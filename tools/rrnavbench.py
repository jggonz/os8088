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


def main():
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
