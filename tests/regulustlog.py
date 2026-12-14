#!/usr/bin/env python3
"""regulustlog - THE TALK LEDGER PROTOTYPE on the glass (make RRTLOG=1,
apps/regulus/rrtlog.inc, docs/plans/REGULUS-TALK-CHANGES-PLAN.md): a real
NEW RUN on the emulated 5150 with CGA, a lone Hercules and an XT's VGA
(mode 0Dh), driven down regulusmission's road (its seed, its board, its
pokes) to the three talks that move what a ledger says:

  crate   TAKE THE JOB on THE SPARE PUMP: `mission 0` - the crate aboard
  bounty  CLAIM THE BOUNTY (MG3CLAIM): givecr $0; rep FEDS 1; rep
          SCALLYWAGS -1 - credits and standing gained, standing lost
  fine    BARRED's PAY: takecr $0; unbar - credits taken, standing raised

With TLOG=1 (run it on a RRTLOG=1 tree: OS88_TREE=build/trees/tlog) each
choice opens THE LEDGER: its rows laid on a canvas equal to
rrtalk.ledger_rows, and the guest's entries (st_tlog, st_tln) equal to
rrtalk.ledger_bytes(rrtalk.ledger(before, after)) of the run's own state
read before and after the choice - the LOCKSTEP; any key then goes on to
the choice's node. TLOGRED=1 is the red arm: the state before taken with a
credit more, so the lockstep FAILS. Without TLOG (the shipped tree) it
keeps the same moments as they ship - the BEFORE pictures.

TLOGSHOTS=dir (shots/ledger by default) gets each moment's full screen
and its view cropped, both scaled 2x: <adapter>-<moment>-<what>[-view].png

    OS88_TREE=build/trees/tlog TLOG=1 python3 tests/regulustlog.py [--only cga|herc|vga]
    python3 tests/regulustlog.py [--only ...]          # the BEFORE pictures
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
import regulusarrival as RA                                 # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulushold as RH                                    # noqa: E402
import regulusmission as MN                                 # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import regulusseed as RSD                                   # noqa: E402
import rrgal as G                                           # noqa: E402
import rrmsn as MS                                          # noqa: E402
import rrprobe                                              # noqa: E402
import rrtalk as TK                                         # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
TLOG = os.environ.get("TLOG") == "1"
RED = os.environ.get("TLOGRED") == "1"
FAILS = []
GORSE = 2


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulustlog: FAIL " + msg, flush=True)
    return cond


def view_rect(tag):
    """the cockpit's VIEW on the glass (the talk's page), by adapter - cut
    out of each machine's own picture: x, y, w, h"""
    return {"cga": (60, 0, 520, 140), "vga": (60, 0, 520, 140),
            "herc": (105, 0, 480, 244)}[tag]


def shot(m, tag, moment, what):
    from PIL import Image
    d = os.environ.get("TLOGSHOTS") or os.path.join(ROOT, "shots", "ledger")
    os.makedirs(d, exist_ok=True)
    wd, ht, data = m.fbuf(0)
    im = Image.frombytes("RGB", (wd, ht), bytes(data))
    base = os.path.join(d, "%s-%s-%s" % (tag, moment, what))
    im.resize((wd * 2, ht * 2), Image.NEAREST).save(base + ".png")
    x, y, w, h = view_rect(tag)                 # (640 x 200, Hercules 720 x 350)
    sx, sy = wd / (720.0 if tag == "herc" else 640.0), ht / (350.0 if tag == "herc" else 200.0)
    box = (int(x * sx), int(y * sy), int((x + w) * sx), int((y + h) * sy))
    v = im.crop(box)
    v.resize((v.width * 2, v.height * 2), Image.NEAREST).save(base + "-view.png")
    print("regulustlog: %s %s" % (base + ".png", (wd, ht)), flush=True)


def state(m, p):
    """the run's ledger state, as rrtalk.ledger_state reads a ctx"""
    run = K["RRST_RUN"]
    cr = struct.unpack("<I", RG.state_read(m, p, run + K["RRRN_CREDITS"], 4))[0]
    h = RG.state_read(m, p, run + K["RRRN_HOLD"], 64)
    st = [b - 256 if b & 0x80 else b for b in RG.state_read(m, p, run + K["RRRN_STAND"], 6)]
    fu = RG.state_read(m, p, K["RRST_NAV"] + 121, 2)       # (FNV_JFUEL, FNV_SFUEL)
    return (cr, [(h[2 * i], h[2 * i + 1]) for i in range(32)], st, fu[0], fu[1])


def take(m, p, lst, tag, form, cells, nrows, moment):
    """Enter on the chosen choice: the ledger (TLOG) checked and kept, then
    the node after it; else the node as shipped"""
    s0 = state(m, p)
    if RED:
        s0 = (s0[0] + 1,) + s0[1:]
    rows, _n = RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
    if TLOG:
        s1 = state(m, p)
        want = TK.ledger(s0, s1)
        povend = RA.tl().bss("ST_POVEND")
        seg = p.block()["slots"]["M4"][0]
        rd = lambda o, n: bytes(m.read((seg << 4) + povend + o, n))     # noqa: E731
        tsum, tln = rd(0, 1)[0], rd(3, 1)[0]
        log = rd(4, 4 * tln)
        check(tsum == 1 and log == TK.ledger_bytes(want),
              "%s: %s: the ledger up %d, the guest's entries %s (rrtalk.ledger %s: %r)"
              % (tag, moment, tsum, log.hex(), TK.ledger_bytes(want).hex(), want))
        got = MN.card(rows)
        x0 = struct.unpack("<H", RA.stn(m, p, lst, "st_tx0", 2))[0]
        wr = TK.ledger_rows(want)
        for r, w in enumerate(wr):
            g = got.get(r, "")
            g = g if r == 0 else g[x0:]
            check(g == w, "%s: %s: ledger row %d %r (rrtalk %r)" % (tag, moment, r, g, w))
        print("regulustlog: %s: %s: the ledger %r" % (tag, moment, wr[2:-2]), flush=True)
        shot(m, tag, moment, "ledger")
        RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)
        shot(m, tag, moment, "next")
    else:
        shot(m, tag, moment, "before")


def one(tag, machine, form, lst):
    SP, SH = RG._maps()
    g = G.galaxy(MN.GSEED)
    run, names = MN.model(g)
    cells, nrows = (56, 26) if form == "herc" else (32, 16)
    sel = lst.bss("st_sel")
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not RG.new_run_here(m, p, SH, tag, gseed=MN.GSEED, docked=True):
            sys.exit(1)
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
               "NEW RUN docked", 30.0)
        p.wait_ticks(6)
        RG.intro_past(m, p)
        p.wait_ticks(4)
        rb = RG.run_block(m, p)
        here, spoi = rb[K["RRRN_NODE"]], rb[G.run_at("run_flags") + 1] - 1
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        RG.state_poke(m, p, K["RRST_SYS"] + 16 + 16 * spoi + 10, bytes([GORSE]))
        RG.rehail_dock(m, p, tag)
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"] and d["slots"]["M4"][1] == K["RRM_STN"],
               "re-docked", 30.0)
        p.wait_ticks(6)
        os.environ.setdefault("MSNSHOTS", os.path.join(ROOT, "build", "regulus-proto", "tlog"))
        board, c, _e = MN.open_board(m, p, lst, tag, form, run, cells, nrows, sel, "t1")
        bi = MN.offer_at(m, p, board, names["THE SPARE PUMP"])
        if not check(bi is not None, "%s: no SPARE PUMP on the board" % tag):
            return
        RA.typed(m, p, lst, lambda: m.key("Enter"), cells, nrows)      # the offer
        take(m, p, lst, tag, form, cells, nrows, "crate")              # TAKE THE JOB
        NK.key(p, "Enter", "Enter: ON MY WAY")
        p.wait(lambda d: RA.stn(m, p, lst, "st_scr")[0] == 1, "the station menu again", 20.0)
        p.wait_ticks(6)
        # the bounty: regulusmission's DOCK step written, re-docked
        pi = names["WANTED: 1 PIRATE"]
        ent = bytearray(MS.ML_SIZE)
        ent[:8] = bytes([3, pi, 2 | MS.MLS_RES, here, spoi, here, 0xFF, 5])
        struct.pack_into("<H", ent, MS.ML_PAY, 900)
        RG.state_poke(m, p, K["RRST_RUN"] + K["RRRN_MLOG"] + MS.ML_SIZE, bytes(ent))
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        claim = run.step(pi, 2)["node"]
        RG.rehail_dock(m, p, tag)
        p.wait(lambda d: (d["mode"] == K["RRMO_STATION"] and RA.stn(m, p, lst, "st_scr")[0] != 1
                          and RA.stn(m, p, lst, "st_tnode")[0] == claim), "the claim", 20.0)
        RA.typed(m, p, lst, lambda: None, cells, nrows)
        shot(m, tag, "bounty", "choice")
        take(m, p, lst, tag, form, cells, nrows, "bounty")             # CLAIM THE BOUNTY
        NK.key(p, "Enter", "Enter: REQUEST DOCKING")
        p.wait(lambda d: RA.stn(m, p, lst, "st_scr")[0] == 1, "the station menu", 20.0)
        p.wait_ticks(6)
        # the fine: GORSE's standing at the bar, re-docked: BARRED, PAY
        RG.state_poke(m, p, K["RRST_RUN"] + K["RRRN_STAND"] + GORSE - 1,
                      bytes([MS.REP_BAR & 255]))
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        node = TK.START("BARRED")
        RG.rehail_dock(m, p, tag)
        p.wait(lambda d: (d["mode"] == K["RRMO_STATION"] and RA.stn(m, p, lst, "st_scr")[0] != 1
                          and RA.stn(m, p, lst, "st_tnode")[0] == node), "BARRED", 20.0)
        RA.typed(m, p, lst, lambda: None, cells, nrows)
        shot(m, tag, "fine", "choice")
        take(m, p, lst, tag, form, cells, nrows, "fine")               # PAY
        print("regulustlog: %s: the crate, the bounty, the fine" % tag, flush=True)


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    MN.choose()
    if RSD.pick_only():
        sys.exit(0)
    lst = RH.Lst()
    for tag, machine, form in MN.ADAPTERS:
        if only and tag != only:
            continue
        one(tag, machine, form, lst)
    if FAILS:
        print("regulustlog: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulustlog: OK")


if __name__ == "__main__":
    main()
