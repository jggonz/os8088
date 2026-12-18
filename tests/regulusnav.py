#!/usr/bin/env python3
"""regulusnav - Regulus Run's NAVIGATION on the emulated 5150, CGA and
Hercules: the guest's NAV and FLT stepped by the host beside
rrnav.spine_step, block for block, through a whole session in REGULUS (18.26)
(docs/REGULUS-SPEC.md 17; docs/plans/completed/REGULUS-NAV-PLAN.md 11.1's
`regulus-nav-replay` and `regulus-nav-overlay`).

For each adapter (os8088_5150_cga_gla, os8088_5150_herc_gla): boot, open
B:/REGULUS.O88, Enter (the door), then the HOST takes the simulation
(RRMB_HOST 1), sets a SYSTEM scenario (RRSNF_SET | RRSNF_NEW | RRSNF_SYS,
seed 5), asks for mode SYSTEM and steps it (RRMB_STEP); after EVERY step the
guest's two blocks (the simulation's and the NAV block) equal
rrsim.pack + the reference's NAV block byte for byte, and at checkpoints
NAV's packet (SCENE read at the frame loop's end, tests/regulusflight.py's
scene(): the backdrop, RRSF_NAVX, the marker list, the streak flag, and
REGULUS-SPEC 11.7.2's RRSF_FACET - clear for the arrived body's backdrop,
the option's otherwise) equals rrnav.nav_packet:

  1. N: the overlay on; THE REACH PROOF, LIVE - the nose put on each POI
     (W poked in both), a few ticks, and the POI has a square in the marker
     list and is selected (or its twin is: Tab steps between them);
  2. Tab to QUARRY, J: the spool, the jump (packets at its start and half
     way), the ARRIVAL at a planet (pinned within 110 of T_PLANET_NEAR);
  3. Tab to KEYSTONE, J: an arrival at a STATION - the local object a
     station inside ARRIVE_HU;
     (2 and 3: the generator's seed poked, in both, to one rrnav says
     ARRIVES - every jump in REGULUS crosses a zone, 18.26.1);
  4. Tab to TAILINGS with the generator's seed poked so a decision point
     INTERCEPTS (rrnav decides which seed): the drop-out, the enemy, N
     refused, thrust away, J refused DRIVE INTERDICTED (17.8.3: the line
     read), the PILGRIM's slip poked (ODDS_SLIP), J's LONG spool, the jump
     RESUMED, the arrival;
  5. Tab to LANEGATE, J, J again mid-jump: an ABORT into open space;
  6. the guest's recorder ring from the slip's poke on (the last state
     poked by hand) as an .RRC FORMAT 2 with the system record
     (rrnav.record_system): its final state is the guest's, it REPLAYS
     (rrnav.play_system) - and every checkpoint the GUEST's recorder took
     (RRST_RCK, one every 256 ticks of its segment) is the reference's
     checksum at that tick, the whole session long.

Every wait is on the guest's own state (the mailbox's sequence byte, the
debug block). Out of scope while they move: the map, the panels, the dock
screen, how markers and streaks are DRAWN (tools/rrexact.py's), F9.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusflight as RF                                  # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
SY = N.REGULUS          # RRSNF_SYS without GEN: THE REGULUS SYSTEM (18.26.5)
NPR = K["RRST_NPRIV"]
ADAPTERS = (("cga", "os8088_5150_cga_gla", 2), ("herc", "os8088_5150_herc_gla", 1))
IN_TAB, IN_NAV, IN_JUMP, IN_THR = 0x0400, 0x1000, 0x2000, 0x0040
FAILS = []


class Fail(Exception):
    pass


def say(tag, msg):
    print("regulusnav: %s: %s" % (tag, msg), flush=True)


def want(st):
    return S.pack(st) + bytes(st.nav)


def first_diff(a, b):
    return next((i for i in range(min(len(a), len(b))) if a[i] != b[i]),
                None if len(a) == len(b) else min(len(a), len(b)))


class Session(object):
    def __init__(self, m, p, fmt, tag):
        self.m, self.p, self.tag = m, p, tag
        self.g = N.guest_geom(fmt)
        self.ref = None
        self.seg = None
        self.cks = {}               # the reference's checksum at every tick
        self.nchk = self.npk = 0

    # --- the guest ----------------------------------------------------------
    def _rd(self, mm):
        seg = self.p.block()["segs"]["STATE"]
        return bytearray(mm.read(seg << 4, 8192))

    def stateb(self):
        return M.heap_read(self.m, self._rd, "the Regulus STATE segment")

    def blocks(self):
        st = self.stateb()
        return (bytes(st[:S.STATE_SIZE])
                + bytes(st[K["RRST_NAV"]:K["RRST_NAV"] + S.nvb()["SIZE"]]))

    def poke(self, off, data):
        RF._poke(self.m, self.seg, off, data)

    def mode(self):
        return self.p.block()["mode"]

    def setup(self, seed):
        RF.mailbox(self.p, K["RRMB_HOST"], 1)
        d, _ = RF.state_block(self.m, self.p)
        self.seg = d["segs"]["STATE"]
        scen = bytes([S.player_class("CORSAIR"), 0]) + struct.pack("<H", seed) + bytes(
            [K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_SYS"], 0])
        self.poke(K["RRST_SCEN"], scen)
        r = self.p.mode("SYSTEM")
        if r != 0:
            raise Fail("RRMB_MODE SYSTEM answered %04X" % r)
        RF.mailbox(self.p, K["RRMB_STEP"], 0, 1)
        self.ref = N.new_flight(SY, seed=seed)
        self.cks[self.ref.tick] = S.checksum(self.ref)
        self.check("the setup")

    # --- lockstep -----------------------------------------------------------
    def check(self, what):
        got, exp = self.blocks(), want(self.ref)
        i = first_diff(got, exp)
        if i is not None:
            nvg = N.NavView(bytearray(got[S.STATE_SIZE:]))
            nvr = N.NavView(self.ref.nav)
            raise Fail("%s: the blocks differ at %d (the NAV block from %d): "
                       "guest %s rrnav %s; NAV mode %d/%d sel %d/%d"
                       % (what, i, S.STATE_SIZE, got[i:i + 6].hex(),
                          exp[i:i + 6].hex(), nvg.mode, nvr.mode, nvg.sel,
                          nvr.sel))
        self.nchk += 1

    def step(self, word, cnt, what=""):
        """RRMB_STEP in the guest (200 ticks a command at most), the same
        ticks in the reference - spine_step's loop, written out so the
        reference's checksum is kept at EVERY tick (the recorder's
        checkpoints fall inside steps)."""
        left = cnt
        while left:
            n = min(left, 200)
            RF.mailbox(self.p, K["RRMB_STEP"], word, n, guest=120.0)
            w = word
            for _ in range(n):
                w, _, _ = N.system_tick(self.ref, SY, w)
                self.cks[self.ref.tick] = S.checksum(self.ref)
            left -= n
        self.check(what or "input %04X x %d" % (word, cnt))

    def nv(self):
        return N.NavView(self.ref.nav)

    def pose(self, W):
        self.ref.WX, self.ref.WY, self.ref.WZ = [list(v) for v in W]
        self.poke(S.offs_of("WX"), struct.pack("<9h", *W[0], *W[1], *W[2]))

    def calm(self):
        """a seed under which the jump to the selection ARRIVES, poked in
        both (before the cut: the recording starts at leg 4's poke)"""
        sd = find_seed(self.ref, intercept=False)
        self.ref.seed = sd
        self.poke(S.offs_of("seed"), struct.pack("<H", sd))

    def tab_to(self, i):
        if not self.nv().flags & N.NVF_OVERLAY:     # out of subspace the
            self.step(IN_NAV, 1, "N")               # overlay is off (17.6,
            self.step(0, 2, "N up")                 # RR_SIMVER 12): Tab
            if not self.nv().flags & N.NVF_OVERLAY:  # needs it
                raise Fail("N did not switch the overlay back on")
        for _ in range(len(SY["pois"]) + 1):
            if self.nv().sel == i:
                return
            self.step(IN_TAB, 1, "Tab")
            self.step(0, 1, "Tab up")
        raise Fail("Tab never reached POI %d" % i)

    def until(self, cond, word, most, what, chunk=8):
        n = 0
        while not cond():
            if n >= most:
                raise Fail("%s did not happen in %d ticks" % (what, most))
            self.step(word, chunk, what)
            n += chunk
        return n

    # --- the packet ---------------------------------------------------------
    def packet(self, what):
        sc = RF.scene(self.m, self.p)
        st = self.stateb()
        mode = self.mode()
        if mode == K["RRMO_JUMP"]:
            tabs = []
            for i in range(len(SY["pois"])):
                if st[NPR + 336 + i]:
                    d0, d1, d2, _, t = struct.unpack_from("<hhhHH", st, NPR + 80 + 10 * i)
                    tabs.append(([d0, d1, d2], t))
                else:
                    tabs.append(None)
            exp = N.nav_packet(self.ref, SY, self.g, "jump", tabs)
        else:
            exp = N.nav_packet(self.ref, SY, self.g, "system")
        bad = []
        if exp["bd"] is not None:
            for off, b in exp["bd"].items():
                o = K["RRSC_BD"] + off
                if bytes(sc[o:o + len(b)]) != b:
                    bad.append("backdrop +%d %s, rrnav %s"
                               % (off, sc[o:o + len(b)].hex(), b.hex()))
        # THE ARRIVED BODY FULL (REGULUS-SPEC 11.7.2, rrnav.arrived_full):
        # the backdrop HERE's, out of contact, has RRSF_FACET cleared; any
        # other keeps the option's (FAST BACKDROPS)
        if exp["bd"] is not None:
            want = 0 if exp["full"] else (K["RRSF_FACET"] if self.p.spine_read(
                K["RR_OPT_OFF"] + K["RRO_FACET"], 1)[0] else 0)
            if sc[K["RRSC_FLAGS"]] & K["RRSF_FACET"] != want:
                bad.append("RRSF_FACET %d, rrnav %d (full %d)"
                           % (bool(sc[K["RRSC_FLAGS"]] & K["RRSF_FACET"]), bool(want), exp["full"]))
        X = K["RRSNX"]
        navx = bool(sc[K["RRSC_FLAGS"]] & K["RRSF_NAVX"])
        marks = []
        if exp["marks"] is not None:
            marks = [list(struct.unpack_from("<hhBBBB", sc, X + 8 + 8 * k))
                     for k in range(sc[X])]
            if not navx or marks != exp["marks"]:
                bad.append("markers %r (NAVX %d), rrnav %r" % (marks, navx, exp["marks"]))
            if mode == K["RRMO_JUMP"] and sc[X + 1] != exp["streak"]:
                bad.append("streak flag %d, rrnav %d" % (sc[X + 1], exp["streak"]))
        elif navx:
            bad.append("RRSF_NAVX with no overlay")
        if bad:
            raise Fail("%s: the packet: %s" % (what, "; ".join(bad)))
        self.npk += 1
        return marks

    # --- the recorder -------------------------------------------------------
    def ring(self):
        st = self.stateb()
        R = K["RRST_REC"]
        if st[R + K["RRSR_FLAGS"]] & 1:
            raise Fail("the recorder ring is FULL (RRSRF_FULL)")
        n = struct.unpack_from("<H", st, R + K["RRSR_N"])[0]
        ticks = struct.unpack_from("<H", st, R + K["RRSR_TICKS"])[0]
        t0 = struct.unpack_from("<H", st, R + K["RRSR_T0"])[0]
        nck = struct.unpack_from("<H", st, R + K["RRSR_NCK"])[0]
        words = []
        for i in range(n):
            hold, w = struct.unpack_from("<BH", st, R + K["RRSR_DATA"] + 3 * i)
            words += [w] * hold
        cks = [struct.unpack_from("<H", st, K["RRST_RCK"] + 2 * i)[0]
               for i in range(nck)]
        return words, ticks, t0, cks


def name(i):
    return SY["pois"][i]["name"]


def find_seed(st0, intercept=True):
    """A generator seed under which the jump to the selection is intercepted
    (or, intercept False, ARRIVES: every jump in REGULUS crosses a zone,
    18.26.1) - the reference decides."""
    for sd in range(1, 4000):
        st = S.unpack_start(S.pack_start(st0))
        st.seed = sd
        N.spine_step(st, SY, IN_JUMP, 1)
        for _ in range(800):
            N.spine_step(st, SY, 0, 1)
            nv = N.NavView(st.nav)
            if nv.mode == N.NM_DROP:
                if (nv.here == 0xFF) == intercept:
                    return sd
                break
    raise Fail("no seed intercepts the jump to POI %d" % N.NavView(st0.nav).sel)


def session(s, tag, shot):
    s.setup(5)
    s.step(0, 2, "the first ticks")
    # 1 the overlay and the reach proof, live
    s.step(IN_NAV, 1, "N")
    s.step(0, 2, "N up")
    nv = s.nv()
    if not nv.flags & N.NVF_OVERLAY:
        raise Fail("N did not switch the overlay on")
    shot("1-overlay")
    s.packet("the overlay on")
    dirs = N.poi_dirs(SY, nv.P, nv.items())
    direct = twins = 0
    for i, d in enumerate(dirs):
        if d is None:
            continue
        s.pose(N.look_at(d))
        s.step(0, 7, "the nose on %s" % name(i))
        sel = s.nv().sel
        marks = s.packet("the nose on %s" % name(i))
        if not any(mk[5] == i + 1 and mk[3] in (N.MK_SQUARE, N.MK_SELECT)
                   for mk in marks):
            raise Fail("the nose on %s: no square for it in %r" % (name(i), marks))
        if sel == i:
            direct += 1
        elif sel != 0xFF and N.dot14(dirs[sel], d) >= N.COS_STEAL:
            twins += 1
        else:
            raise Fail("the nose on %s selected %d" % (name(i), sel))
    if direct + twins < 6:
        raise Fail("the reach proof saw %d POIs - too few to mean anything"
                   % (direct + twins))
    say(tag, "the reach proof, live: %d POIs squared, %d selected directly, "
        "%d by a twin" % (direct + twins, direct, twins))
    # 2 QUARRY: a planet
    s.tab_to(4)
    s.calm()
    s.step(IN_JUMP, 1, "J")
    if s.nv().mode != N.NM_SPOOL:
        raise Fail("J did not spool (NAV mode %d)" % s.nv().mode)
    n = s.until(lambda: s.nv().mode == N.NM_JUMP, 0, 400, "the spool to end", 4)
    if s.mode() != K["RRMO_JUMP"]:
        raise Fail("the jump began and the spine's mode is %d, not JUMP" % s.mode())
    s.packet("the jump begins")
    jn = s.nv().jn
    s.step(0, jn // 2, "half the jump")
    s.packet("half way to QUARRY")
    shot("2-jump-half")
    s.until(lambda: s.nv().mode != N.NM_JUMP, 0, jn, "the arrival at QUARRY", 8)
    s.until(lambda: s.nv().mode == N.NM_AREA, 0, 40, "the drop-out", 2)
    nv = s.nv()
    it0 = nv.items()[0]
    if nv.here != 4 or it0["i"] != 4 or it0["t"] < N.T_PLANET_NEAR - 110:
        raise Fail("at QUARRY: here %d, first item %r" % (nv.here, it0))
    s.step(0, 3)
    if s.mode() != K["RRMO_SYSTEM"]:
        raise Fail("arrived and the spine's mode is %d, not SYSTEM" % s.mode())
    s.packet("at QUARRY")
    shot("3-at-gorse")
    say(tag, "QUARRY: a spool of %d ticks, a jump of %d, the planet pinned at "
        "t %d" % (n, jn, it0["t"]))
    # 3 KEYSTONE: a station
    s.step(0, N.CHARGE_T, "the drive charging")
    s.tab_to(3)
    s.calm()
    s.step(IN_JUMP, 1, "J")
    s.until(lambda: s.nv().mode == N.NM_JUMP, 0, 400, "the spool to end", 4)
    s.until(lambda: s.nv().mode == N.NM_AREA, 0, 600, "the arrival at KEYSTONE", 8)
    st = s.ref
    if s.nv().here != 3 or st.lkind != N.K_STATION or st.L[2] >> 8 > N.ARRIVE_HU:
        raise Fail("at KEYSTONE: here %d, the local object %d at %r"
                   % (s.nv().here, st.lkind, st.L))
    s.step(0, 3)
    s.packet("at KEYSTONE")
    shot("4-at-refinery")
    say(tag, "KEYSTONE: the local object a station (model %d) %d hu ahead"
        % (st.lmodel, st.L[2] >> 8))
    # 4 TAILINGS: an interception, forced by the seed
    s.step(0, N.CHARGE_T, "the drive charging")
    s.tab_to(5)
    seed = find_seed(s.ref)
    s.ref.seed = seed
    s.poke(S.offs_of("seed"), struct.pack("<H", seed))
    s.cut = (s.ring()[1], S.unpack_start(S.pack_start(s.ref)))
    s.step(IN_JUMP, 1, "J")
    s.until(lambda: s.nv().mode == N.NM_JUMP, 0, 400, "the spool to end", 4)
    s.until(lambda: s.nv().mode != N.NM_JUMP, 0, 600, "the interception", 4)
    s.step(0, 2)
    st = s.ref
    if not st.flags & S.SF_ENEMY or s.nv().here != 0xFF:
        raise Fail("no interception on the way to TAILINGS (flags %02X)" % st.flags)
    say(tag, "INTERCEPTED (seed %04X): a %s %d hu out"
        % (seed, next((n for n, d in S.ENEMY_SHIPS.items() if d['model'] == st.estat.model), st.estat.model), st.range))
    s.until(lambda: s.nv().mode == N.NM_AREA, 0, 40, "the drop-out", 2)
    s.packet("the fight")
    shot("5-intercepted")
    s.step(IN_NAV, 1, "N in contact (refused: NAV OFFLINE)")
    s.step(IN_THR, 60, "run: thrust")
    # THE INTERDICTION (RR_SIMVER 57, REGULUS-SPEC 17.8.3): the interceptor
    # not yet inside ESCAPE_HU, J is refused - DRIVE INTERDICTED on the line
    s.step(IN_THR, N.CHARGE_T, "the drive charging")
    if s.ref.flags & S.SF_CLOSE:
        raise Fail("the interceptor closed before the J (range %d)" % s.ref.range)
    s.step(IN_THR | IN_JUMP, 1, "J: INTERDICTED")
    sc = RF.scene(s.m, s.p)
    nt = bytes(sc[K["RRSI"] + K["RRSI_NOTET"]:K["RRSI"] + K["RRSI_NOTET"] + K["RRSI_NOTEN"]])
    nt = nt.split(b"\0")[0].decode("ascii", "replace")
    if s.nv().mode != N.NM_AREA or nt != N.INTD_TEXT:
        raise Fail("J at a fresh interceptor %d hu out: NAV mode %d, the line %r (want "
                   "AREA and %r)" % (s.ref.range, s.nv().mode, nt, N.INTD_TEXT))
    shot("5b-interdicted")
    say(tag, "INTERDICTED at %d hu: J refused, the line %r" % (s.ref.range, nt))
    s.step(IN_THR, 1, "J up")
    # ...and THE PILGRIM'S SLIP (the odds byte's ODDS_SLIP, poked in both):
    # J's long spool through it. The recording is cut again here, the
    # poke in its start state
    o = K["RRST_NAV"] + S.nvb()["ODDS"]
    s.ref.nav[S.nvb()["ODDS"]] |= N.ODDS_SLIP
    s.poke(o, bytes([s.ref.nav[S.nvb()["ODDS"]]]))
    s.check("the slip poked")
    s.cut = (s.ring()[1], S.unpack_start(S.pack_start(s.ref)))
    s.step(IN_THR | IN_JUMP, 1, "J: the long spool")
    if s.nv().mode != N.NM_SPOOL or not s.nv().flags & N.NVF_LONG:
        s.step(IN_THR, N.CHARGE_T, "the drive charging")
        s.step(IN_THR | IN_JUMP, 1, "J: the long spool")
    if s.nv().mode != N.NM_SPOOL or not s.nv().flags & N.NVF_LONG:
        raise Fail("no long spool (NAV mode %d, range %d)" % (s.nv().mode, s.ref.range))
    nsp = 0
    while s.nv().mode == N.NM_SPOOL:
        s.step(IN_THR, 1, "the long spool")
        nsp += 1
        if nsp > 400:
            raise Fail("the long spool never ended")
    if s.nv().mode != N.NM_JUMP:
        raise Fail("the escape failed (NAV mode %d)" % s.nv().mode)
    say(tag, "ESCAPED: a long spool of %d ticks, the jump RESUMED (%d ticks)"
        % (nsp, s.nv().jn))
    s.until(lambda: s.nv().mode == N.NM_AREA, 0, 700, "the arrival at TAILINGS", 8)
    if s.nv().here != 5:
        raise Fail("not at TAILINGS (here %d)" % s.nv().here)
    # 5 LANEGATE, aborted
    s.step(0, N.CHARGE_T, "the drive charging")
    s.tab_to(7)
    s.step(IN_JUMP, 1, "J")
    s.until(lambda: s.nv().mode == N.NM_JUMP, 0, 400, "the spool to end", 4)
    s.step(0, 100, "into the jump")
    s.step(IN_JUMP, 1, "J: ABORT")
    s.until(lambda: s.nv().mode == N.NM_AREA, 0, 40, "the drop-out", 2)
    if s.nv().here != 0xFF:
        raise Fail("the abort left here %d, not open space" % s.nv().here)
    s.step(0, 4)
    s.packet("open space")
    shot("6-open-space")
    say(tag, "ABORTED into open space at %r su" % (s.nv().P,))
    # 6 the recording
    words, ticks, t0, cks = s.ring()
    at, start = s.cut
    data, fin = N.record_system(start, words[at:], SY)
    if S.checksum(fin) != S.crc16(s.blocks()):
        raise Fail("the recording's last state is not the guest's")
    ok, msg, _ = N.play_system(data)
    if not ok:
        raise Fail("the .RRC does not replay: %s" % msg)
    h = S.parse_rrc(data)           # (raises unless it is format 2)
    if h["sysrec"] != N.record_bytes(SY):
        raise Fail("the recording's system record is not REGULUS'")
    bad = [(n, c, s.cks.get(t0 + 256 * (n + 1)))
           for n, c in enumerate(cks) if s.cks.get(t0 + 256 * (n + 1)) != c]
    if not cks or bad:
        raise Fail("the guest recorder's %d checkpoints against the reference's "
                   "checksums: %s" % (len(cks), bad or "none taken"))
    say(tag, "%d steps equal, %d packets equal; the ring's %d ticks from the "
        "slip poke as an .RRC format 2 (%d bytes): %s; the guest's %d "
        "checkpoints are the reference's" % (s.nchk, s.npk, len(words) - at,
                                              len(data), msg, len(cks)))


def one(tag, machine, fmt):
    with os88ui.boot(RF.SYSIMG, apps=RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["frames"] > 0, "the door", 40.0)
        p.wait_ticks(9)

        def shot(nm):
            RF.shot(m, tag, nm)
        s = Session(m, p, fmt, tag)
        try:
            session(s, tag, shot)
        except Fail as e:
            raise Fail("%s: %s (tick %d)" % (tag, e, s.ref.tick if s.ref else -1))
        RF.mailbox(p, K["RRMB_HOST"], 0)


def main():
    need(RF.SYSIMG)
    need(RF.GAMEIMG)
    only = sys.argv[1:] or [a[0] for a in ADAPTERS]
    for tag, machine, fmt in ADAPTERS:
        if tag not in only:
            continue
        try:
            one(tag, machine, fmt)
        except (Fail, M.MartyError, rrprobe.ProbeError, os88ui.UIError) as e:
            FAILS.append(str(e))
            print("regulusnav: FAIL %s" % e, flush=True)
    if FAILS:
        print("regulusnav: %d FAILED" % len(FAILS))
        sys.exit(1)
    print("regulusnav: ok (%s)" % ", ".join(only))


if __name__ == "__main__":
    main()
