#!/usr/bin/env python3
"""t_regulus_navmod - Regulus Run's ASSEMBLED NAV module (build's rrnav.bin)
equals the reference's `rrnav.nav_tick` and `nav_packet` over fuzzed
sessions, on an 8086 emulated by unicorn (REGULUS-SPEC 17.7 and 17.9, in
docs/REGULUS-SPEC.md; docs/plans/completed/REGULUS-NAV-PLAN.md 11.1).

Host only (unicorn), no MartyPC: the module is a flat real-mode image with a
header (RRH_*), a context block (RRC_*) and a verb table, and it reaches the
spine only through RRC_SVC - so it can run alone. The harness lays it at a
paragraph with its bss, points its context at a STATE, a SCENE and a spine
of its own (the service entry an `int 80h; retf 2` the hook answers:
RRSV_SETINP the word FLT is to fly by, RRSV_MODEREQ the mode row asked for,
RRSV_KEY no key, RRSV_TONE counted), and calls the verbs as the spine does:

  * the setup: RRSNF_SET | RRSNF_NEW | RRSNF_SYS in the scenario, RRV_INIT
    and one RRV_M_TICK, then the simulation block is rrnav.new_flight's
    (FLT is not here: its tick is rrsim.tick on both sides, which
    tests/regulusflight.py holds equal to the guest's FLT);
  * EVERY TICK of a fuzzed session (waits, turns and thrust in every
    combination, N, Tab, J, Enter), on both sides: NAV's tick (the guest's
    RRV_M_TICK against rrnav.nav_tick), the word FLT is to fly by and the
    mode row asked for compared, then rrsim.tick on both - and the two
    blocks (the simulation's and the NAV block) equal BYTE FOR BYTE;
  * after every tick a FRAME (RRV_M_FRAME, over a packet FLT left with no
    backdrop) and its SCENE against rrnav.nav_packet: the backdrop fields,
    RRSF_NAVX, the marker list and, in a jump, the streak flag;
  * THE SUBJECT FULL (REGULUS-SPEC 11.7.2): FAST BACKDROPS on (the
    spine's record, FLT's flags), every frame with a backdrop its
    RRSF_FACET rrnav.arrived_full's - cleared for the SUBJECT's (HERE, else
    the jump's DESTINATION) out of contact, kept for any other, kept for
    the subject at an interception's drop-out - and at the arrival at GORSE
    the same frame with SF_ENEMY poked in, FAST again; and its PREMISE, every tick: an enemy
    present only with here FFh (a fight never begins at a POI); RED ARMS: the reference drawing every
    body FULL, the reference keeping the subject FULL in contact, the
    reference drawing a jump's destination FAST, and the MODULE with
    nv_full's contact test gone each part;
  * per adapter geometry (CGA's view and Hercules', RRG_FMT 2 and 1), two
    seeds each; the session must have DEPARTED, ARRIVED or ABORTED and been
    INTERCEPTED somewhere, and drawn markers, or it compared too little;
  * THE LADDERS (RR_SIMVER 42, REGULUS-SPEC 19.9.4): sessions with KESTREL's
    record at danger tiers 0, 3 and 6 (its byte 13 poked, the reference's
    `tier` the same), so each band's cells are taken - the guest's spawn
    record (the class, SPAWN_LIV) equal to rrnav.pick_enemy's, several
    classes and a livery among them; RED ARM: the reference picking the
    other candidate of each cell must part from the guest;
  * A SKIRMISH IS ONLY ITS FIGHT (RR_SIMVER 71, REGULUS-SPEC 18.26.5):
    FSF_SKIRM set, a session's jumps - the forced one under a seed that is
    intercepted outside a skirmish - meet no interception, NAV equal to
    rrnav; RED ARMS: rrnav.SKIRM_RULE off, and the module's FSF_SKIRM test
    flipped;
  * NO DROP-OUT EARLY (RR_SIMVER 83, 17.8.5): the sessions' jumps roll from
    rrnav.jump_min; RED ARM: the reference with the rule before (MIN_RULE
    off) parts;
  * RED ARM: the same module with its cosine table (nv_cosq, the packed
    runs `rrnav.py emit` wrote) every base word past the first off by 40 must DIVERGE from the reference
    within the session - the harness can fail.

This is NAV in isolation: the spine's scheduling, FLT and R3D are
tests/regulusflight.py's and the MartyPC lockstep's (tests/regulusnav.py).
"""
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR  # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_EFLAGS, UC_X86_REG_BX,  # noqa: E402
                               UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_DX,
                               UC_X86_REG_ES, UC_X86_REG_IP, UC_X86_REG_SP,
                               UC_X86_REG_SS)

K = rrprobe.K
SY = N.KESTREL
MOD, STATE, SCENE, SPINE, STK = 0x1000, 0x3000, 0x5000, 0x6000, 0x7000
NPR = K["RRST_NPRIV"]
TICKS = 2500
SEEDS = (1, 2)
# (fmt, view w, view h, fx, fy) as the guest's VID sets them for NAV
GEO = {"cga": (2, 256, 128, 256, 213), "herc": (1, 448, 208, 448, 289)}


class Host(object):
    """rrnav.bin in unicorn's 8086 with a spine of the harness's own."""

    def __init__(self, img, adapter):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_16)
        mu.mem_map(0, 1 << 20)
        bss = struct.unpack_from("<H", img, K["RRH_BSS"])[0]
        mu.mem_write(MOD << 4, img + bytes(bss + 64))
        ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
        self.verbs = [struct.unpack_from("<H", img, K["RRH_VERBS"] + 2 * v)[0]
                      for v in range(img[K["RRH_NVERBS"]])]
        c = (MOD << 4) + ctx
        mu.mem_write(c, struct.pack("<HHHHHHHH", STATE, SCENE, 0, 0, 0,
                                    0, SPINE, SPINE))   # RRC_SVC = SPINE:0
        fmt, vw, vh, fx, fy = GEO[adapter]
        g = bytearray(K["RRG_SIZE"])
        g[K["RRG_MODE"]] = 4
        g[K["RRG_FMT"]] = fmt
        for name, v in (("RRG_VW", vw), ("RRG_VH", vh), ("RRG_FX", fx),
                        ("RRG_FY", fy)):
            struct.pack_into("<H", g, K[name], v)
        mu.mem_write(c + K["RRC_GEOM"], bytes(g))
        # the service entry: int 80h (the hook), retf 2; the return lands
        # on a nop at SPINE:10h, where emu_start stops
        mu.mem_write(SPINE << 4, bytes([0xCD, 0x80, 0xCA, 0x02, 0x00]))
        mu.mem_write((SPINE << 4) + 0x10, bytes([0x90]))
        # FAST BACKDROPS on (5.3, the 8088-class default): a jump's packet
        # takes it from the record (nv_pkflg), a SYSTEM frame's from FLT's
        # flags, which frame() sets - so 11.7.2's FULL is a clear seen
        mu.mem_write((SPINE << 4) + K["RR_OPT_OFF"] + K["RRO_FACET"], b"\x01")
        mu.hook_add(UC_HOOK_INTR, self._svc)
        self.inp, self.reqs, self.tones = None, [], 0
        self.mode = K["RRMO_SYSTEM"]

    def _svc(self, uc, intno, ud):
        ax = uc.reg_read(UC_X86_REG_AX)
        ah, al = ax >> 8, ax & 0xFF
        if ah == K["RRSV_SETINP"]:
            self.inp = uc.reg_read(UC_X86_REG_BX)
        elif ah == K["RRSV_MODEREQ"]:
            self.reqs.append(al)
        elif ah == K["RRSV_KEY"]:
            uc.reg_write(UC_X86_REG_AX, 0)
        elif ah == K["RRSV_TONE"]:
            self.tones += 1
        elif ah == K["RRSV_RUNRAM"]:    # (23.14.1) no RUN'S RAM here: CF=1, so
            uc.reg_write(UC_X86_REG_EFLAGS,     # NAV's encounters and the
                         uc.reg_read(UC_X86_REG_EFLAGS) | 1)    # missions' log
            # (ne_pool, ms_ram) stand down instead of writing through
            # whatever ES the call left

    def call(self, verb, ax=0, dx=0):
        mu = self.mu
        mu.mem_write((SPINE << 4) + K["RR_DBG_OFF"] + K["RRDB_MODE"],
                     bytes([self.mode]))
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, 0xFFF0 - 4)
        mu.mem_write((STK << 4) + 0xFFF0 - 4, struct.pack("<HH", 0x10, SPINE))
        for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, MOD),
                     (UC_X86_REG_ES, 0), (UC_X86_REG_AX, ax),
                     (UC_X86_REG_DX, dx), (UC_X86_REG_IP, self.verbs[verb])):
            mu.reg_write(r, v)
        mu.emu_start((MOD << 4) + self.verbs[verb], (SPINE << 4) + 0x10,
                     count=5000000)

    def state(self):
        return bytearray(self.mu.mem_read(STATE << 4, 8192))

    def set_state(self, b):
        self.mu.mem_write(STATE << 4, bytes(b))

    def scene(self):
        return bytearray(self.mu.mem_read(SCENE << 4, 2048))


def put_sim(h, st):
    b = h.state()
    b[:S.STATE_SIZE] = S.pack(st)
    b[K["RRST_NAV"]:K["RRST_NAV"] + len(st.nav)] = st.nav
    h.set_state(b)


def get_sim(h):
    b = h.state()
    st = S.unpack_into(S.Rec(S.STATE), S.STATE, bytes(b[:S.STATE_SIZE]))
    st.nav = bytearray(b[K["RRST_NAV"]:K["RRST_NAV"] + S.nvb()["SIZE"]])
    return st


def want(st):
    return S.pack(st) + bytes(st.nav)


def first_diff(a, b):
    return next((i for i in range(min(len(a), len(b))) if a[i] != b[i]),
                None if len(a) == len(b) else min(len(a), len(b)))


def start(img, adapter, seed, fuel=None, odds=0, skirm=False):
    h = Host(img, adapter)
    b = h.state()
    b[K["RRST_SCEN"] + K["RRSN_FLAGS"]] = (K["RRSNF_SET"] | K["RRSNF_NEW"]
                                           | K["RRSNF_SYS"])
    h.set_state(b)
    h.call(K["RRV_INIT"])
    h.call(K["RRV_M_TICK"], 0)
    ref = N.new_flight(SY, seed=seed)
    if fuel is not None:                # (F1) a run's tanks: they COUNT
        N.fuel_set(ref, 2, fuel[0], fuel[1])
    N.NavView(ref.nav).odds = odds      # (RR_SIMVER 50, 12.7.12: the fit's)
    if skirm:                           # (RR_SIMVER 71, 18.26.5) SETUP's
        ref.flags |= S.SF_SKIRM         # QUICK SKIRMISH: FLT's FSF_SKIRM
    put_sim(h, ref)
    b = h.state()
    b[K["RRST_SCEN"] + K["RRSN_FLAGS"]] = K["RRSNF_SET"] | K["RRSNF_SYS"]
    rec = bytearray(N.system_bytes(SY))         # (the ladders' legs: SY's
    rec[13] = SY.get("tier", 0)                 # record - its rows - its
    rec[14] = SY.get("faction", 0)              # tier and its holder)
    b[K["RRST_SYS"]:K["RRST_SYS"] + len(rec)] = rec
    h.set_state(b)
    return h, ref


def frame(h, ref, g, stats, held=None):
    """RRV_M_FRAME over FLT's packet with no backdrop; -> [what differs]."""
    sc = h.scene()
    sc[K["RRSC_FLAGS"]] = K["RRSF_EXT"] | K["RRSF_FACET"]  # (FLT's, FAST
    sc[K["RRSC_BD"]] = 0                                    # BACKDROPS on)
    h.mu.mem_write(SCENE << 4, bytes(sc))
    stb = h.state()
    h.call(K["RRV_M_FRAME"], 0, 0)
    sc = h.scene()
    # the frame's direction table (the tick's cosmetic round robin of true
    # skies, read off the guest): a jump's packet needs it, and since N6 so
    # does a SYSTEM frame in a DROP-OUT (the pinned body's disc as the jump
    # drew it, rrnav.nav_packet)
    tabs = []
    for i in range(len(SY["pois"])):
        if stb[NPR + 336 + i]:
            d0, d1, d2, _, t = struct.unpack_from("<hhhHH", stb,
                                                  NPR + 80 + 10 * i)
            tabs.append(([d0, d1, d2], t))
        else:
            tabs.append(None)
    if h.mode == K["RRMO_JUMP"]:
        exp = N.nav_packet(ref, SY, g, "jump", tabs)
        stats["jump frames"] += 1
    else:
        exp = N.nav_packet(ref, SY, g, "system", tabs, held=held)
        stats["system frames"] += 1
        if N.NavView(ref.nav).mode == N.NM_DROP:
            stats["drop frames"] = stats.get("drop frames", 0) + 1
    bad = []
    if N.NavView(ref.nav).flags & N.NVF_FUEL:   # (F1) the fuel instruments
        fi = tuple(sc[K["RRSX"] + K["RRSX_JFUEL"]:K["RRSX"] + K["RRSX_JFUEL"] + 4])
        if fi != N.fuel_inst(ref, SY):
            bad.append("fuel instruments %r, rrnav %r" % (fi, N.fuel_inst(ref, SY)))
        stats["fuel frames"] = stats.get("fuel frames", 0) + 1
        stats["slow frames"] = stats.get("slow frames", 0) + (fi[3] >> 1 & 1)
    if exp["bd"] is not None:
        stats["backdrops"] += 1
        for off, b in exp["bd"].items():
            o = K["RRSC_BD"] + off
            if bytes(sc[o:o + len(b)]) != b:
                bad.append("backdrop +%d %s, rrnav %s" % (off, sc[o:o + len(b)].hex(),
                                                          b.hex()))
        # THE SUBJECT FULL (REGULUS-SPEC 11.7.2, rrnav.arrived_full): HERE's
        # backdrop, else the DESTINATION's (a jump's zoom), out of contact
        # clears RRSF_FACET; any other keeps it
        fast = bool(sc[K["RRSC_FLAGS"]] & K["RRSF_FACET"])
        if fast == exp["full"]:
            bad.append("RRSF_FACET %d, rrnav full %d" % (fast, exp["full"]))
        k = "full frames" if exp["full"] else "fast frames"
        stats[k] = stats.get(k, 0) + 1
        if h.mode == K["RRMO_JUMP"] and exp["full"]:
            stats["jump full frames"] = stats.get("jump full frames", 0) + 1
        if ref.flags & S.SF_ENEMY:      # (the interception's drop-out: the
            stats["contact backdrops"] = stats.get("contact backdrops", 0) + 1  # subject FAST)
    elif sc[K["RRSC_BD"]]:
        bad.append("backdrop kind %d, rrnav none" % sc[K["RRSC_BD"]])
    navx = bool(sc[K["RRSC_FLAGS"]] & K["RRSF_NAVX"])
    X = K["RRSNX"]
    if exp["marks"] is None:
        if navx:
            bad.append("RRSF_NAVX with no overlay")
    else:
        stats["markers"] += len(exp["marks"])
        got = [list(struct.unpack_from("<hhBBBB", sc, X + 8 + 8 * k))
               for k in range(sc[X])]
        if not navx or got != exp["marks"]:
            bad.append("markers %r (NAVX %d), rrnav %r" % (got, navx, exp["marks"]))
        if h.mode == K["RRMO_JUMP"] and sc[X + 1] != exp["streak"]:
            bad.append("streak %d, rrnav %d" % (sc[X + 1], exp["streak"]))
    return bad


def contact_frame(h, ref, g, stats, tick):
    """11.7.2's CONTACT half: at an arrived body whose backdrop is drawn
    FULL, the same frame with an enemy present (SF_ENEMY poked into both
    blocks, then put back) - FAST again, the guest's flag rrnav's. A fight
    never begins at a POI (17.8: only an interception spawns, and here is
    FFh then), so this is the rule held by construction, not a path the
    session can reach"""
    nvr = N.NavView(ref.nav)
    it = N.nav_pick(ref, SY)
    if nvr.here == 0xFF or it is None or it["i"] != nvr.here:
        return
    gst, keep = get_sim(h), ref.flags
    for st in (gst, ref):
        st.flags |= S.SF_ENEMY
    put_sim(h, gst)
    exp_full = N.arrived_full(ref, it["i"])
    bad = frame(h, ref, g, stats)
    gst = get_sim(h)
    gst.flags &= ~S.SF_ENEMY & 0xFF
    ref.flags = keep
    put_sim(h, gst)
    if exp_full:
        bad.append("rrnav.arrived_full says FULL in contact")
    if bad:
        raise Part(tick, "an arrived body in CONTACT: %s" % "; ".join(bad))
    stats["contact at here"] = stats.get("contact at here", 0) + 1


NE_HDIR, NE_HOLD = K["RRST_NAV"] + 134 + 30, K["RRST_NAV"] + 134 + 36   # (rrnavq.inc)


def held_frame(h, ref, g, stats, tick):
    """THE HELD PLACE's frame (REGULUS-SPEC 23.4.3; rrenc.inc ne_fire): at
    SHOALS (a belt, the local object a prop) with a ship present, NE_HOLD
    and NE_HDIR poked as a fire leaves them (the nose at the fire): the
    backdrop is the place's FORM along that direction (SHOALS given a belt's
    form, 12, in both records for the frame) - rrnav.nav_packet(held=);
    with NO form the area's pick, as without. RED ARM: the reference not
    told of the hold must part from the guest"""
    nvr = N.NavView(ref.nav)
    if nvr.here != 6:
        raise Part(tick, "the held frame's premise: HERE %d, not SHOALS" % nvr.here)
    d = [ref.WX[2], ref.WY[2], ref.WZ[2]]
    gst, keep = get_sim(h), ref.flags
    for st in (gst, ref):
        st.flags |= S.SF_ENEMY
    put_sim(h, gst)
    rec = K["RRST_SYS"] + 16 + 16 * 6 + 15
    for form in (12, 0):
        b = h.state()
        b[rec] = form
        b[NE_HOLD] = 7
        b[NE_HDIR:NE_HDIR + 6] = struct.pack("<3h", *d)
        h.set_state(b)
        SY["pois"][6]["form"] = form
        try:
            bad = frame(h, ref, g, stats, held=(6, d))
            red = bool(frame(h, ref, g, stats)) if form else True
        finally:
            SY["pois"][6].pop("form", None)
        if bad:
            raise Part(tick, "a HELD place (form %d): %s" % (form, "; ".join(bad)))
        if not red:
            raise Part(tick, "RED ARM: the reference with no hold agrees with the held frame")
        stats["held frames, form %d" % form] = stats.get("held frames, form %d" % form, 0) + 1
    b = h.state()
    b[rec] = 0
    b[NE_HOLD] = 0
    h.set_state(b)
    gst = get_sim(h)
    gst.flags &= ~S.SF_ENEMY & 0xFF
    ref.flags = keep
    put_sim(h, gst)


def parley_kind(st):
    """The spawn record NAV left: None when its row cannot parley
    (rrnav.PARLEY), else whether it does (SPAWN_PARLEY: RR_SIMVER 39's
    chance, the seed's low byte under PARLEY_ODDS)"""
    o = S.nvb()["SPAWN"]
    prof, fac = st.nav[o + 2], st.nav[o + 3] & S.SPAWN_FMASK
    slot = prof & ~S.SPAWN_PARLEY & 0xFF    # (RR_SIMVER 42: the ship byte is the
    if slot not in N.PARLEY.get(fac, ()):   # ladder's class; every table's rows
        return None                         # author profile = slot, rrgal ENC_BASE)
    return bool(prof & S.SPAWN_PARLEY)


def intercept_seed(st0, want=None, odecide=False):
    """A generator seed under which a J now is intercepted (the reference
    decides; tests/regulusnav.py's find_seed), or None. `want` True/False:
    an interception by a row that can parley, and does / does not.
    `odecide` (12.7.12): one the block's ODDS decide - the same seed with
    the odds byte 0 is not intercepted there"""
    def drop(sd, bare):
        st = S.unpack_start(S.pack_start(st0))
        st.seed = sd
        if bare:
            N.NavView(st.nav).odds = 0
        N.spine_step(st, SY, 0x2000, 1)
        for k in range(800):
            N.spine_step(st, SY, 0, 1)
            nv = N.NavView(st.nav)
            if nv.mode == N.NM_AREA and k > 8:
                return None                     # J refused: no seed helps
            if nv.mode == N.NM_DROP:
                return st
        return False
    for sd in range(1, 4000 if want is not None or odecide else 1000):
        st = drop(sd, False)
        if st is None:
            return None
        if st is not False and N.NavView(st.nav).here == 0xFF and (want is None or parley_kind(st) is want):
            if odecide:
                sb = drop(sd, True)
                if sb and N.NavView(sb.nav).here == 0xFF:
                    continue                    # (intercepted without them too)
            return sd
    return None


class Part(Exception):
    """The guest and the reference parted: (tick, what)."""


def intd_probe(step, nv, h, ref, stats, box):
    """(RR_SIMVER 57, REGULUS-SPEC 17.8.3) THE INTERDICTION, at the drop-out
    of an interception straight to the fight: the drive charged, J - refused
    DRIVE INTERDICTED (the guest's message line says so) unless the odds
    byte's ODDS_SLIP (the PILGRIM) lets the long spool start; then the
    interceptor flown to until it CLOSES (SF_CLOSE) and J again - the natural
    jam's DRIVE JAMMED now, the interdiction over. Both sides tick through
    `step`, so every block is compared as well."""
    def has_hostile():
        return S.SF_ENEMY & ref.flags and not ref.flags & S.SF_CIVIL
    if not has_hostile() or ref.flags & S.SF_CLOSE or ref.ai in (S.AI_HOLD, S.AI_FLEE):
        stats["intd unmet"] = stats.get("intd unmet", 0) + 1
        return
    step(0, N.CHARGE_T)
    if ref.flags & S.SF_CLOSE or not has_hostile():
        stats["intd unmet"] = stats.get("intd unmet", 0) + 1
        return
    slip = N.NavView(ref.nav).odds & N.ODDS_SLIP
    step(0x2000, 1)
    ev = box["ev"]
    note = bytes(h.scene()[K["RRSI"] + K["RRSI_NOTET"]:K["RRSI"] + K["RRSI_NOTET"] + 20])
    note = note.split(b"\0")[0].decode("ascii", "replace")
    if slip:
        if nv().mode == N.NM_SPOOL and nv().flags & N.NVF_LONG and not ev.refuse:
            stats["slipped"] = stats.get("slipped", 0) + 1
        return
    if ev.refuse == N.RF_JAMMED and ev.intd and nv().mode == N.NM_AREA:
        stats["interdicted"] = stats.get("interdicted", 0) + 1
        if note == N.INTD_TEXT:
            stats["intd note"] = stats.get("intd note", 0) + 1
    n = 0
    while n < 3000 and has_hostile() and not ref.flags & S.SF_CLOSE:
        step(0x0001 if n & 64 else 0, 8)            # (a turn now and then: the
        n += 8                                      # interceptor flies to us)
    if has_hostile() and ref.flags & S.SF_CLOSE:
        step(0x2000, 1)
        ev = box["ev"]
        if ev.refuse == N.RF_JAMMED and not ev.intd:
            stats["closed, jammed"] = stats.get("closed, jammed", 0) + 1


def session(img, adapter, seed, ticks, stats, fuel=None, pwant=None, red=False, odds=0,
            odecide=False, intd=False, skirm=False):
    """A fuzzed session, then a directed tail (Tab to a planet and a
    station, J, the arrival uninterrupted) -> None, or (tick, what
    differed). `fuel`: (jump, subspace) - the tanks counting (F1), so the
    jumps spend, start past the tank (F2: SUB FUEL TOO LOW) and run dry -
    the roll and its event (17.8.2) - on the way."""
    rnd = random.Random(seed)
    h, ref = start(img, adapter, seed, fuel, odds, skirm)
    g = N.guest_geom(GEO[adapter][0])
    box = {"tick": 0}

    def step(inp, cnt):
        for _ in range(cnt):
            tick = box["tick"]
            h.inp, h.reqs = None, []
            h.call(K["RRV_M_TICK"], inp)
            w = h.inp if h.inp is not None else inp
            gst = get_sim(h)
            out, ev = N.nav_tick(ref, SY, inp)
            box["ev"] = ev
            if w != out:
                raise Part(tick, "input %04X: NAV flies FLT by %04X, rrnav %04X"
                           % (inp, w, out))
            if (ev.mode is not None) != bool(h.reqs) or (h.reqs and h.reqs[0] != ev.mode):
                raise Part(tick, "input %04X: mode rows asked %r, rrnav %r"
                           % (inp, h.reqs, ev.mode))
            dd = first_diff(want(gst), want(ref))
            if dd is not None:
                nvg, nvr = N.NavView(gst.nav), N.NavView(ref.nav)
                raise Part(tick, "input %04X: the blocks differ at %d (the NAV "
                           "block from %d): guest %s rrnav %s; NAV mode %d/%d "
                           "sel %d/%d" % (inp, dd, S.STATE_SIZE,
                                          want(gst)[dd:dd + 6].hex(),
                                          want(ref)[dd:dd + 6].hex(), nvg.mode,
                                          nvr.mode, nvg.sel, nvr.sel))
            if ev.event:
                stats[ev.event[0]] = stats.get(ev.event[0], 0) + 1
                if ev.event[0] == "intercept":
                    k = {None: "no parley row", True: "parley",
                         False: "straight to the fight"}[parley_kind(ref)]
                    stats[k] = stats.get(k, 0) + 1
                    sb = ref.nav[S.nvb()["SPAWN"] + 1]      # (the ladder's pick)
                    k = "class %s%s" % (S.SHIP_NAMES[sb & 0x7F],
                                        "+" if sb & S.SPAWN_LIV else "")
                    stats[k] = stats.get(k, 0) + 1
            if ev.refuse in (N.RF_NOSFUEL, N.RF_SDRY):
                k = "too low" if ev.refuse == N.RF_NOSFUEL else "dry"
                stats[k] = stats.get(k, 0) + 1
            if ev.fuel:                 # (F2) the roll's outcome, the beacon's
                k = "fuel " + ev.fuel
                stats[k] = stats.get(k, 0) + 1
            S.tick(gst, w)
            S.tick(ref, out)
            if ref.flags & S.SF_ENEMY:  # (11.7.2's premise: a fight is never
                stats["contact ticks"] = stats.get("contact ticks", 0) + 1  # AT
                if N.NavView(ref.nav).here != 0xFF:                         # a POI)
                    raise Part(tick, "an enemy present with here %d (11.7.2's "
                               "premise: only an interception spawns, in open "
                               "space)" % N.NavView(ref.nav).here)
            put_sim(h, gst)
            box["tick"] += 1
            bad = frame(h, ref, g, stats)
            if bad:
                raise Part(box["tick"], "FRAME (mode %d): %s" % (h.mode, "; ".join(bad)))
            for rq in h.reqs:
                if rq in (K["RRMO_SYSTEM"], K["RRMO_JUMP"]):
                    h.mode = rq

    def nv():
        return N.NavView(ref.nav)
    try:
        while box["tick"] < ticks:
            r = rnd.random()
            if r < 0.25:
                step(0, rnd.randrange(1, 60))
            elif r < 0.45:
                step(rnd.choice([1, 2, 4, 8, 5, 6, 9, 10, 0x10, 0x20])
                     | rnd.choice([0, 0x40, 0x80, 0x100, 0x200, 0x800]),
                     rnd.randrange(1, 40))
            elif r < 0.55:
                step(0x1000, 1)                 # N
            elif r < 0.75:
                step(0x0400, 1)                 # Tab
            elif r < 0.92:
                step(0x2000, rnd.randrange(1, 3))   # J
            else:
                step(0x4000, 1)                 # Enter
        # the directed tail: wherever the fuzz left the ship, out of any
        # fight's reach is not guaranteed - so it flies to two destinations
        # by the keys, and whatever the reference does (an arrival, an
        # interception) the guest must do too
        step(0, 1600)
        for dest in (4, 5):                     # GORSE (a planet), REFINERY
            for _ in range(len(SY["pois"]) + 1):
                if nv().sel == dest:
                    break
                step(0x0400, 1)
                step(0, 1)
            step(0, N.CHARGE_T)
            step(0x2000, 1)
            n = 0
            while n < 1600 and not (nv().mode == N.NM_AREA and n > 8):
                step(0, 8)
                n += 8
            step(0, 40)
            if dest == 4:
                contact_frame(h, ref, g, stats, box["tick"])
        # an INTERCEPTION, forced by the seed as tests/regulusnav.py forces
        # one: since N6 (the destination pinned, no snap at departure) the
        # fuzz above and two jumps rarely cross a zone that draws one, and a
        # session that never saw one compared less than it says
        step(0, N.CHARGE_T)
        if not nv().flags & N.NVF_OVERLAY:      # (the selection is the
            step(0x1000, 1)                     # overlay's: N)
            step(0, 1)
        for _ in range(len(SY["pois"]) + 1):
            if nv().sel == 6:                   # SHOALS, across the belt
                break
            step(0x0400, 1)
            step(0, 1)
        if skirm:                       # (RR_SIMVER 71) a seed that WOULD be
            ref.flags &= ~S.SF_SKIRM    # intercepted outside a skirmish
            sd = intercept_seed(ref, pwant, odecide)
            ref.flags |= S.SF_SKIRM
            stats["skirm seed"] = stats.get("skirm seed", 0) + (sd is not None)
        else:
            sd = intercept_seed(ref, pwant, odecide)
        if odecide:
            stats["odds decided"] = stats.get("odds decided", 0) + (sd is not None)
        if red:                         # (the red arm: the chance gone once
            N.PARLEY_ODDS = 255         # the seed is chosen - main restores)
        if sd is not None:
            ref.seed = sd
            gst = get_sim(h)
            gst.seed = sd
            put_sim(h, gst)
        step(0x2000, 1)
        n = 0
        while n < 1600 and not (nv().mode == N.NM_AREA and n > 8):
            step(0, 8)
            n += 8
        if intd:                        # (RR_SIMVER 57, 17.8.3)
            intd_probe(step, nv, h, ref, stats, box)
            return None
        step(0, 40)
        if fuel is not None:            # (F2) a tank of 1 unit to the REFINERY
            for dest in (5, 3):         # (or HIGHDOCK): it runs dry on the way,
                step(0, N.CHARGE_T)     # the roll made (17.8.2)
                if nv().here == dest or nv().mode != N.NM_AREA:
                    continue
                for o in (ref.nav, None):
                    if o is None:
                        gst = get_sim(h)
                        o = gst.nav
                    v = N.NavView(o)
                    v.sel, v.sfuel = dest, 1
                    if o is not ref.nav:
                        put_sim(h, gst)
                step(0x2000, 1)
                n = 0
                while n < 1600 and not (nv().mode == N.NM_AREA and n > 8):
                    step(0, 8)
                    n += 8
                step(0, 40)
        # THE HELD PLACE (23.4.3): last, so nothing above is moved - SHOALS
        # (a belt) arrived at, tried until the reference gets there (an
        # interception on the way is the reference's too). Since RR_SIMVER
        # 57 (17.8.3) a fight's interceptor INTERDICTS until it closes, so
        # the ship is given the PILGRIM's drive (ODDS_SLIP, in both
        # records) to spool out of one, as every ship could before
        gst = get_sim(h)
        for o in (ref.nav, gst.nav):
            v = N.NavView(o)
            v.odds = v.odds | N.ODDS_SLIP
        put_sim(h, gst)
        for _ in range(4):
            if nv().here == 6 or nv().mode != N.NM_AREA:
                break
            step(0, N.CHARGE_T)
            if not nv().flags & N.NVF_OVERLAY:
                step(0x1000, 1)
                step(0, 1)
            for _ in range(len(SY["pois"]) + 1):
                if nv().sel == 6:
                    break
                step(0x0400, 1)
                step(0, 1)
            step(0x2000, 1)
            n = 0
            while n < 1600 and not (nv().mode == N.NM_AREA and n > 8):
                step(0, 8)
                n += 8
            step(0, 40)
        if nv().here == 6:
            held_frame(h, ref, g, stats, box["tick"])
    except Part as e:
        return e.args
    return None


def main():
    import os88build
    t = os88build.tree(targets=("regulus.o88",))
    img = open(os.path.join(t.dir, "rrnav.bin"), "rb").read()
    check(img[:4] == b"RRM1" and img[K["RRH_ID"]] == K["RRM_NAV"],
          "rrnav.bin is a module image, id RRM_NAV", "REGULUS-SPEC 7.1")
    stats = {"system frames": 0, "jump frames": 0, "markers": 0,
             "backdrops": 0}
    for adapter in GEO:
        for seed in SEEDS:
            r = session(img, adapter, seed, TICKS, stats)
            check(r is None, "%s, seed %d: %d ticks of NAV in unicorn equal "
                  "to rrnav.nav_tick, blocks and packets" % (adapter, seed, TICKS),
                  "REGULUS-SPEC 17.7: the guest's NAV and the reference part "
                  "at tick %s: %s" % r if r else "")
    for ev in ("depart", "arrive", "abort", "intercept"):
        check(stats.get(ev, 0) > 0, "the sessions saw a %r (%r)"
              % (ev, {k: v for k, v in stats.items()}),
              "a fuzz that never reached it compared less than it says")
    check(stats["markers"] > 1000 and stats["jump frames"] > 100,
          "the frames compared markers and jumps (%r)" % stats)
    # THE SUBJECT FULL (REGULUS-SPEC 11.7.2): FULL frames (HERE's backdrop,
    # and a JUMP's destination disc) and FAST ones compared, the subject
    # in contact (an interception's drop-out, an arrival's poked) FAST;
    # RED ARMS: the reference drawing every body FULL out of contact, the
    # subject FULL in contact, and only the arrived body FULL (the jump's
    # zoom FAST, the rule before the owner's follow-up) - each must part
    keys = ("full frames", "fast frames", "jump full frames", "contact backdrops",
            "contact at here", "contact ticks")
    check(stats.get("full frames", 0) > 50 and stats.get("fast frames", 0) > 50
          and stats.get("jump full frames", 0) > 50
          and stats.get("contact backdrops", 0) > 0
          and stats.get("contact at here", 0) > 0 and stats.get("contact ticks", 0) > 100,
          "11.7.2: FULL (arrived, the jump's zoom) and FAST backdrops compared, "
          "and the subject in contact (%r)" % {k: stats.get(k, 0) for k in keys})
    hk = ("held frames, form 12", "held frames, form 0")
    check(all(stats.get(k, 0) > 0 for k in hk), "23.4.3 THE HELD PLACE: at SHOALS with a ship, "
          "the FORM the backdrop along the nose at the fire, a formless place the area's pick - "
          "rrnav.nav_packet(held=); RED ARM: the reference told of no hold parts (%r)"
          % {k: stats.get(k, 0) for k in hk}, "REGULUS-SPEC 23.4.3")

    def subj(st):
        nv_ = N.NavView(st.nav)
        return N.opt(nv_.here) if nv_.here != 0xFF else N.opt(nv_.dest)
    af = N.arrived_full
    for name, fn in (("every body FULL out of contact",
                      lambda st, poi: poi is not None and not st.flags & S.SF_ENEMY),
                     ("the subject FULL in contact",
                      lambda st, poi: poi is not None and poi == subj(st)),
                     ("the jump's destination FAST (here only)",
                      lambda st, poi: poi is not None and poi == N.opt(N.NavView(st.nav).here)
                      and not st.flags & S.SF_ENEMY)):
        N.arrived_full = fn
        try:
            r = session(img, "cga", 1, 400, dict(stats))
        finally:
            N.arrived_full = af
        check(r is not None, "red arm: the reference with %s parts from the guest"
              " (%s)" % (name, r[1][:70] if r else "-"), "11.7.2's rule is untested")
    # THE JUMP TARGET HOLDS STILL (REGULUS-SPEC 17.8.6, 2026-12-16): a jump's
    # destination mark, not a kept item, at the jump's LINE (NAV's nv_jmdir,
    # rrnav.jump_mark_dir) - every jump frame above compared it; RED ARM:
    # the reference marking it at the true direction from P (MARK_LINE off,
    # the rule before) parts from the guest in one of the sessions
    N.MARK_LINE = False
    try:
        r = None
        for seed in SEEDS:
            r = session(img, "cga", seed, TICKS, dict(stats))
            if r is not None:
                break
    finally:
        N.MARK_LINE = True
    check(r is not None and "marker" in r[1], "red arm: the reference marking a jump's destination at "
          "its true direction parts from the guest (%s)" % (r[1][:70] if r else "-"),
          "17.8.6's mark is untested")
    # THE PARLEY'S CHANCE (RR_SIMVER 39, REGULUS-SPEC 20.8): an interception
    # by a pirate row that can parley, forced each way - the guest's spawn
    # record (its SPAWN_PARLEY bit from the seed's low byte) equal to
    # rrnav's; RED: the reference with the chance gone (PARLEY_ODDS 255,
    # nearly always) parts from the guest on the one that fights at once
    ps = {"system frames": 0, "jump frames": 0, "markers": 0, "backdrops": 0}
    for want in (True, False):
        r = session(img, "cga", 5, 1200, ps, pwant=want)
        check(r is None, "the parley's chance, %s: NAV equal to rrnav"
              % ("parley" if want else "straight to the fight"),
              "REGULUS-SPEC 20.8: they part at tick %s: %s" % r if r else "")
    check(ps.get("parley", 0) and ps.get("straight to the fight", 0),
          "a pirate interception parleyed and one did not (%r)" % ps)
    odds = N.PARLEY_ODDS
    try:
        r = session(img, "cga", 5, 1200, dict(ps), pwant=False, red=True)
    finally:
        N.PARLEY_ODDS = odds
    check(r is not None, "red arm: the reference without the chance (PARLEY_ODDS "
          "255) parts from the guest", "the parley's chance is untested")
    # THE LADDERS (RR_SIMVER 42, 19.9.4): KESTREL's record at three tiers,
    # one a band, two sessions each - every interception's class and livery
    # NAV's (the blocks compared every tick); RED: the other candidate
    global SY
    keep = SY
    ls = {"system frames": 0, "jump frames": 0, "markers": 0, "backdrops": 0}
    try:
        for t in (0, 3, 6):
            SY = dict(keep, tier=t)
            for sd in (2, 9):
                r = session(img, "cga", 20 + t + sd, 300, ls)
                check(r is None, "the ladder at tier %d (seed %d): NAV's picks equal "
                      "rrnav.pick_enemy" % (t, sd),
                      "REGULUS-SPEC 19.9.4: they part at tick %s: %s" % r if r else "")
        SY = dict(keep, tier=3)
        pk = N.pick_enemy
        N.pick_enemy = lambda f, t, sl, seed: pk(f, t, sl, seed ^ 0x40)
        try:
            r = session(img, "cga", 25, 300, dict(ls))
        finally:
            N.pick_enemy = pk
        check(r is not None, "red arm: the reference picking each cell's other "
              "candidate parts from the guest", "the ladder's pick is untested")
    finally:
        SY = keep
    # THE SYSTEM'S OWN (RR_SIMVER 44, GENVER 4, 19.9.4): every row faction 0,
    # the record's byte 14 each of rrfac's factions in turn - NAV flies that
    # faction's ladder (rrnav.row_faction); RED: the reference reading the
    # row's 0 as it is (no ladder) parts
    zero = [[(w, 0, sl, pr) for (w, _, sl, pr) in t] for t in keep["encs"]]
    try:
        for f in range(1, N.LADDER_NFAC + 1):
            SY = dict(keep, encs=zero, faction=f, tier=3)
            fs = {"system frames": 0, "jump frames": 0, "markers": 0, "backdrops": 0}
            r = session(img, "cga", 30 + f, 300, fs)
            got = sorted(k[6:] for k in fs if k.startswith("class "))
            check(r is None and fs.get("intercept", 0) > 0, "a faction-0 row in a "
                  "system held by %s: NAV flies its ladder as rrnav.row_faction "
                  "(%d interception(s): %s)" % (N._F.FACTIONS[f]["name"],
                                                fs.get("intercept", 0), ", ".join(got)),
                  "REGULUS-SPEC 19.9.4: they part at tick %s: %s" % r if r else
                  "no interception: the faction's ladder was not flown")
            print("t_regulus_navmod: held by %s: %d interception(s), %s"
                  % (N._F.WORDS[f], fs.get("intercept", 0), ", ".join(got)))
            for k, v in fs.items():
                if k.startswith("class "):
                    ls[k] = ls.get(k, 0) + v
        SY = dict(keep, encs=zero, faction=4, tier=3)
        rf = N.row_faction
        N.row_faction = lambda row, sy: row[1]
        try:
            r = session(img, "cga", 34, 300, dict(ls))
        finally:
            N.row_faction = rf
        check(r is not None, "red arm: the reference not reading the system's "
              "holder for a 0 row parts from the guest", "byte 14 is untested")
    finally:
        SY = keep
    cls = sorted(k for k in ls if k.startswith("class "))
    print("t_regulus_navmod: the ladders: %s" % ", ".join("%s %d" % (k[6:], ls[k]) for k in cls))
    check(len(cls) >= 4 and any(k.endswith("+") for k in cls),
          "the ladders' sessions spawned four classes or more and a livery (%r)" % cls)
    # FUEL (F1, 17.8.1; F2, 17.8.2): the tanks counting - the CORSAIR's,
    # nearly dry, so a J past the tank starts (SUB FUEL TOO LOW) and runs dry
    # on the way - the roll and its event, the beacon - the fuel instruments
    # and the SLOW state
    fs = {"system frames": 0, "jump frames": 0, "markers": 0, "backdrops": 0}
    for adapter in GEO:
        r = session(img, adapter, 3, TICKS, fs, fuel=(20, 7))
        check(r is None, "%s, fuel: %d ticks with the tanks counting equal rrnav "
              "(spend, SUB FUEL TOO LOW, the roll, the instruments)" % (adapter, TICKS),
              "REGULUS-SPEC 17.8.2: parted at tick %s: %s" % r if r else "")
    for k in ("too low", "dry", "arrive"):
        check(fs.get(k, 0) > 0, "the fuel sessions saw %r (%r)" % (k, fs),
              "a fuel session that never reached it compared less than it says")
    check(fs.get("fuel frames", 0) > 1000 and fs.get("slow frames", 0) > 0,
          "the fuel frames compared the instruments, SLOW among them (%r)" % fs)
    check(any(k.startswith("fuel ") for k in fs), "the fuel sessions rolled (%r)" % fs,
          "the roll (17.8.2) was compared by none")
    # RED ARMS (fuel): the reference refusing past the tank (F1's rule), and
    # the reference making no roll, must each part from the module
    for sw in ("F2_GO", "FUEL_ROLL"):
        keep = getattr(N, sw)
        setattr(N, sw, False)
        try:
            r = session(img, "cga", 3, TICKS, dict(fs), fuel=(20, 7))
        finally:
            setattr(N, sw, keep)
        check(r is not None, "RED ARM (%s off): the reference PARTS from the module" % sw,
              "if not, the fuel session compares nothing")
    # THE ODDS (RR_SIMVER 50, REGULUS-SPEC 12.7.12): the block's odds byte
    # as each fit makes it - a WARHORN, a HUSH, two WARHORNs, two HUSHes,
    # one of each - every tick equal; the forced interception one the ODDS
    # decide where they raise the danger (the same seed bare is not one)
    os_ = {"system frames": 0, "jump frames": 0, "markers": 0, "backdrops": 0}
    # (RR_SIMVER 56, 20.16.1) and A TRACKER, the byte's bit 7 - bare and on
    # a WARHORN - x5/4 after the fit's, each one the odds decide
    for m in (20, 12, 25, 9, 15, N.ODDS_TRACK, 20 | N.ODDS_TRACK):
        r = session(img, "cga", 5, 600, os_, odds=m, odecide=m > 16)
        check(r is None, "odds %02Xh: NAV's rolls equal rrnav's (odds_danger)" % m,
              "REGULUS-SPEC 12.7.12, 20.16.1: parted at tick %s: %s" % r if r else "")
    check(os_.get("odds decided", 0) == 4 and os_.get("intercept", 0) >= 4,
          "the odds sessions met interceptions only the odds made (%r)" % os_,
          "a WARHORN raising nothing compared nothing")
    # RED ARM (12.7.12): the module ignoring the odds byte (nv_zodds' `jz .x`
    # made a jmp) must part from the reference at the odds' interception
    zo = bytes([0x8A, 0x0E]) + struct.pack("<H", K["RRST_NAV"] + S.nvb()["ODDS"]) \
        + bytes([0x80, 0xE1, 0x3F, 0x74])     # (and cl, 3Fh: RR_SIMVER 57)
    at = img.find(zo)
    check(at > 0 and img.count(zo) == 1, "nv_zodds' odds test is in rrnav.bin once",
          "the odds' red arm below would patch nothing")
    if at > 0:
        bad = bytearray(img)
        bad[at + len(zo) - 1] = 0xEB
        r = session(bytes(bad), "cga", 5, 600, dict(os_), odds=25, odecide=True)
        check(r is not None, "RED ARM: a module blind to WARHORN's odds parts from the reference",
              "12.7.12's odds are untested")
    # RED ARM (20.16.1): the module blind to the TRACKER (nv_zodds' `test
    # ..., 80h` / `jz .k` made a jmp) must part from the reference
    zt = bytes([0xF6, 0x06]) + struct.pack("<H", K["RRST_NAV"] + S.nvb()["ODDS"]) + bytes([0x80, 0x74])
    at = img.find(zt)
    check(at > 0 and img.count(zt) == 1, "nv_zodds' tracker test is in rrnav.bin once",
          "the tracker's red arm below would patch nothing")
    if at > 0:
        bad = bytearray(img)
        bad[at + len(zt) - 1] = 0xEB
        r = session(bytes(bad), "cga", 5, 600, dict(os_), odds=N.ODDS_TRACK, odecide=True)
        check(r is not None, "RED ARM: a module blind to a TRACKER parts from the reference",
              "20.16.1's tracker is untested")
    # INTERDICTION (RR_SIMVER 57, REGULUS-SPEC 17.8.3): an interception
    # straight to the fight, J at the drop-out - refused DRIVE INTERDICTED
    # on both sides and on the guest's message line; the interceptor flown
    # to until it CLOSES, and J then the natural jam's; and with the odds
    # byte's ODDS_SLIP (the PILGRIM) the long spool starts instead. RED
    # ARMS: the reference with no interdiction (INTD_RULE off) and the
    # module with nv_intd made `clc; ret` must each part
    ns = {"system frames": 0, "jump frames": 0, "markers": 0, "backdrops": 0}
    for m in (0, N.ODDS_SLIP):
        for adapter in GEO:
            r = session(img, adapter, 5, 300, ns, pwant=False, odds=m, intd=True)
            check(r is None, "%s, odds %02Xh: the interdiction's session equal to rrnav "
                  "(17.8.3)" % (adapter, m),
                  "REGULUS-SPEC 17.8.3: parted at tick %s: %s" % r if r else "")
    check(ns.get("interdicted", 0) == 2 and ns.get("intd note", 0) == 2
          and ns.get("closed, jammed", 0) == 2 and ns.get("slipped", 0) == 2,
          "17.8.3: J at an interception's drop-out INTERDICTED (the line DRIVE "
          "INTERDICTED), J once it closed the natural jam, and the PILGRIM's slip "
          "spooling (%r)" % {k: ns.get(k, 0) for k in ("interdicted", "intd note",
                                                        "closed, jammed", "slipped",
                                                        "intd unmet")},
          "the interdiction was compared by none")
    keep = N.INTD_RULE
    N.INTD_RULE = False
    try:
        r = session(img, "cga", 5, 300, dict(ns), pwant=False, intd=True)
    finally:
        N.INTD_RULE = keep
    check(r is not None, "RED ARM: the reference with no interdiction parts from the module",
          "17.8.3's interdiction is untested")
    ct = bytes([0xF6, 0x06]) + struct.pack("<H", K["RRST_NAV"] + S.nvb()["FLAGS"]) \
        + bytes([N.NVF_CONTACT, 0x74])
    cl = bytes([0xF6, 0x06]) + struct.pack("<H", S.offs_of("flags")) + bytes([S.SF_CLOSE, 0x75])
    it = img.find(cl) - 7
    check(it > 0 and img[it:it + 6] == ct and img.count(cl) == 1,
          "nv_intd (its contact and FSF_CLOSE tests) is in rrnav.bin once",
          "the interdiction's red arm below would patch nothing")
    if it > 0:
        bad = bytearray(img)
        bad[it:it + 2] = b"\xF8\xC3"              # clc; ret
        r = session(bytes(bad), "cga", 5, 300, dict(ns), pwant=False, intd=True)
        check(r is not None, "RED ARM: a module that never interdicts parts from the reference",
              "17.8.3's guest half is untested")
    # A SKIRMISH IS ONLY ITS FIGHT (RR_SIMVER 71, REGULUS-SPEC 18.26.5, the
    # owner 2026-12-13: "I'm getting HAILED in QUICK SKIRMISH"): FLT's
    # FSF_SKIRM set, the fuzz and the directed jumps - the forced one under
    # a seed that IS intercepted outside a skirmish - meet NOBODY, the
    # module equal to rrnav every tick. RED ARMS: the reference rolling a
    # skirmish's jumps (SKIRM_RULE off) and the module with nv_t_jump's
    # FSF_SKIRM test gone must each part
    ks = {"system frames": 0, "jump frames": 0, "markers": 0, "backdrops": 0}
    for adapter in GEO:
        r = session(img, adapter, 5, 1200, ks, pwant=False, skirm=True)
        check(r is None, "%s, a skirmish (FSF_SKIRM): NAV equal to rrnav (18.26.5)" % adapter,
              "REGULUS-SPEC 18.26.5: parted at tick %s: %s" % r if r else "")
    check(ks.get("skirm seed", 0) == 2 and not ks.get("intercept", 0)
          and ks.get("depart", 0) >= 4 and ks.get("arrive", 0) >= 2,
          "18.26.5: a skirmish's jumps (%d departed, %d arrived), the forced one under an "
          "intercepting seed, met no interception (%d)" % (ks.get("depart", 0),
                                                             ks.get("arrive", 0),
                                                             ks.get("intercept", 0)),
          "a skirmish that never jumped through a roll compared nothing: %r" % ks)
    keep = N.SKIRM_RULE
    N.SKIRM_RULE = False
    try:
        r = session(img, "cga", 5, 1200, dict(ks), pwant=False, skirm=True)
    finally:
        N.SKIRM_RULE = keep
    check(r is not None, "RED ARM: the reference rolling a skirmish's jumps parts from "
          "the module", "18.26.5's rule is untested")
    sk = bytes([0xF6, 0x06]) + struct.pack("<H", S.offs_of("flags")) + bytes([S.SF_SKIRM, 0x75])
    at = img.find(sk)
    check(at > 0 and img.count(sk) == 1, "nv_t_jump's FSF_SKIRM test is in rrnav.bin once",
          "the skirmish's red arm below would patch nothing")
    if at > 0:
        bad = bytearray(img)
        bad[at + len(sk) - 1] = 0x74            # jnz .x -> jz .x: rolls
        r = session(bytes(bad), "cga", 5, 1200, dict(ks), pwant=False, skirm=True)
        check(r is not None, "RED ARM: a module that rolls a skirmish's jumps parts from "
              "the reference", "18.26.5's guest half is untested")
    # RED ARM (RR_SIMVER 83, REGULUS-SPEC 17.8.5): the reference with the
    # rule before 83 (MIN_RULE off: decision points from SEG_TICKS, every
    # SEG_TICKS) parts from the module, whose first is at jump_min - the
    # fuzz's sessions above, equal every tick, are the rule's positive half
    keep = N.MIN_RULE
    N.MIN_RULE = False
    try:
        r = None
        for seed in SEEDS:
            r = session(img, "cga", seed, TICKS, dict(stats))
            if r is not None:
                break
    finally:
        N.MIN_RULE = keep
    check(r is not None, "RED ARM: the reference rolling from SEG_TICKS (the rule before "
          "RR_SIMVER 83) parts from the module", "17.8.5's minimum is untested")
    # RED ARM (11.7.2): nv_full's contact test gone from the MODULE (its
    # `jnz .r` before `and byte [es:RRSC_FLAGS], ~RRSF_FACET`) - the arrived
    # body FULL in contact - must part from the reference
    andf = bytes([0x75, 0x06, 0x26, 0x80, 0x26]) + struct.pack("<H", K["RRSC_FLAGS"]) \
        + bytes([~K["RRSF_FACET"] & 0xFF])
    at = img.find(andf)
    check(at > 0 and img.count(andf) == 1, "nv_full's contact test is in rrnav.bin once",
          "the 11.7.2 red arm below would patch nothing")
    if at > 0:
        bad = bytearray(img)
        bad[at:at + 2] = b"\x90\x90"
        r = session(bytes(bad), "cga", 1, 400, {"system frames": 0, "jump frames": 0,
                                                 "markers": 0, "backdrops": 0})
        check(r is not None and "CONTACT" in r[1], "RED ARM: a module that keeps "
              "the arrived body FULL in contact parts from the reference (%s)"
              % (r[1][:60] if r else "-"), "11.7.2's contact half is untested")
    # RED ARM: nv_cosq's words past the first off by 40 - the session must part
    # (the size pass: nv_cosq is rrnav.cos_runs' 32 rows of dw base, db step,
    # dw the step's changes, and the end word - the bases doctored)
    rows = [int(ln.split()[1]) for ln in N.cos_runs()]
    cos = b"".join(struct.pack("<HBH", rows[3 * k], rows[3 * k + 1], rows[3 * k + 2])
                   for k in range(32)) + struct.pack("<H", rows[96])
    at = img.find(cos)
    check(at > 0 and img.count(cos) == 1, "nv_cosq is in rrnav.bin once",
          "the red arm below would patch nothing")
    if at > 0:
        bad = bytearray(img)
        for k in list(range(at + 5, at + 5 * 32, 5)) + [at + 5 * 32]:
            struct.pack_into("<H", bad, k, (struct.unpack_from("<H", img, k)[0] - 40) & 0xFFFF)
        r = session(bytes(bad), "cga", SEEDS[0], TICKS, {"system frames": 0,
                                                       "jump frames": 0,
                                                       "markers": 0,
                                                       "backdrops": 0})
        check(r is not None, "RED ARM: a doctored cosine table DIVERGES from "
              "the reference", "if not, this row compares nothing")
        if r:
            print("t_regulus_navmod: red arm parted at tick %d: %s" % (r[0], r[1][:100]))
    print("t_regulus_navmod: %d sessions of %d ticks: %s"
          % (len(GEO) * len(SEEDS), TICKS, ", ".join("%s %d" % kv for kv in sorted(stats.items()))))
    done("t_regulus_navmod")


if __name__ == "__main__":
    main()
