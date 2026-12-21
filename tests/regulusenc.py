#!/usr/bin/env python3
"""regulusenc - Regulus Run's ENCOUNTERS (REGULUS-SPEC 23, waves E1-E3)
played in a real run on the emulated XT's VGA (or --machine): a NEW RUN
docked at its home station, LEAVE, the zones calmed (no interception's draw
falls on the row; RG.calm, which also sets every built-in encounter's
weight 0), then each leg sets the weights it is about (RG.enc_weights) and
flies the map's J.

THE SEED IS CHOSEN, not remembered (REGULUS-SPEC 23.19, 23.19.12: a galaxy
loads 17-21 of its content groups, so the pool - and which place holds
which encounter, rrenc.poi_entry's - is the seed's): each leg's need_*
says what the leg flies, and tests/regulusseed.py walks the seeds from 2A17
up for the first whose model holds it - the places with it (choose). NAV's
own entries at that seed (premise: its SELFTEST under unicorn) are held to
the model's, so a pick that read another galaxy fails before the boot.
`--pick-only` prints the pick and stops. The POIs named below are 2A17's
when the row was written.

--leg event (the row `regulus-event`, E1):
  1. ENCSUN alone weighted: J to the SUN (POI 0, whose roll hits at 205/256;
     the pick: a sun whose roll hits):
     on the arrival the talk opens AT ONCE - mode HOLD, the talk block's node
     RRTK_ENCSUN, nobody speaking - the place's WHERE YOU HAVE BEEN bit set
     and the live state spent; Enter through COPY THE CHARTS, back in SYSTEM;
  2. the shipped weights: J to the PLANET (the pick: a planet whose entry is ENCSURV): on the arrival a
     CIVIL ship of the MERIDIAN GUILD in contact, the live state SHIP, the
     bit set; it HOLDS - the player's shield and hull untouched 6 s on; the
     message line through the contact and after it (the LAND offer, 23.13);
     C opens ITS talk - the pilot's (RRTS_PILOT), RRTK_ENCSURV, V0 90;
     JUST PASSING then CLOSE CHANNEL: the outcome LEAVE, SYSTEM, the ship
     gone (it jumps out);
  (E5) between 1 and 2: the run SAVED (Esc, Esc) and CONTINUED (Enter);
  (the owner's report, 2026-12-09) at both opens STN's own page kind is the
     TALK (2, not the tutorial's 1) going back to the flight (0); after the
     tender's close the view holds none of the talk's units (ViewWatch, on
     CGA; a card of two pages: the link's RRSLH_VIEW and the mode), and a held turn MOVES
     the view with no trails (its lit units never pile up).
     ENCPGRED=1 pokes STN's way back to 0FFh while the talk is up - what the
     clobbered AX left - and the close must still come back clean (st_pend);
  3. J home and J back to the planet: NOTHING - no contact, no talk, the
     live state none (the bit: once a place, 23.5.5).

--leg hail (the row `regulus-intercept-hail`, E2):
  1. the shipped weights: J to the BEACON (the pick: a place - a beacon first -
     whose entry is ENCTRAD, a SHORT record):
     the jump DROPS OUT short of it - open space (HERE 0FFh), the
     destination still the beacon, a CIVIL Meridian free trader in contact,
     the live state SHIP, the beacon's bit already set; the trader HOLDS (the
     player's shield and hull untouched 6 s on); C opens its talk - the
     pilot's, RRTK_ENCTRAD, V0 and V1 rrenc.fire_values' (the talk block's); NO THANKS
     then CLOSE CHANNEL: LEAVE, the trader gone;
  2. J to the beacon again: it ARRIVES (HERE the beacon), nothing fires.
  3. (23.4.3.1, 2026-12-16) ENCTRAD alone weighted, J to ANOTHER beacon
     whose SHORT is not armed (rrenc.short_kept): the jump ARRIVES (HERE
     the beacon), the trader there, the live state SHIP, the bit set, the
     beacon HELD (NE_HOLD its POI + 1, no local object); NO THANKS: the
     trader gone, the beacon placed again (the local object a beacon,
     NE_HOLD 0).

--leg fifty (the row `regulus-enc-fifty`, E6, REGULUS-SPEC 23.17): ten of
  the fifty FORCED in turn at the home system's places - their weight alone
  in the pool, the place's bit cleared: EVFLARE and FEDFORM at the sun,
  EVPROBE and MERCOUR (SHORT, a guild courier) at a planet, GORLOST (a GORSE
  ship) and SCWTIP (SHORT, LOCAL 9) at another, ORGRECALL (an ORG ship) and
  EVSPILL (SHORT, at once) at a third, KLAPOET and EVLOOP at the beacon -
  2A17's places; the pick's are wherever each, forced, is the entry, and a
  record this galaxy has no place for is another of ITS group (the same
  voice) with its trigger and its ship (need_fifty).
  Each opens on ITS record's node (a ship's after its hail and C), the
  window its chunk, Esc ends it, the ship goes, SYSTEM. ENCRED=1 (every
  weight 0) fails every one. ENCONLY=A,B runs those alone.

THE BASE (E5, REGULUS-SPEC 23.15): at each talk's open the topic window is
the talk's chunk byte for byte (unpacked against the base staged in front of
it) and THE RUN'S RAM holds the base; the event leg SAVES and CONTINUES
between the sun and the planet, so the tender's talk opens after CONTINUE.

ENCRED=1 is the red arm: every encounter's weight left 0 (no record can be
picked) - each leg's first check FAILS. ENCBASERED=1 zeroes THE BASE in
THE RUN'S RAM before the talk that is checked - its window check FAILS.
ENCVRED=1 (the hail leg) expects the trader's V scaled at the next tier up
rather than the system's - the V check FAILS. ENCSHOTS=dir keeps the glass.

    python3 tests/regulusenc.py --leg event|hail|fifty [--machine os8088_xt_vga]
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.append(os.path.join(HERE, "unit"))
import os88build                                            # noqa: E402
import os88marty as M                                       # noqa: E402
import os88ui                                               # noqa: E402
import regulusgen as RG                                     # noqa: E402
import regulushailarr as HA                                 # noqa: E402
import regulushold as RH                                    # noqa: E402
import regulusnavkeys as NK                                 # noqa: E402
import regulusseed as RS                                    # noqa: E402
import rrenc as E                                           # noqa: E402
import rrgal as G                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrprobe                                              # noqa: E402
import rrsim as S                                           # noqa: E402
from os88fixture import need                                # noqa: E402

K = rrprobe.K
GSEED = 0x2A17                      # (the leg's: choose() picks it off the model)
SEED = []                           # the picked regulusseed.Seed
PLACES = {}                         # the leg's places at that seed (choose)
NE = K["RRST_NAV"] + 134            # (REGULUS-SPEC 23.9 as built: rrnavq.inc's NE)
NE_STATE = NE + 0
NES_NONE, NES_SHIP = 0, 3
FSF_ENEMY = 0x02                    # (build/rrgen/rrsim.inc)
FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("regulusenc: FAIL " + msg, flush=True)
    return cond


def shot(m, tag, name):
    d = os.environ.get("ENCSHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        wd, ht, data = m.fbuf(0)
        M.write_png_rgb(os.path.join(d, "%s-%s.png" % (tag, name)), wd, ht, data)


BASE = {}


def window(m, p, tag, talk, what):
    """THE BASE (REGULUS-SPEC 23.15, wave E5): an open encounter talk's topic
    window - MODELS at RRK_WIN, as rr_sv_enctop left it: the base copied in
    front, the chunk unpacked behind it, moved down - is the talk's CHUNK
    byte for byte (rrenc.chunk_of of the set's chunk holding `talk`), and
    THE RUN'S RAM holds the base unpacked at its head's RRE_HBASE"""
    if not BASE:
        BASE["base"] = E.base_build()
        for sd in E.SETS:
            for ch in E.chunk_talks(E.set_talks(sd)):
                for t in ch:
                    BASE[t["name"]] = E.chunk_of(ch)
    want = BASE[talk]
    ck = RG.bss_off("build/regulus.lst", r"\[rr_ckds\]")
    m.pause()
    try:
        seg = struct.unpack("<H", p.spine_read(ck, 2))[0]
        bat = struct.unpack("<H", bytes(m.read((seg << 4) + 16 + K["RRE_HBASE"], 2)))[0]
        base = bytes(m.read((seg << 4) + bat, E.BASE_BYTES)) if bat else b""
        mseg = p.block()["segs"]["MODELS"]
        got = bytes(m.read((mseg << 4) + E.RRK_WIN, len(want)))
    finally:
        m.run()
    check(bat and base == BASE["base"], "%s: %s: THE RUN'S RAM's base at %d is %s rrenc.base_build's"
          % (tag, what, bat, "" if base == BASE["base"] else "NOT"))
    check(got == want, "%s: %s: the topic window is %s %s's chunk (%d bytes, unpacked against "
          "the base; first difference at %s)" % (
              tag, what, "" if got == want else "NOT", talk, len(want),
              next((i for i in range(len(want)) if got[i] != want[i]), None)))
    print("regulusenc: %s: %s: the window holds %s's chunk (%d bytes) behind THE BASE: %s"
          % (tag, what, talk, len(want), got == want), flush=True)


def base_red(m, p):
    """ENCBASERED=1: THE BASE in THE RUN'S RAM zeroed (the read made it, the
    open copies it): every chunk unpacks against nothing - the window checks
    FAIL"""
    ck = RG.bss_off("build/regulus.lst", r"\[rr_ckds\]")
    m.pause()
    try:
        seg = struct.unpack("<H", p.spine_read(ck, 2))[0]
        bat = struct.unpack("<H", bytes(m.read((seg << 4) + 16 + K["RRE_HBASE"], 2)))[0]
        m.write((seg << 4) + bat, bytes(E.BASE_BYTES))
    finally:
        m.run()
    print("regulusenc: ENCBASERED: THE BASE at %d zeroed" % bat, flush=True)


def to_continue(m, p, tag):
    """(E5) the run SAVED and CONTINUED: Esc, LEAVE? Esc (the save, the
    TITLE), Enter (CONTINUE, the title's first choice) - back in SYSTEM, the
    zones calmed again (CONTINUE makes the system again)"""
    RG.to_title(p)
    p.wait_ticks(6)
    NK.key(p, "Enter", "CONTINUE")
    p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"] and d["slots"]["M2"][1] == K["RRM_NAV"],
           "CONTINUE's flight", 40.0)
    p.wait_ticks(40)
    RG.calm(m, p, None)
    print("regulusenc: %s: CONTINUE" % tag, flush=True)


def topic_ids():
    """{RRTK_<talk>: node} - since E3 (REGULUS-SPEC 23.14) a talk's first node
    is its CHUNK's, the record's ER_NODE (rrenc.build_set), not the store's"""
    return {"RRTK_" + c["talk"]: r["node"] for sd in E.SETS if sd.get("recs")
            for c, r in zip(sd["recs"], E.build_set(sd)[1])}   # (23.19.9: a talk
                                                # is in whichever group holds it)


POOL = []
CORE_TALKS = {c["talk"] for c in E.CORE}


def talk_of(r):
    """a pool record's talk: its set's `k`-th record (rrenc.pool_of); None
    past them (24.2: the MISSIONS set's headers and steps follow its own)"""
    recs = next(sd for sd in E.SETS if sd["id"] == r["set"])["recs"]
    return recs[r["k"]]["talk"] if r["k"] < len(recs) else None


def premise(tag):
    """rrenc's entries at the seed's home system: {poi: talk}"""
    import t_regulus_encmod as T            # (unicorn: NAV's own SELFTEST)
    m = T.I.Mod("rrnav")
    m.verb(K["RRV_INIT"])
    pool = T.pool_of(GSEED, G.galaxy(GSEED))["pool"]
    POOL[:] = [dict(r, talk=talk_of(r)) for r in pool]
    # (E6) the E1-E2 legs weigh those seven alone (RG.enc_weights' dict, by
    # talk: ARRIVALS is a content group, REGULUS-SPEC 23.19, so its place in
    # the pool is the roll's): every other record of the pool 0, as the
    # guest will hold it
    pool = [r if r["talk"] in CORE_TALKS else dict(r, weight=0) for r in POOL]
    m.verb(K["RRV_SELFTEST"], GSEED, 1 << 8)
    home = m.st(T.RUN + K["RRRN_NODE"], 1)[0]
    m.verb(K["RRV_SELFTEST"], 0, (2 << 8) | home)
    sy = m.st(T.SYS, 512)
    out = {}
    pois = [sy[16 + 16 * i:32 + 16 * i] for i in range(sy[3])]
    for i in range(sy[3]):
        e = E.poi_entry(GSEED, home, i, pois[i], sy[14], sy[13], pool, 0, False, pois=pois,
                        verb=T.verb_of(m, sy, i))   # (28.12.7: a settled planet, a giant)
        if e is not None:
            out[i] = pool[e]["talk"]
    print("regulusenc: %s: seed %04X node %d: the entries %r" % (tag, GSEED, home, out),
          flush=True)
    if SEED:                            # (the pick's model is the guest's NAV)
        sd = SEED[0]
        host = sd.entries(sd.weighted({c["talk"]: c["weight"] for c in E.CORE}))
        check(home == sd.home and host == out, "%s: seed %04X: NAV's home %d entries %r, "
              "the pick's model (regulusseed) %d %r - the pick reads a different galaxy"
              % (tag, GSEED, home, out, sd.home, host))
    return home, out


# THE SEED IS CHOSEN, NOT REMEMBERED (REGULUS-SPEC 23.19, 23.19.12): a
# galaxy loads 17-21 of its content groups, so which records the pool holds -
# and which place holds which - is the roll's. Each leg says what it needs
# and regulusseed walks the seeds from 2A17 up for the first that holds it
CORE_W = {c["talk"]: c["weight"] for c in E.CORE}


def need_event(s):
    """E1: the SUN's roll hits with ENCSUN alone weighted, and a PLANET's
    entry is ENCSURV with the shipped weights"""
    if not s.rolls("ENCSUN", "ENCSURV"):
        return None
    sun = [i for i in s.of_kind(E.N.K_SUN)
           if s.entry(i, s.weighted({"ENCSUN": CORE_W["ENCSUN"]})) == s.index("ENCSUN")]
    pl = [i for i, t in s.entries(s.weighted(CORE_W)).items()
          if t == "ENCSURV" and s.kind(i) == E.N.K_PLANET]
    return sun and pl and dict(sun=sun[0], planet=pl[0])


def need_hail(s):
    """E2: a place whose entry is ENCTRAD (SHORT) with the shipped weights
    and whose SHORT is ARMED (rrenc.short_kept, 23.4.3.1) - a BEACON first,
    as the row was written (any place but a station: a ship comes out short
    of any); and (23.4.3.1) `held`, another BEACON where ENCTRAD FORCED is
    the entry and is NOT armed: the arrival fires it, the beacon held"""
    if not s.rolls("ENCTRAD"):
        return None
    tr = [i for i, t in s.entries(s.weighted(CORE_W)).items() if t == "ENCTRAD"
          and s.kind(i) != E.N.K_STATION and E.short_kept(s.gs, s.home, i, s.pois[i])]
    tr.sort(key=lambda i: s.kind(i) != E.N.K_BEACON)
    if not tr:
        return None
    hb = [i for i in s.forced("ENCTRAD") if i != tr[0] and s.kind(i) == E.N.K_BEACON
          and not E.short_kept(s.gs, s.home, i, s.pois[i])]
    return hb and dict(beacon=tr[0], held=hb[0])


def ship_of(r):
    return (r["trig"], bool(r["spawn"] & 7))


def need_fifty(s):
    """E6: each of FIFTY_LOOK's ten FORCED at a home place (RS.Seed.forced) -
    the record named, or when this galaxy holds no place for it, another of
    ITS group (the same faction's voice) of the same kind (its trigger, a
    ship or none) -> [(talk, POI)]; every group of the ten loaded"""
    if not s.rolls(*[t for t, _p in FIFTY_LOOK]):
        return None
    core = set(CORE_W)
    out, used = [], set()
    for talk, poi in FIFTY_LOOK:
        want = ship_of(s.pool[s.index(talk)])
        got = None
        for t in [talk] + RS.group_talks(talk):
            k = s.index(t)
            if t in used or t in core or k is None or ship_of(s.pool[k]) != want:
                continue
            f = s.forced(t)
            if f:
                got = (t, poi if poi in f else f[0])
                break
        if got is None:
            return None
        used.add(got[0])
        out.append(got)
    return out


def choose(leg):
    """the leg's seed and places, off the model -> Seed (GSEED set)"""
    global GSEED
    sd, PL = RS.pick({"event": need_event, "hail": need_hail, "fifty": need_fifty}[leg],
                     "regulus-%s" % {"event": "event", "hail": "intercept-hail",
                                     "fifty": "enc-fifty"}[leg])
    GSEED = sd.gs
    SEED[:] = [sd]
    PLACES.clear()
    PLACES.update(PL if isinstance(PL, dict) else {"look": PL})
    PLACES["station"] = sd.station
    print("regulusenc: %s: the places %r" % (leg, PLACES), flush=True)
    return sd


def ne_state(m, p):
    return RG.state_read(m, p, NE_STATE, 1)[0]


def vbit(m, p, node, poi):
    w = struct.unpack("<H", bytes(RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_VMAP"]
                                                + 2 * node, 2)))[0]
    return bool(w >> poi & 1)


def talk_block(m, p):
    b = bytes(RG.state_read(m, p, K["RRST_TALK"], 8))
    return b[0], b[1], b[3], struct.unpack_from("<HH", b, 4)


def ship(m, p):
    """an enemy-side ship there (the sim's SF_ENEMY: a CIVIL ship raises no
    CONTACT, 22.15)"""
    sa = p.block()["segs"]["STATE"] << 4
    return bool(m.read(sa + S.offs_of("flags"), 1)[0] & FSF_ENEMY)


def hail_line(m, p, guest=6.0):
    """the message line once it reads `<NAME> C:ANSWER` (the ship's hail,
    23.13), or what it read when the wait ran out"""
    box = {}

    def hailed(mm):
        box["t"] = HA.note(mm, p).split(b"\0")[0]
        return b"C:ANSWER" in box["t"]
    try:
        M.until(m, hailed, "the ship's hail", guest=guest)
    except M.MartyError:
        pass
    return box.get("t", b"")


def armour(m, p):
    """the player's shield and hull, as the sim block holds them"""
    sa = p.block()["segs"]["STATE"] << 4
    return bytes(m.read(sa + S.offs_of("pshield"), 4)), bytes(m.read(sa + S.offs_of("phull"), 2))


def holds(m, p, tag, what):
    """the ship in contact 6 s on: the player untouched"""
    a0 = armour(m, p)
    try:
        M.until(m, lambda mm: armour(mm, p) != a0, "a shot", guest=6.0)
    except M.MartyError:
        pass
    check(armour(m, p) == a0 and ship(m, p),
          "%s: %s: 6 s of contact - the player's shield/hull %r -> %r, contact %d (want "
          "untouched, still in contact: the ship HOLDS and does not fire first)"
          % (tag, what, a0, armour(m, p), bool(ship(m, p))))


def talk_until(m, p, keys, what):
    """keys typed into an open talk (each one waited on) until SYSTEM"""
    for k in keys:
        if p.block()["mode"] != K["RRMO_HOLD"]:
            break
        NK.key(p, k, "%s: %s" % (what, k))
        p.wait_ticks(24)
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the talk", 20.0)
    except M.MartyError:
        pass


def talk_take(m, p, picks, what):
    """an open talk walked by STN's own bytes, not by a count of keys: for
    each choice index in `picks`, the node's text out (Enter skips the
    typing while st_tdone is 0 - choices that move nothing, so no LEDGER), the
    cursor (st_tsel) moved there with Up/Down - it STARTS where 20.8.2 and
    20.8.4 put it (the default, or past a greyed one: ENCTRAD's BUY FUEL
    greys with too few credits, and the cursor starts on HAGGLE), so a blind
    Down count lands where the credits say - and Enter; then SYSTEM"""
    for k in picks:
        for _ in range(8):
            if p.block()["mode"] != K["RRMO_HOLD"]:
                return
            if not tlk(m, p, "st_tdone"):
                NK.key(p, "Enter", "%s: the text out" % what)
            else:
                break
            p.wait_ticks(6)
        for _ in range(8):
            sel = tlk(m, p, "st_tsel")
            if sel == k:
                break
            NK.key(p, "ArrowDown" if sel < k else "ArrowUp", "%s: to choice %d" % (what, k))
            p.wait_ticks(2)
        check(tlk(m, p, "st_tsel") == k, "%s: the cursor on %d, not choice %d"
              % (what, tlk(m, p, "st_tsel"), k))
        NK.key(p, "Enter", "%s: choice %d" % (what, k))
        p.wait_ticks(12)
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after the talk", 20.0)
    except M.MartyError:
        pass


# THE PAGE C OPENS IS THE TALK (the owner's report, 2026-12-09, CGA: a C on
# the survey tender's hail opened the TUTORIAL, and after it the flight's
# dust was never erased). STN's st_pgk the kind it opened (PGK_TALK 2, not
# the tutorial's 1) and st_pfrom where its close goes back to (0 the flight)
PGK_TALK = 2
_STL = []


def tlk(m, p, name):
    if not _STL:
        _STL.append(RH.Lst("rrstn"))
    seg = p.block()["slots"]["M4"][0]
    return m.read((seg << 4) + _STL[0].bss(name), 1)[0]


def own_page(m, p, tag, what):
    """the page up is a TALK going back to the flight - STN's own bytes, not
    the talk block (nv_tkopen writes that whatever STN then opens)"""
    k, fr = tlk(m, p, "st_pgk"), tlk(m, p, "st_pfrom")
    print("regulusenc: %s: %s: STN's page kind %d, back to %d" % (tag, what, k, fr), flush=True)
    check(k == PGK_TALK and fr == 0, "%s: %s: STN opened page kind %d going back to %d (want "
          "the TALK %d, back to the flight 0: kind 1 is the TUTORIAL)" % (tag, what, k, fr, PGK_TALK))


def pg_red(m, p):
    """ENCPGRED=1: STN's way back poked to 0FFh while the talk is up - what
    st_tmopen's clobbered AX left there (AH - 1 of a flight's 0). The close
    must still come back to a clean flight (st_pgback: anything but the hold,
    the station or a DOCK is the flight)"""
    seg = p.block()["slots"]["M4"][0]
    if not _STL:
        _STL.append(RH.Lst("rrstn"))
    m.pause()
    try:
        m.write((seg << 4) + _STL[0].bss("st_pfrom"), b"\xff")
    finally:
        m.run()
    print("regulusenc: ENCPGRED: STN's st_pfrom poked 0FFh", flush=True)


def view_flag(m, p, tag, what, ticks=30):
    """the link's RRSLH_VIEW cleared `ticks` after a close: R3D made its view
    afresh (19.14.3)"""
    p.wait_ticks(ticks)
    sc = p.block()["segs"]["SCENE"] << 4
    hold = m.read(sc + K["RRSL"] + K["RRSL_HOLD"], 1)[0]
    check(not hold & 0x80 and p.block()["mode"] == K["RRMO_SYSTEM"],
          "%s: %s: %d ticks on, RRSLH_VIEW %d and mode %d (want cleared - R3D made the view "
          "afresh - in SYSTEM)" % (tag, what, ticks, hold >> 7, p.block()["mode"]))


def esc_to_flight(m, p, tag):
    """whatever a close left up (the owner: "after exiting it"), Esc until
    the flight - as a player gets out - so the view is checked where the
    player then flies (none on a good close: it is SYSTEM already)"""
    for _ in range(4):
        if p.block()["mode"] == K["RRMO_SYSTEM"]:
            return
        NK.key(p, "Escape", "%s: Esc out of mode %d" % (tag, p.block()["mode"]))
        p.wait_ticks(24)


def lit(units):
    return sum(1 for u in units if (any(u) if isinstance(u, tuple) else u))


def trails(n):
    """the samples read as a view drawn with NO ERASE: such a view only ever
    ADDS lit units, so its count never falls (each sample at least the one
    before, less a 16th or 8 - a planet's shading drawn over a star) and,
    the turn moving everything in it, climbs - past the first by 64. A view
    that erases FALLS as a body turns out of it, and may rise while another
    crosses it and fall again (the soak of 2026-12-11: [394, 406, 15, 157,
    27, 27], a body crossing at the fourth sample, read as a trail by the
    test this replaced - which, on a build with r3_erase a bare `ret`, read
    [771, 1042, 1112, 1152, 1198, 1258] as no trail: twice its least never
    came)"""
    return (len(n) > 1 and n[-1] > n[0] + 64
            and all(b >= a - max(8, a >> 4) for a, b in zip(n, n[1:])))


def no_trails(m, p, tag, what, steps=6, every=8, more=10):
    """NO TRAILS: the flight turning (ArrowLeft held) - every star and mote
    crosses the view; a view drawn with no erase (the owner's report) smears
    each one into a line, so the view's lit units GROW frame on frame and
    never fall. The first page's lit units sampled every `every` ticks of
    the turn, read by trails(); while they read as one the turn goes on, up
    to `more` samples past `steps` (a body turned into the view at the end
    climbs as well - and is turned out of it again); and the turn must MOVE
    the view, in SYSTEM (a view frozen under a screen nobody closed is the
    same fault's other face). ENCTRAILRED=1 is the measure's red arm: each
    sample taken as a view with no erase leaves it (its own lit units and
    every earlier sample's) - FAIL"""
    red = os.environ.get("ENCTRAILRED")
    m.key("ArrowLeft", down=True, up=False)
    n, us = [], []
    try:
        for k in range(steps + more):
            p.wait_ticks(every)
            us.append(RH.view_units(m, tag)[0])
            if red and len(us) > 1:
                us[-1] = [a if (any(a) if isinstance(a, tuple) else a) else b
                          for a, b in zip(us[-2], us[-1])]
            n.append(lit(us[-1]))
            if k + 1 >= steps and not trails(n):
                break
    finally:
        m.key("ArrowLeft", down=False, up=True)
    p.wait_ticks(4)
    shot(m, tag, "e1-turned")
    mv = sum(1 for a, b in zip(us[1], us[-1]) if a != b)
    print("regulusenc: %s: %s: the view's lit units every %d ticks of a turn: %r; %d units "
          "moved" % (tag, what, every, n, mv), flush=True)
    check(mv >= 8 and p.block()["mode"] == K["RRMO_SYSTEM"],
          "%s: %s: a turn moved %d of the view's units, mode %d (want the flight, SYSTEM, its "
          "view drawn: the stars cross it)" % (tag, what, mv, p.block()["mode"]))
    check(not trails(n), "%s: %s: TRAILS - the view's lit units every %d ticks of a turn %r "
          "climb and never fall (want about level, or falling as a body turns out of view: "
          "each frame erases the last)" % (tag, what, every, n))


def open_by_c(m, p, tag, what):
    NK.key(p, "KeyC", "C: answer the hail (%s)" % what)
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the hail's talk", 20.0)
    except M.MartyError:
        pass
    p.wait_ticks(30)


def ship_gone(m, p, guest=60.0):
    try:
        M.until(m, lambda mm: not ship(mm, p), "the ship to go",
                guest=guest)
    except M.MartyError:
        pass
    p.wait_ticks(20)
    return not ship(m, p)


def leg_event(m, p, tag, home, ent, red):
    tk = topic_ids()
    sun, pl = PLACES["sun"], PLACES["planet"]   # (choose: the model's)
    npoi = RG.state_read(m, p, K["RRST_SYS"], 16)[3]
    if not check(ent.get(pl) == "ENCSURV", "%s: seed %04X's planet %d: NAV's entry %r "
                 "(want ENCSURV: the pick's model %r)" % (tag, GSEED, pl, ent.get(pl), ent)):
        return
    # 1. AN EVENT AT ONCE: the sun, ENCSUN alone weighted
    if not red:
        RG.enc_weights(m, p, {c["talk"]: c["weight"] for c in E.CORE if c["talk"] == "ENCSUN"})
    HA.jump_to(m, p, tag, sun, npoi)
    try:
        p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "the event's talk", 10.0)
    except M.MartyError:
        pass
    p.wait_ticks(40)
    shot(m, tag, "e1-sun-talk")
    own_page(m, p, tag, "the sun's arrival")
    window(m, p, tag, "ENCSUN", "the sun's talk")
    node, spk, _, v = talk_block(m, p)
    check(p.block()["mode"] == K["RRMO_HOLD"] and node == tk["RRTK_ENCSUN"] and spk == K["RRTS_ENC"]
          and vbit(m, p, home, sun) and ne_state(m, p) == NES_NONE,
          "%s: THE ARRIVAL at the sun: mode %d, the talk's node %d speaker %d, the bit %d, "
          "NE %d (want HOLD, RRTK_ENCSUN %d, nobody 0, set, spent)"
          % (tag, p.block()["mode"], node, spk, vbit(m, p, home, sun), ne_state(m, p),
             tk["RRTK_ENCSUN"]))
    talk_until(m, p, ["Enter"] * 6, "ENCSUN")
    shot(m, tag, "e1-sun-after")
    check(p.block()["mode"] == K["RRMO_SYSTEM"], "%s: the sun's talk ended in mode %d, not "
          "SYSTEM" % (tag, p.block()["mode"]))
    # (E5) SAVE and CONTINUE: the next talk opens from THE RUN'S RAM as
    # CONTINUE leaves it - its base too
    to_continue(m, p, tag)
    if os.environ.get("ENCBASERED"):
        base_red(m, p)
    # 2. AN EVENT WITH A SHIP: the planet, the shipped weights
    if not red:
        RG.enc_weights(m, p, {c["talk"]: c["weight"] for c in E.CORE})
    HA.jump1(m, p, tag, pl, npoi)
    line = hail_line(m, p)
    p.wait_ticks(20)
    nv = NK.nav_now(m, p)
    shot(m, tag, "e1-planet-contact")
    check(line.endswith(b" C:ANSWER"), "%s: the tender's hail: the line %r (want '<NAME> "
          "C:ANSWER', the pilot's)" % (tag, line))
    check(nv.here == pl and ship(m, p) and ne_state(m, p) == NES_SHIP
          and vbit(m, p, home, pl),
          "%s: THE ARRIVAL at the planet %d: here %d, contact %d, NE %d, the bit %d (want "
          "here, a CIVIL ship in contact, SHIP %d, set)"
          % (tag, pl, nv.here, bool(ship(m, p)), ne_state(m, p),
             vbit(m, p, home, pl), NES_SHIP))
    print("regulusenc: %s: the line in the planet's contact: %r" % (tag, line), flush=True)
    holds(m, p, tag, "the survey tender")
    vw = RH.ViewWatch(m, p, tag)
    open_by_c(m, p, tag, "the survey tender")
    shot(m, tag, "e1-planet-talk")
    own_page(m, p, tag, "C at the tender")
    vw.up()
    window(m, p, tag, "ENCSURV", "the tender's talk, after CONTINUE")
    node, spk, _, v = talk_block(m, p)
    check(p.block()["mode"] == K["RRMO_HOLD"] and node == tk["RRTK_ENCSURV"]
          and spk == K["RRTS_PILOT"] | K["RRTS_ENC"] and v[0] == 90,
          "%s: C at the tender: mode %d, node %d, speaker %d, V0 %d (want HOLD, RRTK_ENCSURV "
          "%d, the pilot, 90)" % (tag, p.block()["mode"], node, spk, v[0], tk["RRTK_ENCSURV"]))
    if os.environ.get("ENCPGRED"):
        pg_red(m, p)
    talk_until(m, p, ["Enter", "ArrowDown", "Enter", "Enter", "Enter"], "ENCSURV")
    if tag == "cga":
        vw.closed("the tender's talk closed", check, ticks=(30, 60))
    else:
        view_flag(m, p, tag, "the tender's talk closed")
    # (A CARD OF TWO PAGES - Hercules, VGA: the planet fills the view, a
    # dithered disc whose pattern and place move frame on frame, and only
    # the page on the glass held the talk - so the other page's "units the
    # screen drew" are the planet's own motion, and ViewWatch's per-page
    # test reads that motion: Hercules 15 units one run and 1,247 the next,
    # VGA 0 and then 411 of 792, the glass clean every time. There the
    # link's RRSLH_VIEW, the mode and no_trails below are the checks)
    out = talk_block(m, p)[2]
    check(p.block()["mode"] == K["RRMO_SYSTEM"] and out == K["RRTE_LEAVE"],
          "%s: JUST PASSING: mode %d, the outcome %d (want SYSTEM, LEAVE %d)"
          % (tag, p.block()["mode"], out, K["RRTE_LEAVE"]))
    esc_to_flight(m, p, tag)
    gone = ship_gone(m, p)
    line2 = HA.note(m, p).split(b"\0")[0]
    shot(m, tag, "e1-planet-after")
    print("regulusenc: %s: the line after the tender went: %r" % (tag, line2), flush=True)
    no_trails(m, p, tag, "after the tender's talk")
    check(gone and ne_state(m, p) == NES_NONE, "%s: the tender: gone %d, NE %d (want gone, "
          "none)" % (tag, gone, ne_state(m, p)))
    # 3. ONCE A PLACE: home, and back
    HA.jump_to(m, p, tag, PLACES["station"], npoi)
    HA.jump1(m, p, tag, pl, npoi)
    p.wait_ticks(60)
    nv = NK.nav_now(m, p)
    shot(m, tag, "e1-planet-again")
    check(nv.here == pl and not ship(m, p) and ne_state(m, p) == NES_NONE
          and p.block()["mode"] == K["RRMO_SYSTEM"],
          "%s: BACK at the planet: here %d, contact %d, NE %d, mode %d (want no event: the "
          "bit is set)" % (tag, nv.here, bool(ship(m, p)), ne_state(m, p),
                           p.block()["mode"]))


def fired_values(m, p, tag, talk):
    """(23.16) the V0 and V1 the fire SHOULD carry: rrenc.fire_values of
    the pool record NE says fired (its byte 1, the pool index), at the
    system's tier and holder (RRST_SYS bytes 13, 14) and the run's own
    standings (RRRN_STAND) - so the expectation follows the records'
    tuning (round 4 re-valued the records: ENCTRAD's 150, 110 became 665,
    490 at 2A17's home) instead of a literal. ENCVRED=1 is its red arm:
    the values scaled at the NEXT tier up, the guest's system misread -
    the V check FAILS"""
    k = RG.state_read(m, p, NE + 1, 1)[0]
    r = POOL[k] if k < len(POOL) else {}
    check(r.get("talk") == talk, "%s: NE's record %d is %r (want %s: the premise moved)"
          % (tag, k, r.get("talk"), talk))
    sy = RG.state_read(m, p, K["RRST_SYS"], 16)
    st = [b - 256 if b & 0x80 else b
          for b in RG.state_read(m, p, K["RRST_RUN"] + K["RRRN_STAND"], 6)]
    red = 1 if os.environ.get("ENCVRED") else 0
    want = E.fire_values(r, sy[13] + red, sy[14], lambda f: st[f - 1])
    print("regulusenc: %s: %s fired, record %d: tier %d, holder %d -> V %r"
          % (tag, talk, k, sy[13], sy[14], want), flush=True)
    return want


def leg_hail(m, p, tag, home, ent, red):
    tk = topic_ids()
    bc = PLACES["beacon"]               # (choose: the model's)
    npoi = RG.state_read(m, p, K["RRST_SYS"], 16)[3]
    if not check(ent.get(bc) == "ENCTRAD", "%s: seed %04X's POI %d: NAV's entry %r (want "
                 "ENCTRAD: the pick's model %r)" % (tag, GSEED, bc, ent.get(bc), ent)):
        return
    if not red:
        RG.enc_weights(m, p, {c["talk"]: c["weight"] for c in E.CORE})
    if os.environ.get("ENCBASERED"):
        base_red(m, p)
    HA.jump1(m, p, tag, bc, npoi)
    line = hail_line(m, p)
    p.wait_ticks(20)
    nv = NK.nav_now(m, p)
    shot(m, tag, "e2-short-contact")
    check(line.endswith(b" C:ANSWER"), "%s: the trader's hail: the line %r (want '<NAME> "
          "C:ANSWER', the pilot's)" % (tag, line))
    check(nv.here == 0xFF and nv.dest == bc and ship(m, p)
          and ne_state(m, p) == NES_SHIP and vbit(m, p, home, bc),
          "%s: THE SHORT INTERCEPT on the jump to the beacon %d: here %d, dest %d, contact %d, "
          "NE %d, the bit %d (want open space 0FFh, the beacon, a trader in contact, SHIP, "
          "set)" % (tag, bc, nv.here, nv.dest, bool(ship(m, p)),
                    ne_state(m, p), vbit(m, p, home, bc)))
    print("regulusenc: %s: the line at the stand-off: %r" % (tag, line), flush=True)
    if not ship(m, p):
        return
    want_v = fired_values(m, p, tag, "ENCTRAD")
    holds(m, p, tag, "the free trader")
    open_by_c(m, p, tag, "the free trader")
    shot(m, tag, "e2-trader-talk")
    window(m, p, tag, "ENCTRAD", "the trader's talk")
    node, spk, _, v = talk_block(m, p)
    check(p.block()["mode"] == K["RRMO_HOLD"] and node == tk["RRTK_ENCTRAD"]
          and spk == K["RRTS_PILOT"] | K["RRTS_ENC"] and v == want_v,
          "%s: C at the trader: mode %d, node %d, speaker %d, V %r (want HOLD, RRTK_ENCTRAD "
          "%d, the pilot, rrenc.fire_values %r)" % (tag, p.block()["mode"], node, spk, v,
                                                    tk["RRTK_ENCTRAD"], want_v))
    talk_take(m, p, [2, 0], "ENCTRAD: NO THANKS, CLOSE CHANNEL")
    out = talk_block(m, p)[2]
    check(p.block()["mode"] == K["RRMO_SYSTEM"] and out == K["RRTE_LEAVE"],
          "%s: NO THANKS: mode %d, the outcome %d (want SYSTEM, LEAVE %d)"
          % (tag, p.block()["mode"], out, K["RRTE_LEAVE"]))
    esc_to_flight(m, p, tag)
    gone = ship_gone(m, p)
    shot(m, tag, "e2-trader-gone")
    check(gone, "%s: the trader did not go" % tag)
    HA.jump1(m, p, tag, bc, npoi)
    p.wait_ticks(60)
    nv = NK.nav_now(m, p)
    shot(m, tag, "e2-beacon-arrived")
    check(nv.here == bc and not ship(m, p) and ne_state(m, p) == NES_NONE,
          "%s: the jump again: here %d, contact %d, NE %d (want ARRIVED at %d, no event)"
          % (tag, nv.here, bool(ship(m, p)), ne_state(m, p), bc))
    # 3. (23.4.3.1) A BEACON'S ENCOUNTER AT THE BEACON: ENCTRAD alone, a
    # beacon whose SHORT is not armed - the arrival fires it, the beacon held
    hb = PLACES["held"]
    if not red:
        RG.enc_weights(m, p, {"ENCTRAD": CORE_W["ENCTRAD"]})
    vclear(m, p, home, hb)
    HA.jump1(m, p, tag, hb, npoi)
    line = hail_line(m, p)
    p.wait_ticks(20)
    nv = NK.nav_now(m, p)
    shot(m, tag, "e2-beacon-held")
    check(nv.here == hb and ship(m, p) and ne_state(m, p) == NES_SHIP and vbit(m, p, home, hb)
          and ne_hold(m, p) == hb + 1 and lkind(m, p) == 0 and line.endswith(b" C:ANSWER"),
          "%s: AT THE BEACON %d (23.4.3.1): here %d, contact %d, NE %d, the bit %d, NE_HOLD %d, "
          "the local object's kind %d, the line %r (want ARRIVED, the trader, SHIP, set, %d, "
          "none, its hail)" % (tag, hb, nv.here, bool(ship(m, p)), ne_state(m, p),
                               vbit(m, p, home, hb), ne_hold(m, p), lkind(m, p), line, hb + 1))
    if not ship(m, p):
        return
    open_by_c(m, p, tag, "the free trader at the beacon")
    talk_take(m, p, [2, 0], "ENCTRAD at the beacon: NO THANKS, CLOSE CHANNEL")
    esc_to_flight(m, p, tag)
    gone = ship_gone(m, p)
    p.wait_ticks(20)
    shot(m, tag, "e2-beacon-released")
    check(gone and ne_hold(m, p) == 0 and lkind(m, p) == E.N.K_BEACON,
          "%s: the trader gone %d: NE_HOLD %d, the local object's kind %d (want 0, the beacon "
          "%d placed again)" % (tag, gone, ne_hold(m, p), lkind(m, p), E.N.K_BEACON))


def ne_hold(m, p):
    """NAV's NE_HOLD (rrnavq.inc: NE + 36): the HELD place + 1, 0 none"""
    return RG.state_read(m, p, NE + 36, 1)[0]


def lkind(m, p):
    """the sim's FS_lkind: the area's local object's kind (0: none)"""
    sa = p.block()["segs"]["STATE"] << 4
    return m.read(sa + S.offs_of("lkind"), 1)[0]


# (E6, REGULUS-SPEC 23.17) THE FIFTY ON THE GLASS: ten of wave E6's records,
# every faction's voice and the factionless, each FORCED - its weight alone
# in the pool, its place's WHERE YOU HAVE BEEN bit cleared - at a home-system
# place whose arrival roll hits: (talk, POI)
FIFTY_LOOK = (("EVFLARE", 0), ("FEDFORM", 0), ("EVPROBE", 1), ("MERCOUR", 1),
              ("GORLOST", 3), ("SCWTIP", 3), ("ORGRECALL", 5), ("EVSPILL", 5),
              ("KLAPOET", 7), ("EVLOOP", 7))


def vclear(m, p, node, poi):
    """the place's WHERE YOU HAVE BEEN bit cleared, the tanks full"""
    a = K["RRST_RUN"] + K["RRRN_VMAP"] + 2 * node
    w = struct.unpack("<H", bytes(RG.state_read(m, p, a, 2)))[0] & ~(1 << poi)
    sa = p.block()["segs"]["STATE"] << 4
    m.pause()
    try:
        m.write(sa + a, struct.pack("<H", w))
        RG.fuel_full(m, sa)                 # (ten jumps: no DRY drop-out on the way)
    finally:
        m.run()


def leg_fifty(m, p, tag, home, ent, red):
    npoi = RG.state_read(m, p, K["RRST_SYS"], 16)[3]
    del ent
    only = os.environ.get("ENCONLY")
    for talk, poi in PLACES["look"]:    # (choose: FIFTY_LOOK at this seed)
        if only and talk not in only.split(","):
            continue
        k = next((i for i, r in enumerate(POOL) if r["talk"] == talk), None)
        if not check(k is not None, "%s: %s is not in seed %04X's pool: the premise moved"
                     % (tag, talk, GSEED)):
            continue
        r = POOL[k]
        if NK.nav_now(m, p).here == poi:            # (away first, nothing weighed)
            RG.enc_weights(m, p, 0)
            HA.jump_to(m, p, tag, PLACES["station"], npoi)
        RG.enc_weights(m, p, 0 if red else [0] * k + [r["weight"]])
        vclear(m, p, home, poi)
        HA.jump1(m, p, tag, poi, npoi)
        spawn = r["spawn"] & 7
        if spawn:                                   # a SHIP: its hail, C
            line = hail_line(m, p)
            p.wait_ticks(20)
            shot(m, tag, "f-%s-hail" % talk.lower())
            check(line.endswith(b" C:ANSWER"), "%s: %s: the hail: the line %r" % (tag, talk, line))
            open_by_c(m, p, tag, talk)
        else:
            try:
                p.wait(lambda d: d["mode"] == K["RRMO_HOLD"], "%s's talk" % talk, 10.0)
            except M.MartyError:
                pass
            p.wait_ticks(40)
        p.wait_ticks(150)                           # (the page typed out)
        shot(m, tag, "f-%s-talk" % talk.lower())
        node, spk, _, v = talk_block(m, p)
        ok = check(p.block()["mode"] == K["RRMO_HOLD"] and node == r["node"]
                   and bool(spk & K["RRTS_PILOT"]) == bool(spawn),
                   "%s: %s at POI %d (%s): mode %d, the talk's node %d speaker %d (want HOLD, "
                   "node %d, %s)" % (tag, talk, poi, E.TRIG_NAMES[r["trig"] & 7],
                                     p.block()["mode"], node, spk, r["node"],
                                     "the pilot" if spawn else "nobody"))
        if ok:
            window(m, p, tag, talk, "%s's talk" % talk)
            print("regulusenc: %s: %s at POI %d: open, V %r" % (tag, talk, poi, v), flush=True)
        talk_until(m, p, ["Escape"] * 8, talk)
        if spawn:
            check(ship_gone(m, p), "%s: %s: the ship did not go after the talk" % (tag, talk))
        shot(m, tag, "f-%s-after" % talk.lower())
        check(p.block()["mode"] == K["RRMO_SYSTEM"], "%s: %s: after the talk mode %d, not SYSTEM"
              % (tag, talk, p.block()["mode"]))


def main():
    need(RG.RF.SYSIMG)
    need(RG.RF.GAMEIMG)
    machine = (sys.argv[sys.argv.index("--machine") + 1] if "--machine" in sys.argv
               else "os8088_xt_vga")
    leg = sys.argv[sys.argv.index("--leg") + 1] if "--leg" in sys.argv else "event"
    tag = "cga" if "cga" in machine else ("herc" if "herc" in machine else "vga")
    red = bool(os.environ.get("ENCRED"))
    choose(leg)
    home, ent = premise(tag)
    if RS.pick_only():
        sys.exit(1 if FAILS else 0)
    SP, SH = RG._maps()
    with os88ui.boot(RG.RF.SYSIMG, apps=RG.RF.GAMEIMG, machine=machine, quick=True,
                     verbose=False) as ui:
        m = ui.m
        ui.open_drive("B")
        ui.still()
        w = ui.open("REGULUS.O88")
        p = RG.door(ui, m, w)
        if not RG.new_run_here(m, p, SH, tag, gseed=GSEED, docked=True):
            sys.exit(1)
        p.wait(lambda d: d["mode"] == K["RRMO_STATION"], "NEW RUN docked", 30.0)
        p.wait_ticks(6)
        RG.intro_past(m, p)
        p.wait_ticks(4)
        check(RG.run_block(m, p)[9] - 1 == PLACES["station"], "%s: NEW RUN %04X docked at "
              "POI %d, not the home station %d" % (tag, GSEED, RG.run_block(m, p)[9] - 1,
                                                    PLACES["station"]))
        NK.key(p, "Escape", "LEAVE")
        p.wait(lambda d: d["mode"] == K["RRMO_SYSTEM"], "SYSTEM after LEAVE", 20.0)
        p.wait_ticks(40)
        RG.calm(m, p, None)             # (no interception's draw; every
                                        # encounter's weight 0 - each leg
                                        # sets the ones it is about)
        {"event": leg_event, "hail": leg_hail, "fifty": leg_fifty}[leg](m, p, tag, home, ent, red)
    fails = FAILS + HA.FAILS
    if fails:
        print("regulusenc: %d FAILED" % len(fails))
        sys.exit(1)
    print("regulusenc: OK - %s: %s" % (tag, "an arrival event at once at the sun, a planet's "
          "tender that holds and hails, nothing at a place again" if leg == "event" else
          "a SHORT intercept: the jump pulled out short, a trader that holds and hails, the "
          "beacon arrived at after" if leg == "hail" else
          "wave E6's ten forced - every faction's voice and the factionless - each opened "
          "on its node, its chunk in the window, ended, the ship gone"))


if __name__ == "__main__":
    main()
