#!/usr/bin/env python3
"""rrnavcost.py - Regulus Run: what R3D's NAV extension COSTS a frame
(REGULUS-SPEC 17.9, Wave N3), measured on MartyPC.

    python3 tools/rrnavcost.py MACHINE ADAPTER [GROUP...]
        MACHINE os8088_5150_herc_gla / os8088_5150_cga_gla / os8088_xt_vga
                (os8088_5150_both_gla with RRPRIMARY=herc: R3D into COMPOSE)
        ADAPTER herc / cga / planar16 / hercpage
        GROUP   marks, bigmarks, streaks, big, phase, sub (default: all);
                mk, stk: one scene of marks, of streaks (for RRTRACE)

A MEASUREMENT, not a suite row. As tools/rrexact.py: FLT and SHL unloaded,
the host owns SCENE; here the host writes a NEW packet at every entry to
R3D's draw verb (the guest paused), so every frame is drawn - a turning
pose, moving markers, a jump's dust - and reads MartyPC's cycle counter at
R3D's stages (r3_t_*), at V's PRESENT and at the next frame's input. Each
GROUP runs its scenes against a twin without the feature, 16 frames each;
the report is per scene: R3D's draw, the erase, raster, lines (marks,
markers) and list stages, and PRESENT, mean and worst, thousands of cycles.
RRSHOTS=DIR writes the glass of each scene's last frame there. RRTRACE=N
steps the Nth frame of each scene instruction by instruction from R3D's
draw to its end (rrbench.trace_frame) and prints its cycles by routine
(RRTRACEOUT: the per-line JSON).
"""
import sys, os, struct, math, copy
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.chdir(os.environ.get('RRROOT', REPO))
import os88ui, os88marty, rrprobe, rrrender as R, rrtables as T

machine, adapter = sys.argv[1], sys.argv[2]
groups = sys.argv[3:] or ["marks", "bigmarks", "streaks", "big", "phase", "sub"]
K = R.abi_equs()
PG = adapter == "hercpage"
g = dict(T.ADAPTERS["herc" if PG else adapter])
L = R.DEFAULT_LIGHT
NF = 16
w, h = g["w"], g["h"]
cx, cy = w // 2, h // 2
ppb = {"1bpp": 8, "2bpp": 4, "planar16": 8}[g["fmt"]]


def turn(k, yaw0=20, pitch0=10):
    return ("t", yaw0 + 3 * k, pitch0 + (k % 5), k)


def seq_marks(on):
    im, isel = T.ink(T.MAT["beam"], 0), T.ink(T.MAT["glow"], 0)
    for k in range(NF):
        sc = R.ship_scene("station", 700, turn(k), 0, (20 + k, -10))
        sc["backdrop"] = {"kind": "planet", "dir": R.unit((-0.3 + 0.004 * k, 0.15, 1)), "radius": 500,
                          "mat": "steel", "shade": 5, "night": [60, -40], "nightmat": "night", "nightshade": 1}
        sc["dust"], sc["dseed"] = [[0, 0, 0]] * 16, 0
        mk = [[cx + 30 + k, cy - 12, 6, 2, isel, 0]] + \
             [[cx + dx + k, cy + dy, 4, 1, im, 0] for dx, dy in ((-80, 20), (70, 30), (-40, -40), (90, -35), (-100, -10))]
        sc["navx"] = {"markers": mk} if on else {}
        yield sc


def seq_bigmarks(half, n=6, r=900):
    """The overlay round a LARGE planet (17.19's bad scene): the planet's own
    doubled square of `half` rows round its disc (half 0: the disc's own
    half-height + 3, enclosing it), five more squares round POIs in front
    of it, a station far off; turning slowly."""
    im, isel = T.ink(T.MAT["beam"], 0), T.ink(T.MAT["glow"], 0)
    for k in range(NF):
        sc = R.ship_scene("station", 2400, turn(k), 1, (-200 + 4 * k, 60))
        sc["backdrop"] = {"kind": "planet", "dir": R.unit((0.03 - 0.002 * k, 0.02, 1)), "radius": r,
                          "mat": "steel", "shade": 5, "night": [60, -40], "nightmat": "night", "nightshade": 1}
        b = R.backdrop_box(sc["backdrop"], g)
        pcx, pcy = (b[0] + b[2]) * ppb // 2, (b[1] + b[3]) // 2
        mk = [[pcx, pcy, half or (b[3] - b[1]) // 2 + 3, 2, isel, 0]] + \
             [[cx + dx - k, cy + dy, 4 if j else 6, 1, im, 0] for j, (dx, dy) in
              enumerate(((-80, 20), (70, 30), (-40, -40), (90, -35), (-100, -10)))]
        sc["navx"] = {"markers": mk[:n]} if n else {}
        yield sc


def seq_streaks(on, move=160):
    for k in range(NF):
        sc = {"objects": [], "light": L, "dust": [[0, 0, 0]] * 12, "dseed": 0 if k == 0 else None,
              "motion": {"move": move}}
        if on:
            sc["navx"] = {"streak": True,
                          "markers": [[cx - 50 + 4 * k, cy + 10, 0, 0, T.ink(T.MAT["dust"], 7), 0],
                                      [cx + 60 + 5 * k, cy - 20, 0, 0, T.ink(T.MAT["dust"], 7), 0]]}
        yield sc


def seq_big(grow, model="station", planet=True):
    for k in range(NF):
        sc = R.ship_scene(model, 300, turn(k, 28, 10), 0, (60, -40))
        sc["objects"][0].update(big=grow > 0, grow=grow)
        sc["navx"] = {}
        if planet:
            sc["backdrop"] = {"kind": "planet", "dir": R.unit((-0.25 + 0.003 * k, -0.12, 1)), "radius": 800,
                              "mat": "steel", "shade": 5, "night": [70, 30], "nightmat": "night", "nightshade": 1}
        yield sc


def seq_phase(ph, nx=True, r=1024, lace=False):
    for k in range(NF):
        sc = {"objects": [], "light": L, "interlace": lace,
              "backdrop": {"kind": "planet", "dir": R.unit((0.02 + 0.003 * k, -0.01, 1)), "radius": r,
                           "mat": "steel", "shade": 5, "night": [-80, 50], "nightmat": "night", "nightshade": 1,
                           "phase": ph}}
        if nx:
            sc["navx"] = {}
        yield sc


def seq_sub(model):
    sw, sh = (176, 120) if g["fmt"] == "1bpp" else (96, 72)
    sub = [((w - sw) // ppb // 2) & ~1, ((h - sh) // 2) & ~3, sw // ppb, sh]
    for k in range(NF):
        if model == "planet":
            sc = {"objects": [], "light": L, "backdrop": {
                "kind": "planet", "dir": [0, 0, 16384], "radius": 700, "mat": "steel", "shade": 5,
                "night": [-90, 20], "nightmat": "night", "nightshade": 1, "phase": 40 - 6 * k}}
        else:
            sc = R.ship_scene(model, 300, ("t", 8 * k, 16, 0), 0)
        sc["navx"] = {"sub": sub}
        yield sc


SEQS = {
    "marks": [("no markers", lambda: seq_marks(False)), ("6 markers", lambda: seq_marks(True))],
    "bigmarks": [("big planet, no markers", lambda: seq_bigmarks(16, 0)),
                 ("big planet, sel 16 + 5", lambda: seq_bigmarks(16)),
                 ("big planet, sel round it + 5", lambda: seq_bigmarks(0)),
                 ("planet r500, sel round it + 5", lambda: seq_bigmarks(0, 6, 500)),
                 ("planet r300, sel round it + 5", lambda: seq_bigmarks(0, 6, 300)),
                 ("planet fills, sel 60 + 5", lambda: seq_bigmarks(60, 6, 2000))],
    "mk": [("6 markers", lambda: seq_marks(True))],
    "stk": [("12 streaks move 100", lambda: seq_streaks(True, 100))],
    "streaks": [("12 dust", lambda: seq_streaks(False)), ("12 streaks move 60", lambda: seq_streaks(True, 60)),
                ("12 streaks move 100", lambda: seq_streaks(True, 100)),
                ("12 streaks, 2 glare", lambda: seq_streaks(True)),
                ("12 streaks move 255", lambda: seq_streaks(True, 255))],
    "big": [("dock x1.00", lambda: seq_big(0)), ("dock x1.125 (g4)", lambda: seq_big(4)),
            ("dock x1.25 (g8)", lambda: seq_big(8)), ("gunship x1.25", lambda: seq_big(8, "gunship", False))],
    "phase": [("planet 14deg, no NAVX", lambda: seq_phase(0, False)), ("phase 0", lambda: seq_phase(0)),
              ("phase +60", lambda: seq_phase(60)), ("phase +120", lambda: seq_phase(120)),
              ("phase -60", lambda: seq_phase(-60)), ("phase -108", lambda: seq_phase(-108)),
              ("phase -60 interlaced", lambda: seq_phase(-60, lace=True))],
    "sub": [("sub station", lambda: seq_sub("station")), ("sub gunship", lambda: seq_sub("gunship")),
            ("sub planet", lambda: seq_sub("planet"))],
}


def lstoff(lst, label):
    import re
    Ls = open(lst).read().split("\n")
    for i, l in enumerate(Ls):
        if re.search(r"(^|\s)%s:" % re.escape(label), l):
            for l2 in Ls[i + 1:]:
                mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                if mm:
                    return int(mm.group(1), 16)
    raise KeyError(label)


R3LST = {"herc": "build/rr3dh.lst", "cga": "build/rr3dc.lst", "planar16": "build/rr3dp.lst",
         "hercpage": "build/rr3dk.lst"}[adapter]
PRIMARY = os.environ.get("RRPRIMARY")
card = 0
with os88ui.boot("build/os8088-360.img", apps="build/regulus360.img", machine=machine,
                 quick=PRIMARY is None) as ui:
    m = ui.m
    if PRIMARY:
        sys.path.insert(0, os.path.join(REPO, "tests"))
        import dispcp, os88sym
        S = os88sym.linear
        cards = {c["idx"]: c for c in m.cards()}
        want = dispcp.PRIMARY_CARD[PRIMARY]
        card = [i for i, c in cards.items() if c["type"] == want][0]
        kind = [k for k, v in dispcp.KIND_CARD.items() if v == want][0]
        if m.read(S("vid_kind"), 1)[0] != kind:
            dispcp.open_panel(m, ui.mo, S, os88marty.settle)
            dispcp.set_primary(m, ui.mo, S, os88marty.settle,
                               dispcp.adapter_row(m.read(S("vid_avail"), 1)[0], kind), card=card)
            dispcp.close_panel(m, ui.mo, S, os88marty.settle, card=card)
        ui.card = card
    ui.path("B:/REGULUS.O88")
    os88marty.keystroke(m, "Enter")
    p = rrprobe.Probe(m)
    d = p.wait(lambda d: d["bracket"] and d["frames"] > 3, "flying", guest=60)
    p.command(rrprobe.K["RRMB_UNLOAD"], rrprobe.K["RRS_W1"])
    p.command(rrprobe.K["RRMB_UNLOAD"], rrprobe.K["RRS_M1"])
    scn = d["segs"]["SCENE"]
    b = p.block()
    w2 = b["slots"]["W2"][0]
    vseg = b["slots"]["V"][0]
    names, bps = {}, []

    def bp(seg, off, name):
        bps.append({"type": "execseg", "seg": seg, "off": off})
        names[((seg << 4) + off) & 0xFFFFF] = name

    def verb(seg, v):
        return struct.unpack("<H", bytes(m.read(m.lin(seg, K["RRH_VERBS"] + 2 * v), 2)))[0]
    bp(w2, verb(w2, 4), "draw")
    for s in ("dust", "erase", "dplot", "raster", "mesh", "lines", "list", "end"):
        bp(w2, lstoff(R3LST, "r3_t_" + s), s)
    bp(vseg, verb(vseg, 4), "present")
    m.breakpoints(bps)
    seqn = [1000]
    print("%-9s %-26s %s" % (adapter, "scene", "   FRAME     draw   xform  dust   erase  dplot raster  lines   list present (k cycles: mean/worst; FRAME = draw to draw, the whole frame; present = V.PRESENT to the next draw)"))
    for grp in groups:
        for title, mk in SEQS[grp]:
            frames = []
            state = None
            gen = mk()
            cur, pres = None, None
            nwritten = 0
            pending = None
            while True:
                m.run()
                if not m.wait_stop(120, poll=0.001):
                    raise SystemExit("no stop")
                st = m.status()
                nm = names.get(((st["cs"] << 4) + st["ip"]) & 0xFFFFF)
                c = int(st["cycles"])
                if nm is None:
                    continue
                if nm == "draw":
                    if cur is not None and "end" in cur and "present" in cur:
                        cur["next"] = c
                        frames.append(cur)
                    if nwritten == NF:      # (the last frame is on the glass)
                        if os.environ.get("RRSHOTS"):
                            wd, ht, data = m.fbuf(card=card)
                            os88marty.write_png_rgb(os.path.join(os.environ["RRSHOTS"], "guest_%s_%s.png" % (
                                adapter, "".join(ch if ch.isalnum() else "_" for ch in title))), wd, ht, data)
                        break
                    sc = next(gen)
                    if sc.get("dseed", 0) is None and state:       # (the dust carried on)
                        sc = dict(sc, dust=state["dust"], dseed=state["dseed"])
                    elif sc.get("dseed", 0) is None:
                        sc["dseed"] = 0
                    seqn[0] += 1
                    if sc.get("navx") is not None:
                        m.write(m.lin(scn, K["RRSNX"]), R.pack_navx(sc))
                    m.write(m.lin(scn, 0), R.pack_scene(sc, flags=K["RRSF_EXT"], seq=seqn[0]))
                    state = R.advance(sc, g)
                    nwritten += 1
                    cur = {"draw": c}
                    if os.environ.get("RRTRACE") and nwritten == int(os.environ["RRTRACE"]):
                        import rrbench, json as _j
                        tf = os.environ.get("RRTRACEOUT", os.path.join(REPO, "build", "rrtrace.json"))
                        rrbench.trace_frame(m, {w2: ("R3D", R3LST)}, (w2, lstoff(R3LST, "r3_t_end")), tf)
                        by = {}
                        for k_, v_ in _j.load(open(tf)).items():
                            r_ = "|".join(k_.split("|")[:2])
                            by[r_] = by.get(r_, 0) + v_[0]
                        print("  trace %s: %s" % (title, ", ".join("%s %.1f" % (k_, v_ / 1000.0) for k_, v_ in
                              sorted(by.items(), key=lambda kv: -kv[1])[:24])), flush=True)
                        cur = None
                elif cur is not None and nm in ("dust", "erase", "dplot", "raster", "mesh", "lines", "list", "end"):
                    cur[nm] = c
                elif nm == "present" and cur is not None:
                    cur["present"] = c
            fr = frames[2:]                   # (the first two: no history yet)

            def stat(f):
                v = [f(x) / 1000.0 for x in fr]
                return "%5.1f/%5.1f" % (sum(v) / len(v), max(v)) if v else "    -    "
            print("%-9s %-26s %s %s %s %s %s %s %s %s %s %s" % (
                adapter, title, stat(lambda x: x["next"] - x["draw"]),
                stat(lambda x: x["end"] - x["draw"]), stat(lambda x: x["dust"] - x["draw"]),
                stat(lambda x: x["erase"] - x["dust"]), stat(lambda x: x["dplot"] - x["erase"]),
                stat(lambda x: x["raster"] - x["dplot"]),
                stat(lambda x: x["lines"] - x["raster"]), stat(lambda x: x["list"] - x["lines"]),
                stat(lambda x: x["end"] - x["list"]),
                stat(lambda x: x["next"] - x["present"])), flush=True)
