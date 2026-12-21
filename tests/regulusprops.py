#!/usr/bin/env python3
"""regulusprops - Regulus Run's PROPS on the emulated 5150 with CGA
(REGULUS-SPEC 11.6, 12.11; Wave N7): REGULUS's prop POIs each show
their own model, and the lanegate can be flown through.

THE FLIGHT: tools/rrnavbench.py's plan_props (arrive=8, near=False,
REG_PROP_POIS) - a SYSTEM flight at THE REGULUS SYSTEM (18.26: what the
guest flies for RRSNF_SYS without GEN since GENVER 9; it was KESTREL, now a
host fixture only), from LASTPORT, Tab and J to TAILINGS (the belt),
LANEGATE, WAYMARK (the beacon) and SPALL (the derelict) in turn, each arrival and eight frames after it; at the gate,
W turned so its way through is the nose and L put 900 hu ahead (a host's
write, guest and reference alike), full throttle until it is 600 behind.
Stepped through the mailbox two ticks a frame in lockstep with the
reference (rrnav.spine_step), as tools/rrbench.py nav does, and after EVERY
frame the guest's simulation and NAV blocks must equal the reference's - the
arrival's lmodel and lbump (nv_mbump's per-model bump: RR_SIMVER 13) and the
ring's passage included.

Then, per POI:
  - a frame's packet names the POI's model - by NAME here, the row's own
    table (MODELS), not REGULUS's, so a wrong kind->model row is caught;
  - R3D's guest slot (r3_gid) holds that prop's id once it has been drawn,
    and R3D's load count (r3_gloads) rose by exactly ONE across the POI's
    frames: copied and converted once, held after;
  - the guest's lbump is rrsim.MODEL_BUMP's for the model (the gate's a
    RING: LB_RING | its radius).
And the gate: some frame's RRSX_FEV2 carried EV2_GATE (in the aperture),
no frame's RRSX_FEV carried EV_BUMP, and L went from 900 ahead to 600
behind - flown THROUGH. Then the gate TURNED (RR_SIMVER 19, REGULUS-SPEC
18.23.1): its facing written (a generated gate's at that bearing), W turned
to it, L 900 ahead and 140 off the axis - inside the turned aperture only -
and through again: EV2_GATE, no bump, and the packet's basis for it the
turned axes (rrsim.local_rows), every frame. Both passages draw the ring
in TRUE PERSPECTIVE (RR_ABI 35, REGULUS-SPEC 11.3.3): every one of the
gate's frames, the arrival's too, carries RRSOL_PERSP exactly while lrange
is under rrsim.RING_PERSP, its
range the true lrange (no fight clamp, no frozen size), never RRSOL_BIG.

THE FRAMES: two of each POI's packets (the first two that draw the prop)
and six of each passage - from 500 ahead to just behind the eye, where
the frame passes round the view and the near plane clips it - are replayed through tools/rrexact.py's `file`
mode on the same adapter - FLT and SHL unloaded, the host owning SCENE -
and R3D's COMPOSE, dirty list and the glass must equal rrrender.py's
drawing of the same packet (the dust taken out: a replay has no history),
with each POI's first packet a guest load and the rest none.
"""
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
import rrnav as NV                                          # noqa: E402
import rrnavbench as NB                                     # noqa: E402
import rrrender as R                                        # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
SYSIMG, GAMEIMG = "build/os8088-360.img", "build/regulus360.img"
MACHINE, ADAPTER, R3LST = "os8088_5150_cga_gla", "cga", "build/rr3dc.lst"
MODELS = {"belt": "rock2", "gate": "lanegate", "beacon": "beacon", "derelict": "dsection"}
SY, SEED = NV.REGULUS, NB.REG_PROPS_SEED    # (KESTREL's flight until GENVER 9)
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusprops: FAIL %s" % msg, flush=True)
    return cond


def lstoff(lst, label):
    Ls = open(os88build.at(lst), errors="replace").read().split("\n")
    for i, l in enumerate(Ls):
        if re.search(r"(^|\s)%s:" % re.escape(label), l):
            for l2 in Ls[i + 1:]:
                mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                if mm:
                    return int(mm.group(1), 16)
    raise KeyError(label)


def bssoff(lst, use):
    """A bss cell's offset off the listing line that uses it."""
    for l in open(os88build.at(lst), errors="replace").read().split("\n"):
        if use in l:
            mm = re.search(r"\[([0-9A-F]{2})([0-9A-F]{2})\]", l)
            if mm:
                return int(mm.group(2) + mm.group(1), 16)
    raise KeyError(use)


def fly():
    """The flight, in lockstep. -> the frames' records, or None."""
    plan, (ok, why) = NB.plan_props(SEED, SY, arrive=8, near=False, pois=NB.REG_PROP_POIS)
    if not check(ok, "the reference's plan did not do what it says: %s" % why):
        return None
    ref = NV.new_flight(SY, NB.PLAYER, SEED)
    nvsz = NV.nav_block_layout()[1]
    gid_off = bssoff(R3LST, "cmp bl, [r3_gid]")
    gl_off = bssoff(R3LST, "inc word [r3_gloads]")
    nsc = max(K["RRSNX"] + K["RRSNX_SIZE"], K["RRSC_XEND"], K["RRSX"] + 16)
    out = []
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=MACHINE, quick=True, verbose=False) as ui:
        m = ui.m
        ui.path("B:/REGULUS.O88")
        w = ui.wait_window("Regulus Run")
        p = rrprobe.Probe(m, w)
        m.key("Enter")
        p.wait(lambda b: b["bracket"] and b["ticks"] > 4, "the bracket", guest=90)
        for o_, v_ in ((K["RRO_ILACE"], 0), (K["RRO_DUST"], 0)):
            check(p.command("opt", o_, v_)[0] == 0, "RRMB_OPT refused")
        p.command(K["RRMB_HOST"], 1)
        b = p.block()
        state = b["segs"]["STATE"]
        m.write(m.lin(state, K["RRST_SCEN"]), bytes([S.player_class(NB.PLAYER), 0]) +
                struct.pack("<H", SEED) + bytes([K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_SYS"], 1]))
        r = p.mode("SYSTEM")
        check(r in (0, K["RRE_AGAIN"]), "the SYSTEM mode answered %r" % (r,))
        b = p.block()
        state, scene = b["segs"]["STATE"], b["segs"]["SCENE"]
        p.command(K["RRMB_STEP"], 0, 1)          # the setup tick
        b = p.block()
        spine, w2 = b["spine"], b["slots"]["W2"][0]
        stl = m.lin(state, 0)
        mb = m.lin(spine, K["RR_DBG_OFF"])

        def blocks():
            return bytes(m.read(stl, S.STATE_SIZE)) + bytes(m.read(stl + K["RRST_NAV"], nvsz))
        if not check(blocks() == S.pack(ref) + bytes(ref.nav), "the setup: the guest's blocks "
                     "differ from the reference's"):
            return None
        m.breakpoints([{"type": "execseg", "seg": spine, "off": lstoff("build/regulus.lst", "rr_mailbox")}])
        f = 0
        try:
            while True:
                m.run()
                if not m.wait_stop(120, poll=0.001):
                    check(False, "frame %d: no stop at rr_mailbox" % f)
                    return None
                if f > 0:                       # the frame just drawn
                    fr_ = plan[f - 1]
                    want = S.pack(ref) + bytes(ref.nav)
                    got = blocks()
                    if got != want:
                        i = next(i for i in range(len(got)) if got[i] != want[i])
                        check(False, "frame %d (%s): the guest's blocks differ from the reference's "
                              "at %d (guest %02X, reference %02X)" % (f - 1, fr_["stage"], i, got[i], want[i]))
                        return None
                    sc = bytes(m.read(m.lin(scene, 0), nsc))
                    x = K["RRSX"]
                    out.append(dict(
                        f=f - 1, stage=fr_["stage"], pk=sc[:max(K["RRSNX"] + K["RRSNX_SIZE"], K["RRSC_XEND"])],
                        fev=struct.unpack_from("<H", sc, x + K["RRSX_FEV"])[0],
                        fev2=struct.unpack_from("<H", sc, x + K["RRSX_FEV2"])[0],
                        gid=m.read(m.lin(w2, gid_off), 1)[0],
                        gl=struct.unpack("<H", bytes(m.read(m.lin(w2, gl_off), 2)))[0],
                        lmodel=ref.lmodel, lbump=ref.lbump, lz=ref.L[2] >> 8, lrange=ref.lrange,
                        rows=[list(v) for v in S.local_rows(ref)]))
                if f >= len(plan):
                    break
                fr_ = plan[f]
                if fr_["poke"]:                 # the gate's run: W and L, both sides
                    pos = fr_["poke"][-1]
                    if fr_["poke"][0] in ("W", "F"):
                        ref.WX, ref.WY, ref.WZ = [list(v) for v in fr_["poke"][-2]]
                        m.write(stl + S.offs_of("WX"), struct.pack("<9h", *(ref.WX + ref.WY + ref.WZ)))
                    if fr_["poke"][0] == "F":       # the gate's FACING (RR_SIMVER 19)
                        ref.lfc, ref.lfs = fr_["poke"][1]
                        m.write(stl + S.offs_of("lfc"), struct.pack("<hh", ref.lfc, ref.lfs))
                    ref.L = [c << 8 for c in pos]
                    ref.lrange = S.rlen(*pos)
                    m.write(stl + S.offs_of("L"), struct.pack("<BhBhBhHH", 0, pos[0], 0, pos[1], 0, pos[2],
                                                               ref.lbump, ref.lrange))
                NV.spine_step(ref, SY, fr_["w"], NB.TPF)
                m.write(mb + K["RRMB_ARG0"], struct.pack("<HH", fr_["w"], NB.TPF))
                m.write(mb + K["RRMB_CMD"], bytes([K["RRMB_STEP"]]))
                f += 1
        finally:
            m.breakpoints([])
            if m.stopped():
                m.run()
    print("regulusprops: %d frames, the guest's blocks equal the reference's every frame" % len(out),
          flush=True)
    return out


def persp(name, T, what):
    """RRSOL_PERSP (RR_ABI 35, REGULUS-SPEC 11.3.3): every drawn frame of a
    passage - the ring in true perspective exactly while lrange <
    RING_PERSP, at its true range, never LARGE; the passage reaches both."""
    n = [0, 0]
    for r in T:
        o = [o for o in R.unpack_scene(r["pk"])[0]["objects"] if o and o["model"] == name]
        if not o:
            continue
        o = o[0]
        want = r["lrange"] < S.RING_PERSP
        n[want] += 1
        if not check(bool(o.get("persp")) == want and not o.get("big") and (
                not want or o["range"] == r["lrange"]),
                "%s, frame %d (L.z %d, lrange %d): persp %s big %s range %d - want persp %s at "
                "range %d (RRSOL_PERSP under RING_PERSP %d)" % (
                    what, r["f"], r["lz"], r["lrange"], o.get("persp"), o.get("big"), o["range"],
                    want, r["lrange"], S.RING_PERSP)):
            return
    check(n[1] > 4, "%s: drawn in true perspective in only %d frames" % (what, n[1]))
    print("regulusprops: %s: in true perspective on %d frames, the weak path on %d"
          % (what, n[1], n[0]), flush=True)


def judge(out):
    """The per-POI and the gate's assertions. -> the replay's scenes."""
    scenes = []                         # (rrexact puts its own blank first)
    gl0 = out[0]["gl"]
    for tag, name in MODELS.items():
        mid = R.model_id(name)
        F = [r for r in out if r["stage"].split(".")[0] == tag]
        drawn = [r for r in F if any(o and o["model"] == name for o in R.unpack_scene(r["pk"])[0]["objects"])]
        if not check(drawn, "%s: no frame's packet names %s (models seen: %s)" % (tag, name, sorted(set(
                str(o and o["model"]) for r in F for o in R.unpack_scene(r["pk"])[0]["objects"])))):
            continue
        check(drawn[0]["gid"] == mid, "%s: R3D's guest slot holds id %d after %s was drawn, not %d"
              % (tag, drawn[0]["gid"], name, mid))
        loads = (F[-1]["gl"] - gl0) & 0xFFFF
        check(loads == 1, "%s: R3D loaded a prop %d times across the POI's %d frames (want once: "
              "copied, converted, then held)" % (tag, loads, len(F)))
        gl0 = F[-1]["gl"]
        check(drawn[0]["lbump"] == S.MODEL_BUMP[mid], "%s: lbump %04X, not MODEL_BUMP's %04X"
              % (tag, drawn[0]["lbump"], S.MODEL_BUMP[mid]))
        pick = drawn[:2]
        if tag == "gate":
            T = [r for r in F if r["stage"] == "gate.through"]
            check(any(r["fev2"] & S.EV2_GATE for r in T), "the gate: no frame's RRSX_FEV2 carried "
                  "EV2_GATE - never in the aperture")
            check(not any(r["fev"] & S.EV_BUMP for r in F), "the gate: a BUMP (frames %s)"
                  % [r["f"] for r in F if r["fev"] & S.EV_BUMP][:6])
            check(T and T[0]["lz"] > 600 and T[-1]["lz"] < -600, "the gate: not flown through "
                  "(L.z %s .. %s)" % (T and T[0]["lz"], T and T[-1]["lz"]))
            persp(name, F, "the gate's frames")
            near = [r for r in T if -150 < r["lz"] < 500 and any(
                o and o["model"] == name for o in R.unpack_scene(r["pk"])[0]["objects"])]
            pick += near[::max(1, len(near) // 6)][:6]
            print("regulusprops: the gate: %d frames of the passage, EV2_GATE on %d, no bump; L.z %d .. %d"
                  % (len(T), sum(1 for r in T if r["fev2"] & S.EV2_GATE), T[0]["lz"], T[-1]["lz"]), flush=True)
            # THE TURNED GATE (RR_SIMVER 19, REGULUS-SPEC 18.23): its facing
            # poked, flown through OFF its axis (inside the turned aperture
            # only: the unturned test bumps there) - and the packet's basis
            # for it is its axes turned (rrsim.local_rows), not W
            T2 = [r for r in F if r["stage"] == "gate.turned"]
            check(any(r["fev2"] & S.EV2_GATE for r in T2), "the TURNED gate: no EV2_GATE - its "
                  "ring's test does not follow its facing")
            check(T2 and T2[0]["lz"] > 600 and T2[-1]["lz"] < -600, "the TURNED gate: not flown "
                  "through (L.z %s .. %s)" % (T2 and T2[0]["lz"], T2 and T2[-1]["lz"]))
            nb = 0
            for r in T2:
                o = [o for o in R.unpack_scene(r["pk"])[0]["objects"] if o and o["model"] == name]
                if not o:
                    continue
                Wl = r["rows"]
                want = [[S._w16(sg * Wl[n][0]), S._w16(-sg * Wl[n][1]), S._w16(sg * Wl[n][2])]
                        for n, sg in ((0, 1), (1, -1), (2, 1))]
                got = [list(v) for v in o[0]["basis"]]
                nb += 1
                if not check(got == want, "the TURNED gate, frame %d: the packet's basis %r, not "
                             "its turned axes' %r" % (r["f"], got, want)):
                    break
            check(nb > 4, "the TURNED gate: drawn in only %d frames" % nb)
            near2 = [r for r in T2 if -150 < r["lz"] < 500]
            pick += near2[::max(1, len(near2) // 6)][:6]
            print("regulusprops: the TURNED gate (facing %d, %d): %d frames, EV2_GATE on %d, no bump, "
                  "the basis turned on %d drawn frames" % (NB.GATE_F + (len(T2), sum(
                      1 for r in T2 if r["fev2"] & S.EV2_GATE), nb)), flush=True)
        for j, r in enumerate(pick):
            sc = R.unpack_scene(r["pk"])[0]
            sc.pop("seq", None)
            sc["dust"], sc["dseed"] = [], 0       # (a replay has no dust history)
            sc["GL"] = int(j == 0)
            scenes.append(("PP %s f%d" % (tag, r["f"]), sc))
        print("regulusprops: %s: %s drawn from frame %d, guest slot id %d, %d load(s); lbump %04X"
              % (tag, name, drawn[0]["f"], drawn[0]["gid"], loads, drawn[0]["lbump"]), flush=True)
    return scenes


def replay(scenes):
    with tempfile.TemporaryDirectory() as farm:
        os.symlink(os.path.dirname(os.path.abspath(os88build.at("build/regulus.lst"))),
                   os.path.join(farm, "build"))
        for e in os.listdir(ROOT):
            if e != "build":
                os.symlink(os.path.join(ROOT, e), os.path.join(farm, e))
        sf = os.path.join(farm, "scenes.json")
        json.dump(scenes, open(sf, "w"))
        outd = os.path.join(farm, "out")
        os.makedirs(outd)
        e = dict(os.environ, RRROOT=farm, RREXACT=outd, RRSCENES=sf)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "rrexact.py"), MACHINE, ADAPTER, "file"],
                           cwd=ROOT, env=e, capture_output=True, text=True, timeout=900)
    log = r.stdout + r.stderr
    res = re.findall(r"^\s*\d+ (\S.{0,25}?)\s+(OK |BAD)\s(.*)$", log, re.M)
    bad = [n for n, v, rest in res if v != "OK " or "BAD" in rest]
    fin = re.search(r"^EXACT %s: (.*)$" % ADAPTER, log, re.M)
    ok = (r.returncode == 0 and len(res) == len(scenes) + 1 and not bad and fin
          and fin.group(1) == "ALL OK; glass ALL OK")
    check(ok, "the replay: rc %d, %d of %d scenes (its blank first), BAD %s; %s\n%s" % (
        r.returncode, len(res), len(scenes) + 1, bad[:8], fin.group(0) if fin else "no EXACT line", log[-1500:]))
    if ok:
        print("regulusprops: %d of the flight's packets drawn by R3D exactly as rrrender draws them, "
              "the glass too, each POI's first a guest load and the rest none" % len(scenes), flush=True)


def main():
    need(SYSIMG)
    need(GAMEIMG)
    try:
        out = fly()
    except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
        check(False, "the flight: %s" % e)
        out = None
    if out:
        scenes = judge(out)
        if not FAILS:
            replay(scenes)
    if FAILS:
        print("regulusprops: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusprops: ok")


if __name__ == "__main__":
    main()
