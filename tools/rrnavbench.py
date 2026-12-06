#!/usr/bin/env python3
"""rrnavbench.py - Regulus Run: the NAVIGATION BAD SCENES (REGULUS-SPEC
17.9.2), a script for the real NAV and FLT in the guest, planned here on
the reference (tools/rrnav.py, whose ticks the guest's equal - 17.19) and
replayed by `tools/rrbench.py nav`, host-stepped, deterministic.

    python3 tools/rrnavbench.py [--seed N]     # print the plan's stages

The script, two ticks a frame (rrbench's TPF), from a SYSTEM flight's
setup at HIGHDOCK (KESTREL, the fighter, the seed below):

  A  the overlay ON (N), turning right continuously, twice round: MERIDIAN
     - the planet HIGHDOCK orbits - sweeps through the view, filling it,
     its square and the other POIs' with it;
  C  the station at DOCK scale: the local object put 200 m ahead (a host's
     write, as tests/regulusflight.py does: L and its range), the overlay on,
     the nose swinging across it - the local object grown (RRSOL_BIG);
  B  Tab to GORSE and J: the spool, the jump - its streaks while the
     destination is no disc, the disc growing - and the ARRIVAL;
  D  (the drive recharged) Tab to SHOALS and J: a jump the seed makes the
     generator INTERCEPT - the drop-out frame - and the first frames of the
     fight, the interceptor about 10 km out.

Each frame is tagged with its stage (and, for B, its phase: spool, streaks,
disc, arrival). rrbench.py nav reports mean and worst tenth a stage.
"""
import sys, os, struct
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rrnav as N, rrsim as S   # noqa: E402

SY = N.KESTREL
PLAYER = "fighter"
SEED = 6                    # (--seed: the default intercepts D's jump and not B's)
IN_N, IN_J, IN_TAB = 0x1000, 0x2000, 0x0400
TPF = 2
DOCK_L = (0, 60, 400)       # C's local object: 200 m ahead, a little low (hu)


def plan(seed=SEED, sy=SY):
    """-> (frames, ok): frames a list of dict(w=word, stage=, poke=None or
    ('L', pos)), ok = the script did what the docstring says on the
    reference. The reference state is advanced as it goes."""
    st = N.new_flight(sy, PLAYER, seed)
    out = []
    why = []

    def nv():
        return N.NavView(st.nav)

    def step(w, stage, poke=None):
        if poke:
            pos = poke[1]
            st.L = [c << 8 for c in pos]
            st.lrange = S.rlen(*pos)
        lg = []
        N.spine_step(st, sy, w, TPF, lg)
        ev = [e.event for e, _ in lg if e.event]
        out.append(dict(w=w, stage=stage, poke=poke, mode=nv().mode, ev=ev))
        return ev

    def tab_to(name, stage):
        want = N.poi_index(sy, name)
        for _ in range(2 * len(sy['pois'])):
            if nv().sel == want:
                return True
            step(IN_TAB, stage)
            step(0, stage)
        return nv().sel == want

    # A: the overlay on (a press: NAV starts with its keys held), turning
    step(0, "A")
    step(IN_N, "A")
    step(0, "A")
    for _ in range(230):
        step(S.IN_YAW_R, "A")
    # C: the station at dock scale, the nose swinging across it
    step(0, "C", ("L", DOCK_L))
    for k in range(60):
        step(S.IN_YAW_R if (k // 10) % 2 else S.IN_YAW_L, "C")
    # B: Tab to GORSE, J: spool, jump, arrival
    for _ in range(6):
        step(0, "B")
    if not tab_to("GORSE", "B"):
        why.append("no GORSE by Tab")
    step(IN_J, "B")
    arrived = False
    for _ in range(400):
        ev = step(0, "B")
        if any(e[0] == "intercept" for e in ev):
            why.append("B intercepted")
            break
        if any(e[0] == "arrive" for e in ev):
            arrived = True
            break
    if not arrived:
        why.append("B: no arrival")
    for _ in range(30):
        step(S.IN_YAW_R, "B")
    # D: recharge, Tab to SHOALS, J, the interception and the fight
    for _ in range(60):
        step(0, "D")
    if not tab_to("SHOALS", "D"):
        why.append("no SHOALS by Tab")
    step(IN_J, "D")
    got = False
    for _ in range(500):
        ev = step(0, "D")
        if any(e[0] == "arrive" for e in ev):
            break
        if any(e[0] == "intercept" for e in ev):
            got = True
            break
    if not got:
        why.append("D: no interception")
    for _ in range(40):
        step(S.IN_THR_UP if False else 0, "D")
    # the phases: B's spool / streaks / disc / arrival, D's drop-out / fight
    seen = set()
    for i, f in enumerate(out):
        f["phase"] = f["stage"]
        if f["stage"] in ("B", "D"):
            m = f["mode"]
            f["phase"] += {N.NM_SPOOL: ".spool", N.NM_JUMP: ".jump", N.NM_DROP: ".drop"}.get(m, "")
            if any(e[0] in ("arrive", "intercept") for e in f["ev"]):
                f["phase"] = f["stage"] + ".event"
                seen.add(f["stage"])
            elif m == N.NM_AREA and f["stage"] in seen:
                f["phase"] = f["stage"] + (".arrived" if f["stage"] == "B" else ".fight")
    return out, (not why, why)


# THE PROPS (REGULUS-SPEC 11.6, Wave N7): `plan_props` - KESTREL's prop
# POIs, each Tab, J, the arrival (its first frames: the guest slot's load)
# and a turn; then the prop at NEAR range (a host's write of L, as C: 450
# hu ahead, level 0) turning; and the LANEGATE flown THROUGH: W turned so
# the gate's way through (the world's x) is the nose, L 900 hu ahead on it,
# full throttle until it is 600 behind (EV2_GATE, no bump).
PROP_POIS = (("SHOALS", "belt"), ("LANEGATE", "gate"), ("BEACON", "beacon"), ("REFINERY", "refinery"))
PROPS_SEED = 6
NEAR_L = (40, -20, 450)
GATE_L = (0, 0, 900)
GATE_W = ([0, 0, 16384], [0, 16384, 0], [-16384, 0, 0])   # world x on the nose


def plan_props(seed=PROPS_SEED, sy=SY, arrive=24, near=True):
    """-> (frames, (ok, why)) as plan(); stages '<poi>.<what>': .jump (the
    spool and the jump), .event (the arrival frame), .arrive (the 24 frames
    after it), .near (the prop 450 hu ahead, turning), .through (the gate's
    approach and passage). A frame's poke is ('L', pos) or ('W', basis, pos)
    (the basis written too: the gate's run). f['gate'] = EV2_GATE on a tick
    of the frame, f['bump'] = EV_BUMP. arrive: the frames after an arrival;
    near=False: no .near stage (tests/regulusprops.py's shorter flight)."""
    st = N.new_flight(sy, PLAYER, seed)
    out = []
    why = []

    def nv():
        return N.NavView(st.nav)

    def step(w, stage, poke=None):
        if poke:
            if poke[0] == "W":
                st.WX, st.WY, st.WZ = [list(v) for v in poke[1]]
            pos = poke[-1]
            st.L = [c << 8 for c in pos]
            st.lrange = S.rlen(*pos)
        lg = []
        ev2 = bump = 0
        for _ in range(TPF):
            N.spine_step(st, sy, w, 1, lg)
            ev2 |= st.events2
            bump |= st.events & S.EV_BUMP
        ev = [e.event for e, _ in lg if e.event]
        out.append(dict(w=w, stage=stage, poke=poke, mode=nv().mode, ev=ev, lmodel=st.lmodel,
                        gate=bool(ev2 & S.EV2_GATE), bump=bool(bump), lz=st.L[2] >> 8))
        return ev

    def tab_to(name, stage):
        want = N.poi_index(sy, name)
        if not nv().flags & N.NVF_OVERLAY:   # (an arrival leaves it off, 17.6)
            step(IN_N, stage)
            step(0, stage)
        for _ in range(2 * len(sy['pois'])):
            if nv().sel == want:
                return True
            step(IN_TAB, stage)
            step(0, stage)
        return nv().sel == want

    step(0, "start")
    step(IN_N, "start")                      # the overlay on: Tab picks
    step(0, "start")
    for name, tag in PROP_POIS:
        for _ in range(60):                  # the drive recharged
            step(0, tag + ".jump")
        if not tab_to(name, tag + ".jump"):
            why.append("no %s by Tab" % name)
        step(IN_J, tag + ".jump")
        arrived = False
        for _ in range(500):
            ev = step(0, tag + ".jump")
            if any(e[0] == "intercept" for e in ev):
                why.append("%s intercepted" % name)
                break
            if any(e[0] == "arrive" for e in ev):
                arrived = True
                out[-1]["stage"] = tag + ".event"
                break
        if not arrived:
            why.append("%s: no arrival" % name)
            break
        want = sy['pois'][N.poi_index(sy, name)]['model']
        if st.lmodel != want:
            why.append("%s: lmodel %d, not %d" % (name, st.lmodel, want))
        for k in range(arrive):
            step(S.IN_YAW_R if k >= 8 else 0, tag + ".arrive")
        if tag == "gate":
            step(0, tag + ".through", ("W", GATE_W, GATE_L))
            for _ in range(160):
                step(S.IN_THR_UP, tag + ".through")
                if out[-1]["lz"] < -600:
                    break
            seg = [f for f in out if f["stage"] == "gate.through"]
            if not any(f["gate"] for f in seg):
                why.append("the gate: no EV2_GATE")
            if any(f["bump"] for f in seg):
                why.append("the gate: a bump flying through")
            if seg[-1]["lz"] >= -600:
                why.append("the gate: not through (L.z %d)" % seg[-1]["lz"])
            for _ in range(10):              # (slow down: the next jump)
                step(S.IN_THR_DN, tag + ".through")
        elif near:
            step(0, tag + ".near", ("L", NEAR_L))
            for k in range(30):
                step(S.IN_YAW_R if (k // 10) % 2 else S.IN_YAW_L, tag + ".near")
    for f in out:
        f["phase"] = f["stage"]
    return out, (not why, why)


def main():
    if "--props" in sys.argv:
        sd = PROPS_SEED
        if "--seed" in sys.argv:
            sd = int(sys.argv[sys.argv.index("--seed") + 1])
        if "--search" in sys.argv:
            for sd in range(1, 200):
                fr, (ok, why) = plan_props(sd)
                print("seed %d: %s, %d frames" % (sd, "ok" if ok else why, len(fr)))
                if ok:
                    break
            return
        fr, (ok, why) = plan_props(sd)
        print("props seed %d: %s, %d frames" % (sd, "OK" if ok else "NOT OK: %s" % why, len(fr)))
        cnt = {}
        for f in fr:
            cnt[f["phase"]] = cnt.get(f["phase"], 0) + 1
        for k in sorted(cnt):
            print("  %-16s %d frames" % (k, cnt[k]))
        g = [f for f in fr if f["stage"] == "gate.through"]
        print("  gate: L.z %s; EV2_GATE frames %d, bump frames %d" % (
            [f["lz"] for f in g[:40]], sum(f["gate"] for f in g), sum(f["bump"] for f in g)))
        return
    seed = SEED
    if "--seed" in sys.argv:
        seed = int(sys.argv[sys.argv.index("--seed") + 1])
    if "--search" in sys.argv:
        for sd in range(1, 400):
            fr, (ok, why) = plan(sd)
            if ok:
                print("seed %d: ok, %d frames" % (sd, len(fr)))
        return
    fr, (ok, why) = plan(seed)
    print("seed %d: %s, %d frames" % (seed, "OK" if ok else "NOT OK: %s" % why, len(fr)))
    cnt = {}
    for f in fr:
        cnt[f["phase"]] = cnt.get(f["phase"], 0) + 1
    for k in sorted(cnt):
        print("  %-10s %d frames" % (k, cnt[k]))


if __name__ == "__main__":
    main()
