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
PLAYER = "CORSAIR"   # (RR_SIMVER 23: a class; today's fighter + armour)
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
    if not nv().flags & N.NVF_OVERLAY:  # (out of subspace the overlay is
        step(IN_N, "D")                 # off, RR_SIMVER 12: N before Tab)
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
#   P  (RRPODF=1, 17.12.4) E again with a CARGO POD beside the fight: the
#      scanner's second dot - its cost is P less RRPODF=0's P, the same
#      frames with no pod (H, V: RRPOD, RRSALV)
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


def _pod_poke(st):
    """H's poke: the area's pod (rrsim.pod_born, group 1), 150 m ahead and
    a little to the right, the ship stopped so it stays in view."""
    n = S.pod_born(st, 1)
    st.thing[n].T = [40 << 8, 0, 300 << 8]
    st.thing[n].trange = S.rlen(40, 0, 300)
    st.pspeed = 0


def _podf_poke(st):
    """P's poke (17.12.4): a pod (group 1) 200 m off to the left and ahead,
    in a fight - not drawn (the enemy is object 0), the scanner's second
    dot; the ship's speed left as E had it."""
    n = S.pod_born(st, 1)
    st.thing[n].T = [-200 << 8, 0, 300 << 8]
    st.thing[n].trange = S.rlen(-200, 0, 300)


def _pod_clear(st):
    for n in range(S.TH_N):
        if st.thing[n].tkind == S.TK_POD:
            S.thing_drop(st, n)
            break


def _salv_poke(st):
    """V's poke (RR_SIMVER 39, 12.10.9): a gunship's salvage field round the
    ship (75 m ahead) with a load's ANIMATION running - started again
    whenever it ends, its salvage never taken, so it is never consumed."""
    th = st.thing[0]
    if th.tkind != S.TK_FIELD:
        th = S.Rec(S.THING)
        th.tkind, th.tsrc, th.tage, th.trad, th.tseed = S.TK_FIELD, 1, 200, 12, 0x5A35
        th.T = [0, 0, 150 << 8]
        th.trange = 150
        th.tloot = th.tmodel = 0xFF
        st.thing[0] = th
    if not th.tflags & S.TF_ANIM:
        th.tflags = S.TF_SALV | S.TF_IN | (S.SALV_ANIM << 5)
    st.pspeed = 0


def _salv_clear(st):
    if st.thing[0].tkind == S.TK_FIELD:
        S.thing_drop(st, 0)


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
        if os.environ.get("RRPOD"):     # H (RR_ABI 73, 19.10.2): D's swing with
            step(0, "H", _pod_poke)     # a CARGO POD 150 m ahead beside the
            swing("H", 60)              # station - its cost is H less D
            step(0, "H.end", _pod_clear)
        if os.environ.get("RRSALV"):    # V (RR_SIMVER 39, 12.10.9): D's swing
            step(0, "V", _salv_poke)    # with a SALVAGE's pieces flying - its
            swing("V", 60, poke=lambda k: _salv_poke)   # cost is V less D
            step(0, "V.end", _salv_clear)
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
        if os.environ.get("RRPODF"):    # P (17.12.4): E's fight again with a
            pf = os.environ["RRPODF"] != "0"    # CARGO POD beside it - the
            step(0, "P", _podf_poke if pf else None)    # scanner's second dot;
            swing("P", 80, extra=lambda k: FIRE | (S.IN_FIRE2 if k & 4 else 0),
                  poke=_pose_poke, half=5)  # its cost: RRPODF=1's P less
            step(0, "P.end", _pod_clear)    # RRPODF=0's (the same frames, no pod)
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


# THE PROPS (REGULUS-SPEC 11.6, Wave N7): `plan_props` - KESTREL's prop
# POIs, each Tab, J, the arrival (its first frames: the guest slot's load)
# and a turn; then the prop at NEAR range (a host's write of L, as C: 450
# hu ahead, level 0) turning; and the LANEGATE flown THROUGH: W turned so
# the gate's way through (the world's x) is the nose, L 900 hu ahead on it,
# full throttle until it is 600 behind (EV2_GATE, no bump).
PROP_POIS = (("SHOALS", "belt"), ("LANEGATE", "gate"), ("BEACON", "beacon"), ("REFINERY", "refinery"))
PROPS_SEED = 4           # (6 until RR_SIMVER 14: an arrival earns no grace, and 6 is intercepted on the way to BEACON)
# REGULUS's (GENVER 9, REGULUS-SPEC 18.26): the guest's SYSTEM flight
# without RRSNF_GEN is THE REGULUS SYSTEM since KESTREL became a host
# fixture, so tests/regulusprops.py flies these - the belt TAILINGS (rock2),
# the LANEGATE, the beacon WAYMARK and the derelict SPALL (dsection), from
# LASTPORT (HERE). KEYSTONE is not a leg (it was the run's end until
# REGULUS-SPEC 25.8 moved that to the sphere). Seed 4: 1-3 are intercepted
# on the way to TAILINGS (its zone's
# danger 120).
REG_PROP_POIS = (("TAILINGS", "belt"), ("LANEGATE", "gate"), ("WAYMARK", "beacon"),
                 ("SPALL", "derelict"))
REG_PROPS_SEED = 4
NEAR_L = (40, -20, 450)
GATE_L = (0, 0, 900)
GATE_W = ([0, 0, 16384], [0, 16384, 0], [-16384, 0, 0])   # world x on the nose
# RR_SIMVER 19 (REGULUS-SPEC 18.23): the gate again, TURNED - a host's write
# of its facing (lfc, lfs) as a generated gate's at KESTREL's gate's own
# bearing (NAV writes 0 for an authored record), W turned so the turned way
# through is the nose, and through: the ring's test and the frame's basis
# follow the facing (lfc, lfs, 0) = unit14 of the gate's place
GATE_F = tuple(N.unit14([14800, -11200, 0])[:2])
GATE_LT = (0, 140, 900)  # off the axis: inside the TURNED aperture only


def gate_w(c, s):
    """GATE_W turned by a facing: the nose (c, s, 0), up (-s, c, 0), right -z."""
    return ([0, -s, c], [0, c, s], [-16384, 0, 0])


def plan_props(seed=PROPS_SEED, sy=SY, arrive=24, near=True, pois=PROP_POIS):
    """-> (frames, (ok, why)) as plan(); stages '<poi>.<what>': .jump (the
    spool and the jump), .event (the arrival frame), .arrive (the 24 frames
    after it), .near (the prop 450 hu ahead, turning), .through (the gate's
    approach and passage). A frame's poke is ('L', pos) or ('W', basis, pos)
    (the basis written too: the gate's run). f['gate'] = EV2_GATE on a tick
    of the frame, f['bump'] = EV_BUMP. arrive: the frames after an arrival;
    near=False: no .near stage (tests/regulusprops.py's shorter flight);
    pois: the (name, tag) legs in order (REG_PROP_POIS: REGULUS's)."""
    st = N.new_flight(sy, PLAYER, seed)
    out = []
    why = []

    def nv():
        return N.NavView(st.nav)

    def step(w, stage, poke=None):
        if poke:
            if poke[0] == "W":
                st.WX, st.WY, st.WZ = [list(v) for v in poke[1]]
            if poke[0] == "F":
                st.lfc, st.lfs = poke[1]
                st.WX, st.WY, st.WZ = [list(v) for v in poke[2]]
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
    for name, tag in pois:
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
            c, s_ = GATE_F               # the TURNED gate (RR_SIMVER 19)
            step(0, tag + ".turned", ("F", GATE_F, gate_w(c, s_), GATE_LT))
            for _ in range(160):
                step(S.IN_THR_UP, tag + ".turned")
                if out[-1]["lz"] < -600:
                    break
            seg = [f for f in out if f["stage"] == "gate.turned"]
            if not any(f["gate"] for f in seg):
                why.append("the turned gate: no EV2_GATE")
            if any(f["bump"] for f in seg):
                why.append("the turned gate: a bump flying through")
            if seg[-1]["lz"] >= -600:
                why.append("the turned gate: not through (L.z %d)" % seg[-1]["lz"])
            for _ in range(10):
                step(S.IN_THR_DN, tag + ".turned")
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
