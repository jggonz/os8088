#!/usr/bin/env python3
"""rrbench.py - Regulus Run's BAD-SCENE BENCHMARK (docs/REGULUS-SPEC.md 6.5).

A MEASUREMENT, not a suite row: MartyPC's cycle counter at every stage
boundary of a deterministic, host-stepped fight. Minutes a run.

    python3 tools/rrbench.py snap TAG              # freeze build/ into a snapshot
    python3 tools/rrbench.py run MACHINE TAG AREA [FRAMES]   # one run (RRROOT=snapshot)
    python3 tools/rrbench.py all TAG [-j N] [-f FRAMES] [-m h,c,v] [-a 0,6,7] [-o il=1,dust=1]
    python3 tools/rrbench.py report TAG-h-a0 ...   # per stage, mean / worst 10%
    python3 tools/rrbench.py summary TAG [TAG2...] [-a 0,6,7]   # the 6.5 tables

Snapshots and runs live under $RRBENCH (default build/rrbench/): a
snapshot is the listings and the two 360KB images a run reads, so a tree
can be rebuilt while its snapshot is measured. MACHINE is a MartyPC
machine (os8088_5150_herc_gla, os8088_5150_cga_gla, os8088_xt_vga) or
h / c / v; AREA is a scenario area (12.6): 0 EMPTY, 5 sun, 6 planet,
7 nebula, 8 station. The OPTIONS (5.3) are poked into the spine's record
before the fight: RROPT (or `all`'s -o) "il=1" interlaces the backdrop,
"dust=1" asks for 12 particles; unnamed, both are off on every adapter. SHOTS=n writes the glass of n frames beside the run
(SHOTDIR), every seventh frame or, with SHOTWHEN=beams, frames that drew a
player's beam, or with SHOTWHEN=cross, frames whose enemy overlaps the
backdrop (the options' look sheets, REGULUS-SPEC 11.3.1).

THE BAD SCENE: a backdrop in view, the player turning, the enemy on screen
at its normal fighting range. The host steps the simulation through the
mailbox (RRMB_HOST / RRMB_STEP, two ticks a frame) and, before every step,
writes the ENEMY'S POSE into STATE - a gunship (the costliest model), AI
frozen (FS_flags bit 0), speed 0, its range swept 500..800 hu (250..400 m)
and its place swayed round the crosshair, its attitude turning - so it is
in the view, near detail, every frame, while the player's input turns
continuously: yaw right always, pitch up and down in turn, roll now and
then, both mounts firing (bolts in the air, hits on the gunship, effects
playing) and the speaker allowed to play the combat song (SND's
RRSNCF_SPKMUS). FLT's own FRAME publishes the packet. The enemy's hull is
topped up each frame so the fight never ends. The guest's orientation and
published backdrop are checked against rrsim's Orient / area_packet every
frame (the cosmetic rules are exact too).
"""
import sys, os, re, struct, json, math, shutil, subprocess, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path[:0] = [HERE]
BENCH = os.path.abspath(os.environ.get("RRBENCH", os.path.join(REPO, "build", "rrbench")))
MACH = {"h": "os8088_5150_herc_gla", "c": "os8088_5150_cga_gla", "v": "os8088_xt_vga"}
R3LST = {"os8088_5150_herc_gla": "build/rr3dh.lst", "os8088_5150_cga_gla": "build/rr3dc.lst",
         "os8088_xt_vga": "build/rr3dp.lst"}
TGT = {"h": 397727, "c": 318182, "v": 318182}
KIND = {"0": "none", "5": "sun", "6": "planet", "7": "nebula", "8": "station"}
TPF = 2
HZ = 4772727.0
RATE = 36.41


# ---------------------------------------------------------------- snapshot
SNAPFILES = ["regulus.lst", "rr3dh.lst", "rr3dc.lst", "rr3dp.lst", "rr3dk.lst", "rrflt.lst", "rrvid.lst",
             "rrvp.lst", "regulus360.img", "os8088-360.img"]
# the R3D build in slot W2 (RRDB_SLOTID) -> its listing: R3DH (rr3dk) on a lone
# Hercules since REGULUS-SPEC 8.4, R3D (rr3dh) beside a colour card
R3BYID = {3: "build/rr3dh.lst", 14: "build/rr3dc.lst", 15: "build/rr3dp.lst", 16: "build/rr3dk.lst"}


def snap(tag, src=REPO):
    d = os.path.join(BENCH, tag)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "build"))
    for f in SNAPFILES:
        if f == "rr3dk.lst" and not os.path.exists(os.path.join(src, "build", f)):
            continue                    # (a tree before REGULUS-SPEC 8.4)
        shutil.copy(os.path.join(src, "build", f), os.path.join(d, "build", f))
    os.symlink(os.path.realpath(os.path.join(src, "build", "martypc")), os.path.join(d, "build", "martypc"))
    print("snapshot", d)


# ---------------------------------------------------------------- one run
def lstoff(lst, label):
    Ls = open(lst, errors="replace").read().split("\n")
    for i, l in enumerate(Ls):
        if re.search(r"(^|\s)%s:" % re.escape(label), l):
            for l2 in Ls[i:]:
                mm = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", l2)
                if mm:
                    return int(mm.group(1), 16)
    raise KeyError(label)


def sc_w():
    """FLT's SC_W (STATE offset), off its listing: `mov di, SC_W` (BF lo hi)."""
    for l in open("build/rrflt.lst", errors="replace"):
        if re.search(r"mov di, SC_W\s*$", l.split(";")[0]):
            b = re.match(r"\s*\d+ [0-9A-F]{8} BF([0-9A-F]{2})([0-9A-F]{2})", l)
            return int(b.group(2) + b.group(1), 16)
    raise KeyError("SC_W")


def frame_input(S, f):
    inp = S.IN_YAW_R | S.IN_FIRE1
    if f & 4:
        inp |= S.IN_FIRE2
    ph = (f // 12) % 4
    if ph == 1:
        inp |= S.IN_PITCH_UP
    elif ph == 3:
        inp |= S.IN_PITCH_DN
    r = (f // 18) % 6
    if r == 2:
        inp |= S.IN_ROLL_R
    elif r == 5:
        inp |= S.IN_ROLL_L
    return inp


def enemy_pose(f):
    """(P ints x, y up, z; X, Y, Z sim-frame basis), half-metres / s2.14."""
    import rrrender as R
    r = 650 + 150 * math.sin(f / 23.0)
    x = r * 0.10 * math.sin(f / 17.0)
    y = r * 0.07 * math.cos(f / 13.0)
    z = math.sqrt(r * r - x * x - y * y)
    yaw = 128 + 40 * math.sin(f / 29.0) + f * 0.6        # 256ths
    pitch = 14 + 10 * math.sin(f / 19.0)
    roll = 12 * math.sin(f / 37.0)
    B = R.euler_basis(yaw, pitch, roll)                  # view space, y down
    X = (B[0][0], -B[0][1], B[0][2])
    Y = (-B[1][0], B[1][1], -B[1][2])
    Z = (B[2][0], -B[2][1], B[2][2])
    return (int(round(x)), int(round(y)), int(round(z))), X, Y, Z


def run(machine, tag, area, nfr=240):
    machine = MACH.get(machine, machine)
    root = os.environ.get("RRROOT", REPO)
    out = os.environ.get("BENCHOUT", os.path.join(BENCH, "runs"))
    os.makedirs(out, exist_ok=True)
    os.chdir(root)
    import os88marty as M, os88ui, rrprobe, rrsim as S, rrrender as R, rrtables as T
    K = rrprobe.K

    def offs(spec):
        o, d = 0, {}
        for name, kind, *n in spec:
            cnt = n[0] if n else 1
            sz = S._size(kind) if isinstance(kind, list) else S.SIZES[kind]
            d[name] = o
            o += sz * cnt
        return d
    FS, FSS, SCW = offs(S.STATE), offs(S.STAT), sc_w()
    r3lst = R3LST[machine]
    shots = int(os.environ.get("SHOTS", "0"))
    with os88ui.boot("build/os8088-360.img", apps="build/regulus360.img",
                     machine=machine, quick=True) as ui:
        m = ui.m
        ui.path("B:/REGULUS.O88")
        w = ui.wait_window("Regulus Run")
        p = rrprobe.Probe(m, w)
        m.key("Enter")
        b = p.wait(lambda b: b["bracket"] and b["ticks"] > 4, "the bracket", guest=90)
        spine, state, scene = b["spine"], b["segs"]["STATE"], b["segs"]["SCENE"]
        # THE OPTIONS (REGULUS-SPEC 5.3), poked into the spine's record: RROPT
        # "il=1,dust=1"; unnamed ones 0 (interlace off, 16 dust) on every
        # adapter, whatever its default; "none" for a snapshot older than
        # the record (nothing poked)
        ov = {"il": 0, "dust": 0}
        rropt = os.environ.get("RROPT", "")
        for kv in filter(None, rropt.split(",")):
            if kv != "none":
                k_, v_ = kv.split("=")
                ov[k_] = int(v_)
        if rropt != "none":
            m.write(m.lin(spine, K["RR_OPT_OFF"] + K["RRO_ILACE"]), bytes([ov["il"]]))
            m.write(m.lin(spine, K["RR_OPT_OFF"] + K["RRO_DUST"]), bytes([ov["dust"]]))
        p.command(K["RRMB_HOST"], 1)
        p.command("mode", K["RRMO_FLIGHT"])
        m.write(m.lin(state, K["RRST_SCEN"]),
                struct.pack("<BBHBB", 0, 1, 7, K["RRSNF_SET"], area))
        r = p.command("load", K["RRM_FLT"])
        assert r[0] == 0, r
        b = p.block()
        sseg = b["slots"]["S"][0]
        if sseg:
            ctx = struct.unpack("<H", bytes(m.read(m.lin(sseg, K["RRH_CTX"]), 2)))[0]
            cb = m.lin(sseg, ctx + K["RRC_SIZE"] + K["RRSNC_FLAGS"])
            m.write(cb, bytes([m.read(cb, 1)[0] | K["RRSNCF_SPKMUS"]]))
        bps, names = [], {}

        def bp(seg, off, name):
            bps.append({"type": "execseg", "seg": seg, "off": off})
            names[(seg << 4) + off & 0xFFFFF] = name

        for lab in ("rr_input", "rr_mailbox", "rr_requests", "rr_mret"):
            bp(spine, lstoff("build/regulus.lst", lab), lab)
        for slot, verbs in (("V", {4: "present", 5: "hud"}), ("W1", {4: "tick", 5: "frame"}),
                            ("W2", {4: "draw"}), ("S", {4: "sound"}), ("M1", {5: "shl"})):
            seg = b["slots"][slot][0]
            if not seg:
                continue
            for v, nm in verbs.items():
                off = struct.unpack("<H", bytes(m.read(m.lin(seg, K["RRH_VERBS"] + 2 * v), 2)))[0]
                bp(seg, off, "v:" + nm)
        w2 = b["slots"]["W2"][0]
        r3lst = R3BYID.get(b["slots"]["W2"][1], r3lst)
        print("W2: module 0x%02X, %s" % (b["slots"]["W2"][1], r3lst), flush=True)
        for s in ["dust", "latch", "erase", "dplot", "raster", "mesh", "lines", "list", "end"]:
            try:
                bp(w2, lstoff(r3lst, "r3_t_" + s), "s:" + s)
            except KeyError:
                assert s == "latch", s      # (R3DP's alone: RRSV_LATCH, 8.3)
        m.breakpoints(bps)
        mb = m.lin(spine, K["RR_DBG_OFF"])
        stl = m.lin(state, 0)
        frames, cur, stage, t0, sub, st0 = [], None, None, None, None, None
        f, done, nbad, nshot, mirror, pend = 0, False, 0, 0, None, None
        o = S.Orient()
        while True:
            m.run()
            if not m.wait_stop(120, poll=0.001):
                raise SystemExit("no stop")
            st = m.status()
            nm = names.get(((st["cs"] << 4) + st["ip"]) & 0xFFFFF)
            cy = int(st["cycles"])
            if nm is None:
                continue
            if nm == "rr_input":
                if cur is not None and cur.get("t_in") is None:
                    cur["t_in"] = cy
                continue
            if nm.startswith("v:"):
                stage, t0 = nm[2:], cy
                if stage == "present" and pend is not None and pend < f:
                    wd, ht, data = m.fbuf(0)
                    M.write_png_rgb("%s/%s-f%03d.png" % (os.environ.get("SHOTDIR", out), tag, pend), wd, ht, data)
                    pend = None
                    t0 = int(m.status()["cycles"])
                if stage == "draw":
                    sub, st0 = "xform", cy
                continue
            if nm.startswith("s:"):
                if cur is not None and sub:
                    cur["r3." + sub] = cur.get("r3." + sub, 0) + cy - st0
                sub, st0 = nm[2:], cy
                continue
            if nm == "rr_mret":
                if cur is not None and stage:
                    cur[stage] = cur.get(stage, 0) + cy - t0
                    cur["n." + stage] = cur.get("n." + stage, 0) + 1
                    if stage == "draw" and sub:
                        cur["r3." + sub] = cur.get("r3." + sub, 0) + cy - st0
                stage = sub = None
                continue
            if nm == "rr_mailbox":
                if done:
                    break
                # this frame's packet (FLT's FRAME ran before W2.DRAW): what
                # it published, against rrsim's rule on the mirrored turns
                sc = bytes(m.read(m.lin(scene, 0), K["RRSC_SIZE"]))
                kind, nobj = sc[K["RRSC_BD"]], sc[K["RRSC_NOBJ"]]
                gw = struct.unpack("<9h", bytes(m.read(stl + SCW, 18)))
                if mirror is None:
                    o.nf = struct.unpack("<H", bytes(m.read(stl + SCW + 18, 2)))[0]
                else:
                    o.frame()
                    bd, stn = S.area_packet(area, o.W)
                    want = [c for v in o.W for c in v]
                    ok = list(gw) == want
                    gsc = R.unpack_scene(sc)[0]
                    if bd:
                        gbd = gsc["backdrop"]
                        ok = ok and gbd is not None and gbd["kind"] == bd["kind"]
                        if ok and bd["kind"] == "nebula":
                            ok = all(a["dir"] == b_["dir"] and a["radius"] == b_["radius"]
                                     for a, b_ in zip(gbd["blobs"], bd["blobs"]))
                        elif ok:
                            ok = gbd["dir"] == bd["dir"] and gbd["radius"] == bd["radius"] and \
                                gbd.get("night") == bd.get("night")
                    else:
                        ok = ok and kind == 0
                    if stn:
                        ok = ok and nobj == 2 and gsc["objects"][1]["centre"] == stn["centre"] and \
                            gsc["objects"][1]["basis"] == stn["basis"]
                    elif nobj > 1:
                        ok = False
                    if not ok:
                        nbad += 1
                        if nbad < 4:
                            print("frame %d: guest W %s want %s; bd %s station %s; guest kind %d nobj %d"
                                  % (f, gw, want, bd and bd["kind"], bool(stn), kind, nobj), flush=True)
                if cur is None:
                    cur = {"t_in": None}
                else:
                    cur["bd"] = kind
                    cur["stn"] = int(nobj > 1)
                    cur["sc"] = sc.hex()
                    comp = b["segs"]["COMPOSE"]
                    cur["dl"] = bytes(m.read(m.lin(comp, 0), 256)).hex()
                    if "RRD_LRECT" in K:
                        cur["ldl"] = bytes(m.read(m.lin(comp, K["RRD_LRECT"]), 512)).hex()
                cur["t_mb"] = cy
                want = f % 7 == 0
                if os.environ.get("SHOTWHEN") == "beams":     # a player's beam drawn
                    want = any(abs(ln[3] - ln[1]) > 30 for ln in R.unpack_scene(sc)[0].get("lines", []))
                elif os.environ.get("SHOTWHEN") == "cross":
                    want = False
                if os.environ.get("SHOTWHEN") == "cross" and kind and f % 3 == 0:
                    # the enemy over the backdrop: their boxes overlap
                    gsc = R.unpack_scene(sc)[0]
                    gg = T.ADAPTERS[{"os8088_5150_herc_gla": "herc", "os8088_5150_cga_gla": "cga"}.get(
                        machine, "planar16")]
                    bb = R.backdrop_box(gsc["backdrop"], gg)
                    ob = gsc["objects"] and gsc["objects"][0]
                    t_ = ob and R.mesh_transform(dict(ob, light=gsc["light"]), gg)
                    mb_ = t_ and R.mesh_box(t_, gg)
                    if bb and mb_:      # ...a fifth to four fifths of the backdrop
                        ov_ = max(0, min(bb[2], mb_[2]) - max(bb[0], mb_[0])) * \
                            max(0, min(bb[3], mb_[3]) - max(bb[1], mb_[1]))
                        ar_ = (bb[2] - bb[0]) * (bb[3] - bb[1])
                        want = ar_ > 0 and ar_ // 5 <= ov_ <= ar_ * 4 // 5
                if shots and nshot < shots and f >= 8 and want:
                    pend = f                # (shot at the next frame's PRESENT: the
                    nshot += 1              # glass has shown this frame since)
                # the enemy's pose for the next ticks, then the step
                P, X, Y, Z = enemy_pose(f)
                for c in range(3):
                    m.write(stl + FS["P"] + 3 * c + 1, struct.pack("<h", P[c]))
                m.write(stl + FS["X"], struct.pack("<9h", *(X + Y + Z)))
                m.write(stl + FS["espeed"], struct.pack("<hh", 0, 0))
                m.write(stl + FS["E"], struct.pack("<3h", 0, 0, 0))
                fl = m.read(stl + FS["flags"], 1)[0]
                m.write(stl + FS["flags"], bytes([fl | 1]))
                hm = struct.unpack("<H", bytes(m.read(stl + FS["estat"] + FSS["hull_max"], 2)))[0]
                m.write(stl + FS["ehull"], struct.pack("<H", hm))
                ph = struct.unpack("<H", bytes(m.read(stl + FS["pstat"] + FSS["hull_max"], 2)))[0]
                m.write(stl + FS["phull"], struct.pack("<H", ph))
                inp = frame_input(S, f)
                # mirror the ticks' turns (TURN_HOOK) on the guest's own block
                mirror = S.Rec(S.STATE)
                S.unpack_into(mirror, S.STATE, bytes(m.read(stl, S.STATE_SIZE)))
                S.TURN_HOOK = o.turn
                for _ in range(TPF):
                    S.tick(mirror, inp)
                S.TURN_HOOK = None
                m.write(mb + K["RRMB_ARG0"], struct.pack("<HH", inp, TPF))
                m.write(mb + K["RRMB_CMD"], bytes([K["RRMB_STEP"]]))
                f += 1
                continue
            if nm == "rr_requests":
                if cur is not None and "t_mb" in cur:
                    cur["step"] = cy - cur["t_mb"]
                    if cur.get("t_in"):
                        cur["work"] = cy - cur["t_in"]
                        frames.append(cur)
                    cur = {"t_in": None}
                    if f >= nfr:
                        done = True
                continue
        m.breakpoints([])
        m.run()
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb("%s/%s-end.png" % (out, tag), wd, ht, data)
        json.dump(frames, open("%s/%s.json" % (out, tag), "w"))
        print("%s: %d frames; area %d; cosmetic rules %s" % (tag, len(frames), area,
              "EXACT" if nbad == 0 else "%d frames DIFFER" % nbad), flush=True)
        p.command("quit")


# ---------------------------------------------------------------- the matrix
def run_all(tag, jobs=3, nfr=240, ms="h,c,v", areas="0,5,6,7,8", opts=None, snapt=None):
    rd = os.path.join(BENCH, "runs")
    os.makedirs(rd, exist_ok=True)
    todo = [(mk, a) for a in areas.split(",") for mk in ms.split(",")]
    env = dict(os.environ, RRROOT=os.path.join(BENCH, snapt or tag), BENCHOUT=rd)
    if opts is not None:
        env["RROPT"] = opts
    act = []
    while todo or act:
        while todo and len(act) < jobs:
            mk, a = todo.pop(0)
            t = "%s-%s-a%s" % (tag, mk, a)
            log = open(os.path.join(rd, t + ".log"), "w")
            pr = subprocess.Popen([sys.executable, os.path.abspath(__file__), "run", MACH[mk], t, a, str(nfr)],
                                  stdout=log, stderr=subprocess.STDOUT, env=env)
            act.append((pr, t))
        time.sleep(2)
        for pr, t in list(act):
            if pr.poll() is not None:
                act.remove((pr, t))
                last = open(os.path.join(rd, t + ".log")).read().strip().split("\n")[-1]
                print(t, "rc", pr.returncode, last, flush=True)


# ---------------------------------------------------------------- reports
ROWS = [("2 sim ticks", "tick"), ("W1.FRAME", "frame"), ("W2.DRAW", "draw"),
        ("  transform", "r3.xform"), ("  dust step", "r3.dust"), ("  latch wait", "r3.latch"),
        ("  erase", "r3.erase"),
        ("  dust plot", "r3.dplot"), ("  backdrop", "r3.raster"), ("  meshes", "r3.mesh"),
        ("  lines", "r3.lines"), ("  list/end", "r3.list"), ("V.PRESENT", "present"),
        ("M1.FRAME", "shl"), ("V.HUD", "hud"), ("sound", "sound")]
STG = [("tick", "sim"), ("frame", "W1.F"), ("r3.xform", "xform"), ("r3.dust", "dust"), ("r3.latch", "latch"),
       ("r3.erase", "erase"),
       ("r3.dplot", "dplot"), ("r3.raster", "bdrop"), ("r3.mesh", "mesh"), ("r3.lines", "lines"),
       ("r3.list", "list"), ("present", "V.P"), ("work", "FRAME")]


def load(tag, bdonly=None):
    F = json.load(open(os.path.join(BENCH, "runs", tag + ".json")))
    F = [f for f in F[2:] if "work" in f]               # (the first two: settling)
    if bdonly is None:
        bdonly = not tag.endswith("-a0")
    if bdonly:
        F = [f for f in F if f.get("bd") or f.get("stn")]
    F.sort(key=lambda f: f["work"])
    return F


def mw(F, k):
    w = F[len(F) - max(1, len(F) // 10):]
    mean = lambda L: sum(f.get(k, 0) for f in L) / len(L)    # noqa: E731
    return mean(F), mean(w)


def report(tags):
    for tag in tags:
        F = load(tag)
        if not F:
            print("== %s: no frames" % tag)
            continue
        n = len(F)
        print("== %s: %d frames (2 ticks each)" % (tag, n))
        print("  %-14s %9s %9s" % ("stage", "mean", "worst10%"))
        tot = [0, 0]
        for nm, k in ROWS:
            a, b = mw(F, k)
            if not nm.startswith("  "):
                tot[0] += a
                tot[1] += b
            print("  %-14s %9.0f %9.0f" % (nm, a, b))
        a, b = mw(F, "work")
        print("  %-14s %9.0f %9.0f" % ("spine, keys", a - tot[0], b - tot[1]))
        w = [f["work"] for f in F]
        print("  %-14s %9.0f %9.0f   (median %d, p90 %d, max %d)" % ("A FRAME", a, b, w[n // 2], w[n * 9 // 10], w[-1]))


def summary(tags, areas="0,5,6,7,8", ms="h,c,v"):
    names = {"h": "Hercules", "c": "CGA", "v": "VGA"}
    print("| adapter | backdrop | " + " | ".join("%s %s" % (t, n) for t in tags for n in ("mean", "worst 10%"))
          + " | target |")
    print("|---|---|" + "---|" * (2 * len(tags) + 1))
    for m in ms.split(","):
        for a in areas.split(","):
            r = [mw(load("%s-%s-a%s" % (t, m, a)), "work") for t in tags]
            print("| %s | %s | %s | %dk |" % (names[m], KIND[a], " | ".join("%.0fk" % (x[i] / 1000) for x in r for i in (0, 1)),
                                             TGT[m] // 1000))
    print()
    for t in tags:
        print("stages, %s (thousands of cycles a frame, mean / worst 10%%):" % t)
        print("| adapter | backdrop | " + " | ".join(n for _, n in STG) + " |")
        print("|---|---|" + "---|" * len(STG))
        for m in ms.split(","):
            for a in areas.split(","):
                F = load("%s-%s-a%s" % (t, m, a))
                print("| %s | %s | %s |" % (names[m], KIND[a], " | ".join(
                    "%.1f/%.1f" % tuple(v / 1000 for v in mw(F, k)) for k, _ in STG)))
        print()


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return
    cmd, a = a[0], a[1:]

    def opt(flag, d):
        if flag in a:
            i = a.index(flag)
            v = a[i + 1]
            del a[i:i + 2]
            return v
        return d
    if cmd == "snap":
        snap(a[0], opt("--src", REPO))
    elif cmd == "run":
        run(a[0], a[1], int(a[2]), int(a[3]) if len(a) > 3 else 240)
    elif cmd == "all":
        j, fr, ms, ar = int(opt("-j", "3")), int(opt("-f", "240")), opt("-m", "h,c,v"), opt("-a", "0,5,6,7,8")
        op, sn = opt("-o", None), opt("-s", None)     # -s SNAP: runs named TAG of snapshot SNAP
        run_all(a[0], j, fr, ms, ar, op, sn)
    elif cmd == "report":
        report(a)
    elif cmd == "summary":
        ar, ms = opt("-a", "0,5,6,7,8"), opt("-m", "h,c,v")
        summary(a, ar, ms)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
