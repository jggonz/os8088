#!/usr/bin/env python3
"""rrtitlebench.py - what the TITLE'S VIEW costs R3D (REGULUS-SPEC 15.9.5).

A MEASUREMENT, not a suite row: SHL and FLT unloaded, the host pins SHL's
own title packets (rrtitle.title_scene: the class's ship turning a yaw step
a frame, the dust drifting) into SCENE one frame at a time and MartyPC's
cycle counter times R3D's draw (r3_draw to r3_t_end) and the whole frame
(the spine's frame end to the next) - the same N frames, the same yaws and
the same dust, in three variants:

    ship    the ship alone (today's title before 15.9)
    title   the ship, the planet KEPT (RRSF_BDKEEP) and the plate's
            RRSF_DUSTX - the title as built
    nokeep  the ship and the planet with no keep (drawn every frame)

    python3 tools/rrtitlebench.py MACHINE [FRAMES] [CLASS]   # h, c, v or a name

Prints a line a variant: the mean and the worst frame, R3D's and the
frame's, cycles and ms at 4.77 MHz; and title less ship.
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.chdir(REPO)
import os88ui            # noqa: E402
import os88marty as M    # noqa: E402
import rrprobe           # noqa: E402
import rrrender as R     # noqa: E402
import rrtitle as TT     # noqa: E402
from rrbench import lstoff, MACH     # noqa: E402

K = R.abi_equs()
HZ = 4.772727
machine = MACH.get(sys.argv[1], sys.argv[1])
NF = int(sys.argv[2]) if len(sys.argv) > 2 else 40
CLS = int(sys.argv[3]) if len(sys.argv) > 3 else 0
AD = {"os8088_5150_herc_gla": "herc", "os8088_5150_cga_gla": "cga", "os8088_xt_vga": "vga"}[machine]
R3LST = {"herc": "build/rr3dk.lst", "cga": "build/rr3dc.lst", "vga": "build/rr3dp.lst"}[AD]


def fend():
    Ls = open("build/regulus.lst").read().split("\n")
    k = next(n for n, ln in enumerate(Ls) if "call rr_mailbox" in ln and "between frames" in ln)
    while not re.match(r"\s*\d+ ([0-9A-F]{8}) 30C0", Ls[k]):
        k -= 1
    return int(re.match(r"\s*\d+ ([0-9A-F]{8})", Ls[k]).group(1), 16)


FEND = fend()
A3, Z3 = lstoff(R3LST, "r3_draw"), lstoff(R3LST, "r3_t_end")
STAGES = ["r3_draw", "r3_t_dust", "r3_t_erase", "r3_t_dplot", "r3_t_raster", "r3_t_mesh",
          "r3_t_lines", "r3_t_list", "r3_t_end"]
SOFF = [lstoff(R3LST, n) for n in STAGES]


def variant(v, k, state):
    sc = TT.title_scene(CLS, 400 + 2 * k, AD, planet=v not in ("ship", "plate"),
                        plate=v in ("title", "plate"))
    if v == "nokeep":
        sc.pop("bdkeep")
    if state is None:
        sc["dust"] = [[0, 0, 0]] * TT.SH_NDUST
        sc["dseed"] = 0
    else:
        sc["dust"], sc["dseed"] = state
    return sc


with os88ui.boot("build/os8088-360.img", apps="build/regulus360.img", machine=machine,
                 quick=True, verbose=False) as ui:
    m = ui.m
    ui.path("B:/REGULUS.O88")
    M.keystroke(m, "Enter")
    p = rrprobe.Probe(m)
    p.wait(lambda d: d["bracket"] and d["frames"] > 3, "flying", guest=60)
    p.command(rrprobe.K["RRMB_UNLOAD"], rrprobe.K["RRS_W1"])
    p.command(rrprobe.K["RRMB_UNLOAD"], rrprobe.K["RRS_M1"])
    scn = p.block()["segs"]["SCENE"]
    spine = p.block()["spine"]
    res = {}
    seq = 1000
    for v in os.environ.get("RRTBV", "ship,title,nokeep").split(","):
        g = dict(R.T.ADAPTERS[TT.GEO[AD]])
        state = None
        r3, fr, st_ = [], [], []
        for k in range(NF + 4):
            sc = variant(v, k, state)
            seq += 1
            if m.stopped():
                m.run()
            m.breakpoints([{"type": "execseg", "seg": spine, "off": FEND}])
            m.wait_stop(60)
            m.write(m.lin(scn, 0), R.pack_scene(sc, flags=K["RRSF_EXT"], seq=seq))
            sa = R.advance(sc, g)
            state = (sa["dust"], sa["dseed"])
            w2 = p.block()["slots"]["W2"][0]
            f0 = int(m.status()["cycles"])
            cs = []
            for so in SOFF:
                m.breakpoints([{"type": "execseg", "seg": w2, "off": so}])
                m.run()
                m.wait_stop(60)
                cs.append(int(m.status()["cycles"]))
            c0, c1 = cs[0], cs[-1]
            if k >= 4:
                st_.append([b - a for a, b in zip(cs, cs[1:])])
            m.breakpoints([{"type": "execseg", "seg": spine, "off": FEND}])
            m.run()
            m.wait_stop(60)
            f1 = int(m.status()["cycles"])
            if k >= 4:                  # (the pages hold the planet by then)
                r3.append(c1 - c0)
                fr.append(f1 - f0)
        m.breakpoints([])
        m.run()
        res[v] = (r3, fr)
        print("%-6s %-7s stages: %s" % (AD, v, " ".join("%s %d" % (STAGES[j][5:], sum(x[j] for x in st_) / len(st_))
                                                      for j in range(len(STAGES) - 1))), flush=True)
        print("%-6s %-7s R3D mean %7d worst %7d (%.1f ms)  frame mean %7d worst %7d (%.1f ms)"
              % (AD, v, sum(r3) / len(r3), max(r3), sum(r3) / len(r3) / HZ / 1000,
                 sum(fr) / len(fr), max(fr), sum(fr) / len(fr) / HZ / 1000), flush=True)
    d = [a - b for a, b in zip(res["title"][0], res["ship"][0])]
    print("%-6s title less ship, R3D a frame: mean %+d, min %+d, max %+d; the whole frame: mean %+d"
          % (AD, sum(d) / len(d), min(d), max(d),
             sum(a - b for a, b in zip(res["title"][1], res["ship"][1])) / len(d)))
