#!/usr/bin/env python3
"""regulusflight - Regulus Run on the emulated 5150, Hercules and CGA: the
door, the shell's screens, a fight whose simulation equals the reference
tick for tick, the way out, and the memory back (docs/REGULUS-SPEC.md 6, 9,
12, 15).

For each adapter (os8088_5150_herc_gla, os8088_5150_cga_gla):

  1. boot (quick), open B:/REGULUS.O88 through os88ui, note the heap claims
     and the screen, press Enter in the window: the door takes the bracket,
     and the debug block (tools/rrprobe.py) says TITLE, the adapter's FSX
     mode (FSXM_HERC / FSXM_CGA320) and the guest tick counter moving;
  2. Down, Enter, Enter: QUICK SKIRMISH's SETUP, then FLIGHT - every wait on RRDB_MODE and the
     guest's own RRDB_TICKS, never the host's clock;
  3. the HOST takes the simulation (RRMB_HOST 1), sets a scenario in STATE
     (RRST_SCEN: fighter v gunship, seed 7, RRSNF_SET | RRSNF_NEW), and steps
     it with RRMB_STEP through a fixed script of input words (turns on every
     axis, thrust both ways, both mounts, flares; the enemy's missiles, a
     decoy and a hit, REGULUS-SPEC 12.7) for 300 ticks. After EVERY step the
     guest's simulation block (STATE[0:FSIM_SIZE]) is compared byte for byte
     with tools/rrsim.py's `pack()` of the same ticks, and at the end FLT's
     own checkpoint (RRST_CKTICK, RRST_CKCRC, RRST_CKN) must say tick 256 and
     rrsim's `checksum()` of the block at tick 256 (REGULUS-SPEC 12.2-12.3);
  3b. RR_SIMVER 8, REGULUS-SPEC 17.7 (Wave N2): a SYSTEM flight. The host
     sets the scenario (fighter, seed 5, area PLANET, RRSNF_SET | RRSNF_NEW
     | RRSNF_SYS), asks for mode SYSTEM (NAV from the cache) and steps the
     setup: the guest's blocks equal rrsim.new_system's. NO-ENEMY FLIGHT:
     the station pulled to 350 m in both, a script that flies into it (the
     BUMP: pushed out, the ship stopped - asserted to happen), turns and
     fires at nothing, the blocks compared after every step and FRAME's
     packet against rrsim.frame_objects (object 0 a held place, object 1
     the station, RRSIF_NOTGT). THE RETURN DOOR: slot M4 unloaded and STN
     evicted (NAV is resident since RR_ABI 49: the cache's one KEEP module
     is STN), the HOLD asked for - RRE_AGAIN, the bracket left and entered
     again with RRDF_RESUME - and SYSTEM asked for again; the flight CONTINUED:
     the guest's blocks
     equal the reference advanced by the ticks the clock ran meanwhile (no
     keys: input 0), never a fresh setup. A SPAWNED FIGHT: a spawn record
     poked into the NAV block (a gunship 10 km out), the fight stepped and
     compared, and the packet's enemy and the arbiter's choice checked;
  4. Esc, Esc, Esc: FLIGHT -> SETUP -> TITLE -> out of the bracket. The
     block says out (RRDF_BRACKET clear, RRDB_FSXM = RRG_NOMODE, every slot
     empty), the kernel's [fsx_task] is FFh again, and the rendered screen is
     the one captured before the door, pixel for pixel - the desktop is back;
  5. close the window: every heap claim the launch made is gone, and the
     claim table is the one captured before the launch.

  3c. THE EIGHT CLASSES (RR_SIMVER 23, REGULUS-SPEC 19, Wave H2): for each of
     rrship's classes a fight loaded as a recording's start (RRSNF_LOAD: the
     class's derived block, an enemy spawned at a danger TIER of its own,
     the shields low so hits reach both hulls), stepped through a script
     with the POWER ROUTING changed twice mid-fight (the link's RRSL_ROUTE,
     P's path) and a CARGO mass poked once (rrship.derive with cargo at
     RRST_DSTAT and the link's RRSL_PSTAT) - the blocks equal rrsim after
     every step; then the guest's RING, turned into an .RRC with its
     events (rrsim.ring_to_rrc), replays to the same state, EVT_ROUTE twice
     and EVT_PSTAT once in it. RED ARMS, each a reference with one rule
     taken out (no armour, no routing, no stat block applied, no tier):
     every one must part from the guest, or the leg did not exercise it.
     The MASTIFF's enemy carries a PIERCE (19.2.1, 0 on every weapon
     today) so FLT's armour step less it is compared too (a fifth red arm).
     The SYSTEM leg's spawned gunship comes at tier 3 (FLT's fl_tier).
     THE NEW HULLS (RR_SIMVER 26, REGULUS-SPEC 19.9): the PILGRIM fights a
     CUTTER, the ATLAS a FRIGATE and the MAGPIE a PICKET, each named by the
     record. RR_SIMVER 42 (REGULUS-SPEC 19.9.4): a pending spawn record
     whose ship byte is the CLASS NAV's ladder picked - a jalopy, a warden,
     and three in a faction's LIVERY (SPAWN_LIV: a pirate fighter, a KLANG
     talon, a MERIDIAN GUILD lantern) - is taken by FLT's own tick (fl_tspawn) to
     the class and the block's elivery; red arms: the reference reading the
     ship byte as a slot (ENEMY_UP's days), and without the livery.
  3d. THE ARMS (RR_SIMVER 27, REGULUS-SPEC 12.7.9, wave A1): FITTED players
     (rrsim.player_fit) - a CORSAIR with LONGSHANKS, a MASTIFF with
     SERPENTINE, an ATLAS with ROOK on its heavy alt - loaded as starts with
     the enemy's AI frozen, stepped through a firing script, the blocks equal
     rrsim after every step; the enemy's hull reached, ROOK's missile hits.
     Red arms: the reference without the hit's SPLIT (SERPENTINE, ROOK) and
     with the class's stock mount in place of the fitted one. A2 (RR_SIMVER
     28): THRESHER, FOWLER's BURST, the ATLAS's WARDEN and SCEPTRE's ARC,
     STARLING's lock and turn, each with the FX rule out as a red arm.
     RR_SIMVER 76 (REGULUS-SPEC 12.7.2.1): THE MISSILE COOLDOWN - the legs
     that launch missiles are flown by FLT with MSL_COOL; red arm: the
     reference without it (MSL_COOL 0, 75's rule) parts from them.

Out of scope while it is moving (the trailing-agent brief): the 16-colour
path (VGA/EGA), the debug overlay (DBG, slot X1), and the recorder's
ring-full segment switch.
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88build                                            # noqa: E402
import os88sym                                              # noqa: E402
import os88ui                                               # noqa: E402
import rrnav                                               # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim                                                # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
SYSIMG, GAMEIMG = "build/os8088-360.img", "build/regulus360.img"
ADAPTERS = (("herc", "os8088_5150_herc_gla", "FSXM_HERC"),
            ("cga", "os8088_5150_cga_gla", "FSXM_CGA320"))
FSXM = {n: int(v) for n, v in re.findall(      # SPEC.md 53.4, read not copied
    r"^(FSXM_\w+)\s+equ\s+(\d+)", open(os.path.join(ROOT, "apps",
                                                    "os88api.inc")).read(),
    re.M)}
SCEN = ("CORSAIR", "gunship", 7)   # (RR_SIMVER 23: the player a CLASS -
                                    # CORSAIR is today's fighter but armour)
I = rrsim
# (input word, ticks): every axis both ways, thrust, both mounts, flares,
# idle. RR_SIMVER 7: in these 300 ticks the gunship locks and launches both
# its missiles, a flare decoys one (the draw), it fizzles on the flare, the
# other hits; the alt key without a lock and the flare key with none left
# are refused (EV2_NOLOCK, EV2_DRY) - `rrsim.py` says so, tick by tick
SCRIPT = ((I.IN_FIRE2, 24), (I.IN_THR_UP | I.IN_FLARE, 25),
          (I.IN_YAW_R | I.IN_PITCH_UP, 37),
          (I.IN_FIRE1, 24), (I.IN_ROLL_L | I.IN_THR_DN, 30),
          (I.IN_YAW_L | I.IN_PITCH_DN | I.IN_FIRE2, 45),
          (I.IN_ROLL_R | I.IN_FIRE1 | I.IN_FIRE2 | I.IN_FLARE, 51), (0, 64))
NTICKS = sum(n for _, n in SCRIPT)
FAILS = []
# the SYSTEM flight (RR_SIMVER 8): (player, seed, area); the station pulled
# to LZ hu; a script that bumps it, turns and fires at nothing; the spawn
# record (a gunship, its profile, where rrnav.intercept_spawn puts draw
# 5Ah); a script for the fight that follows
SYSF = ("CORSAIR", 5, 1)
LZ = 700
SYS1 = ((I.IN_THR_UP, 60), (I.IN_THR_DN | I.IN_YAW_R | I.IN_PITCH_UP, 30),
        (I.IN_THR_UP | I.IN_FIRE1 | I.IN_FLARE, 40),
        (I.IN_ROLL_L | I.IN_YAW_L, 45))
STIER = 3                       # (RR_SIMVER 23: the spawn at a danger tier)
SPAWN = struct.pack(I.SPAWN_FMT, 1, 1, I.ENEMY_SHIPS["gunship"]["profile"],
                    STIER << I.SPAWN_TSH, *rrnav.intercept_spawn(0x5A),
                    rrnav.pilot_for(0, STIER))
SYS2 = ((I.IN_FIRE1 | I.IN_YAW_R, 40), (I.IN_THR_DN | I.IN_FIRE2, 40),
        (I.IN_PITCH_DN, 50), (0, 60))
NVB = I.nvb()
# the arbiter's pose (found by search, rrsim.frame_objects decides): W, and
# the station (hu, the player's frame)
ARB_W = (15640, -2743, 4048, 1762, 15799, 3971, -4552, -3348, 15378)
ARB_L = (30, -23, 800)


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusflight: FAIL %s" % msg, flush=True)
    return cond


def claims(m):
    """[(seg, paras, owner)] off mem_tab, on a paused, compactor-idle guest."""
    E = os88sym.equates()
    raw = m.read(os88sym.linear("mem_tab"), E["MEM_MAX"] * E["MC_SIZE"])
    out = []
    for i in range(E["MEM_MAX"]):
        seg, para, own = struct.unpack_from("<HHH", raw, i * E["MC_SIZE"])
        if seg:
            out.append((seg, para, own))
    return out


def state_block(m, p):
    """(debug block, STATE[0:2048]) in one paused, compactor-idle snapshot:
    the blocks, the scenario and the checkpoint (RRST_SCEN 1024 since
    RR_ABI 53)."""
    def rd(mm):
        d = p.block()
        seg = d["segs"]["STATE"]
        return d, bytes(mm.read(seg << 4, 2048)) if seg else b""
    return M.heap_read(m, rd, "the Regulus STATE segment")


def mailbox(p, cmd, arg0=0, arg1=0, guest=30.0):
    return p.command(cmd, arg0, arg1, guest=guest)


def key(p, name, mode, what):
    """A key to the bracket's own loop, then the mode it should lead to."""
    M.key_taken(p.m, name, ui=False, what="Regulus to take %s" % name)
    return p.wait(lambda d: d["mode"] == mode and d["bracket"],
                  what, guest=20.0)


def blocks(st):
    """The two blocks of a STATE dump: the sim's and the NAV block's."""
    return st[:rrsim.STATE_SIZE] + st[K["RRST_NAV"]:K["RRST_NAV"] + NVB["SIZE"]]


def want(ref):
    return rrsim.pack(ref) + bytes(ref.nav)


def fight(m, p, tag):
    """Step the guest and the reference together; compare after each step."""
    pl, en, seed = SCEN
    r0, r1 = mailbox(p, K["RRMB_HOST"], 1)
    check(r0 == 0, "%s: RRMB_HOST answered %04X" % (tag, r0))
    check(p.block()["flags"] & K["RRDF_HOST"], "%s: RRDF_HOST is not set "
          "after RRMB_HOST 1" % tag)
    d, st0 = state_block(m, p)
    ckn0 = struct.unpack_from("<H", st0, K["RRST_CKN"])[0]
    scen = bytes([I.player_class(pl), I.SHIP_NAMES.index(en)]) + \
        struct.pack("<H", seed) + bytes([K["RRSNF_SET"] | K["RRSNF_NEW"]])
    _poke(m, d["segs"]["STATE"], K["RRST_SCEN"], scen)
    mailbox(p, K["RRMB_STEP"], 0, 1)         # this tick sets the fight up
    ref = rrsim.new_state(pl, en, seed)
    _, st = state_block(m, p)
    ok = check(blocks(st) == want(ref), "%s: after the RRSNF_NEW tick the "
               "guest blocks are not rrsim.new_state%r (first difference at "
               "%s)" % (tag, SCEN, _diff(blocks(st), want(ref))))
    at256 = None
    done = 0
    for inp, cnt in SCRIPT:
        if not ok:
            break
        mailbox(p, K["RRMB_STEP"], inp, cnt, guest=60.0)
        for _ in range(cnt):
            rrsim.tick(ref, inp)
            done += 1
            if ref.tick == 256:
                at256 = rrsim.checksum(ref)
        _, st = state_block(m, p)
        ok = check(blocks(st) == want(ref),
                   "%s: after %d ticks (input %04X x %d) the guest blocks "
                   "differ from rrsim's at offset %s: guest CRC %04X, "
                   "rrsim %04X" % (tag, done, inp, cnt,
                                   _diff(blocks(st), want(ref)),
                                   rrsim.crc16(blocks(st)),
                                   rrsim.checksum(ref)))
    if not ok:
        return
    check(ref.result == 0, "%s: the scripted fight ENDED in rrsim (result "
          "%d): FLT would restart it and the script compares nothing past "
          "that - change the script" % (tag, ref.result))
    ckt, ckc, ckn = struct.unpack_from("<HHH", st, K["RRST_CKTICK"])
    check(at256 is not None and ckt == 256 and ckc == at256
          and ckn == ckn0 + 1,
          "%s: FLT's checkpoint: tick %d CRC %04X count %d; rrsim at tick "
          "256: %s, count %d" % (tag, ckt, ckc, ckn,
                                 "%04X" % at256 if at256 is not None
                                 else "never reached", ckn0 + 1))
    print("regulusflight: %s: %d ticks stepped, block equal after every "
          "step, checkpoint at 256 = %04X" % (tag, done, ckc), flush=True)
    mailbox(p, K["RRMB_HOST"], 0)


def scene(m, p):
    """SCENE (the packet and the instrument block) as a WHOLE frame left it:
    the guest stopped by a breakpoint at the frame loop's end (every FRAME
    stage run, the mailbox not yet) - a read anywhere else can land between
    FLT's FRAME and NAV's (Wave N4: NAV's FRAME writes into FLT's packet),
    or inside one, half written. The host holds the clock: the state does
    not move between frames."""
    if not hasattr(scene, "fend"):
        L = open(os88build.at("build/regulus.lst")).read().split("\n")
        k = next(n for n, ln in enumerate(L)
                 if "call rr_mailbox" in ln and "between frames" in ln)
        while not re.match(r"\s*\d+ ([0-9A-F]{8}) 30C0", L[k]):
            k -= 1
        scene.fend = int(re.match(r"\s*\d+ ([0-9A-F]{8})", L[k]).group(1), 16)
    m.breakpoints([{"type": "execseg", "seg": p.block()["spine"],
                    "off": scene.fend}])
    try:
        for _ in range(2):          # (the first stop may close a frame begun
            if m.stopped():         # before the state was poked)
                m.run()
            M.until(m, lambda mm: mm.stopped(), "the frame loop's end",
                    guest=20.0)
        sc = bytes(m.read(p.block()["segs"]["SCENE"] << 4, 1024))
    finally:
        m.breakpoints([])
        m.run()
    return sc


def shot(m, tag, name):
    """$RFSHOTS set: the glass now, for a person to look at (no assertion)."""
    d = os.environ.get("RFSHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


def frame_check(m, p, ref, fs, area, tag, what):
    """FRAME's object list against rrsim.frame_objects."""
    sc = scene(m, p)
    exp = rrsim.frame_objects(ref, area, fs)
    # NAV's FRAME follows FLT's in SYSTEM (Wave N4, REGULUS-SPEC 17.9): the
    # area's backdrop into a packet FLT left without one, and the local
    # object close up made LARGE (rrnav.nav_packet, big_level)
    g = rrnav.guest_geom(1 if tag == "herc" else 2)
    nav = rrnav.nav_packet(ref, rrnav.REGULUS, g, "system")
    big = rrnav.big_level(ref, g)
    nobj = sc[K["RRSC_NOBJ"]]
    ok = check(nobj == len(exp["objs"]), "%s: %s: %d objects in the packet, "
               "rrsim.frame_objects %d (the arbiter %d; the guest's models "
               "%s, backdrop %d)" % (tag, what, nobj, len(exp["objs"]), fs.arb,
                                     [sc[K["RRSC_OBJ"] + i * K["RRSO_SIZE"]]
                                      for i in range(min(nobj, 2))],
                                     sc[K["RRSC_BD"] + K["RRSB_KIND"]]))
    for i, o in enumerate(exp["objs"][:nobj]):
        q = K["RRSC_OBJ"] + i * K["RRSO_SIZE"]
        got = {"model": sc[q + K["RRSO_MODEL"]],
               "level": sc[q + K["RRSO_LEVEL"]],
               "centre": list(struct.unpack_from("<3h", sc, q + K["RRSO_CENTRE"])),
               "basis": [list(struct.unpack_from("<3h", sc, q + K["RRSO_BASIS"] + 6 * r))
                         for r in range(3)],
               "range": struct.unpack_from("<H", sc, q + K["RRSO_RANGE"])[0]}
        if o["model"] == 0xFF:          # the held place: its model and z
            ok = check(got["model"] == 0xFF and got["centre"][2] == 0,
                       "%s: %s: object %d is not the held place (%r)"
                       % (tag, what, i, got)) and ok
            continue
        if i == 1 and big:
            o = dict(o, level=o["level"] | big)
        if o.get("persp"):              # RRSOL_PERSP, the ring (RR_ABI 35)
            o = dict(o, level=o["level"] | K["RRSOL_PERSP"])
        ok = check(all(got[k] == o[k] for k in ("model", "level", "centre",
                                                "basis", "range")),
                   "%s: %s: object %d is %r, rrsim %r" % (tag, what, i, got,
                                                          o)) and ok
    bk = sc[K["RRSC_BD"] + K["RRSB_KIND"]]
    wk = {None: 0, "sun": 1, "planet": 2, "nebula": 3}[
        exp["backdrop"] and exp["backdrop"]["kind"]]
    if not wk and nav["bd"]:
        wk = nav["bd"][0][0]
    ok = check(bk == wk, "%s: %s: backdrop kind %d, rrsim %d"
               % (tag, what, bk, wk)) and ok
    notgt = bool(sc[K["RRSI"] + K["RRSI_FLAGS"]] & K["RRSIF_NOTGT"])
    ok = check(notgt == (not ref.flags & rrsim.SF_ENEMY),
               "%s: %s: RRSIF_NOTGT %d with the enemy %s" % (
                   tag, what, notgt,
                   "present" if ref.flags & rrsim.SF_ENEMY else "absent")) and ok
    return ok, nobj, fs.arb


def steps(m, p, ref, script, tag, what, events=None, fs=None, area=None):
    """Step a script in guest and reference; compare after each step. A
    SYSTEM flight's tick is NAV's and then FLT's (rrnav.spine_step: NAV
    ticks first in the row and may hand FLT another word, Wave N4).

    THE ARBITER'S MEMORY (fs): the guest renders at least one whole FRAME
    after every RRMB_STEP before its loop reaches the mailbox again
    (regulus.asm's frame loop: FRAME, then rr_mailbox), and FLT's arbiter
    keeps its choice FRAME TO FRAME (SC_arb). So the host's FrameState is
    advanced once after every step too, or the reference skips the frames
    in between and its hysteresis starts from another choice than the
    guest's (more frames at one state change nothing: the rule is
    idempotent on a fixed state)."""
    for inp, cnt in script:
        mailbox(p, K["RRMB_STEP"], inp, cnt, guest=60.0)
        log = []
        rrnav.spine_step(ref, rrnav.REGULUS, inp, cnt, log)
        if fs is not None:
            rrsim.frame_objects(ref, area, fs)
        if events is not None:
            events.extend(fev for _, fev in log)
        _, st = state_block(m, p)
        if not check(blocks(st) == want(ref),
                     "%s: %s: after input %04X x %d (tick %d) the guest "
                     "blocks differ from rrsim's at offset %s"
                     % (tag, what, inp, cnt, ref.tick,
                        _diff(blocks(st), want(ref)))):
            return False
    return True


def _lbytes(ref, pos):
    return struct.pack("<BhBhBhHH", 0, pos[0], 0, pos[1], 0, pos[2],
                       ref.lbump, I.rlen(*pos))


def loc(m, seg, ref, pos):
    """Put the local object at pos (hu ints) in guest and reference - L, its
    bump radius and its range, one write, so FRAME never sees an L its
    range does not describe."""
    ref.L = [c << 8 for c in pos]
    ref.lrange = I.rlen(*pos)
    _poke(m, seg, I.offs_of("L"), _lbytes(ref, pos))


def system(m, p, tag):
    """RR_SIMVER 8: no-enemy flight, the return door that continues it, a
    spawned fight (the docstring's 3b)."""
    pl, seed, area = SYSF
    mailbox(p, K["RRMB_HOST"], 1)
    d, st0 = state_block(m, p)
    seg = d["segs"]["STATE"]
    scen = bytes([I.player_class(pl), 0]) + struct.pack("<H", seed) + \
        bytes([K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_SYS"], area])
    _poke(m, seg, K["RRST_SCEN"], scen)
    r = p.mode("SYSTEM")
    check(r == 0 and p.block()["mode"] == K["RRMO_SYSTEM"],
          "%s: RRMB_MODE SYSTEM answered %04X" % (tag, r))
    mailbox(p, K["RRMB_STEP"], 0, 1)        # the setup tick: NAV's block
    ref = rrnav.new_flight(rrnav.REGULUS, pl, seed)     # anew, then FLT's
    _, st = state_block(m, p)
    if not check(blocks(st) == want(ref), "%s: the SYSTEM setup: the guest "
                 "blocks are not rrsim.new_system (first difference at %s)"
                 % (tag, _diff(blocks(st), want(ref)))):
        return
    # the station pulled close, in both: the script flies into it
    loc(m, seg, ref, (0, 0, LZ))
    fs = I.FrameState()
    evs = []
    if not steps(m, p, ref, SYS1, tag, "no-enemy flight", evs, fs, area):
        return
    check(any(e & I.EV_BUMP for e in evs), "%s: the script never bumped the "
          "station (lrange %d) - the bump went untested" % (tag, ref.lrange))
    check(not ref.flags & I.SF_ENEMY and ref.lkind, "%s: no enemy and a "
          "station after the no-enemy script (flags %02X, lkind %d)"
          % (tag, ref.flags, ref.lkind))
    ok, nobj, _ = frame_check(m, p, ref, fs, area, tag, "no-enemy flight")
    shot(m, tag, "1-noenemy")
    if ok:
        print("regulusflight: %s: SYSTEM, no enemy: %d ticks equal, the "
              "station bumped, %d objects, no target" % (tag, ref.tick, nobj),
              flush=True)
    # THE RETURN DOOR mid-flight: M4 out of its slot and STN out of the
    # cache (RR_ABI 49: NAV is resident; STN is the one KEEP module)
    # (RR_ABI 70: STN is RESIDENT in M4 only when something read it there -
    # a RUN's entry (rr_ckstn, until RR_ABI 87), or its own load; the composer shared
    # the slot and DISPLACES it, rr_ckld, which a host-set SYSTEM flight on
    # CGA and Hercules has just read. RRMB_EVICT answers 0 when STN was
    # resident and RRE_NOMOD when it was not (REGULUS-SPEC 9): either way the
    # slot holds no STN after it, and that is the miss the door needs)
    doors = p.cache()["doors"]
    held = p.cache()["sres"]["M4"] == K["RRM_STN"]
    mailbox(p, K["RRMB_UNLOAD"], K["RRS_M4"])
    r0, _ = mailbox(p, K["RRMB_EVICT"], K["RRM_STN"])
    check(r0 == (0 if held else K["RRE_NOMOD"]) and p.cache()["sres"]["M4"] != K["RRM_STN"],
          "%s: RRMB_EVICT STN answered %04X with STN %sresident in M4 (want %04X), "
          "M4 then holds %d" % (tag, r0, "" if held else "NOT ",
                                0 if held else K["RRE_NOMOD"], p.cache()["sres"]["M4"]))
    r = p.mode("HOLD")
    check(r == K["RRE_AGAIN"] and p.cache()["doors"] > doors,
          "%s: the HOLD with STN evicted did not go by the return door (RES0 "
          "%04X)" % (tag, r))
    # I closes the hold as the player's does - once STN's screen is ARMED: a
    # key read in the frame that opened it, or before a frame with no key,
    # is dropped (st_frame's st_arm: a screen opened by a key does not take
    # that key's repeats), and RRMB_MODE's answer comes before STN's first
    # frame. (I did close it in this scenario on all three adapters at
    # dcd0031b5 once the evict was asked rightly: what an earlier pass saw as
    # "I did not close the hold" was this race or the door's failure before it)
    f0 = p.block()["frames"]
    p.wait(lambda d: d["frames"] >= f0 + 3, "the hold's first frames", 10.0)
    key(p, "KeyI", K["RRMO_SYSTEM"], "I: the hold closed, back in SYSTEM")
    mailbox(p, K["RRMB_HOST"], 1)
    _, st = state_block(m, p)
    gt = struct.unpack_from("<H", st, I.offs_of("tick"))[0]
    ran = (gt - ref.tick) & 0xFFFF
    rrnav.spine_step(ref, rrnav.REGULUS, 0, ran)  # the clock's ticks, no keys
    if not check(0 < ran < 2000 and blocks(st) == want(ref),
                 "%s: after the return door the flight did not CONTINUE: "
                 "%d ticks ran, the blocks differ from the reference advanced "
                 "by them at %s (a fresh setup would be tick 1)"
                 % (tag, ran, _diff(blocks(st), want(ref)))):
        return
    shot(m, tag, "2-resumed")
    print("regulusflight: %s: the return door: %d ticks ran on the clock "
          "between, the flight continued (tick %d)" % (tag, ran, ref.tick),
          flush=True)
    if not pods(m, p, tag, seg, d["segs"]["SCENE"], ref, fs, area):
        return
    # A SPAWNED FIGHT: the record into the NAV block, taken by the next tick
    o = K["RRST_NAV"] + NVB["SPAWN"]
    _poke(m, seg, o, SPAWN)
    ref.nav[NVB["SPAWN"]:NVB["SPAWN"] + I.SPAWN_N] = SPAWN
    evs = []
    if not steps(m, p, ref, SYS2, tag, "the spawned fight", evs, fs, area):
        return
    tg = I.enemy_tier(I.ENEMY_SHIPS["gunship"], STIER)
    check(ref.flags & I.SF_ENEMY and ref.estat.model == 1
          and (ref.estat.hull_max, ref.estat.armour) == (tg["hull_max"], tg["armour"])
          and (ref.estat.hull_max, ref.estat.armour)     # (RR_SIMVER 74, 26.16:
          != (I.ENEMY_SHIPS["gunship"]["hull_max"],      # tier 3's hull is 100%
              I.ENEMY_SHIPS["gunship"].get("armour", 0)),  # - its armour + 24)
          "%s: the spawn record set no gunship up at tier %d (flags %02X, "
          "hull_max %d, armour %d)" % (tag, STIER, ref.flags, ref.estat.hull_max,
                                       ref.estat.armour))
    ok, nobj, arb = frame_check(m, p, ref, fs, area, tag, "the spawned fight")
    shot(m, tag, "3-spawned")
    if ok:
        print("regulusflight: %s: a spawned gunship at %d hu: %d ticks "
              "equal, %d objects, the arbiter %d" % (tag, ref.range, ref.tick,
                                                     nobj, arb), flush=True)
    # THE ARBITER walked through its states (17.4): the station out of the
    # draw range a tick (no contention), then a pose - W, the station 400 m
    # off, the ship still - that pitching down takes from the station
    # drawn (LOCAL), to the backdrop (BD), to neither in view (NONE)
    loc(m, seg, ref, (0, 0, 27000))
    if not steps(m, p, ref, ((0, 1),), tag, "the station out of range",
                 None, fs, area):
        return
    frame_check(m, p, ref, fs, area, tag, "the station out of range")
    # the pose, W, the speed and L in ONE paused write (a frame between
    # separate writes would see half a pose), then a whole frame of it in
    # the guest (scene() waits for one) and in the reference: the frames
    # the guest renders on the pose before the first step are not left to
    # the host's timing (the arbiter keeps its choice frame to frame)
    ref.WX, ref.WY, ref.WZ = list(ARB_W[0:3]), list(ARB_W[3:6]), list(ARB_W[6:9])
    ref.pspeed = 0
    ref.L = [c << 8 for c in ARB_L]
    ref.lrange = I.rlen(*ARB_L)
    _pokes(m, seg, ((I.offs_of("WX"), struct.pack("<9h", *ARB_W)),
                    (I.offs_of("pspeed"), struct.pack("<h", 0)),
                    (I.offs_of("L"), _lbytes(ref, ARB_L))))
    scene(m, p)
    rrsim.frame_objects(ref, area, fs)
    seen = []
    for _ in range(16):
        if not steps(m, p, ref, ((I.IN_PITCH_DN, 8),), tag, "the arbiter",
                     None, fs, area):
            return
        ok, nobj, arb = frame_check(m, p, ref, fs, area, tag,
                                    "the arbiter at tick %d" % ref.tick)
        if not ok:
            return
        if arb != (seen[-1] if seen else None):
            shot(m, tag, "4-arbiter-%d-%s" % (len(seen), "-BL"[arb]))
        seen.append(arb)
    check(I.ARB_LOCAL in seen and I.ARB_BD in seen and I.ARB_NONE in seen,
          "%s: the arbiter's walk saw %r, not all three of its states - the "
          "pose no longer exercises it" % (tag, seen))
    print("regulusflight: %s: the arbiter, packet for packet: %s" % (
        tag, "".join("-BL"[a] for a in seen)), flush=True)
    parley(m, p, tag, seg, d["segs"]["SCENE"], ref, fs, area)
    mailbox(p, K["RRMB_HOST"], 0)


PARLEY = struct.pack(I.SPAWN_FMT, 1, 2, I.ENEMY_SHIPS["raider"]["profile"] | I.SPAWN_PARLEY,
                     3, *rrnav.intercept_spawn(0x37), rrnav.pilot_for(3, 0))


def parley(m, p, tag, seg, sseg, ref, fs, area):
    """THE PARLEY (RR_SIMVER 38, REGULUS-SPEC 20.8): a pirate raider's spawn
    record with SPAWN_PARLEY - FLT's fl_tspawn sets it HOLDING (AI_HOLD) and
    begins no fight (RRST_FIGHTS still); 240 ticks stepped equal to rrsim,
    nothing fired; then the link's RRSL_TALK 2 (a talk's LEAVE: EVT_TALK,
    taken at the END of the step's first tick) - it spools and jumps away,
    the blocks equal every step. RED: the reference without SPAWN_PARLEY
    parts at the first step."""
    fights = struct.unpack("<H", bytes(m.read((seg << 4) + K["RRST_FIGHTS"], 2)))[0]
    _poke(m, seg, K["RRST_NAV"] + NVB["SPAWN"], PARLEY)
    ref.nav[NVB["SPAWN"]:NVB["SPAWN"] + I.SPAWN_N] = PARLEY
    red = ref.copy()
    red.nav[NVB["SPAWN"] + 2] &= 0x7F
    rrnav.spine_step(red, rrnav.REGULUS, 0, 2)
    if not steps(m, p, ref, ((0, 2),), tag, "the parley's spawn", None, fs, area):
        return False
    check(I.pack(red) != I.pack(ref), "%s: red arm: the spawn without SPAWN_PARLEY "
          "flies the same - the parley is untested" % tag)
    if not steps(m, p, ref, ((0, 60),) * 4, tag, "the parley's hold", None, fs, area):
        return False
    f1 = struct.unpack("<H", bytes(m.read((seg << 4) + K["RRST_FIGHTS"], 2)))[0]
    ok = check(ref.ai == I.AI_HOLD and ref.flags & I.SF_ENEMY and f1 == fights
               and not any(b.life and b.flags & I.FK_ENEMY for b in ref.bolt),
               "%s: the parley: AI %s, fights %d -> %d, enemy rounds %d (want HOLD, no "
               "fight begun, none)" % (tag, I.AI_NAMES[ref.ai], fights, f1,
                                       sum(1 for b in ref.bolt if b.life and b.flags & I.FK_ENEMY)))
    shot(m, tag, "5-parley")
    _poke(m, sseg, K["RRSL"] + K["RRSL_TALK"], bytes([I.TALK_LEAVE]))
    mailbox(p, K["RRMB_STEP"], 0, 1, guest=60.0)
    rrnav.spine_step(ref, rrnav.REGULUS, 0, 1)
    I.apply_event(ref, I.EVT_TALK, bytes([I.TALK_LEAVE]))
    rrsim.frame_objects(ref, area, fs)
    if not steps(m, p, ref, ((0, 20),) * 6, tag, "the parley's LEAVE", None, fs, area):
        return False
    ok = check(not ref.flags & I.SF_ENEMY, "%s: LEAVE: the pirate still there (AI %s)"
               % (tag, I.AI_NAMES[ref.ai])) and ok
    if ok:
        print("regulusflight: %s: THE PARLEY: held 242 ticks equal, nothing fired, no "
              "fight begun; LEAVE by the link, gone - the blocks equal rrsim's" % tag, flush=True)
    return ok


def pods(m, p, tag, seg, sseg, ref, fs, area):
    """THE PODS (H6, RR_ABI 73, REGULUS-SPEC 19.10), the link FLT takes at
    the END of a step's first tick, so the reference applies each after one
    tick: RRSL_POD (STN's eject: a group) makes the area's pod (rrsim
    pod_born) - drawn as object 0 beside the station (frame_objects) - and
    the same group again makes NOTHING (one pod an area); RRSL_PSTAT 2 with
    a run's ship record and a laden hold in the RUN block re-derives the
    block in FLT (rd_derive, rrship.rederive); RRSL_PICK takes the pod
    (thing_drop). Each step's blocks equal rrsim's. RED: the reference with
    a pod an EVT_POD parts at the second request."""
    import rrship
    cls = rrship.CLASS_NAMES.index(SYSF[0])
    _, run, _ = rrship.new_run(cls, 0, 0x2A17)
    b = bytearray(run)
    hb = rrship.run3_at("run_hold")
    h = [(b[hb + 2 * i], b[hb + 2 * i + 1]) for i in range(rrship.CELLS)]
    h, _ = rrship.hold_put(h, rrship.CLASSES[cls]["mask"], 0, rrship.I_MACHINES, 5)
    b[hb:hb + 2 * rrship.CELLS] = rrship.hold_bytes(h)
    run = bytes(b)
    ok = True
    for what, link, ev in (("an eject's pod", "RRSL_POD", (I.EVT_POD, bytes([3]))),
                           ("the same pod asked again", "RRSL_POD", (I.EVT_POD, bytes([3]))),
                           ("the re-derive", "RRSL_PSTAT", (I.EVT_PSTAT, rrship.rederive(run))),
                           ("the pick-up", "RRSL_PICK", (I.EVT_PICK, bytes([0])))):
        if link == "RRSL_PSTAT":
            _poke(m, seg, K["RRST_RUN"], run[:rrship.RUN_SAVED])
            val = 2
        else:
            val = 3 if link == "RRSL_POD" else 1
        _poke(m, sseg, K["RRSL"] + K[link], bytes([val]))
        mailbox(p, K["RRMB_STEP"], 0, 1, guest=60.0)
        rrnav.spine_step(ref, rrnav.REGULUS, 0, 1)
        I.apply_event(ref, *ev)
        rrsim.frame_objects(ref, area, fs)
        if not steps(m, p, ref, ((0, 2),), tag, what, None, fs, area):
            return False
        npod = sum(1 for t in ref.thing if t.tkind == I.TK_POD)
        if what == "an eject's pod":
            fo, nobj, _ = frame_check(m, p, ref, fs, area, tag, "the pod in view")
            ok = check(npod == 1 and fo, "%s: the pod: %d pods, FRAME's object 0 %s"
                       % (tag, npod, "the pod" if fo else "NOT the pod")) and ok
            shot(m, tag, "1b-pod")
            red = ref.copy()
            I.POD_RULE = False
            try:
                I.apply_event(red, I.EVT_POD, bytes([3]))
            finally:
                I.POD_RULE = True
            check(I.pack(red) != I.pack(ref), "%s: red arm: a pod an EVT_POD "
                  "changes nothing at the second request" % tag)
        elif what == "the same pod asked again":
            ok = check(npod == 1, "%s: one pod an area: %d pods" % (tag, npod)) and ok
        elif what == "the re-derive":
            ok = check(ref.pstat.speed_max < rrship.stat_of(rrship.derive_ship(
                rrship.ship_unpack(run[rrship.run3_at("run_ship"):][:rrship.SHIP_SIZE]))).speed_max,
                "%s: the laden re-derive is not slower" % tag) and ok
        else:
            ok = check(npod == 0, "%s: the pick-up left %d pods" % (tag, npod)) and ok
    if ok:
        print("regulusflight: %s: THE PODS: born, one an area, the re-derive, taken - "
              "the blocks equal rrsim's, the pod drawn as object 0" % tag, flush=True)
    return ok


# THE EIGHT CLASSES (3c): (class, enemy, seed, the enemy's tier[, its
# faction: RR_SIMVER 26's promotion]), and the
# script: (input, ticks, the link's poke before the step - None, ("route",
# presses) or ("cargo", tonnes)); the poke is taken at the END of the step's
# first tick (fl_link), so the reference applies it after one tick
PIERCE = 64                     # (3c: the MASTIFF's enemy's mounts)
# (RR_SIMVER 65-67: the KITE's gunship flies at tier 3, not 2 - at tier 2 its
# SAKER's damage is the early row's 40/64 and the KITE's armour took so little
# off it that the script's last block was the same without armour, the red
# arm toothless; at tier 3 the arm bites for every seed 21-29, the model says)
# (RR_SIMVER 73, 26.15: TS_DMG's tier 3 60, was 76 - the KITE's s27 and the
# LANTERN's s27 armour arms flew the same; the host's sweep's next seeds
# whose every arm bites at tier 3: s28, s30)
# (RR_SIMVER 76, the missile cooldown (12.7.2.1): the player's missiles a
# launch per 3 s - the WREN's s21, the KITE's s28, the PILGRIM's s30 and the
# LANTERN's s28 armour arms flew the same; the host's sweep's first seeds
# from 21 whose every arm bites: s22, s35, s23, s48)
# (RR_SIMVER 78, the LURCHER at 100 (12.7.2.2): the MAGPIE's s31 picket
# died inside the script and its armour arm flew the same; the host's
# sweep's first seed from 21 whose every arm bites: s26)
# (RR_SIMVER 81, REGULUS-SPEC 12.7.5.4: the ATLAS's WARDEN at 4 every 18
# ticks - 2 every 6 until then - never reaches the tier-4 frigate's hull in
# the script at seeds 21-89; the host's sweep's first whose every arm bites:
# a tier-4 GUNSHIP s23)
CLASSES = ((0, 1, 22, 1), (1, 1, 35, 3), (2, 1, 23, 3), (3, 0, 24, 4),
           (4, 3, 23, 3), (5, 1, 23, 4), (6, 1, 48, 1), (7, 4, 26, 2))
# THE CLASS AND THE LIVERY (3c, RR_SIMVER 42; ENEMY_UP's promotion until
# 39): (class, the record's ship byte, faction, tier, the class FLT must
# spawn, its livery) - two faction hulls as they are, three shared hulls in
# a faction's paint (one R3D's own, two props)
_LV = I.SPAWN_LIV
PROMOTE = ((2, 14, 3, 3, "jalopy", 0), (3, 13, 4, 6, "warden", 0),
           (0, 0 | _LV, 3, 2, "fighter", 3), (1, 15 | _LV, 6, 4, "talon", 6),
           (4, 9 | _LV, 1, 7, "lantern", 1))
CSCRIPT = ((I.IN_FIRE1 | I.IN_FIRE2, 40, None),
           (I.IN_FIRE1 | I.IN_FIRE2, 40, ("route", 1)),
           (I.IN_PITCH_UP | I.IN_FIRE2 | I.IN_FIRE1, 30, ("cargo", 160)),
           (I.IN_FIRE1 | I.IN_FIRE2 | I.IN_THR_DN, 40, ("route", 1)),
           (I.IN_YAW_L | I.IN_FIRE1, 50, None))


def cls_start(k, en, seed, tier, fac=0):
    """A class's fight start: rrsim.new_state, the enemy spawned again at
    `tier` (take_spawn: the tier rule; a faction's promotion), both shields
    low."""
    st = I.new_state(k, I.SHIP_NAMES[en], seed)
    I.spawn_record(st, en, I.ENEMY_SHIPS[I.SHIP_NAMES[en]]["profile"],
                   (0, 0, 1800), fac, tier)
    I.take_spawn(st)
    st.pshield, st.eshield = 12, 4
    if k == 3:                      # PIERCE (19.2.1): today's weapons have
        for w in st.estat.w:        # none, so the MASTIFF's enemy is given
            w.pierce = PIERCE       # some - FLT's armour step less it
    return st


def cls_ref(st, k, script, no=None):
    """The reference flown through `script` -> [the block after each step].
    `no`: a RED ARM - one rule taken out ('armour', 'route', 'pstat')."""
    import rrship
    keep = I.armour_cut
    if no == "armour":
        I.armour_cut = lambda rem, a, p=0: rem
    try:
        st = st.copy()
        if no == "pierce":
            for w in st.estat.w:
                w.pierce = 0
        out = []
        for inp, cnt, ev in script:
            for t in range(cnt):
                I.tick(st, inp)
                if t == 0 and ev and ev[0] == "route" and no != "route":
                    I.apply_event(st, I.EVT_ROUTE, bytes([(st.proute + ev[1]) % 3]))
                if t == 0 and ev and ev[0] == "cargo" and no != "pstat":
                    I.apply_event(st, I.EVT_PSTAT, rrship.derive(k, cargo=ev[1]))
            out.append(I.pack(st) + bytes(st.nav))
        return out, st
    finally:
        I.armour_cut = keep


def classes(m, p, tag):
    """3c: the eight classes, tick for tick."""
    import rrship
    mailbox(p, K["RRMB_HOST"], 1)
    if p.block()["mode"] != K["RRMO_FLIGHT"]:
        p.mode("FLIGHT")
    d, _ = state_block(m, p)
    seg, sseg = d["segs"]["STATE"], d["segs"]["SCENE"]
    for row in CLASSES:
        k, en, seed, tier = row[:4]
        fac = row[4] if len(row) > 4 else 0
        what = "%s: %s v %s (tier %d, faction %d)" % (tag, rrship.CLASS_NAMES[k],
                                                      I.SHIP_NAMES[en], tier, fac)
        st0 = cls_start(k, en, seed, tier, fac)
        scen = bytes([k, en]) + struct.pack("<H", seed) + \
            bytes([K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_LOAD"]])
        _pokes(m, seg, ((K["RRST_RSTART"], I.pack_start(st0)), (K["RRST_SCEN"], scen)))
        mailbox(p, K["RRMB_STEP"], 0, 1)        # the LOAD tick: no tick
        _, st = state_block(m, p)
        if not check(blocks(st) == want(st0), "%s: the loaded start differs at %s"
                     % (what, _diff(blocks(st), want(st0)))):
            continue
        wants, fin = cls_ref(st0, k, CSCRIPT)
        ok = True
        for (inp, cnt, ev), w in zip(CSCRIPT, wants):
            if ev and ev[0] == "route":
                _poke(m, sseg, K["RRSL"] + K["RRSL_ROUTE"], bytes([ev[1]]))
            elif ev:
                _pokes(m, seg, ((K["RRST_DSTAT"], rrship.derive(k, cargo=ev[1])),))
                _poke(m, sseg, K["RRSL"] + K["RRSL_PSTAT"], b"\x01")
            mailbox(p, K["RRMB_STEP"], inp, cnt, guest=60.0)
            _, st = state_block(m, p)
            if not check(blocks(st) == w, "%s: after input %04X x %d (%s) the "
                         "blocks differ from rrsim's at %s" % (what, inp, cnt, ev,
                                                               _diff(blocks(st), w))):
                ok = False
                break
        if not ok:
            continue
        hulls = (fin.phull < st0.phull, fin.ehull < st0.ehull)
        check(all(hulls) and fin.result == 0, "%s: the script did not reach "
              "both hulls with the fight still on (player %d -> %d, enemy %d -> "
              "%d, result %d): armour went untested" % (
                  what, st0.phull, fin.phull, st0.ehull, fin.ehull, fin.result))
        # the RING, as F9 would keep it, replays to the same state
        ring = M.heap_read(m, lambda mm: bytes(mm.read(
            p.block()["segs"]["STATE"] << 4, K["RRST_RSTART"] + I.START_SIZE)),
            "the Regulus STATE segment")
        data, rfin, info = I.ring_to_rrc(ring)
        ev = []
        okp, msg, pst = I.play(data, events=ev)
        ids = [e[1] for e in ev]
        check(okp and I.checksum(pst) == I.checksum(fin)
              and ids.count(I.EVT_ROUTE) == 2 and ids.count(I.EVT_PSTAT) == 1,
              "%s: the ring as a recording: %s, events %r" % (what, msg, ids))
        # RED ARMS: each rule out of the reference parts it from the guest
        for no in ("armour", "route", "pstat") + (("pierce",) if k == 3 else ()):
            wv, _ = cls_ref(st0, k, CSCRIPT, no)
            check(wv[-1] != wants[-1], "%s: red arm: the reference without %s "
                  "flies the same - the leg does not exercise it" % (what, no))
        flat = I.new_state(k, I.SHIP_NAMES[en], seed)
        I.spawn_record(flat, en, I.ENEMY_SHIPS[I.SHIP_NAMES[en]]["profile"],
                       (0, 0, 1800), 0, 0)
        I.take_spawn(flat)
        check(I.pack(flat) != I.pack(st0) or tier == 0, "%s: red arm: the tier "
              "changed nothing at the spawn" % what)
        print("regulusflight: %s: %d ticks equal, routing %s, armour %d/%d, the "
              "ring replays with its events" % (what, fin.tick - st0.tick,
                                                I.ROUTE_NAMES[fin.proute],
                                                fin.pstat.armour, fin.estat.armour),
              flush=True)
    mailbox(p, K["RRMB_HOST"], 0)


def promotions(m, p, tag):
    """3c's spawn by class (RR_SIMVER 42): a start with the spawn record
    PENDING (the ladder's class, maybe SPAWN_LIV, a faction, a tier), loaded,
    and the guest's own first tick takes it (fl_tspawn) - the blocks, elivery
    in them, equal rrsim's after 1 and 40 ticks, and the enemy flies the class
    and livery the record names. Red arms: the reference reading the ship
    byte as ENEMY_UP's slot, and the reference without the livery, each
    spawn another block."""
    import rrship
    mailbox(p, K["RRMB_HOST"], 1)
    if p.block()["mode"] != K["RRMO_FLIGHT"]:
        p.mode("FLIGHT")
    d, _ = state_block(m, p)
    seg = d["segs"]["STATE"]
    for k, sb, fac, tier, want_nm, liv in PROMOTE:
        en = sb & 0x7F
        what = "%s: spawn: %s v a %s of faction %d at tier %d, livery %d" % (
            tag, rrship.CLASS_NAMES[k], I.SHIP_NAMES[en], fac, tier, liv)
        st0 = I.new_state(k, I.SHIP_NAMES[en], 31 + k)
        I.spawn_record(st0, sb, I.ENEMY_SHIPS[I.SHIP_NAMES[en]]["profile"],
                       (300, -200, 2600), fac, tier)
        scen = bytes([k, en]) + struct.pack("<H", 31 + k) + \
            bytes([K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_LOAD"]])
        _pokes(m, seg, ((K["RRST_RSTART"], I.pack_start(st0)), (K["RRST_SCEN"], scen)))
        mailbox(p, K["RRMB_STEP"], 0, 1)        # the LOAD tick: no tick
        ref = st0.copy()
        ok = True
        for inp, cnt in ((0, 1), (I.IN_FIRE1 | I.IN_YAW_L, 39)):
            for _ in range(cnt):
                I.tick(ref, inp)
            mailbox(p, K["RRMB_STEP"], inp, cnt, guest=60.0)
            _, st = state_block(m, p)
            w = I.pack(ref) + bytes(ref.nav)
            if not check(blocks(st) == w, "%s: after %d ticks the blocks differ "
                         "from rrsim's at %s" % (what, cnt, _diff(blocks(st), w))):
                ok = False
                break
        if not ok:
            continue
        check(ref.estat.model == I.ENEMY_SHIPS[want_nm]["model"] and ref.flags & I.SF_ENEMY
              and ref.elivery == liv << 2,
              "%s: the reference spawned model %d livery %d, not the %s in %d" % (
                  what, ref.estat.model, ref.elivery >> 2, want_nm, liv))
        keep = I.enemy_class            # RED ARMS: the ship byte as a slot
        arms = [("the ship byte as ENEMY_UP's slot", lambda s, f: (s % 3, 0))]
        if liv:
            arms.append(("the livery", lambda s, f: (keep(s, f)[0], 0)))
        for nm, fn in arms:
            I.enemy_class = fn
            try:
                red = st0.copy()
                I.tick(red, 0)
            finally:
                I.enemy_class = keep
            one = st0.copy()
            I.tick(one, 0)
            check(I.pack(red) != I.pack(one), "%s: red arm: the reference "
                  "without %s spawns the same block" % (what, nm))
        print("regulusflight: %s: the guest spawned the %s, 40 ticks equal" % (what, want_nm),
              flush=True)
    mailbox(p, K["RRMB_HOST"], 0)


# THE ARMS (3d, RR_SIMVER 27, REGULUS-SPEC 12.7.9): a FITTED player
# (rrsim.player_fit: class.gun[.alt] by WEAPONS labels, `x` the stock) whose
# block is loaded as a start, the enemy's AI FROZEN (SF_FROZEN: it flies
# straight, so a fixed script's shots land), stepped through ASCRIPT with the
# blocks compared after every step. Red arms: the reference without the
# SPLIT (A1's rule) where the fit has one, and the reference with the class's
# STOCK mount in place of the fitted one - each must part from the guest.
# (spec, enemy, seed, tier, the mount fitted)
# (spec, enemy, seed, tier, the mount fitted[, the spawn's z, hu])
ARMS = (("corsair.lsh", 2, 31, 2, 0), ("mastiff.srp", 1, 32, 1, 0),
        ("atlas.x.rok", 1, 34, 0, 1),
        # A2 (RR_SIMVER 28): the guns - THRESHER on rounds, FOWLER's BURST
        # (a cone inside 1 km), WARDEN's and SCEPTRE's ARC - and STARLING's
        # own lock and turn (its PAIR is A3's)
        # (RR_SIMVER 81, 12.7.5.4: THRESHER 6 a round every 18 ticks and
        # FOWLER 12 every 30 - the gunship's split and the fighter's burst
        # arms flew the same at every seed 35-99 / 36-99; the host's sweep's
        # first whose every arm parts: a tier-3 FRIGATE s35, and FOWLER's
        # tier-0 frigate s36 at 500 hu)
        ("corsair.thr", 5, 35, 3, 0), ("corsair.fwl", 5, 36, 0, 0, 500),
        ("atlas", 0, 37, 1, 0), ("corsair.scp", 1, 38, 2, 0),
        ("corsair.x.stl", 0, 39, 0, 1),
        # A3 (RR_SIMVER 30): VIGIL's and CRESSET's HEAT to the lock and the
        # cooling, ARBALEST's DRAW loosed (DSCRIPT), STARLING's PAIR (above),
        # PALL's EMP; CORONA's NOVA and LODESTONE's TRUE against a LIVE enemy
        # (its missiles to kill, its flares to ignore: the script the bot's)
        ("corsair.vgl", 0, 40, 0, 0), ("corsair.cst", 0, 41, 0, 0, 700),
        ("corsair.arb", 1, 42, 0, 0, 1800, "draw"),
        ("corsair.x.pal", 1, 44, 0, 1),
        # (CORONA's leg: seed 43, tier 0, 600 ticks until RR_SIMVER 54's
        # turn-all rule (12.5.1) - after it that fighter's missiles never
        # came inside the NOVA's reach, so NOVA_MSL_RULE's red arm flew the
        # same. Swept enemy x tier x length x seed 43..48: the tier-5
        # fighter (STARLING's PAIR) over 900 ticks, seed 47, is the first
        # whose fight spends an enemy missile in the nova, with the fight
        # still on (result 0) and the NOVA and stock arms parting too)
        # (RR_SIMVER 62, REGULUS-SPEC 26.10: the AI tier table and the tier
        # scale moved both live legs - CORONA's seed 47 fighter spent no
        # missile in the nova, LODESTONE's tier-0 raider died inside 240
        # ticks; re-swept, seed 48, and tier 1 seed 47, are the first whose
        # fights keep every arm parting with the fight still on)
        # (RR_SIMVER 67, REGULUS-SPEC 26.13: the beam's miss and the duty
        # trim moved it again - seed 48's fighter spent no missile in the
        # nova; seed 43 is the first of 40-71 whose every arm parts)
        # (RR_SIMVER 73, 26.15: the late beam's miss and the duty trim moved
        # it once more - seed 43's NOVA_MSL_RULE arm flew the same; seed 45
        # is the first of 43-79 whose every arm parts, the host's sweep)
        # (RR_SIMVER 74, 26.16, COMBAT BALANCE PASS 2: seed 45's NOVA_MSL_RULE
        # arm flew the same and LODESTONE's s47 raider died inside 240 ticks;
        # the host's sweep - seed 55 and seed 49 the first whose every arm
        # parts with the fight still on)
        # (RR_SIMVER 76, the missile cooldown, 12.7.2.1: seed 55's
        # NOVA_MSL_RULE arm flew the same; seed 43 is the first of 43-89
        # whose every arm parts with the fight still on, the host's sweep)
        # (RR_SIMVER 77, 26.18, THE TAIL RULE: seed 43's NOVA_MSL_RULE arm flew
        # the same; seed 52 is the first of 44-52 whose every arm parts with
        # the fight still on, the host's sweep)
        # (RR_SIMVER 80, 26.16.2 and 26.19, the classes' turn and the slow
        # heavy: no fighter at tiers 3, 5, 6 or 7 of seeds 44-83 spends a
        # missile in the nova now; the tier-5 GUNSHIP's s59 is the first of
        # 44-79 on the host's sweep (RR_SIMVER 79's LURCHER 60 under it) whose
        # every arm parts with the fight still on - the NOVA the subject, not
        # the target)
        # (RR_SIMVER 81, 12.7.5.4: the NOVA at energy / 4 on 120 - s59's
        # CORSAIR died inside its 900 ticks and its NOVA_MSL_RULE arm flew the
        # same; s66 the host's sweep's first of 44-99 whose every arm parts
        # with the fight still on)
        ("corsair.cor", 1, 66, 5, 0, 1800, "live", 900),
        ("corsair.x.lod", 2, 49, 1, 1, 1800, "live", 240),
        # A3u (RR_SIMVER 31): the utilities - MANTLE by U (the link's
        # RRSL_UTIL), PORTCULLIS ON at the start against a raider that flees
        # (a KITE: it turns), THISTLE, COURSER held and FETCH against live
        # enemies, TUSK's ram, GOVERNOR routed SHD (REPRIEVE ends the fight,
        # which SHL's result screen takes: its leg is the host's recording)
        ("wren.x.x.mnt", 1, 50, 0, 0, 1800, "mantle"),
        ("kite.x.x.prt", 2, 52, 0, 0, 1800, "jam", 200),
        ("pilgrim", 0, 52, 0, 0, 1800, "live", 400),
        ("lantern", 0, 51, 0, 0, 4000, "live", 600),   # (62: s53's FETCH no
                                                        # longer decoys a missile;
                                                        # 66: nor s55's - s57;
                                                        # 78: s57 won - s51)
        ("atlas.x.x.x.tsk", 0, 54, 0, 1, 300, "ram"),
        ("magpie.x.x.x.gov", 1, 56, 0, 0, 1800, "gov"),
        # A5 (RR_SIMVER 36): the ENEMIES' arms by tier, live - the fighter's
        # VIGIL (tier 2, its HEAT) and STARLING (5, its PAIR), the picket's
        # WARDEN (6, the ARC: tier 4 until RR_SIMVER 73, 26.15, 5 until 78), the
        # gunship's SERPENTINE and MANTLE (4), the raider's PALL (3, its EMP
        # on you)
        # (RR_SIMVER 78, 12.7.2.2: the LURCHER at 100 won five legs inside
        # their ticks - kite.x.x.prt s51, lantern s57, the tier-2 fighter s60,
        # the tier-5 picket s62, the tier-3 raider s65; re-seeded on the
        # host's sweep to the first from 50 with every arm parting and the
        # fight still on: s52, s51, s90, s50 - and the picket at TIER 6 s52:
        # no tier-5 picket of seeds 50-89 lives 250-500 ticks, and the tier-6
        # one still parts EARC_RULE)
        ("corsair", 0, 90, 2, 0, 1800, "live", 500), ("corsair", 0, 64, 5, 0, 1800, "live", 600),
        # (RR_SIMVER 80, 26.16.2 and 26.19: the tier-4 gunship s63 killed the
        # player inside its 700 ticks - the slow heavy turns at you; s50 the host's sweep's
        # first from 50 with every arm parting and the fight still on)
        ("corsair", 4, 52, 6, 0, 1800, "live", 500), ("corsair", 1, 50, 4, 0, 1800, "live", 700),
        ("corsair", 2, 50, 3, 0, 1800, "live", 500))
ERULES = ("EHEAT_RULE", "EARC_RULE", "EPAIR_RULE", "EUTIL_RULE")   # (A5's red arms)
_F12 = I.IN_FIRE1 | I.IN_FIRE2
ASCRIPT = ((_F12, 60), (_F12 | I.IN_PITCH_UP, 12), (_F12, 80), (_F12 | I.IN_YAW_L, 10),
           (_F12, 90))
DSCRIPT = ((_F12, 70), (I.IN_FIRE2, 6), (_F12, 20), (I.IN_FIRE2 | I.IN_PITCH_UP, 6),
           (_F12, 66), (I.IN_FIRE2, 10), (_F12, 74))
# (A3's red arms: each fx the fit flies, its rule out - rrsim's switch)
FX_ARMS = {(I.WK_BEAM, I.WK_FX_ARC): ("WK_FX_ARC", 99), (I.WK_BEAM, I.WK_FX_BURST): ("WK_FX_BURST", 99),
           (I.WK_BEAM, I.WK_FX_HEAT): ("WK_FX_HEAT", 99), (I.WK_BEAM, I.WK_FX_DRAW): ("DRAW_RULE", False),
           (I.WK_BEAM, I.WK_FX_NOVA): ("WK_FX_NOVA", 99), (I.WK_MSL, I.WK_MFX_PAIR): ("WK_MFX_PAIR", 99),
           (I.WK_MSL, I.WK_MFX_EMP): ("EMP_RULE", False), (I.WK_MSL, I.WK_MFX_TRUE): ("TRUE_RULE", False)}


def arm_script(row, st0):
    """A leg's input script: ASCRIPT, DSCRIPT (`draw`: the key let go three
    times), or (`live`) the bot's on the reference, in its 4-tick holds."""
    mode = row[6] if len(row) > 6 else None
    if mode == "draw":
        return DSCRIPT
    if mode == "mantle":                # (A3u) U pressed: the third field
        return ((_F12, 30, 0), (_F12, 60), (_F12, 30, 0), (_F12, 60))
    if mode == "ram":
        return ((I.IN_THR_UP, 40), (I.IN_THR_UP | _F12, 20))
    if mode not in ("live", "jam", "rpv"):
        return ASCRIPT
    st, bot, out = st0.copy(), I.Bot(1), []
    for _ in range(row[7]):
        inp = bot(st) | (I.IN_BURN if I.bot_burn(st) else 0)
        I.tick(st, inp)
        if out and out[-1][0] == inp:
            out[-1] = (inp, out[-1][1] + 1)
        else:
            out.append((inp, 1))
    return tuple(out)


def arm_start(spec, en, seed, tier, stock=False, z=1800, live=False):
    """An arms leg's start: cls_start's, the player FITTED (or, `stock`, the
    class's own mounts: a red arm), the enemy's AI frozen (`live`: not)."""
    k = I.player_class(spec)
    f = I.player_fit(spec)
    st = I.new_state(f[0] if stock and f else spec, I.SHIP_NAMES[en], seed)
    I.spawn_record(st, en, I.ENEMY_SHIPS[I.SHIP_NAMES[en]]["profile"], (0, 0, z), 0, tier)
    I.take_spawn(st)
    # (RR_SIMVER 62, REGULUS-SPEC 26.10) the tier scale cut the early tiers'
    # hull to 40-62%, and a leg whose enemy dies ends the fight - SHL takes
    # the mode and the next leg's LOAD is not taken: the enemy keeps the
    # hull the old formula gave it (a start poked into both sides alike)
    old = (I.ENEMY_SHIPS[I.SHIP_NAMES[en]]["hull_max"] * I.TIER_SCALE_FORMULA[tier][0]) >> 6
    if st.estat.hull_max < old:
        st.estat.hull_max = st.ehull = old
    st.pshield, st.eshield = 12, 4
    if not live:
        st.flags |= I.SF_FROZEN
    return k, st


def arm_mode(row, st):
    """(A3u) a leg's start as its mode wants it: `jam` the jammer ON and the
    enemy's hull low (it flees), `rpv` the player's hull low, `gov` routed
    to the shields."""
    mode = row[6] if len(row) > 6 else None
    if mode == "jam":
        st.utim[0] = I.UT_ON
        st.ehull = (st.estat.hull_max >> 1) - 1
    elif mode == "rpv":
        st.phull = 4
    elif mode == "gov":
        st.proute = I.ROUTE_SHD
    return st


def arm_ref(st, nosplit=False, nofx=None, script=ASCRIPT):
    """The reference through the script -> ([the blocks after each step],
    the end, the player's missile hits). Red arms: `nosplit`, or `nofx` an
    FX rule's (switch, value) - rrsim's - taken out."""
    keep, kfx = I.damage, nofx and getattr(I, nofx[0])
    if nosplit:
        I.damage = lambda s, who, dmg, pierce=0, split=0: keep(s, who, dmg, pierce)
    if nofx:
        setattr(I, nofx[0], nofx[1])
    try:
        st = st.copy()
        out, mh = [], 0
        for inp, cnt, *press in script:
            for t in range(cnt):
                I.tick(st, inp)
                mh += bool(st.events2 & I.EV2_MSL_E)
                if t == 0 and press:    # (A3u: the link's U or V, taken at
                    I.apply_event(st, I.EVT_UTIL, bytes(press))  # the end of
            out.append(I.pack(st) + bytes(st.nav))  # the step's first tick)
        return out, st, mh
    finally:
        I.damage = keep
        if nofx:
            setattr(I, nofx[0], kfx)


def arms(m, p, tag):
    """3d: the fitted weapons, tick for tick."""
    mailbox(p, K["RRMB_HOST"], 1)
    if p.block()["mode"] != K["RRMO_FLIGHT"]:
        p.mode("FLIGHT")
    d, _ = state_block(m, p)
    seg = d["segs"]["STATE"]
    eparted, mparted = {}, []
    for row in ARMS:
        spec, en, seed, tier, mnt = row[:5]
        z = row[5] if len(row) > 5 else 1800
        live = len(row) > 6 and row[6] in ("live", "jam", "rpv")
        what = "%s: arms: %s v %s" % (tag, spec, I.SHIP_NAMES[en])
        k, st0 = arm_start(spec, en, seed, tier, z=z, live=live)
        st0 = arm_mode(row, st0)
        script = arm_script(row, st0)
        scen = bytes([k, en]) + struct.pack("<H", seed) + \
            bytes([K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_LOAD"]])
        _pokes(m, seg, ((K["RRST_RSTART"], I.pack_start(st0)), (K["RRST_SCEN"], scen)))
        mailbox(p, K["RRMB_STEP"], 0, 1)        # the LOAD tick: no tick
        _, st = state_block(m, p)
        if not check(blocks(st) == want(st0), "%s: the loaded start differs at %s"
                     % (what, _diff(blocks(st), want(st0)))):
            continue
        wants, fin, mh = arm_ref(st0, script=script)
        ok = True
        for (inp, cnt, *press), w in zip(script, wants):
            if press:
                _poke(m, d["segs"]["SCENE"], K["RRSL"] + K["RRSL_UTIL"], bytes([1 << press[0]]))
            mailbox(p, K["RRMB_STEP"], inp, cnt, guest=60.0)
            _, st = state_block(m, p)
            if not check(blocks(st) == w, "%s: after input %04X x %d the blocks "
                         "differ from rrsim's at %s" % (what, inp, cnt, _diff(blocks(st), w))):
                ok = False
                break
        if not ok:
            continue
        check(fin.ehull < st0.ehull or st0.putil, "%s: the script never reached the enemy's hull"
              % what)
        check(fin.result == 0, "%s: the fight ended (result %d): SHL takes the mode "
              "and the next leg's LOAD is not taken - make the enemy tougher" % (what, fin.result))
        w = st0.pstat.w[mnt]
        if I.wk(w) == I.WK_MSL:
            check(mh > 0, "%s: no missile of the fit's hit - its lock and turn untested" % what)
        if w.split and ((w.dmg * (8 + I._snib(w.split >> 4))) >> 3 != w.dmg or w.split & 15):
            wv, _, _ = arm_ref(st0, nosplit=True, script=script)
            check(wv[-1] != wants[-1], "%s: red arm: the reference without the SPLIT "
                  "flies the same - the leg lands no split hit" % what)
        arm = FX_ARMS.get((I.wk(w), I.fxof(w)))
        for a in ([arm] if arm else []) + ([("NOVA_MSL_RULE", False)] if arm and
                                           arm[0] == "WK_FX_NOVA" else []):
            fv, _, _ = arm_ref(st0, nofx=a, script=script)
            check(fv[-1] != wants[-1], "%s: red arm: the reference without %s "
                  "flies the same" % (what, a[0]))
        for kk in {st0.putil & 15, st0.putil >> 4} - {0}:     # (A3u)
            nm = [n for n in dir(I) if n.startswith("UK_") and getattr(I, n) == kk][0]
            uv, _, _ = arm_ref(st0, nofx=(nm, 99), script=script)
            check(uv[-1] != wants[-1], "%s: red arm: the reference without %s flies "
                  "the same" % (what, nm))
        if I.player_fit(spec) and I.player_fit(spec)[1][:2] != (0, 0):
            _, stock = arm_start(spec, en, seed, tier, stock=True, z=z, live=live)
            sv, _, _ = arm_ref(arm_mode(row, stock), script=script)
            check(sv[-1] != wants[-1], "%s: red arm: the class's stock mount flies the "
                  "same - the fitted weapon did nothing" % what)
        if tier and len(row) > 6 and row[6] == "live":   # (A5) the enemy's rules out
            for rule in ERULES:
                ev_, _, _ = arm_ref(st0, nofx=(rule, False), script=script)
                if ev_ != wants:
                    eparted.setdefault(rule, []).append(what)
        if any(I.wk(x) == I.WK_MSL for x in st0.pstat.w + st0.estat.w):
            cv, _, _ = arm_ref(st0, nofx=("MSL_COOL", 0), script=script)   # (RR_SIMVER
            if cv != wants:                                                 # 76)
                mparted.append(what)
        print("regulusflight: %s: %d ticks equal, enemy hull %d -> %d, %d missile "
              "hit(s)" % (what, fin.tick - st0.tick, st0.ehull, fin.ehull, mh), flush=True)
    check(mparted, "%s: red arm: the missile cooldown taken out (RR_SIMVER 75's: a launch "
          "holds only its record's cool) parts from the guest in no leg" % tag)
    for rule in ERULES:
        check(eparted.get(rule), "%s: red arm: without %s no enemy-by-tier leg parts from "
              "the reference" % (tag, rule))
    mailbox(p, K["RRMB_HOST"], 0)


def _poke(m, seg, off, data):
    _pokes(m, seg, ((off, data),))


def _pokes(m, seg, writes):
    """Several writes in ONE pause: no frame sees some and not others."""
    m.pause()
    try:
        for off, data in writes:
            m.write((seg << 4) + off, data)
    finally:
        m.run()


def _diff(a, b):
    for i in range(min(len(a), len(b))):
        if a[i] != b[i]:
            return "%d (guest %02X, rrsim %02X)" % (i, a[i], b[i])
    return "none" if len(a) == len(b) else "length"


CLOCK_X, CLOCK_H = 560, 16      # the menu bar's clock (regulusnavkeys'):
                                # the classes' fights can carry its minute


def unclocked(fb):
    """fbuf with the menu bar's clock masked."""
    w, h, data = fb
    data = bytearray(data)
    bpp = len(data) // (w * h) if w * h else 1
    for y in range(min(CLOCK_H, h)):
        a = (y * w + CLOCK_X) * bpp
        data[a:(y + 1) * w * bpp] = bytes((y + 1) * w * bpp - a)
    return (w, h, bytes(data))


def one(tag, machine, fsxm):
    with os88ui.boot(SYSIMG, apps=GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        before = M.heap_read(m, claims, "the claims before launch")
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        desk = unclocked(m.fbuf())
        launched = M.heap_read(m, claims, "the claims after launch")
        ui.press("Enter", done=False)
        d = p.wait(lambda d: d["bracket"] and d["fsxm"] != K["RRG_NOMODE"]
                   and d["frames"] > 0, "the door to take the bracket", 40.0)
        check(d["mode"] == K["RRMO_TITLE"], "%s: the door entered mode %d, "
              "not TITLE" % (tag, d["mode"]))
        check(d["fsxm"] == FSXM[fsxm], "%s: FSX mode %d, want %s (%d)"
              % (tag, d["fsxm"], fsxm, FSXM[fsxm]))
        check(d["err"] == 0, "%s: RRDB_ERR %d at the title" % (tag, d["err"]))
        p.wait_ticks(9)
        M.key_taken(p.m, "ArrowDown", ui=False, what="QUICK SKIRMISH")  # (19.7.1: the front screen's second choice)
        key(p, "Enter", K["RRMO_SETUP"], "TITLE -> SETUP")
        # (a SKIRMISH by the mailbox: SETUP's Enter flies the SYSTEM row
        # since REGULUS-SPEC 18.26.5, and the fight areas are not its values)
        r = p.mode("FLIGHT")
        check(r in (0, K["RRE_AGAIN"]), "%s: RRMB_MODE FLIGHT answered %04X" % (tag, r))
        d = p.wait(lambda d: d["slots"]["W1"][1] == K["RRM_FLT"],
                   "FLT in slot W1", 10.0)
        fight(m, p, tag)
        classes(m, p, tag)
        promotions(m, p, tag)
        arms(m, p, tag)
        system(m, p, tag)
        # the control for the desktop compare below: the fight's screen is
        # NOT the desktop, so an fbuf that stopped following the card fails
        check(unclocked(m.fbuf()) != desk, "%s: the screen in FLIGHT equals the desktop "
              "- the restore check below would compare nothing" % tag)
        key(p, "Escape", K["RRMO_SETUP"], "SYSTEM -> SETUP")
        key(p, "Escape", K["RRMO_TITLE"], "SETUP -> TITLE")
        M.key_taken(m, "Escape", ui=False, what="Regulus to take Escape")
        d = p.wait(lambda d: not d["bracket"], "Esc at the title to leave "
                   "the bracket", 30.0)
        check(d["fsxm"] == K["RRG_NOMODE"], "%s: RRDB_FSXM %d after the "
              "bracket" % (tag, d["fsxm"]))
        check(all(not mid for _, mid in d["slots"].values()),
              "%s: slots still occupied after the bracket: %s"
              % (tag, d["slots"]))
        M.until(m, lambda mm: mm.read(mm.sym("fsx_task"), 1) == b"\xff",
                "the kernel to close the FSX bracket", guest=20.0)
        ui.still()
        back = unclocked(m.fbuf())
        dif = [i for i, (a, b) in enumerate(zip(back[2], desk[2])) if a != b]
        bpp = len(desk[2]) // (desk[0] * desk[1]) if desk[0] * desk[1] else 1
        box = ((min(i // bpp % desk[0] for i in dif), min(i // bpp // desk[0] for i in dif),
                max(i // bpp % desk[0] for i in dif), max(i // bpp // desk[0] for i in dif))
               if dif else None)
        check(back == desk, "%s: the desktop after the bracket is not the "
              "one before it (%dx%d against %dx%d, %d of %d bytes differ, in "
              "the box %r)" % (tag, back[0], back[1], desk[0], desk[1],
                               len(dif), len(desk[2]), box))
        new = [c for c in launched if c not in before]
        check(new, "%s: the launch made no heap claim - the memory check "
              "below would be vacuous" % tag)
        ui.close(ui.window("Regulus Run"))
        owners = set(o for _, _, o in new)
        box = {}

        def freed(mm):
            box["after"] = M.heap_read(mm, claims, "the claims after close")
            return not any(c[2] in owners for c in box["after"])
        try:        # the frees land with the close; a few guest seconds' grace
            M.until(m, freed, "the closed game's claims to be freed",
                    guest=5.0)
        except M.MartyError:
            pass    # reported below, with what is still held
        after = box["after"]
        left = [c for c in after if c[2] in owners]
        check(not left, "%s: claims of the closed game's owner(s) %s are "
              "still held: %s" % (tag, sorted(owners), left))
        # what is left is what was there before: a purgeable claim the
        # launch evicted may stay gone, nothing new may stay
        extra = [c for c in after if c not in before]
        check(not extra, "%s: claims held after close that were not held "
              "before launch: %s" % (tag, extra))
        if not left and not extra:
            print("regulusflight: %s: launch claimed %d paragraphs in %d "
                  "claims, all returned" % (tag, sum(c[1] for c in new),
                                            len(new)), flush=True)


def main():
    need(SYSIMG)
    need(GAMEIMG)
    only = sys.argv[1:] or [a[0] for a in ADAPTERS]
    for tag, machine, fsxm in ADAPTERS:
        if tag in only:
            try:
                one(tag, machine, fsxm)
            except (M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
                check(False, "%s: %s" % (tag, e))
    if FAILS:
        print("regulusflight: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusflight: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
