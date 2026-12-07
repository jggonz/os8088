#!/usr/bin/env python3
"""regulusnewrun.py - REGULUS RUN's NEW RUN pages against their host model,
pixel for pixel (REGULUS-SPEC 15.10, Wave H5; the row `regulus-newrun`).

    python3 tests/regulusnewrun.py [cga|herc|vga ...]   (default: all three)

On each machine boot, open REGULUS, Enter, and on a fresh disk's slot 1 (a
new pilot: WREN alone unlocked, CROWNS 0) take NEW RUN by keys, reading the
card back after every key - every pixel outside the view's interior and the
plate's inside it, on every page the mode draws - against
tools/rrtitle.py's newrun_rows() of the same state (the guest's own glyphs,
out of TABLES):

  1. Enter: THE EXCHANGE (the coin, CROWNS 0, the stub's words);
  2. Enter: YOUR SHIP - WREN, its role and its three lines, the plate WREN's;
  3. Right: KITE - LOCKED 300 CROWNS, the plate KITE's; Enter: the foot
     bar says THE EXCHANGE UNLOCKS IT and the page stays; Left: WREN;
  4. Enter: YOUR PILOT - VANCE with his portrait; Right: the empty card
     (NO PILOT's frame); Enter: NO PILOT HERE YET; Left: VANCE;
  5. Enter: PERKS; Enter: THE GALAXY with the seed SHL rolled (read out of
     its bss) - a digit types nothing outside debug mode;
  6. Esc four times steps back to THE EXCHANGE, each page equal; Esc the
     TITLE (rrtitle.page_rows).
Then (CGA only) Enter through to the seed, debug mode on (RRO_DEBUG poked):
the seed page's keys line, C 0 D E typed, and Enter: the run starts as WREN,
and its first save writes rrship.new_run's pilot, credits (500), arrival
step and cargo into slot 1 - its tanks full and DOCKED at the home system's
first station (RR_ABI 68), then the STATION screen.

Red (by hand): the pilot row's portrait a cell to the left; a locked class
taken without debug mode (step 3's Enter moves on); sh_nrun3 not called
(the credits 0).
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
import regulustitle as RT  # noqa: E402

K = rrprobe.K
MACHINES = {"cga": "os8088_5150_cga_gla", "herc": "os8088_5150_herc_gla",
            "vga": "os8088_xt_vga"}
OUT = os.path.abspath(os.environ.get("RRNEWRUN", os.path.join(REPO, "build", "rrnewrun")))
SHOTS = os.environ.get("RRSHOTS")
FAILS = []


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


def compare(m, p, ad, fnt, rows, tag, what):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(SHOTS, "%s-%s.png" % (tag, what.replace(" ", "-"))), wd, ht, data)
    want = TT.render_page(ad, rows, fnt)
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
        st = dict(cls=0, pil=0, pts=0, unlocked=1)

        def cmp(step, what, **kw):
            d = dict(st)
            d.update(kw)
            compare(m, p, ad, fnt, TT.newrun_rows(ad, step, seed=seed(), **d), ad, what)
        key(p, "Enter", 12)
        cmp(TT.NR_STORE, "the exchange")
        key(p, "Enter")
        cmp(TT.NR_SHIP, "your ship WREN")
        key(p, "ArrowRight")
        cmp(TT.NR_SHIP, "KITE locked", cls=1)
        key(p, "Enter")
        cmp(TT.NR_SHIP, "KITE Enter refused", cls=1, msg=TT.NR_LOCKED)
        key(p, "ArrowLeft")
        cmp(TT.NR_SHIP, "WREN again")
        key(p, "Enter")
        cmp(TT.NR_PILOT, "your pilot VANCE")
        key(p, "ArrowRight")
        cmp(TT.NR_PILOT, "the empty card", pil=S.BG_N)
        key(p, "Enter")
        cmp(TT.NR_PILOT, "no pilot here yet", pil=S.BG_N, msg=TT.NR_NOPILOT)
        key(p, "ArrowLeft")
        key(p, "Enter")
        cmp(TT.NR_PERKS, "perks")
        key(p, "Enter")
        s0 = seed()
        cmp(TT.NR_SEED, "the galaxy")
        key(p, "Digit5")
        check(seed() == s0, "%s: a digit outside debug mode types nothing (%04X)" % (ad, seed()))
        for step, what in ((TT.NR_PERKS, "back to perks"), (TT.NR_PILOT, "back to the pilot"),
                           (TT.NR_SHIP, "back to the ship"), (TT.NR_STORE, "back to the exchange")):
            key(p, "Escape")
            cmp(step, what)
        key(p, "Escape", 12)
        rows, _c = TT.page_rows(ad, 1, S.SW_EMPTY, None)
        compare(m, p, ad, fnt, rows, ad, "the title again")
        if ad == "cga":
            run_leg(m, p, SH, fnt, cmp)
        M.keystroke(m, "Escape")


def run_leg(m, p, SH, fnt, cmp):
    """debug mode, a typed seed, the run, its first save"""
    sp = p.block()["spine"]
    M.heap_read(m, lambda mm: mm.write((sp << 4) + K["RR_OPT_OFF"] + K["RRO_DEBUG"], b"\x01"),
                "RRO_DEBUG")
    for _ in range(5):
        key(p, "Enter")
    cmp(TT.NR_SEED, "the galaxy in debug mode", debug=True)
    for k in ("KeyC", "Digit0", "KeyD", "KeyE"):
        key(p, k, 3)
    cmp(TT.NR_SEED, "C0DE typed", debug=True)
    key(p, "Enter", 2)
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"] and d["bracket"], "the run", 60.0)
    p.wait_ticks(40)
    d = p.spine_read(K["RR_RUN_OFF"], K["RRSAV_SIZE"])
    at = struct.unpack_from("<H", d, K["RRSAV_IMG"])[0]
    rec = p.spine_read(at, S.SL_SIZE)
    why, r = S.load_slot(rec, 1)
    if not check(why == S.SW_OK, "the run's first save: slot 1 loads (%r)" % why):
        return
    _g, blk, _ = S.new_run(0, 0, 0xC0DE, S.meta_new())
    run = r["run"]
    for f in ("run_bg", "run_credits", "run_intro", "run_hold", "run_dock"):
        a, n = (S.run3_at("run_flags") + 1 if f == "run_dock" else S.run3_at(f),
                {"run_bg": 1, "run_credits": 4, "run_intro": 1, "run_hold": 2 * S.CELLS, "run_dock": 1}[f])
        check(run[a:a + n] == blk[a:a + n], "the run's first save: %s %s (rrship.new_run %s)"
              % (f, run[a:a + n][:8].hex(), blk[a:a + n][:8].hex()))
    sh = S.ship_unpack(run[S.run3_at("run_ship"):S.run3_at("run_ship") + S.SHIP_SIZE])
    check(sh["cls"] == 0, "the run flies WREN (%d)" % sh["cls"])
    check((sh["jfuel"], sh["sfuel"]) == (S.JTANK[0], S.STANK[0]),
          "the run's first save: the tanks %d, %d (want full: %d, %d - RR_ABI 68)"
          % (sh["jfuel"], sh["sfuel"], S.JTANK[0], S.STANK[0]))
    try:                                # NEW RUN starts DOCKED (RR_ABI 68)
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "docked", 20.0)
    except M.MartyError:
        pass
    check(p.block()["mode"] == K["RRMO_STATION"], "NEW RUN after its save: mode %d (want "
          "STATION: a run starts docked)" % p.block()["mode"])


def main(argv):
    SH = shl_maps()
    for ad in argv or ["cga", "herc", "vga"]:
        one(ad, SH)
    print("regulusnewrun: %s" % ("OK" if not FAILS else "%d FAILED" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
