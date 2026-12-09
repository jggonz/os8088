#!/usr/bin/env python3
"""regulusdockface - Regulus Run: THE DOCKMASTER'S FACE (REGULUS-SPEC
21.8.1) on the emulated 5150 with CGA, a lone Hercules and an XT's VGA, a
real run from NEW RUN.

The owner (2026-12-09): "A Guild station is not showing any pilot art in
the docking request dialog ... This is supposed to be 'pick a random pilot
from that faction's art for this station'." A station speaker's box (a
`who station` node) shows one of the station's FACTION's portraits out of
THE PILOT STORE, picked by the station's seed (rrfac.dock_face, NORMATIVE),
never the player's own; a station of no faction the framed `?`.

  1. NEW RUN docked: the backstory's DOCKMASTER ORRIN (a `who station` node
     of nobody's talk) shows the home station's face;
  2. LEAVE; for every faction poked into the home station's POI record
     (byte 10) the hail's box (C, STN's talk in TLK) draws the face
     rrfac.dock_face names for that faction, the guest's own st_sseed and
     the run's card - read as the asset TLK's st_pbox took (st_fa) against
     the store's directory (RRF_DIR);
  3. the same station opened again: the same face;
  4. another system seed (another station's identity) under THE MERIDIAN
     GUILD: another of its faces;
  5. the run's card poked to MOREL (a Guild pilot) and a seed whose pick is
     MOREL: the face passed over for the row's first;
  6. NOBODY: no face (st_fa untouched: the placeholder).

Red without 21.8.1: every station box is the placeholder, st_fa 0.

DOCKSHOTS=dir keeps the screens.

    python3 tests/regulusdockface.py [--only cga|herc|vga]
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
import regulusnavkeys as NK                                 # noqa: E402
import rrfac as F                                           # noqa: E402
import rrprobe                                              # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
ADAPTERS = (("cga", "os8088_5150_cga_gla"),
            ("herc", "os8088_5150_herc_gla"),
            ("vga", "os8088_xt_vga"))
STNS, STNS_N = 204, 12                      # rrstnrec.inc: RRRN_STNS
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusdockface: FAIL " + msg, flush=True)
    return cond


def shot(m, tag, name):
    d = os.environ.get("DOCKSHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


def u16(b):
    return struct.unpack("<H", bytes(b))[0]


def sseed(sysseed, poi):
    """st_srec's station seed: rrgal.mix(seed, poi) then three LCG steps"""
    x = (sysseed ^ (poi * 40503)) & 0xFFFF
    for _ in range(3):
        x = (x * 25173 + 13849) & 0xFFFF
    return x


def tl_read(m, p, name, n):
    seg = p.block()["slots"]["M5"][0]
    return bytes(m.read((seg << 4) + RA.tl().bss(name), n))


def tl_poke(m, p, name, b):
    """only while TLK holds slot M5 (else its next load is zeros anyway)"""
    seg, mod = p.block()["slots"]["M5"][:2]
    if mod == K["RRM_TLK"]:
        m.pause()
        try:
            m.write((seg << 4) + RA.tl().bss(name), bytes(b))
        finally:
            m.run()


def face_id(m, p):
    """the face st_pbox put: st_fa against the store's directory -> the
    pilot id, 0 none (st_fa left 0: the placeholder), None no match"""
    fa = u16(tl_read(m, p, "st_fa", 2))
    if fa == 0:
        return 0
    tb = p.block()["segs"]["TABLES"] << 4
    d = bytes(m.read(tb + K["RRF_OFF"] + K["RRF_DIR"], 2 * (F.P_N + 1)))
    ids = [i for i in range(1, F.P_N + 1) if u16(d[2 * i:2 * i + 2]) == fa]
    return ids[0] if ids else None


def own(m, p):
    bg = RG.run_block(m, p)[K["RRRN_BG"]]
    return F.P_VANCE + bg if bg < 6 else F.P_VANCE


def open_hail(m, p, tag, home, what):
    """C at the home station, not greeted: STN's talk in TLK, its first
    node's box drawn -> (the face's id, the faction, the guest's seed)"""
    RG.state_poke(m, p, K["RRST_RUN"] + STNS, bytes(2 * STNS_N))   # (not greeted)
    tl_poke(m, p, "st_fa", b"\0\0")
    NK.key(p, "KeyC", "C: the station's hail (%s)" % what)
    p.wait(lambda d: d["mode"] == K["RRMO_HOLD"] and d["slots"]["M5"][1] == K["RRM_TLK"],
           "HOLD: the hail's talk", 20.0)
    p.wait_ticks(12)
    got = face_id(m, p), tl_read(m, p, "st_sfac", 1)[0], u16(tl_read(m, p, "st_sseed", 2))
    shot(m, tag, what.replace(" ", "-"))
    NK.key(p, "Escape", "Esc: JUST PASSING")
    p.wait_ticks(4)
    NK.key(p, "Escape", "Esc: CLOSE CHANNEL")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the hail", 20.0)
    p.wait_ticks(20)
    return got


def name(i):
    return F.PILOTS[i]["name"] if i else "the placeholder"


def one(tag, machine):
    SP, SH = RG._maps()
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not RG.new_run_here(m, p, SH, tag, docked=True):
            check(False, "%s: no NEW RUN" % tag)
            return
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 30.0)
        p.wait_ticks(6)
        home = RG.run_block(m, p)[9] - 1
        sys0 = u16(RG.state_read(m, p, K["RRST_SYS"] + 10, 2))
        fac0 = RG.state_read(m, p, K["RRST_SYS"] + 16 + 16 * home + 10, 1)[0]
        # 1. THE BACKSTORY's DOCKMASTER ORRIN (nobody's talk, a station node)
        n = 0
        while RG.run_block(m, p)[G_INTRO()] == 1 and n < 3:
            NK.key(p, "Escape", "past the tutorial")
            p.wait_ticks(4)
            n += 1
        if check(RG.run_block(m, p)[G_INTRO()] == 2, "%s: NEW RUN: no backstory talk "
                 "(run_intro %d)" % (tag, RG.run_block(m, p)[G_INTRO()])):
            p.wait_ticks(12)
            want = F.dock_face(fac0, sseed(sys0, home), own(m, p))
            got = face_id(m, p)
            shot(m, tag, "orrin")
            check(got == want and want, "%s: the backstory's DOCKMASTER at the home station "
                  "(faction %d): %s (want %s, rrfac.dock_face)" % (tag, fac0, name(got) if got is not None
                                                                    else "no store face", name(want)))
        RG.intro_past(m, p)
        p.wait_ticks(4)
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        RG.calm(m, p, None)
        fpoi = K["RRST_SYS"] + 16 + 16 * home + 10

        def case(fac, sysseed, what):
            RG.state_poke(m, p, fpoi, bytes([fac]))
            RG.state_poke(m, p, K["RRST_SYS"] + 10, struct.pack("<H", sysseed))
            got, gfac, gseed = open_hail(m, p, tag, home, what)
            want = F.dock_face(fac, sseed(sysseed, home), own(m, p))
            check(gfac == fac and gseed == sseed(sysseed, home),
                  "%s: %s: the talk's station faction %d seed %04X (want %d %04X)"
                  % (tag, what, gfac, gseed, fac, sseed(sysseed, home)))
            check(got == want, "%s: %s: the dockmaster's face %s (want %s: rrfac.dock_face(%d, %04X))"
                  % (tag, what, name(got) if got is not None else "not the store's", name(want),
                     fac, sseed(sysseed, home)))
            print("regulusdockface: %s: %-24s faction %-10s -> %s" % (tag, what, F.WORDS[fac], name(got)),
                  flush=True)
            return got
        # 2. EVERY FACTION, 3. the same station again
        g1 = case(F.F_MER, sys0, "guild")
        check(case(F.F_MER, sys0, "guild again") == g1, "%s: the same Guild station twice: "
              "two faces" % tag)
        for f in range(2, F.F_N):
            case(f, sys0, "faction %d" % f)
        # 4. ANOTHER GUILD STATION (another seed): another face
        s2 = next(s for s in range(sys0 + 1, sys0 + 4096)
                  if F.dock_face(F.F_MER, sseed(s & 0xFFFF, home)) not in (g1, 0)) & 0xFFFF
        g2 = case(F.F_MER, s2, "guild other")
        check(g2 != g1 and g2 in F.dock_faces(F.F_MER), "%s: two Guild stations: %s and %s "
              "(want two of the Guild's faces)" % (tag, name(g1), name(g2)))
        # 5. THE PLAYER'S OWN FACE passed over: the card MOREL, a seed whose
        # pick is MOREL
        morel = F.pilot_id("MOREL")
        RG.state_poke(m, p, K["RRST_RUN"] + K["RRRN_BG"], bytes([morel - F.P_PLAYER0]))
        s3 = next(s for s in range(sys0, sys0 + 4096)
                  if F.dock_face(F.F_MER, sseed(s & 0xFFFF, home)) == morel) & 0xFFFF
        g3 = case(F.F_MER, s3, "guild, MOREL flying")
        check(g3 != morel and g3 in F.dock_faces(F.F_MER), "%s: the player's own face MOREL "
              "at a Guild station whose pick is MOREL: %s" % (tag, name(g3)))
        # 6. NOBODY: the placeholder
        check(case(0, sys0, "nobody") == 0, "%s: NOBODY's station drew a face" % tag)


def G_INTRO():
    import rrgal as G
    return G.run_at("run_intro")


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    for tag, machine in ADAPTERS:
        if only and tag != only:
            continue
        one(tag, machine)
    if FAILS:
        print("regulusdockface: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusdockface: OK - the dockmaster is its station's faction's face, by its seed")


if __name__ == "__main__":
    main()
