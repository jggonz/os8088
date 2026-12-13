#!/usr/bin/env python3
"""rrbench.py - Regulus Run's BAD-SCENE BENCHMARK (docs/REGULUS-SPEC.md 6.5).

A MEASUREMENT, not a suite row: MartyPC's cycle counter at every stage
boundary of a deterministic, host-stepped fight. Minutes a run.

    python3 tools/rrbench.py snap TAG              # freeze build/ into a snapshot
    python3 tools/rrbench.py run MACHINE TAG AREA [FRAMES]   # one run (RRROOT=snapshot;
                                                    # RRBENEMY=row of rrsim.SHIP_NAMES,
                                                    # default 1 the gunship;
                                                    # RRBRANGE=hu, default 650;
                                                    # RRBAPPROACH=FAR:NEAR:FRAMES an
                                                    # approach, the range falling
                                                    # linearly (11.6.6);
                                                    # RRBTURN=0 the player's
                                                    # stick let go;
                                                    # RRBETIER=its danger tier (A5);
                                                    # RRBFIT=a fitted player,
                                                    # rrsim.player_fit, e.g. mastiff.srp)
    python3 tools/rrbench.py all TAG [-j N] [-f FRAMES] [-m h,c,v] [-a 0,6,7] [-o il=1,dust=1]
    python3 tools/rrbench.py report TAG-h-a0 ...   # per stage, mean / worst 10%
    python3 tools/rrbench.py summary TAG [TAG2...] [-a 0,6,7]   # the 6.5 tables
    python3 tools/rrbench.py diff TAGA TAGB        # per stage, B less A, frame by frame
    python3 tools/rrbench.py base TAG [--store WHAT]   # TAG against tools/rrbench.base.json
    python3 tools/rrbench.py nav MACHINE TAG [SEED]   # the NAVIGATION bad scenes (17.9.2):
                                                    # tools/rrnavbench.py's script
    python3 tools/rrbench.py navreport TAG ...     # ...per phase, mean / worst 10%
    python3 tools/rrbench.py navbase TAG-h TAG-c TAG-v [--store WHAT]   # against
                                                    # tools/rrbench.navbase.json
    python3 tools/rrbench.py scenes MACHINE TAG    # THE SEVEN SCENES A-G
                                                    # (rrnavbench.py --scenes;
                                                    # REGULUS-SPEC 17.9.3)
    python3 tools/rrbench.py lane MACHINE TAG      # THE LANE (REGULUS-SPEC 18.20,
                                                    # G6): a RUN (galaxy 2A17h), the
                                                    # door to a neighbour, the tunnel
                                                    # while the destination is made
                                                    # (L.gen) and after (L.tunnel),
                                                    # the arrival and its drop-out
    python3 tools/rrbench.py scenereport TAG-h TAG-c TAG-v [--store FILE]
                                                    # ...the stages, and ONE
                                                    # table scene x adapter
    (RRBASEF / RRNAVBASEF name the file `base` / `navbase` read and
    --store writes: a base named by commit leaves the stored one alone)

THE OPTIONS' OFF-COST (REGULUS-SPEC 5.4) - an option that is off adds no
line to a frame - in one command, the working tree against a commit:

    python3 tools/rrbench.py snapref HEAD base && python3 tools/rrbench.py snap new \
        && python3 tools/rrbench.py offcost base new

(snapref REF TAG archives and builds that commit's game under $RRBENCH;
offcost steps frames 20-23 of the planet scene on each machine INSTRUCTION
BY INSTRUCTION - TRACE=frames on a `run` does the same - and lists every
routine where a frame ran a source line only one of the two trees HAS, with
its cycles a frame (the rest is the scene's, summed apart); -b poke
or -b none for a base older than RRMB_OPT or than the options. `tdiff A B`
compares two such traces line by line.)

Snapshots and runs live under $RRBENCH (default build/rrbench/): a
snapshot is the listings and the two 360KB images a run reads, so a tree
can be rebuilt while its snapshot is measured. MACHINE is a MartyPC
machine (os8088_5150_herc_gla, os8088_5150_cga_gla, os8088_xt_vga) or
h / c / v; AREA is a scenario area (12.6): 0 EMPTY, 5 sun, 6 planet,
7 nebula, 8 station. The OPTIONS (5.3) are set through the mailbox
(RRMB_OPT) before the fight: RROPT (or `all`'s -o) "il=1" interlaces the
backdrop, "dust=1" asks for 12 particles; unnamed, both are off on every
adapter. "neb=1" is FAST BACKDROPS (RRO_FACET: a nebula's blobs with fewer
sides, a template kind's FAST ops); unnamed it is SET OFF - the game's own
default is on for an 8088-class processor since 2026-12-08 (REGULUS-SPEC
5.3), so a run that left it would measure FAST on MartyPC and FULL on a 286 -
and "neb=-1" leaves the game's default (a snapshot older than RR_ABI 37 has
no FACET option). `nav` and `scenes` take the env RRNAVIL, RRNAVDUST and RRNAVNEB
instead ("none": a snapshot older than the options; "poke": one older than
RRMB_OPT, the record written directly). SHOTS=n writes the glass of n frames beside the run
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
published backdrop are checked against rrsim's area_packet every frame, on
the W the reference's own ticks turned and re-squared (RR_SIMVER 8: W is in
the block) - the cosmetic rules are exact too.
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
             "rrvidc.lst", "rrvp.lst", "rrsnd.lst", "rrshl.lst", "rrnav.lst", "rrscr.lst", "regulus360.img", "os8088-360.img"]
# the R3D build in slot W2 (RRDB_SLOTID) -> its listing: R3DH (rr3dk) on a lone
# Hercules since REGULUS-SPEC 8.4, R3D (rr3dh) beside a colour card
R3BYID = {3: "build/rr3dh.lst", 14: "build/rr3dc.lst", 15: "build/rr3dp.lst", 16: "build/rr3dk.lst"}


def snap(tag, src=REPO):
    d = os.path.join(BENCH, tag)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "build"))
    for f in SNAPFILES:
        if f in ("rr3dk.lst", "rrvidc.lst", "rrnav.lst", "rrscr.lst") and not os.path.exists(os.path.join(src, "build", f)):
            continue                    # (a tree before REGULUS-SPEC 8.4, 13's VID split)
        shutil.copy(os.path.join(src, "build", f), os.path.join(d, "build", f))
    lay = os.path.join(src, "build", "rrgen", "rrlayout.inc")
    if os.path.exists(lay):             # (the derived slot table rrprobe reads,
        os.makedirs(os.path.join(d, "build", "rrgen"))      # RR_ABI 34)
        shutil.copy(lay, os.path.join(d, "build", "rrgen", "rrlayout.inc"))
    os.symlink(os.path.realpath(os.path.join(src, "build", "martypc")), os.path.join(d, "build", "martypc"))
    for e in os.listdir(REPO):          # (the kernel's sources, where os88sym
        if e != "build" and not e.startswith(".git"):   # assembles its map from)
            os.symlink(os.path.join(REPO, e), os.path.join(d, e))
    print("snapshot", d)


def snapref(ref, tag):
    """A snapshot of another COMMIT's game (the base of an off-cost check):
    the ref's tree archived under $RRBENCH, `make regulus regulusdisk` there,
    this tree's system disk beside it (the kernel is not what is compared)."""
    src = os.path.join(BENCH, tag + "-src")
    shutil.rmtree(src, ignore_errors=True)
    os.makedirs(os.path.join(src, "build"))
    tar = os.path.join(BENCH, tag + ".tar")
    subprocess.check_call(["git", "-C", REPO, "archive", "-o", tar, ref])
    subprocess.check_call(["tar", "-xf", tar, "-C", src])
    os.remove(tar)
    os.symlink(os.path.realpath(os.path.join(REPO, "build", "martypc")), os.path.join(src, "build", "martypc"))
    log = os.path.join(BENCH, tag + "-build.log")
    with open(log, "w") as f:
        subprocess.check_call(["make", "regulus", "regulusdisk"], cwd=src, stdout=f, stderr=subprocess.STDOUT)
    shutil.copy(os.path.join(REPO, "build", "os8088-360.img"), os.path.join(src, "build", "os8088-360.img"))
    snap(tag, src)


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


def sc_w(S):
    """W's STATE offset: the block's WX (RR_SIMVER 8: W is simulation)."""
    return S.offs_of("WX")


def frame_input(S, f):
    if os.environ.get("RRQUIET"):       # the QUIET scene: no mount fired, so no
        inp = S.IN_YAW_R                # shot, hit, flash, mark or comm - the
    else:                               # cockpit's idle frame (REGULUS-SPEC 13.5)
        inp = S.IN_YAW_R | S.IN_FIRE1
        if f & 4:
            inp |= S.IN_FIRE2
    if os.environ.get("RRBTURN") == "0":    # the STILL scene: the same fight,
        return inp & ~S.IN_YAW_R            # and the player's stick let go (what
    ph = (f // 12) % 4                      # a turn itself costs: the difference)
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
    """(P ints x, y up, z; X, Y, Z sim-frame basis), half-metres / s2.14.
    RRBRANGE (hu, default 650) moves the sweep's centre - the near, mid and
    far levels of one model (the per-model costs, REGULUS-SPEC 11.6.1)."""
    import rrrender as R
    c = int(os.environ.get("RRBRANGE", "650"))
    r = c + c * 150 // 650 * math.sin(f / 23.0)
    ap = os.environ.get("RRBAPPROACH")      # "FAR:NEAR:FRAMES" - an APPROACH:
    if ap:                                  # the range falls linearly from FAR
        a0, a1, an = (int(v) for v in ap.split(":"))    # to NEAR over FRAMES
        r = a0 + (a1 - a0) * min(f, an) / float(an)     # (REGULUS-SPEC 11.6.6)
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


def lstmap(lst):
    """A listing as {offset: (routine, source text)}: the routine is the last
    label that is neither local nor a macro's."""
    d, lab = {}, "?"
    for l in open(lst, errors="replace"):
        mm = re.match(r"\s*\d+ ([0-9A-F]{8}) ([0-9A-F\[\]\(\)]+)\S*\s+(?:<\d+>\s*)?(.*)", l)
        body = mm.group(3) if mm else re.sub(r"^\s*\d+\s+(?:<\d+>\s*)?", "", l.rstrip("\n"))
        lm = re.match(r"\s*([A-Za-z_][\w]*):", body)
        if lm:
            lab = lm.group(1)
        if mm:
            d.setdefault(int(mm.group(1), 16), (lab, " ".join(body.split(";")[0].split())[:60]))
    return d


class Stages:
    """The verbs' clock: a STACK of open verbs, so a verb called INSIDE
    another (SND's poll inside R3D's draw or inside SCR's whole-screen
    draw, RR_SNDPOLL) neither closes the outer one nor is counted twice.
    Each verb is matched to its own return by the stack pointer (rr_mcall's
    far call: at the verb's entry SP is 4 below where its RETF leaves it at
    rr_mret), so an rr_mret of a verb nobody timed closes nothing. A stage's
    figure is EXCLUSIVE - its own cycles, the nested verb's taken out - and
    so are R3D's sub-stages (REGULUS-SPEC 17.9.4)."""

    def __init__(self, m):
        self.m, self.st = m, []         # [stage, t0, sp at its rr_mret]
        self.sub = self.st0 = None

    def _pause(self, cur, cy):
        if self.st and cur is not None:
            s = self.st[-1]
            cur[s[0]] = cur.get(s[0], 0) + cy - s[1]
            if s[0] == "draw" and self.sub:
                cur["r3." + self.sub] = cur.get("r3." + self.sub, 0) + cy - self.st0

    def enter(self, cur, stage, cy):
        self._pause(cur, cy)
        self.st.append([stage, cy, (self.m.regs()["sp"] + 4) & 0xFFFF])
        if stage == "draw":
            self.sub, self.st0 = "xform", cy

    def substage(self, cur, nm, cy):
        if cur is not None and self.sub and self.st and self.st[-1][0] == "draw":
            cur["r3." + self.sub] = cur.get("r3." + self.sub, 0) + cy - self.st0
        self.sub, self.st0 = nm, cy

    def ret(self, cur, cy):
        """-> the stage closed, or None (a verb nobody timed)."""
        if not self.st or self.m.regs()["sp"] != self.st[-1][2]:
            return None
        self._pause(cur, cy)
        s = self.st.pop()
        if cur is not None:
            cur["n." + s[0]] = cur.get("n." + s[0], 0) + 1
        if s[0] == "draw":
            self.sub = None
        if self.st:                     # the outer verb resumes
            self.st[-1][1] = cy
            if self.st[-1][0] == "draw" and self.sub:
                self.st0 = cy
        return s[0]

    def top(self):
        return self.st[-1][0] if self.st else None


def memshot(m, machine, base):
    """MEMSHOT=1 beside SHOTS: the card's memory as the program left it (both
    Hercules pages, the CGA's 16KB) - a timing-free check of what was drawn,
    where the glass depends on where the raster was when it was sampled."""
    if not os.environ.get("MEMSHOT") or machine == "os8088_xt_vga":
        return
    a, n = (0xB0000, 0x10000) if machine == "os8088_5150_herc_gla" else (0xB8000, 0x4000)
    open(base + ".vram", "wb").write(bytes(m.read(a, n)))


def trace_frame(m, mods, stop, out):
    """Single-step from here to `stop` (seg, off), every instruction's cycles
    to its (module, routine, source line): the per-instruction profile of a
    frame (TRACE=frame; REGULUS-SPEC 5.4's instrument for an option's
    off-cost). {key: [cycles, times]}; code in no module is "other"."""
    maps = {seg: (nm, lstmap(lst)) for seg, (nm, lst) in mods.items()}
    by = {}
    rg = m.regs()
    prev = int(m.status()["cycles"])
    n = 0
    seq = [] if os.environ.get("TRACESEQ") else None    # (TRACESEQ=1: every
    while True:                                         # instruction in order,
        cs, ip = rg["cs"], rg["ip"]                     # for a call tree)
        if seq is not None:
            seq.append((cs, ip, rg["sp"]))
        m.step(1)
        rg = m.regs()
        c = int(m.status()["cycles"])
        if seq is not None:
            seq[-1] += (c - prev,)
        if cs in maps:
            nm, mp = maps[cs]
            lab, txt = mp.get(ip, ("?", "?"))
            key = "%s|%s|%s" % (nm, lab, txt)
        else:
            key = "other|%04X|" % cs
        e = by.setdefault(key, [0, 0])
        e[0] += c - prev
        e[1] += 1
        prev = c
        n += 1
        if (rg["cs"], rg["ip"]) == stop or n > int(os.environ.get("TRACEMAX", "400000")):
            break
    json.dump(by, open(out, "w"))
    if seq is not None:
        json.dump({"mods": {str(k): v for k, v in mods.items()}, "seq": seq},
                  open(out[:-5] + ".seq.json", "w"))
    print("trace: %d instructions, %d cycles -> %s" % (n, sum(v[0] for v in by.values()), out), flush=True)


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
    FS, FSS, SCW = offs(S.STATE), offs(S.STAT), sc_w(S)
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
        # THE OPTIONS (REGULUS-SPEC 5.3), set through the mailbox's RRMB_OPT so
        # the modules APPLY them (5.4): RROPT "il=1,dust=1"; unnamed ones 0
        # (interlace off, 16 dust) on every adapter, whatever its default.
        # "none": a snapshot older than the record (nothing set); "poke":
        # one older than RRMB_OPT, whose modules read the record in place
        ov = {"il": 0, "dust": 0}
        how = "mb"
        for kv in filter(None, os.environ.get("RROPT", "").split(",")):
            if "=" in kv:
                k_, v_ = kv.split("=")
                ov[k_] = int(v_)
            else:
                how = kv
        ol = [(K["RRO_ILACE"], ov["il"]), (K["RRO_DUST"], ov["dust"])]
        ov.setdefault("neb", 0)         # (5.3's FACET option: OFF unless named -
        if ov["neb"] >= 0:              # the game's default is the CPU's; -1,
            ol.append((K["RRO_FACET"], ov["neb"]))      # "neb=-1": left alone)
        if "noface" in ov:              # (13.5's option: named, or the game's
            ol.append((K["RRO_NOFACE"], ov["noface"]))  # default, on - a tree
        for o_, v_ in ol:                               # before it has none)
            if how == "poke":
                m.write(m.lin(spine, K["RR_OPT_OFF"] + o_), bytes([v_]))
            elif how != "none":
                assert p.command("opt", o_, v_)[0] == 0, "RRMB_OPT refused"
        p.command(K["RRMB_HOST"], 1)
        p.command("mode", K["RRMO_FLIGHT"])
        m.write(m.lin(state, K["RRST_SCEN"]),
                struct.pack("<BBHBB", S.player_class("CORSAIR"),
                            int(os.environ.get("RRBENEMY", "1")),   # (the enemy's
                            7, K["RRSNF_SET"], area))               # row: 11.6.1)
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
        frames, cur, SG = [], None, Stages(m)
        f, done, nbad, nshot, mirror, pend = 0, False, 0, 0, None, None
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
                SG.enter(cur, nm[2:], cy)
                if nm == "v:present" and pend is not None and pend < f:
                    wd, ht, data = m.fbuf(0)
                    M.write_png_rgb("%s/%s-f%03d.png" % (os.environ.get("SHOTDIR", out), tag, pend), wd, ht, data)
                    memshot(m, machine, "%s/%s-f%03d" % (os.environ.get("SHOTDIR", out), tag, pend))
                    pend = None
                    SG.st[-1][1] = int(m.status()["cycles"])
                continue
            if nm.startswith("s:"):
                SG.substage(cur, nm[2:], cy)
                continue
            if nm == "rr_mret":
                SG.ret(cur, cy)
                continue
            if nm == "rr_mailbox":
                if done:
                    break
                # this frame's packet (FLT's FRAME ran before W2.DRAW): what
                # it published, against rrsim's rule on the mirrored turns
                sc = bytes(m.read(m.lin(scene, 0), K.get("RRSC_XEND", K["RRSC_SIZE"])))   # (the extension too: 11.1)
                kind, nobj = sc[K["RRSC_BD"]], sc[K["RRSC_NOBJ"]]
                gw = struct.unpack("<9h", bytes(m.read(stl + SCW, 18)))
                if mirror is not None:
                    mw = [mirror.WX, mirror.WY, mirror.WZ]
                    bd, stn = S.area_packet(area, mw)
                    want = [c for v in mw for c in v]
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
                    if mirror.lkind:
                        pass            # (the local object's: frame_objects)
                    elif stn:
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
                    bb = R.backdrop_box(gsc["backdrop"], gg, bool(gsc.get("facet")))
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
                noen = os.environ.get("RRNOENEMY", "")
                if noen:
                    # RR_SIMVER 8's NO-ENEMY FLIGHT (REGULUS-SPEC 12.8): the
                    # enemy-present flag cleared; "2": the station as the
                    # local object where the enemy's pose would be (L, its
                    # bump radius and range in one write)
                    fl = m.read(stl + FS["flags"], 1)[0]
                    m.write(stl + FS["flags"], bytes([fl & ~S.SF_ENEMY & 0xFF]))
                    if noen == "2":
                        m.write(stl + FS["lkind"], struct.pack("<BBBhBhBhHH", S.K_STATION,
                                                                S.MDL_STATION, 0, P[0], 0, P[1], 0,
                                                                P[2], 0, S.rlen(*P)))
                else:
                    for c in range(3):
                        m.write(stl + FS["P"] + 3 * c + 1, struct.pack("<h", P[c]))
                    m.write(stl + FS["X"], struct.pack("<9h", *(X + Y + Z)))
                    m.write(stl + FS["espeed"], struct.pack("<hh", 0, 0))
                    m.write(stl + FS["E"], struct.pack("<3h", 0, 0, 0))
                    fl = m.read(stl + FS["flags"], 1)[0]
                    m.write(stl + FS["flags"], bytes([fl | 1]))
                    if os.environ.get("RRBEFIRE"):
                        # (12.7.10.4) the enemy FIRES: turned to face you, its
                        # AI live in ATTACK, its energy and racks kept full
                        n_ = math.sqrt(sum(c * c for c in P)) or 1.0
                        Zf = [-c / n_ for c in P]
                        Xf = [Zf[2], 0.0, -Zf[0]]
                        nx = math.sqrt(Xf[0] ** 2 + Xf[2] ** 2) or 1.0
                        Xf = [c / nx for c in Xf]
                        Yf = [Zf[1] * Xf[2] - Zf[2] * Xf[1], Zf[2] * Xf[0] - Zf[0] * Xf[2],
                              Zf[0] * Xf[1] - Zf[1] * Xf[0]]
                        q_ = [int(round(c * 16384)) for c in Xf + Yf + Zf]
                        m.write(stl + FS["X"], struct.pack("<9h", *q_))
                        m.write(stl + FS["flags"], bytes([fl & 0xFE]))
                        m.write(stl + FS["ai"], bytes([S.AI_ATTACK, 200]))
                        em_ = struct.unpack("<H", bytes(m.read(stl + FS["estat"] + FSS["energy_max"], 2)))[0]
                        m.write(stl + FS["eenergy"], struct.pack("<H", em_))
                        m.write(stl + FS["eammo"], bytes([200, 0]))
                et =int(os.environ.get("RRBETIER", "0"))
                if et and f == 0:       # (A5: the enemy at a danger TIER - its
                    import rrship       # fit by tier, the tier rule, its utility)
                    row = int(os.environ.get("RRBENEMY", "1"))
                    d = dict(S.ENEMY_SHIPS[S.SHIP_NAMES[row]], w=rrship.enemy_trecs(row, et))
                    eps = S.Rec(S.STAT)
                    S.set_stat(eps, S.enemy_tier(d, et))
                    ebuf = bytearray()
                    S._pack_into(ebuf, eps, S.STAT)
                    m.write(stl + FS["estat"], bytes(ebuf))
                    m.write(stl + FS["eutil"], bytes([rrship.enemy_util(row, et), 0]))
                fit = os.environ.get("RRBFIT")
                if fit:                 # (the arms waves: a FITTED player,
                    if f == 0:          # rrsim.player_fit - its stat block,
                        fps = S.Rec(S.STAT)                 # and its racks kept
                        S.set_stat(fps, S.player_stat(fit))  # full every frame)
                        fbuf = bytearray()
                        S._pack_into(fbuf, fps, S.STAT)
                        m.write(stl + FS["pstat"], bytes(fbuf))
                    m.write(stl + FS["pammo"], bytes([fps.w[0].ammo, fps.w[1].ammo]))
                hm = struct.unpack("<H", bytes(m.read(stl + FS["estat"] + FSS["hull_max"], 2)))[0]
                m.write(stl + FS["ehull"], struct.pack("<H", hm))
                ph = struct.unpack("<H", bytes(m.read(stl + FS["pstat"] + FSS["hull_max"], 2)))[0]
                m.write(stl + FS["phull"], struct.pack("<H", ph))
                inp = frame_input(S, f)
                # the reference's ticks on the guest's own blocks: its W
                # (turned and re-squared by the tick) is what FRAME draws by
                mirror = S.unpack_start(bytes(m.read(stl, S.START_SIZE)))
                for _ in range(TPF):
                    S.tick(mirror, inp)
                m.write(mb + K["RRMB_ARG0"], struct.pack("<HH", inp, TPF))
                m.write(mb + K["RRMB_CMD"], bytes([K["RRMB_STEP"]]))
                f += 1
                if str(f - 1) in os.environ.get("TRACE", "").split(","):
                    # this frame, instruction by instruction, to the mailbox
                    mods = {spine: ("spine", "build/regulus.lst")}
                    vl = "build/rrvp.lst" if machine == "os8088_xt_vga" else "build/rrvid.lst"
                    if machine == "os8088_5150_cga_gla" and os.path.exists("build/rrvidc.lst"):
                        vl = "build/rrvidc.lst"     # (VIDC on the CGA since 13's split)
                    for slot, nm_, lst in (("V", "VID", vl), ("W1", "FLT", "build/rrflt.lst"),
                                           ("W2", "R3D", r3lst), ("S", "SND", "build/rrsnd.lst"),
                                           ("M1", "SHL", "build/rrshl.lst")):
                        if b["slots"][slot][0] and os.path.exists(lst):
                            mods[b["slots"][slot][0]] = (nm_, lst)
                    m.breakpoints([])
                    trace_frame(m, mods, (spine, lstoff("build/regulus.lst", "rr_mailbox")),
                                "%s/%s.trace%d.json" % (out, tag, f - 1))
                    m.breakpoints(bps)
                    cur = None                          # (not a measured frame)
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


# ---------------------------------------------------------------- navigation
def navrun(machine, tag, seed=None, script="nav"):
    """THE NAVIGATION BAD SCENES (REGULUS-SPEC 17.9.2): tools/rrnavbench.py's
    script - the overlay on and a turn past MERIDIAN (A), the station at dock
    scale (C), a jump and its arrival (B), an interception and the fight's
    first frames (D) - stepped through the mailbox, two ticks a frame, by
    the real NAV and FLT. The reference (rrnav.spine_step) is stepped beside
    the guest and their blocks compared after every frame; each frame is
    timed at the module verbs (V, W1, W2 and its stages, M2 - NAV - and S)
    and tagged with its stage and phase (a jump's frames also by what the
    packet drew: streaks or the disc). -> BENCHOUT/TAG.json"""
    machine = MACH.get(machine, machine)
    root = os.environ.get("RRROOT", REPO)
    out = os.environ.get("BENCHOUT", os.path.join(BENCH, "runs"))
    os.makedirs(out, exist_ok=True)
    os.chdir(root)
    import os88marty as M, os88ui, rrprobe, rrsim as S, rrnav as NV, rrnavbench as NB
    K = rrprobe.K
    props = os.environ.get("RRNAVPLAN") == "props"     # the props' scenes (11.6)
    lane = script == "lane"
    if lane:                                # THE LANE (18.20): a run, the door
        import rrgal as G_
        seed = 1 if seed is None else seed
        R_ = G_.Run(LANE_GSEED, NB.PLAYER, seed)
        plan = lane_plan(G_, LANE_GSEED, NB.PLAYER, seed)
        ok = True
    elif props:
        seed = NB.PROPS_SEED if seed is None else seed
        plan, (ok, why) = NB.plan_props(seed)
    else:
        seed = NB.SEED if seed is None else seed
        plan, (ok, why) = (NB.scenes if script == "scenes" else NB.plan)(seed)
    assert ok, ("" if lane else why)
    ref = R_.st if lane else NV.new_flight(NB.SY, NB.PLAYER, seed)
    nvsz = NV.nav_block_layout()[1]
    r3lst = R3LST[machine]
    shots = os.environ.get("SHOTS", "")
    with os88ui.boot("build/os8088-360.img", apps="build/regulus360.img",
                     machine=machine, quick=True) as ui:
        m = ui.m
        ui.path("B:/REGULUS.O88")
        w = ui.wait_window("Regulus Run")
        p = rrprobe.Probe(m, w)
        m.key("Enter")
        b = p.wait(lambda b: b["bracket"] and b["ticks"] > 4, "the bracket", guest=90)
        spine, state, scene = b["spine"], b["segs"]["STATE"], b["segs"]["SCENE"]
        ol = [(K["RRO_ILACE"], int(os.environ.get("RRNAVIL", "0"))),
              (K["RRO_DUST"], int(os.environ.get("RRNAVDUST", "0")))]
        neb = int(os.environ.get("RRNAVNEB", "0"))  # (5.3's FACET: OFF unless named,
        if neb >= 0:                                # -1 the game's default, the CPU's)
            ol.append((K["RRO_FACET"], neb))
        for o_, v_ in ol:
            assert p.command("opt", o_, v_)[0] == 0, "RRMB_OPT refused"
        p.command(K["RRMB_HOST"], 1)
        m.write(m.lin(state, K["RRST_SCEN"]), bytes([S.player_class(NB.PLAYER), 0]) +
                struct.pack("<H", seed) +
                bytes([K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_SYS"]
                       | (K["RRSNF_RUN"] if lane else 0), 1]))
        if lane:                                # (a run: the galaxy's seed)
            m.write(m.lin(state, K["RRST_SCEN"] + K["RRSN_SYSSEED"]), struct.pack("<H", LANE_GSEED))
        r = p.mode("SYSTEM")
        assert r in (0, K["RRE_AGAIN"]), r
        b = p.block()
        state, scene = b["segs"]["STATE"], b["segs"]["SCENE"]
        p.command(K["RRMB_STEP"], 0, 1)          # the setup tick
        b = p.block()
        spine = b["spine"]
        stl = m.lin(state, 0)

        def blocks():
            return bytes(m.read(stl, S.STATE_SIZE)) + bytes(m.read(stl + K["RRST_NAV"], nvsz))
        if lane:                                # the run's home: the reference's flight
            hr = G_.system_bytes(R_.sy)         # in the guest's (the seed is the bench's)
            assert bytes(m.read(stl + K["RRST_SYS"], len(hr))) == hr, "the home record"
            m.write(stl, S.pack(ref))
            m.write(stl + K["RRST_NAV"], bytes(ref.nav))
        good = blocks() == S.pack(ref) + bytes(ref.nav)
        print("setup: the guest's blocks %s the reference's" % ("EQUAL" if good else "DIFFER from"), flush=True)
        bps, names = [], {}

        def bp(seg, off, name):
            bps.append({"type": "execseg", "seg": seg, "off": off})
            names[(seg << 4) + off & 0xFFFFF] = name

        for lab in ("rr_input", "rr_mailbox", "rr_requests", "rr_mret"):
            bp(spine, lstoff("build/regulus.lst", lab), lab)
        for slot, verbs in (("V", {4: "present", 5: "hud"}), ("W1", {4: "tick", 5: "frame"}),
                            ("W2", {4: "draw"}), ("S", {4: "sound"}), ("M1", {5: "shl"}),
                            ("M2", {4: "ntick", 5: "nframe"}), ("M3", {5: "sframe"})):
            seg = b["slots"][slot][0]
            if not seg:
                continue
            for v, nm in verbs.items():
                off = struct.unpack("<H", bytes(m.read(m.lin(seg, K["RRH_VERBS"] + 2 * v), 2)))[0]
                bp(seg, off, "v:" + nm)
        w2 = b["slots"]["W2"][0]
        r3lst = R3BYID.get(b["slots"]["W2"][1], r3lst)
        print("W2: module 0x%02X, %s; M2 %04X" % (b["slots"]["W2"][1], r3lst, b["slots"]["M2"][0]), flush=True)
        for s_ in ["dust", "latch", "erase", "dplot", "raster", "mesh", "lines", "list", "end"]:
            try:
                bp(w2, lstoff(r3lst, "r3_t_" + s_), "s:" + s_)
            except KeyError:
                assert s_ == "latch", s_
        m.breakpoints(bps)
        mb = m.lin(spine, K["RR_DBG_OFF"])
        gloads = None                           # R3D's guest loads (11.6), off its listing
        for l_ in open(r3lst).read().split("\n"):
            if "inc word [r3_gloads]" in l_:
                mm_ = re.search(r"\[([0-9A-F]{2})([0-9A-F]{2})\]", l_)
                gloads = int(mm_.group(2) + mm_.group(1), 16)
        frames, cur, SG = [], None, Stages(m)
        f, done, nbad = 0, False, 0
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
                SG.enter(cur, nm[2:], cy)
                continue
            if nm.startswith("s:"):
                SG.substage(cur, nm[2:], cy)
                continue
            if nm == "rr_mret":
                SG.ret(cur, cy)
                continue
            if nm == "rr_mailbox":
                if done:
                    break
                if f > 0:                       # the frame just drawn: its packet
                    sc = bytes(m.read(m.lin(scene, 0), K["RRSC_SIZE"]))
                    nx = bytes(m.read(m.lin(scene, K["RRSNX"]), K["RRSNX_SIZE"]))
                    if cur is not None:
                        cur["bd"] = sc[K["RRSC_BD"]]
                        cur["nobj"] = sc[K["RRSC_NOBJ"]]
                        rb = K["RRSC_BD"] + K["RRSB_BLOB"] + K["RRSD_RADIUS"]
                        cur["tan"] = struct.unpack("<H", sc[rb:rb + 2])[0] if sc[K["RRSC_BD"]] else 0
                        cur["navx"] = bool(sc[K["RRSC_FLAGS"]] & K["RRSF_NAVX"])
                        cur["nmark"] = nx[K["RRSNX_NMARK"]] if cur["navx"] else 0
                        cur["streak"] = bool(nx[K["RRSNX_FLAGS"]] & K["RRSNXF_STREAK"]) if cur["navx"] else False
                        cur["halves"] = [nx[K["RRSNX_MARK"] + j * K["RRSNM_SIZE"] + K["RRSNM_HALF"]]
                                         for j in range(min(cur["nmark"], 8))]
                    if cur is not None and gloads is not None:
                        cur["gl"] = struct.unpack("<H", bytes(m.read(m.lin(w2, gloads), 2)))[0]
                    g_ = blocks() == S.pack(ref) + bytes(ref.nav)
                    if not g_:
                        nbad += 1
                        if nbad < 4:
                            print("frame %d (%s): the guest's blocks differ from the reference's"
                                  % (f - 1, plan[f - 1]["phase"]), flush=True)
                    if str(f - 1) in shots.split(","):
                        wd, ht, data = m.fbuf(0)
                        M.write_png_rgb("%s/%s-f%03d.png" % (os.environ.get("SHOTDIR", out), tag, f - 1),
                                        wd, ht, data)
                        memshot(m, machine, "%s/%s-f%03d" % (os.environ.get("SHOTDIR", out), tag, f - 1))
                if cur is None:
                    cur = {"t_in": None}
                if f >= len(plan):
                    done = True
                    m.write(mb + K["RRMB_ARG0"], struct.pack("<HH", 0, 1))
                    m.write(mb + K["RRMB_CMD"], bytes([K["RRMB_STEP"]]))
                    cur["t_mb"] = cy
                    continue
                fr_ = plan[f]
                cur["t_mb"] = cy
                cur["phase"] = fr_["phase"]
                cur["f"] = f
                if lane:                        # THE LANE: the door, the reference's
                    if fr_["poke"]:             # run stepped, the phase by what the
                        R_.lane(fr_["poke"][1])     # guest's NAV is doing
                        m.write(m.lin(scene, K["RRSL"] + K["RRSL_LANE"]), bytes([fr_["poke"][1] + 1]))
                    nv_ = NV.NavView(ref.nav)
                    gen = bytes(m.read(stl + K["RRST_RUN"] + K["RRRN_LANE"] + K["RRLN_GEN"], 1))[0]
                    if nv_.mode == NV.NM_LANE:
                        cur["phase"] = "L.gen" if gen != 2 else "L.tunnel"
                    w_ = fr_["w"]
                    for _ in range(NB.TPF):
                        w_, ev_ = R_.step(w_)
                        if ev_.event and ev_.event[0] == "lanearrive":
                            cur["phase"] = "L.event"
                    if cur["phase"] not in ("L.gen", "L.tunnel", "L.event", "L.fly"):
                        cur["phase"] = {NV.NM_DROP: "L.drop", NV.NM_AREA: "L.arrived"}.get(
                            NV.NavView(ref.nav).mode, "L.door")
                    m.write(mb + K["RRMB_ARG0"], struct.pack("<HH", fr_["w"], NB.TPF))
                    m.write(mb + K["RRMB_CMD"], bytes([K["RRMB_STEP"]]))
                    f += 1
                    continue
                if fr_["poke"] and callable(fr_["poke"]):   # the scenes' E and F:
                    fr_["poke"](ref)            # the reference poked, and the guest's
                    m.write(stl, S.pack(ref))   # blocks made the reference's whole
                    m.write(stl + K["RRST_NAV"], bytes(ref.nav))
                elif fr_["poke"]:               # C: the local object, guest and reference
                    pos = fr_["poke"][-1]
                    if fr_["poke"][0] == "W":   # (the props' gate run: W too)
                        ref.WX, ref.WY, ref.WZ = [list(v_) for v_ in fr_["poke"][1]]
                        m.write(stl + S.offs_of("WX"), struct.pack("<9h", *(ref.WX + ref.WY + ref.WZ)))
                    ref.L = [c_ << 8 for c_ in pos]
                    ref.lrange = S.rlen(*pos)
                    m.write(stl + S.offs_of("L"), struct.pack("<BhBhBhHH", 0, pos[0], 0, pos[1], 0, pos[2],
                                                               ref.lbump, ref.lrange))
                NV.spine_step(ref, NB.SY, fr_["w"], NB.TPF)
                m.write(mb + K["RRMB_ARG0"], struct.pack("<HH", fr_["w"], NB.TPF))
                m.write(mb + K["RRMB_CMD"], bytes([K["RRMB_STEP"]]))
                f += 1
                if str(f - 1) in os.environ.get("TRACE", "").split(","):
                    mods = tracemods(machine, b, spine, r3lst)
                    m.breakpoints([])
                    trace_frame(m, mods, (spine, lstoff("build/regulus.lst", "rr_mailbox")),
                                "%s/%s.trace%d.json" % (out, tag, f - 1))
                    m.breakpoints(bps)
                    cur = None
                continue
            if nm == "rr_requests":
                if cur is not None and "t_mb" in cur:
                    if cur.get("t_in") and "phase" in cur:
                        cur["work"] = cy - cur["t_in"]
                        frames.append(cur)
                    cur = {"t_in": None}
                continue
        m.breakpoints([])
        if script == "scenes":
            frames += viewfinder(m, p, K, bps, names, scene, int(os.environ.get("GFRAMES", "90")),
                                 (tracemods(machine, b, spine, r3lst), spine, out, tag))
        json.dump(frames, open("%s/%s.json" % (out, tag), "w"))
        print("%s: %d frames; the guest's blocks %s" % (tag, len(frames),
              "EQUAL the reference's every frame" if nbad == 0 else "DIFFER in %d frames" % nbad), flush=True)
        m.run()


def tracemods(machine, b, spine, r3lst):
    """{segment: (module, listing)} of the bracket's occupants, for trace_frame."""
    mods = {spine: ("spine", "build/regulus.lst")}
    vl = "build/rrvp.lst" if machine == "os8088_xt_vga" else "build/rrvid.lst"
    if machine == "os8088_5150_cga_gla" and os.path.exists("build/rrvidc.lst"):
        vl = "build/rrvidc.lst"
    for slot, nm_, lst in (("V", "VID", vl), ("W1", "FLT", "build/rrflt.lst"),
                           ("W2", "R3D", r3lst), ("S", "SND", "build/rrsnd.lst"),
                           ("M1", "SHL", "build/rrshl.lst"), ("M2", "NAV", "build/rrnav.lst"),
                           ("M3", "SCR", "build/rrscr.lst")):
        if b["slots"][slot][0] and os.path.exists(lst):
            mods[b["slots"][slot][0]] = (nm_, lst)
    return mods


def viewfinder(m, p, K, bps, names, scene, n, tr=None):
    """THE SCENES' G, run FREE (mode PANEL has no tick, so nothing is
    stepped): the host's stepping released, S - the selection's DEEP SCAN,
    REFINERY's station model turning in the VIEWFINDER (17.21) - and n
    frames, each the cycles between two of the spine's mailbox polls (the
    whole loop: a frame's `work` here INCLUDES any wait, so it is the
    period the glass sees), the verbs timed as navrun times them.

    The breakpoints are armed BEFORE S goes down, so the opening is timed
    whatever the host's latency (until 17.9.4 they were armed once the mode
    read PANEL, and the window's set-up fell before or inside the first
    timed frame by chance - the 2.84M of 17.9.3 was that). Every frame
    from the key on is kept, with its mode at the start and the end
    (`m0`, `m1`): the frame the mode changes in is "G.key"; the first two
    that START in PANEL (the window's set-up, then the whole view drawn
    once) are G.open; then G. TRACEG=k,... traces the k-th frame after the
    key (0 = the first) instruction by instruction. Esc closes it. -> frames"""
    m.run()
    p.command(K["RRMB_HOST"], 0)
    m.breakpoints(bps)
    m.key("KeyX", down=True, up=False)
    held, ntr = True, [int(x) for x in os.environ.get("TRACEG", "").split(",") if x]
    out, cur, SG, npanel, k, redo, lastmb = [], None, Stages(m), 0, 0, False, None
    try:
        while len(out) < n:
            if not redo:
                m.run()
                if not m.wait_stop(120, poll=0.001):
                    raise SystemExit("no stop")
            redo = False
            st = m.status()
            nm = names.get(((st["cs"] << 4) + st["ip"]) & 0xFFFFF)
            cy = int(st["cycles"])
            if nm is None or nm in ("rr_input", "rr_requests"):
                continue
            if nm.startswith("v:"):
                SG.enter(cur, nm[2:], cy)
                continue
            if nm.startswith("s:"):
                SG.substage(cur, nm[2:], cy)
                continue
            if nm == "rr_mret":
                SG.ret(cur, cy)
                continue
            if nm != "rr_mailbox" or cy == lastmb:
                continue                # (a trace stops ON the poll: the run
            lastmb = cy                 # after it stops there again)
            mo = p.block()["mode"]
            pm = mo == K["RRMO_PANEL"]
            if cur is not None:
                cur["work"] = cy - cur["t_mb"]
                cur["m1"] = mo
                if cur["m0"] == K["RRMO_PANEL"]:
                    out.append(cur)
                elif pm:
                    cur["phase"] = "G.key"
                    out.append(cur)
                elif k > 60:
                    raise SystemExit("S opened no viewfinder")
            if tr and str(k) == os.environ.get("VFDUMP", ""):
                od, tag = tr[2], tr[3]          # (VFDUMP=k: the card's memory at
                with open("%s/%s.vram%d.bin" % (od, tag, k), "wb") as f_:   # the k-th
                    kind = os.environ.get("VFKIND", "")   # poll after the key, both
                    if kind == "v":                       # pages; VFKIND h, c, v)
                        for pl in m.planes(0, 65536):
                            f_.write(pl)
                    elif kind == "c":
                        f_.write(bytes(m.read(0xB8000, 0x4000)))
                    else:
                        f_.write(bytes(m.read(0xB0000, 0x10000)))
            if held and pm:
                m.key("KeyX", down=False, up=True)
                held = False
            if pm:
                npanel += 1
            elif npanel:
                raise SystemExit("the viewfinder closed by itself")
            cur = {"t_mb": cy, "t_in": None, "m0": mo, "k": k,
                   "phase": "G" if npanel > 2 else "G.open", "f": 10000 + k}
            if tr and k in ntr:
                mods, spine, od, tag = tr
                m.breakpoints([])
                trace_frame(m, mods, (spine, lstoff("build/regulus.lst", "rr_mailbox")),
                            "%s/%s.traceG%d.json" % (od, tag, k))
                m.breakpoints(bps)
                SG = Stages(m)          # (the trace ran the frame: its verbs untimed)
                cur["traced"] = 1
                redo = True             # (stopped at the next frame's poll)
            k += 1
    finally:
        if held:
            m.key("KeyX", down=False, up=True)
    m.breakpoints([])
    m.run()
    m.key("Escape")
    return out


LANE_GSEED = 0x2A17


def lane_plan(G_, gseed, ship, seed):
    """THE LANE's frames: 30 of flight (a turn), the door to the first
    neighbour of the home node, the lane to its arrival, 40 after - the
    count off a host run of the same (the phase of each lane frame is the
    guest's: L.gen while its generation is under way)."""
    import rrnavbench as NB
    r = G_.Run(gseed, ship, seed)
    out = [{"phase": "L.fly", "w": 0x0008 if k < 10 else 0, "poke": None} for k in range(30)]
    for fr in out:
        w = fr["w"]
        for _ in range(NB.TPF):
            w, _e = r.step(w)
    to = r.g["nodes"][r.node]["nb"][0]
    r.lane(to)
    out.append({"phase": "L.door", "w": 0, "poke": ("lane", to)})
    n = 0
    while True:
        w, arr = 0, False
        for _ in range(NB.TPF):
            w, ev = r.step(w)
            arr = arr or bool(ev.event and ev.event[0] == "lanearrive")
        n += 1
        if arr:
            break
        out.append({"phase": "L.lane", "w": 0, "poke": None})
        assert n < 300
    out.append({"phase": "L.lane", "w": 0, "poke": None})
    out += [{"phase": "L.after", "w": 0, "poke": None} for _ in range(40)]
    return out


NAVPH = [("A", "A  overlay on, turning past MERIDIAN"), ("C", "C  the station at dock scale, turning"),
         ("B.spool", "B  the spool"), ("B.jump.streak", "B  the jump: streaks"),
         ("B.jump.disc", "B  the jump: the disc, dots"), ("B.event", "B  the arrival frame"),
         ("B.drop", "B  the drop-out after it"), ("B.arrived", "B  arrived, turning"),
         ("D.jump", "D  the jump"), ("D.event", "D  the interception frame"),
         ("D.drop", "D  the drop-out"), ("D.fight", "D  the fight's first frames")]
NAVST = [("tick", "FLT"), ("ntick", "NAVt"), ("nframe", "NAVf"), ("frame", "W1.F"), ("draw", "R3D"),
         ("r3.erase", "erase"), ("r3.raster", "bdrop"), ("r3.mesh", "mesh"), ("r3.lines", "lines"),
         ("r3.list", "list"), ("present", "V.P"), ("hud", "hud"), ("sound", "snd"), ("work", "FRAME")]


PROPPH = [(t + "." + w, "%-9s %s" % (t, d)) for t in ("belt", "gate", "beacon", "refinery")
          for w, d in (("event", "the arrival frame"), ("arrive", "arrived, turning"),
                       ("near", "450 hu, turning"), ("through", "flown through"))]
NAVPH = NAVPH + [p_ for p_ in PROPPH if not p_[0].endswith(("gate.near", "through")) or
                 p_[0] == "gate.through"]


def navphase(f_):
    ph = f_["phase"]
    if ph == "B.jump":
        ph += ".streak" if f_.get("streak") else ".disc"
    return ph


def navreport(tags):
    """Per phase, mean / worst tenth of each stage, thousands of cycles,
    against the frame's budget (318k CGA and VGA, 398k Hercules)."""
    for tag in tags:
        F = json.load(open(os.path.join(BENCH, "runs", tag + ".json")))
        F = [f_ for f_ in F[2:] if "work" in f_]
        tg = TGT.get(tag.split("-")[-1][:1], None)
        print("== %s: %d frames%s" % (tag, len(F), "" if tg is None else "; budget %dk" % (tg // 1000)))
        print("  %-38s %4s %s" % ("phase", "n", " ".join("%11s" % n for _, n in NAVST)))
        for ph, nm in NAVPH:
            L = sorted([f_ for f_ in F if navphase(f_) == ph], key=lambda f_: f_["work"])
            if not L:
                continue
            row = []
            for k, _ in NAVST:
                a, b = mw(L, k)
                row.append("%5.1f/%5.1f" % (a / 1000.0, b / 1000.0))
            mk = sum(f_.get("nmark", 0) for f_ in L) / float(len(L))
            print("  %-38s %4d %s  (%.1f markers)" % (nm, len(L), " ".join(row), mk))


SCENES = [("A", "A  overlay on, turning among the markers"),
          ("B.jump.streak", "B  the jump: streaks"),
          ("B.jump.disc", "B  the jump: the growing disc"),
          ("C", "C  arrived close to MERIDIAN, a phase, swinging"),
          ("D", "D  the dock approach, the large station"),
          ("E", "E  a fight in SYSTEM, NAV and SCR loaded"),
          ("F", "F  the field near, MERIDIAN behind"),
          ("G.key", "G  the frame S opens it in"),
          ("G.open", "G  the viewfinder's first two frames"),
          ("G", "G  the viewfinder, a station turning"),
          ("L.gen", "L  the lane: the tunnel, the system made"),
          ("L.tunnel", "L  the lane: the tunnel, made"),
          ("L.event", "L  the arrival frame"),
          ("L.drop", "L  the drop-out at the gate"),
          ("L.arrived", "L  arrived, the sun ahead")]
SCST = NAVST[:-1] + [("sframe", "SCR"), ("work", "FRAME")]


def scenestats(tag):
    """{scene: {stage: [mean, worst tenth], 'max': worst frame, 'n': frames}}
    of a `scenes` run (its first two frames, the set-up's, left out)."""
    F = json.load(open(os.path.join(BENCH, "runs", tag + ".json")))
    F = [f_ for f_ in F[2:] if "work" in f_]
    out = {}
    for ph, _ in SCENES:
        L = sorted([f_ for f_ in F if navphase(f_) == ph], key=lambda f_: f_["work"])
        if L:
            out[ph] = {k: [round(v) for v in mw(L, k)] for k, _ in SCST}
            out[ph]["max"] = L[-1]["work"]
            out[ph]["n"] = len(L)
    return out


def scenereport(tags, store=None):
    """`scenes` runs (TAG-h, TAG-c, TAG-v): per scene the stages, mean /
    worst tenth, k cycles; then ONE table, scene x adapter, the whole
    frame's mean / worst tenth / worst frame and the frames a second the
    mean allows, against the budget (OVER at the worst tenth). --store FILE
    writes the figures (a new base: name it by commit; nothing is
    overwritten unless named)."""
    cur = {t.split("-")[-1][:1]: scenestats(t) for t in tags}
    for t in tags:
        mch = t.split("-")[-1][:1]
        print("== %s (budget %dk)" % (t, TGT[mch] // 1000))
        print("  %-44s %4s %s" % ("scene", "n", " ".join("%11s" % n for _, n in SCST)))
        for ph, nm in SCENES:
            r = cur[mch].get(ph)
            if r:
                print("  %-44s %4d %s" % (nm, r["n"], " ".join(
                    "%5.1f/%5.1f" % (r[k][0] / 1000.0, r[k][1] / 1000.0) for k, _ in SCST)))
    ms = sorted(cur, key="hcv".index)
    print("\nscene x adapter: mean / worst 10%% / worst frame (k cycles), frames a second; "
          "OVER = the worst tenth past the budget (%s)" % ", ".join(
              "%s %dk" % (m_, TGT[m_] // 1000) for m_ in ms))
    print("  %-44s %s" % ("", "  ".join("%-30s" % {"h": "Hercules", "c": "CGA", "v": "VGA"}[m_]
                                        for m_ in ms)))
    over = 0
    for ph, nm in SCENES:
        cells = []
        for m_ in ms:
            r = cur[m_].get(ph)
            if not r:
                cells.append("%-30s" % "-")
                continue
            a, b = r["work"]
            fl = b > TGT[m_]
            over += fl
            cells.append("%-30s" % ("%5.0f/%5.0f/%5.0f %4.1f/s%s" % (
                a / 1000.0, b / 1000.0, r["max"] / 1000.0, 4772727.0 / a, " OVER" if fl else "")))
        print("  %-44s %s" % (nm, "  ".join(cells)))
    print("%d cells over the budget at the worst tenth" % over)
    if store:
        json.dump({"what": os.path.basename(store), "scenes": cur}, open(store, "w"),
                  indent=1, sort_keys=True)
        print("stored", store)


NAVBASEF = os.environ.get("RRNAVBASEF", os.path.join(HERE, "rrbench.navbase.json"))  # (a base named by commit: set it)


def navstats(tag):
    """{phase: {stage: [mean, worst tenth]}} of a `nav` run's frames."""
    F = json.load(open(os.path.join(BENCH, "runs", tag + ".json")))
    F = [f_ for f_ in F[2:] if "work" in f_]
    out = {}
    for ph, _ in NAVPH:
        L = sorted([f_ for f_ in F if navphase(f_) == ph], key=lambda f_: f_["work"])
        if L:
            out[ph] = {k: [round(v) for v in mw(L, k)] for k, _ in NAVST}
            out[ph]["n"] = len(L)
    return out


def navbase(tags, store=None):
    """`nav` runs (TAG-h, TAG-c, TAG-v, the machine's letter last) against
    the STORED navigation baseline, tools/rrbench.navbase.json - the whole
    frame's mean and worst tenth a phase, and the budget; --store WHAT
    rewrites it from these runs."""
    cur = {t.split("-")[-1][:1]: navstats(t) for t in tags}
    if store:
        json.dump({"what": store, "phases": cur}, open(NAVBASEF, "w"), indent=1, sort_keys=True)
        print("stored", NAVBASEF)
        return 0
    B = json.load(open(NAVBASEF))
    print("against the stored navigation baseline (%s): the whole frame, mean / worst tenth, k cycles"
          % B["what"])
    over = 0
    for mch in sorted(cur):
        tg = TGT[mch] / 1000.0
        print("  %s (budget %.0fk)" % (mch, tg))
        for ph, nm in NAVPH:
            if ph not in cur[mch]:
                continue
            a = cur[mch][ph]["work"]
            b = B["phases"].get(mch, {}).get(ph, {}).get("work")
            fl = "OVER" if a[1] / 1000.0 > tg else "ok"
            over += fl == "OVER"
            print("    %-38s %6.1f / %6.1f%s  %s" % (nm, a[0] / 1000.0, a[1] / 1000.0,
                  "" if b is None else "  (base %6.1f / %6.1f: %+5.1f / %+5.1f)" % (
                      b[0] / 1000.0, b[1] / 1000.0, (a[0] - b[0]) / 1000.0, (a[1] - b[1]) / 1000.0), fl))
    print("%d phases over the budget at the worst tenth" % over)
    return 0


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


def diff(ta, tb, areas="0,6,7", ms="h,c,v"):
    """Per stage, tree B less tree A, frame by frame (the same deterministic
    fight, so frame i is frame i): the mean in CYCLES a frame - the options'
    OFF cost when A is the stored baseline (REGULUS-SPEC 5.4)."""
    keys = [k for _, k in ROWS] + ["work"]
    names = [n.strip() for n, _ in ROWS] + ["A FRAME"]
    bad = 0
    for m in ms.split(","):
        for a in areas.split(","):
            A = json.load(open(os.path.join(BENCH, "runs", "%s-%s-a%s.json" % (ta, m, a))))
            B = json.load(open(os.path.join(BENCH, "runs", "%s-%s-a%s.json" % (tb, m, a))))
            P = [(x, y) for x, y in list(zip(A, B))[2:] if "work" in x and "work" in y]
            same = sum(1 for x, y in P if x.get("sc") == y.get("sc") and x.get("dl") == y.get("dl"))
            n = len(P)
            d = {k: sum(y.get(k, 0) - x.get(k, 0) for x, y in P) / n for k in keys}
            oth = d["work"] - sum(d[k] for nm, k in ROWS if not nm.startswith("  "))
            print("== %s - %s, %s area %s: %d frames, %d with the same packet and list"
                  % (tb, ta, m, a, n, same))
            print("   " + "  ".join("%s %+.0f" % (nm, d[k]) for nm, k in zip(names, keys) if abs(d[k]) >= 0.5)
                  + ("  spine,keys %+.0f" % oth if abs(oth) >= 0.5 else ""))
            if abs(d["work"]) >= 0.5:
                bad += 1
    print("%s: %d of the runs differ at the mean" % ("DIFFERS" if bad else "EQUAL", bad))
    return bad


def tdiff(fa, fb, least=1):
    """Two traces (TRACE=frame), B less A by routine: the source lines whose
    cycles or times moved."""
    def ld(fs):                         # (a comma list: summed)
        T = {}
        for f in fs.split(","):
            for k, v in json.load(open(f)).items():
                e = T.setdefault(k, [0, 0])
                e[0] += v[0]
                e[1] += v[1]
        return T
    A, B = ld(fa), ld(fb)
    R = {}
    for k in set(A) | set(B):
        a, b_ = A.get(k, [0, 0]), B.get(k, [0, 0])
        if a != b_:
            mod, lab, txt = k.split("|", 2)
            R.setdefault((mod, lab), []).append((b_[0] - a[0], a, b_, txt))
    tot = jit = 0
    for (mod, lab), L in sorted(R.items(), key=lambda kv: -abs(sum(x[0] for x in kv[1] if x[1][1] != x[2][1]))):
        N = [x for x in L if x[1][1] != x[2][1]]        # run another number of times
        d = sum(x[0] for x in N)
        tot += d
        jit += sum(x[0] for x in L) - d
        if abs(d) < least:
            continue
        print("%+7d  %s %s" % (d, mod, lab))
        for dd, a, b_, txt in sorted(N, key=lambda x: -abs(x[0])):
            print("      %+6d  %5d x%-4d -> %5d x%-4d  %s" % (dd, a[0], a[1], b_[0], b_[1], txt))
    print("%+7d  in lines run another number of times; %+d in lines run the same number (the fetch queue's state)"
          % (tot, jit))
    print("%+7d  in all (%d -> %d)" % (tot + jit, sum(v[0] for v in A.values()), sum(v[0] for v in B.values())))


TRF = os.environ.get("RRTRF", "20,21,22,23")    # the frames an off-cost check steps


def offcost(base, new, ms="h,c,v", area="6", bopt="", least=20):
    """THE OPTIONS' OFF-COST (REGULUS-SPEC 5.4): the bad scene's frames 20-23
    with every option off, instruction by instruction, on snapshot `new`
    against snapshot `base`; then every ROUTINE in which a frame ran a
    source line only one of the two trees HAS (by its text, off the
    listings), with the lines that ran another number of times and their
    cycles a frame. An option that is off must add none: a line of plumbing
    shows here with its price. (A routine both trees have whole is the
    scene's - the dust, the sound's phase and the HUD's instrument differ
    from boot to boot - and is summed apart.)
    Exit status 1 when a routine of this tree's nets `least` cycles a frame
    or more in lines the base never ran."""
    rd = os.path.join(BENCH, "runs")
    os.makedirs(rd, exist_ok=True)
    pr = []
    for t, o in ((base, bopt), (new, os.environ.get("RROPT_NEW", ""))):
        for mk in ms.split(","):
            tag = "oc-%s-%s" % (t, mk)
            if all(os.path.exists("%s/%s.trace%s.json" % (rd, tag, f)) for f in TRF.split(",")):
                continue
            env = dict(os.environ, RRROOT=os.path.join(BENCH, t), BENCHOUT=rd, TRACE=TRF, RROPT=o)
            log = open(os.path.join(rd, tag + ".log"), "w")
            pr.append((subprocess.Popen([sys.executable, os.path.abspath(__file__), "run", MACH[mk], tag, area,
                                         str(int(TRF.split(",")[-1]) + 2)], stdout=log, stderr=subprocess.STDOUT,
                                        env=env), tag))
    for q, tag in pr:
        if q.wait():
            raise SystemExit("%s failed: see %s/%s.log" % (tag, rd, tag))
    nfr, over = len(TRF.split(",")), 0
    for mk in ms.split(","):
        def ld(t):
            T = {}
            for f in TRF.split(","):
                for k, v in json.load(open("%s/oc-%s-%s.trace%s.json" % (rd, t, mk, f))).items():
                    e = T.setdefault(k, [0, 0])
                    e[0] += v[0]
                    e[1] += v[1]
            return T
        def src(t):                     # every line of the tree's listings
            S_ = set()
            b_ = os.path.join(BENCH, t, "build")
            r3 = os.path.basename(R3LST[MACH[mk]])
            if mk == "h" and os.path.exists(os.path.join(b_, "rr3dk.lst")):
                r3 = "rr3dk.lst"        # (a lone Hercules runs R3DH since 8.4)
            vl = "rrvp.lst" if mk == "v" else "rrvid.lst"
            if mk == "c" and os.path.exists(os.path.join(b_, "rrvidc.lst")):
                vl = "rrvidc.lst"       # (VIDC on the CGA since 13's split)
            for nm, lst in (("spine", "regulus.lst"), ("VID", vl),
                            ("FLT", "rrflt.lst"), ("R3D", r3),
                            ("SND", "rrsnd.lst"), ("SHL", "rrshl.lst")):
                if os.path.exists(os.path.join(b_, lst)):
                    S_ |= set("%s|%s|%s" % (nm, lab, txt) for lab, txt in lstmap(os.path.join(b_, lst)).values())
            return S_
        A, B = ld(base), ld(new)
        SA, SB = src(base), src(new)
        R, scene, touched, only = {}, 0, set(), {}
        for k in set(A) | set(B):
            a, b_ = A.get(k, [0, 0]), B.get(k, [0, 0])
            mod, lab, txt = k.split("|", 2)
            if mod == "other":
                continue
            if not (k in SA and k in SB):
                touched.add((mod, lab))
        for k in set(A) | set(B):
            a, b_ = A.get(k, [0, 0]), B.get(k, [0, 0])
            mod, lab, txt = k.split("|", 2)
            if mod == "other":
                continue
            if (mod, lab) in touched and a[1] != b_[1]:
                R.setdefault((mod, lab), []).append((b_[0] - a[0], a[1], b_[1], txt))
            else:                       # a routine both trees have whole: the
                scene += b_[0] - a[0]   # scene's (or the fetch queue's state)
                if not (a[1] and b_[1]):
                    only[(mod, lab)] = only.get((mod, lab), 0) + b_[0] - a[0]
        print("== %s, area %s: %s less %s, the routines with a line only one of them HAS, as run (cycles a frame, %d frames)"
              % (MACH[mk], area, new, base, nfr))
        tot = 0
        for (mod, lab), L in sorted(R.items(), key=lambda kv: -abs(sum(x[0] for x in kv[1]))):
            d = sum(x[0] for x in L) / nfr
            tot += d
            if abs(d) < 1:
                continue
            flag = d >= least and mod != "other"
            over += flag
            print("%+8.0f  %s %s%s" % (d, mod, lab, "   <-- OFF-COST" if flag else ""))
            for dd, na, nb, txt in sorted(L, key=lambda x: -abs(x[0]))[:12]:
                print("      %+7.0f  x%-4d -> x%-4d %s" % (dd / nfr, na, nb, txt))
        O = sorted(((d / nfr, k) for k, d in only.items() if abs(d / nfr) >= least), key=lambda x: -abs(x[0]))
        if O:                           # (code moved to or from a cold path shows
            print("          also, lines both HAVE that only one RAN - the scene's as a rule (a "    # here)
                  "re-orthonormalisation, an effect), but a helper now called every frame too:")
            print("          " + ", ".join("%s %s %+.0f" % (k[0], k[1], d) for d, k in O[:10]))
        print("%+8.0f  in all, in those routines; %+.0f in the routines both have whole (the scene's)" % (tot, scene / nfr))
    print("OFF-COST: %s" % ("%d routine(s) cost %d+ cycles a frame more than the base's" % (over, least)
                            if over else "no routine adds %d cycles a frame with the options off" % least))
    return over


BASEF = os.environ.get("RRBASEF", os.path.join(HERE, "rrbench.base.json"))  # (a base named by commit: set it)


def base(tag, store=False, areas="0,6,7", ms="h,c,v"):
    """The bad scene's per-stage means of run TAG (options off) against the
    STORED baseline, tools/rrbench.base.json; --store rewrites it. The bench
    is not cycle-exact from boot to boot: NOISE is what two runs of one
    build differed by when the baseline was stored."""
    keys = [k for _, k in ROWS] + ["work"]
    cur = {}
    for m in ms.split(","):
        for a in areas.split(","):
            F = json.load(open(os.path.join(BENCH, "runs", "%s-%s-a%s.json" % (tag, m, a))))
            F = [f for f in F[2:] if "work" in f]
            cur["%s-a%s" % (m, a)] = {k: round(sum(f.get(k, 0) for f in F) / len(F)) for k in keys}
    if store:
        old = json.load(open(BASEF)) if os.path.exists(BASEF) else {}
        json.dump({"noise": old.get("noise", {"h": 300, "c": 300, "v": 3000}), "what": store, "stages": cur},
                  open(BASEF, "w"), indent=1, sort_keys=True)
        print("stored", BASEF)
        return 0
    B = json.load(open(BASEF))
    names = dict((k, n.strip()) for n, k in ROWS)
    names["work"] = "A FRAME"
    bad = 0
    print("%s against the stored baseline (%s); cycles a frame at the mean" % (tag, B["what"]))
    for r in sorted(cur):
        st, nz = B["stages"][r], B["noise"][r[0]]
        d = cur[r]["work"] - st["work"]
        over = d > nz
        bad += over
        print("  %-5s A FRAME %7d -> %7d  %+6d (noise %d)%s   %s" % (
            r, st["work"], cur[r]["work"], d, nz, "  OVER" if over else "",
            "  ".join("%s %+d" % (names[k], cur[r][k] - st[k]) for k in keys[:-1]
                      if k in ("tick", "frame", "present", "shl", "hud", "sound") and abs(cur[r][k] - st[k]) >= 100)))
    print("%s" % ("OVER the baseline in %d runs: `offcost` says where" % bad if bad else "within the noise of the baseline"))
    return bad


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
    elif cmd == "diff":
        ar, ms = opt("-a", "0,6,7"), opt("-m", "h,c,v")
        sys.exit(1 if diff(a[0], a[1], ar, ms) else 0)
    elif cmd == "snapref":
        snapref(a[0], a[1])
    elif cmd == "offcost":
        ms, ar, bo, le = opt("-m", "h,c,v"), opt("-a", "6"), opt("-b", ""), int(opt("-l", "20"))
        sys.exit(1 if offcost(a[0], a[1], ms, ar, bo, le) else 0)
    elif cmd == "base":
        st = opt("--store", None)
        sys.exit(1 if base(a[0], st) else 0)
    elif cmd == "tdiff":
        tdiff(a[0], a[1], int(a[2]) if len(a) > 2 else 1)
    elif cmd == "report":
        report(a)
    elif cmd == "nav":
        navrun(a[0], a[1], int(a[2]) if len(a) > 2 else None)
    elif cmd == "navreport":
        navreport(a)
    elif cmd == "scenes":
        navrun(a[0], a[1], int(a[2]) if len(a) > 2 else None, script="scenes")
    elif cmd == "lane":
        navrun(a[0], a[1], int(a[2]) if len(a) > 2 else None, script="lane")
    elif cmd == "scenereport":
        scenereport(a, opt("--store", None))
    elif cmd == "navbase":
        st = opt("--store", None)
        navbase(a, st)
    elif cmd == "summary":
        ar, ms = opt("-a", "0,5,6,7,8"), opt("-m", "h,c,v")
        summary(a, ar, ms)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
