#!/usr/bin/env python3
"""regulusgatehail - Regulus Run: HAILING A GATE (REGULUS-SPEC 17.12.7) on the
emulated XT's VGA and a lone Hercules, a real run from NEW RUN.

The owner (2026-12-09): "hailing a jump gate in a system gets you a
station's docking-request dialog. It should get a gate person instead, who
tells you to fly through the gate." C with no hail raised hails HERE, and
in a run SCR's nv_ktalk sent every TK_HAIL to the station openers, which
never asked what the POI was: a gate got its "faction's" first-docking
HAIL, REQUEST DOCKING on it.

  1. NEW RUN 2A17 docked, the arrival's pages past, LEAVE;
  2. the system map, J to the system's first GATE: on the arrival no hail
     is raised (a gate has no TK_HAIL entry) and the message line names no
     DOCK (its offer is IA_GATE's, `ENTER GATE`);
  3. C: mode HOLD and STN's talk in TLK - the talk block's node RRTK_GATE
     (talk GATE, topic HAILS), the speaker a STATION, its id the gate's POI;
     TLK's record made for the gate - its faction the system's PRIMARY
     (SY+14), not the gate's POI byte (0) - and the box's face
     rrfac.dock_face's for that faction, the guest's own seed and card;
  4. Enter, Enter (the text out, CLOSE CHANNEL): SYSTEM again, the outcome
     none (no dock: never mode STATION), the gate not greeted;
  5. the system's PRIMARY poked to another faction and C again: that
     faction's face - the holder's, read live.

Red before 17.12.7: the talk block's node is a station HAIL (the gate's
POI byte 10 is 0: SCALLYWAGS' STNSCW, REQUEST DOCKING first).

GATESHOTS=dir keeps the screens.

    python3 tests/regulusgatehail.py [--only vga|herc]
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
import regulushailarr as HA                                 # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import rrfac as F                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
ADAPTERS = (("vga", "os8088_xt_vga"), ("herc", "os8088_5150_herc_gla"))
TALK = 1046                                 # RRST_TALK (20.6)
RRTS_STN = 1
STNS, STNS_N = 204, 12                      # rrstnrec.inc: RRRN_STNS
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusgatehail: FAIL " + msg, flush=True)
    return cond


def shot(m, tag, name):
    d = os.environ.get("GATESHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


def u16(b):
    return struct.unpack("<H", bytes(b))[0]


def equ(name):
    for ln in open(os.path.join(ROOT, "build/rrgen/rrtopic.inc")):
        w = ln.split()
        if len(w) >= 3 and w[0] == name and w[1] == "equ":
            return int(w[2], 0)
    raise SystemExit("regulusgatehail: no %s in rrtopic.inc" % name)


def sseed(sysseed, poi):
    """st_srec's seed: rrgal.mix(seed, poi) then three LCG steps"""
    x = (sysseed ^ (poi * 40503)) & 0xFFFF
    for _ in range(3):
        x = (x * 25173 + 13849) & 0xFFFF
    return x


def tl_read(m, p, name, n):
    seg = p.block()["slots"]["M5"][0]
    return bytes(m.read((seg << 4) + RA.tl().bss(name), n))


def face_id(m, p):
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


def name(i):
    return F.PILOTS[i]["name"] if i else "the placeholder"


def hail_gate(m, p, tag, gate, what, gk):
    """C at the gate: the talk opened, read, closed by its one choice"""
    stns0 = RG.state_read(m, p, K["RRST_RUN"] + STNS, 2 * STNS_N)
    NK.key(p, "KeyC", "C: hail the gate (%s)" % what)
    p.wait(lambda d: d["mode"] in (K["RRMO_HOLD"], K["RRMO_PANEL"]), "C's screen", 20.0)
    p.wait(lambda d: d["mode"] == K["RRMO_HOLD"] and d["slots"]["M5"][1] == K["RRM_TLK"],
           "HOLD: the gate's talk", 20.0)
    p.wait_ticks(40)                    # (the teletype: the text in)
    tb = RG.state_read(m, p, TALK, 8)
    sy = RG.state_read(m, p, K["RRST_SYS"], 16)
    fac = sy[14] if sy[14] < F.F_N else 0
    want = F.dock_face(fac, sseed(u16(sy[10:12]), gate), own(m, p))
    got = face_id(m, p)
    gfac = tl_read(m, p, "st_sfac", 1)[0]
    NK.key(p, "Enter", "Enter: the text out")
    p.wait_ticks(12)
    shot(m, tag, what)
    check(tb[0] == gk and tb[1] == RRTS_STN and tb[2] == gate,
          "%s: %s: the talk block node %d speaker %d id %d (want talk GATE's node %d, a "
          "STATION speaking, the gate's POI %d - a station's hail is the bug, 17.12.7)"
          % (tag, what, tb[0], tb[1], tb[2], gk, gate))
    check(gfac == fac, "%s: %s: TLK's record faction %d (want the system's PRIMARY, SY+14 = %d)"
          % (tag, what, gfac, fac))
    check(got == want, "%s: %s: the gate controller's face %s (want %s: rrfac.dock_face(%d, ...))"
          % (tag, what, name(got) if got is not None else "not the store's", name(want), fac))
    NK.key(p, "Enter", "Enter: CLOSE CHANNEL")
    seen = set()

    def back(d):
        seen.add(d["mode"])
        return d["mode"] == K["RRMO_SYSTEM"]
    p.wait(back, "SYSTEM after the gate's talk", 20.0)
    p.wait_ticks(10)
    out = RG.state_read(m, p, TALK + 3, 1)[0]
    check(K["RRMO_STATION"] not in seen and out == 0,
          "%s: %s: the gate's talk ended in outcome %d, modes %r (want none, no STATION)"
          % (tag, what, out, sorted(seen)))
    check(RG.state_read(m, p, K["RRST_RUN"] + STNS, 2 * STNS_N) == stns0,
          "%s: %s: the run's station records moved (the gate greeted?)" % (tag, what))
    print("regulusgatehail: %s: %-8s holder %-10s -> %s" % (tag, what, F.WORDS[fac], name(got)),
          flush=True)
    return fac


def one(tag, machine):
    gk = equ("RRTK_GATE")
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
        RG.intro_past(m, p)
        p.wait_ticks(4)
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        RG.calm(m, p, None)
        npoi = RG.state_read(m, p, K["RRST_SYS"], 16)[3]
        pois = RG.state_read(m, p, K["RRST_SYS"] + 16, 16 * npoi)
        gates = [i for i in range(npoi) if pois[16 * i + 5] == N.K_GATE]
        if not check(gates, "%s: NEW RUN 2A17's first system has no gate (kinds %r)"
                     % (tag, list(pois[5::16]))):
            return
        gate = gates[0]
        # 2. THE ARRIVAL at the gate: no hail, no DOCK on the line
        HA.jump_to(m, p, tag, gate, npoi)
        t = HA.hail_within(m, p, 4.0)
        p.wait_ticks(20)
        t = HA.note(m, p).split(b"\0")[0] if b"C:ANSWER" not in t else t
        shot(m, tag, "arrived-gate")
        check(b"C:ANSWER" not in t and b"DOCK" not in t,
              "%s: the arrival at the gate (POI %d): the message line %r (want no hail, no DOCK)"
              % (tag, gate, t))
        print("regulusgatehail: %s: at the gate, the line reads %r" % (tag, t), flush=True)
        # 3., 4. C: the gate controller
        fac = hail_gate(m, p, tag, gate, "gate", gk)
        # 5. ANOTHER HOLDER: the face follows SY+14
        other = F.F_KLA if fac != F.F_KLA else F.F_MER
        RG.state_poke(m, p, K["RRST_SYS"] + 14, bytes([other]))
        hail_gate(m, p, tag, gate, "holder-%d" % other, gk)
    FAILS.extend(HA.FAILS)


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    for tag, machine in ADAPTERS:
        if only in (None, tag):
            one(tag, machine)
    if FAILS:
        print("regulusgatehail: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusgatehail: OK - a gate's hail is the gate controller's talk, closing, "
          "the holder's face; no hail and no DOCK on the arrival")


if __name__ == "__main__":
    main()
