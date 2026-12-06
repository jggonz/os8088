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


# --- THE SEVEN SCENES (the nav plan's 10.1, as the 2026-12-06 pass named
# them; REGULUS-SPEC 6.5 and 17.9.2): one script, stage letters A to G
#   A  the overlay on, turning among the markers (the script above's A)
#   D  the dock approach: the large station 200 m ahead, swinging (its C)
#   B  Tab to GORSE, J: the spool, streaks, the growing disc, the arrival
#   C  arrived close to GORSE - a planet with a phase - swinging
#   E  a fight in SYSTEM, NAV and SCR loaded: a gunship by the spawn record
#      (NAV's way in at an interception), held in front of GORSE at the
#      6.5 bad scene's pose, shot at, its hull kept up
#   F  the kill (hull 1, the player's fire) and the debris field near, the
#      planet behind it, swinging
#   G  (prepared here: the overlay on, Tab to REFINERY, a station) the
#      VIEWFINDER, S - mode PANEL, no tick, so rrbench runs it FREE, not
#      stepped: the station's model turning
FIRE = S.IN_FIRE1


def _pose_poke(f):
    """E's poke: the enemy at the bad scene's pose for frame f (rrbench's
    enemy_pose), frozen, still, its hull and the player's at their max."""
    import rrbench as RB
    P, X, Y, Z = RB.enemy_pose(f)

    def poke(st):
        st.flags |= S.SF_FROZEN
        for c in range(3):
            st.P[c] = (P[c] << 8) | (st.P[c] & 0xFF)
        st.X, st.Y, st.Z = list(X), list(Y), list(Z)
        st.espeed = st.ewant = 0
        st.E = [0, 0, 0]
        st.ehull = st.estat.hull_max
        st.phull = st.pstat.hull_max
    return poke


def _kill_poke(st):
    st.eshield, st.ehull = 0, 1


def scenes(seed=SEED, sy=SY):
    """-> (frames, ok) as plan(), stages A to F stepped (G's preparation
    tagged G.prep; G itself runs free)."""
    st = N.new_flight(sy, PLAYER, seed)
    out = []
    why = []

    def nv():
        return N.NavView(st.nav)

    def step(w, stage, poke=None):
        if poke and not callable(poke):
            pos = poke[1]
            st.L = [c << 8 for c in pos]
            st.lrange = S.rlen(*pos)
        elif poke:
            poke(st)
        lg = []
        N.spine_step(st, sy, w, TPF, lg)
        ev = [e.event for e, _ in lg if e.event]
        out.append(dict(w=w, stage=stage, poke=poke, mode=nv().mode, ev=ev,
                        enemy=bool(st.flags & S.SF_ENEMY), tk=st.thing[0].tkind))
        return ev

    def tab_to(name, stage):
        want = N.poi_index(sy, name)
        for _ in range(2 * len(sy['pois'])):
            if nv().sel == want:
                return True
            step(IN_TAB, stage)
            step(0, stage)
        return nv().sel == want

    def swing(stage, n, extra=None, poke=None, half=10):
        for k in range(n):      # (left half, right 2 x half, ...: about the start)
            w = S.IN_YAW_R if ((k + half // 2) // half) % 2 else S.IN_YAW_L
            if extra:
                w |= extra(k)
            step(w, stage, poke(k) if poke else None)

    step(0, "A")
    if os.environ.get("RRSCENES") != "G":     # (RRSCENES=G: straight to G's
        # preparation from HIGHDOCK - a profile of the viewfinder, not the table)
        step(IN_N, "A")
        step(0, "A")
        for _ in range(230):
            step(S.IN_YAW_R, "A")
        step(0, "D", ("L", DOCK_L))
        swing("D", 60)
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
        for _ in range(60):
            if nv().mode == N.NM_AREA:
                break
            step(0, "B")
        # C: GORSE arrives on its NIGHT side from HIGHDOCK (a dark disc, little
        # to draw), so on to MERIDIAN - a lit half, a phase - by a second jump
        # (after an arrival its first two decisions are graced: no fight), the
        # nose put on the planet (the autopilot's bits), then the swing
        swing("B.arrived", 20, half=5)
        for _ in range(60):
            step(0, "C.go")
        mer = N.poi_index(sy, "MERIDIAN")   # (behind us: Tab would not reach it -
        step(0, "C.go", lambda s_: setattr(N.NavView(s_.nav), "sel", mer))  # the map's
        step(IN_J, "C.go")                  # choice, written as the map writes it)
        arrived = False
        for _ in range(400):
            ev = step(0, "C.go")
            if any(e[0] == "intercept" for e in ev):
                why.append("C intercepted")
                break
            if any(e[0] == "arrive" for e in ev):
                arrived = True
                break
        if not arrived:
            why.append("C: no arrival")
        for _ in range(60):
            if nv().mode == N.NM_AREA:
                break
            step(0, "C.go")
        g = sy['pois'][N.poi_index(sy, "MERIDIAN")]
        d = N.unit14([N.ppos(g)[c] - nv().P[c] for c in range(3)])
        for _ in range(200):
            bits, on = N.ap_bits([st.WX, st.WY, st.WZ], d, st.pstat.turn_k)
            if on:
                break
            step(bits, "C.face")
        else:
            why.append("C: the nose never reached MERIDIAN")
        swing("C", 60, half=5)
        # E: the spawn record, then the pose held in front of the planet
        step(0, "E", lambda s_: S.spawn_record(s_, 1, 0, (0, 0, 1300)))
        if not st.flags & S.SF_ENEMY:
            why.append("E: the spawn not taken")
        swing("E", 80, extra=lambda k: FIRE | (S.IN_FIRE2 if k & 4 else 0),
              poke=_pose_poke, half=5)
        # F: the kill, the field near with the planet behind it
        killed = False
        for k in range(120):
            step(FIRE, "F.kill", _kill_poke if st.flags & S.SF_ENEMY else None)
            if not st.flags & S.SF_ENEMY and st.thing[0].tkind == S.TK_FIELD:
                killed = True
                break
        if not killed:
            why.append("F: no kill")
        swing("F", 80, half=5)
    # G's preparation: the overlay on, Tab to REFINERY (a station)
    if not nv().flags & N.NVF_OVERLAY:
        step(IN_N, "G.prep")
        step(0, "G.prep")
    if not tab_to("REFINERY", "G.prep"):
        why.append("no REFINERY by Tab")
    for _ in range(4):
        step(0, "G.prep")
    for f in out:
        f["phase"] = f["stage"]
        if f["stage"] == "B":
            f["phase"] += {N.NM_SPOOL: ".spool", N.NM_JUMP: ".jump",
                           N.NM_DROP: ".drop"}.get(f["mode"], "")
            if any(e[0] == "arrive" for e in f["ev"]):
                f["phase"] = "B.event"
    return out, (not why, why)


def main():
    if "--scenes" in sys.argv:
        fr, (ok, why) = scenes()
        print("scenes: %s, %d frames" % ("OK" if ok else "NOT OK: %s" % why, len(fr)))
        cnt = {}
        for f in fr:
            cnt[f["phase"]] = cnt.get(f["phase"], 0) + 1
        for k in sorted(cnt):
            print("  %-10s %d frames" % (k, cnt[k]))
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
