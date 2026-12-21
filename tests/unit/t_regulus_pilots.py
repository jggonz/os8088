#!/usr/bin/env python3
"""t_regulus_pilots - Regulus Run's PILOTS in the game (docs/REGULUS-SPEC.md
21.8, 21.2, 21.3; RR_ABI 101, RR_SIMVER 43): what the build's own gate
(rrface.art_check: every frame decodes, every voice reads back as written)
does not ask.

Host only, off what `make regulus` left in build/:

  * THE PILOT STORE ships to the right adapter: THE KITS (rrkit.rrg, its
    table build/rrgen/rrkits.inc; REGULUS-SPEC 7.6, RR_ABI 135) carry
    an 'F' member a store, which the spine's rr_kread expands into TABLES
    at RRF_OFF, and the member keyed to a VID module (the id it compares
    with rr_vid) is that module's adapter's store - VID the Hercules',
    VIDC the CGA's, VP mode 0Dh's - byte for byte build/rrgen/rrfst<k>.bin.
    THE BUILD SAYS HOW MANY (rrbudget.cgad, off its rrgen/rrcgadsw.inc): as
    shipped three; under make RRCGAD=1 two, the CGA store not on the disk
    and VIDC deriving it at INIT from mode 0Dh's (REGULUS-SPEC 21.8.2,
    t_regulus_cgad), rr_kread keeping the VP member on VIDC too. Either
    way every machine's kit RUN (its one read) holds the store its VID
    reads;
  * EVERY PILOT SPEAKS: each voice covers every trigger the comm table
    (rrface.COMM_MAP) asks of its side - the twelve enemy pilots the
    target's, the six player pilots the own's, COMPUTER its own - so no
    well falls silent on a candidate; and no two pilots share a line set;
  * THE PICK reaches every pilot: NAV's emitted table (nv_pilots, read out
    of build/rrgen/rrnav.inc) under the guest's rule - the faction's pair,
    the seed's bit 5 - meets both of each faction's enemy pilots over the
    seed's low byte, and they are rrfac's pilots of that faction; and the
    pilot is INDEPENDENT of the hull the faction ladder picks (rrnav
    pick_enemy, the seed's bit 6): wherever a ladder cell offers two
    hulls, all four (pilot, hull) pairs come up;
  * THE PARLEY is every faction's: the emitted NV_PARFAC0..NV_PARFAC1 run
    is factions 1..6, and each has a parley talk of its own (rrfac's par,
    no fallback to the pirates');
  * RED ARMS: the pilot picked by the hull's bit, the stores' ids swapped, a voice's DEATH lines dropped, a
    faction's pair made one pilot twice, the parley run cut to the pirates
    - each is seen.
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import os88lz                                               # noqa: E402
import rrface as RF                                         # noqa: E402
import rrfac                                                # noqa: E402
import rrgroup                                              # noqa: E402

BUILD = os.environ.get("OS88_BUILD", os.path.join(ROOT, "build"))
GEN = os.path.join(BUILD, "rrgen")
K = rrgroup.equs()


def unpack(b, inc):
    """[(entry, bytes)] of THE KITS: an entry (kind, dest, X, len, packed,
    offset, id) as rrgroup.parse shapes one - an 'F' member's dest and X
    the spine's (rr_kread: TABLES, RRF_OFF) - and the runs [(R3D id,
    first, count)]"""
    src = open(inc, encoding="utf-8").read()
    fid = int(re.search(r"^RRKIT_FMT equ (\d+)", src, re.M).group(1))
    out = []
    for kind, mid, ln, pk, para in re.findall(
            r"db '(\w)', (\d+)\n\s+dw (\d+), (\d+), (\d+)", src):
        mid, ln, pk, at = int(mid), int(ln), int(pk), int(para) * 16
        dest, x = (K["RR_NSLOT"] + K["RRSEG_TABLES"], K["RRF_OFF"] // 16) \
            if kind == "F" else (0, 0)
        out.append(((ord(kind), dest, x, ln, pk, at, mid),
                    os88lz.decompress(b[at:at + pk], fid, ln)))
    runs = [tuple(int(v) for v in r) for r in re.findall(
        r"^\s+db (\d+), (\d+), (\d+), 0 ;", src[src.index("RR_KRUN"):],
        re.M)]
    return out, runs


# the build's arm (make RRCGAD=1: REGULUS-SPEC 21.8.2) and so the VID whose
# store a machine's kit run carries - under it VIDC derives its own out of
# VP's
import rrbudget                                             # noqa: E402
CGAD = rrbudget.cgad(GEN)
STORE_OF = {"RRM_VIDC": "RRM_VP"} if CGAD else {}


def run_faults(members, runs):
    """every machine's kit run holds the store of the VID it loads"""
    import rrbudget
    bad = []
    for label, (vn, rn) in rrbudget.MACHINES:
        r = [x for x in runs if x[0] == K[rn]]
        if len(r) != 1:
            bad.append("%s: %d kit runs" % (label, len(r)))
            continue
        _r, first, n = r[0]
        fs = [e[6] for e, _b in members[first:first + n] if e[0] == ord("F")]
        if fs != [K[STORE_OF.get(vn, vn)]]:
            bad.append("%s's kit run holds the stores %r, not %s's" % (
                label, fs, vn))
    return bad


def store_faults(members, stores):
    """The 'F' members against the stores, by the VID id the spine keeps."""
    bad = []
    want = {K["RRM_VID"]: 0, K["RRM_VP"]: 2}
    if not CGAD:
        want[K["RRM_VIDC"]] = 1
    fs = [(e, b) for e, b in members if e[0] == ord("F")]
    if sorted(e[6] for e, _ in fs) != sorted(want):
        bad.append("the 'F' members' ids %r, not %r" % ([e[6] for e, _ in fs], sorted(want)))
    for e, b in fs:
        if e[1] != K["RR_NSLOT"] + K["RRSEG_TABLES"] or e[2] * 16 != K["RRF_OFF"]:
            bad.append("store id %d lands at dest %d paragraph %d" % (e[6], e[1], e[2]))
        k = want.get(e[6])
        if k is None:
            continue
        if b != stores[k]:
            bad.append("VID id %d keeps a store that is not rrfst%d.bin" % (e[6], k))
        if b[6] != k:
            bad.append("VID id %d keeps adapter %d's store, wants %d" % (e[6], b[6], k))
    return bad


def voice_faults(c):
    """Every pilot's voice covers its side's triggers; no two share."""
    bad = []
    side = {s: RF.side_triggers(s) for s in (0, 1, 2)}
    for pid in range(1, rrfac.P_N + 1):
        v = RF.voice_of(pid)
        s = 0 if pid >= rrfac.P_PLAYER0 else 1
        have = {t for t, _x in c.get(v, [])}
        miss = [t for t in side[s] if t not in have]
        if miss:
            bad.append("%s (side %d) says nothing on %s" % (v, s, ",".join(miss)))
    have = {t for t, _x in c.get("COMPUTER", [])}
    miss = [t for t in side[2] if t not in have]
    if miss:
        bad.append("COMPUTER says nothing on %s" % ",".join(miss))
    sets = {}
    for pid in range(1, rrfac.P_N + 1):
        key = tuple(sorted(c.get(RF.voice_of(pid), [])))
        if key in sets:
            bad.append("%s and %s share a line set" % (sets[key], RF.voice_of(pid)))
        sets[key] = RF.voice_of(pid)
    return bad


def pick_faults(table):
    bad = []
    for f in range(1, rrfac.F_N):
        met = {table[f * 2 + ((s >> 5) & 1)] for s in range(256)}
        theirs = {i for i in rrfac.ENEMY if rrfac.PILOTS[i]["fac"] == f}
        if met != theirs:
            bad.append("faction %d meets %r, its pilots are %r" % (f, sorted(met), sorted(theirs)))
    return bad


def pair_faults(pilot_for, pick_enemy):
    """(pilot, hull) over the seed's low byte, every faction, band and slot
    whose ladder cell offers two hulls: all four pairs, or they correlate."""
    bad = []
    for f in range(1, rrfac.F_N):
        for tier in range(8):
            for slot in range(3):
                pairs = {(pilot_for(f, s), pick_enemy(f, tier, slot, s)) for s in range(256)}
                pil = {a for a, _b in pairs}
                hul = {b for _a, b in pairs}
                if len(pairs) != len(pil) * len(hul):
                    bad.append("faction %d tier %d slot %d: pilot and hull pair up %r"
                               % (f, tier, slot, sorted(pairs)))
    return bad


def parley_faults(f0, f1):
    bad = []
    if (f0, f1) != (1, rrfac.F_N - 1):
        bad.append("the parley's factions are %d..%d, not 1..%d" % (f0, f1, rrfac.F_N - 1))
    pars = [rrfac.FACTIONS[f]["par"] for f in range(1, rrfac.F_N)]
    if None in pars or len(set(pars)) != len(pars):
        bad.append("the factions' parley talks %r are not one each" % pars)
    return bad


grp = os.path.join(BUILD, "rrkit.rrg")
kinc = os.path.join(GEN, "rrkits.inc")
nav = os.path.join(GEN, "rrnav.inc")
if not check(os.path.exists(grp) and os.path.exists(kinc) and os.path.exists(nav),
             "build/rrkit.rrg, build/rrgen/rrkits.inc and rrnav.inc exist",
             "run `make regulus` first"):
    done("t_regulus_pilots")

members, kruns = unpack(open(grp, "rb").read(), kinc)
eq(run_faults(members, kruns), [], "every machine's KIT run (one read at its "
   "door) holds its VID's pilot store", "REGULUS-SPEC 7.6")
stores = [open(os.path.join(GEN, "rrfst%d.bin" % k), "rb").read() for k in range(3)]
eq(store_faults(members, stores), [], "THE PILOT STORE: one 'F' member a VID, into "
   "TABLES at RRF_OFF, each its adapter's store", "REGULUS-SPEC 21.8: the door keeps "
   "the member whose id is rr_vid")
c = RF.comms()
eq(voice_faults(c), [], "every pilot's voice covers its side's comm triggers; none "
   "shared", "REGULUS-SPEC 21.8: a candidate in a silent pool says nothing")
src = open(nav).read()
m = re.search(r"^nv_pilots: db ([0-9, ]+)", src, re.M)
table = [int(x) for x in m.group(1).split(",")] if m else []
eq(len(table), rrfac.F_N * 2, "nv_pilots: two a faction")
eq(pick_faults(table), [], "THE PICK by the seed's bit 5 reaches both of every "
   "faction's pilots", "REGULUS-SPEC 21.2, RR_SIMVER 43")
import rrnav as NV                                          # noqa: E402
eq(pair_faults(NV.pilot_for, NV.pick_enemy), [], "the pilot is independent of the "
   "ladder's hull: every (pilot, hull) pair of every two-hull cell comes up",
   "REGULUS-SPEC 21.2: the hull is bit 6, the pilot bit 5")
f0 = int(re.search(r"^NV_PARFAC0\s+equ (\d+)", src, re.M).group(1))
f1 = int(re.search(r"^NV_PARFAC1\s+equ (\d+)", src, re.M).group(1))
eq(parley_faults(f0, f1), [], "THE PARLEY: every faction, each its own talk",
   "REGULUS-SPEC 21.3")

# RED ARMS
sw = []
for e, b in members:
    if e[0] == ord("F") and e[6] in (K["RRM_VID"], K["RRM_VP"]):
        e = e[:6] + ((K["RRM_VP"] if e[6] == K["RRM_VID"] else K["RRM_VID"]),)
    sw.append((e, b))
check(store_faults(sw, stores), "red arm: two stores' VID ids swapped is seen")
check(run_faults(sw, kruns), "red arm: a store keyed to another VID inside a "
      "machine's kit run is seen")
c2 = dict(c)
v = RF.voice_of(rrfac.P_KRAG)
c2[v] = [x for x in c[v] if x[0] != "KILL"]
check(voice_faults(c2), "red arm: KRAG's KILL lines dropped (the target's DEATH "
      "candidate) is seen")
t2 = list(table)
t2[2 * 2 + 1] = t2[2 * 2]
check(pick_faults(t2), "red arm: a faction's pair made one pilot twice is seen")
t3 = [table[f * 2] for f in range(rrfac.F_N) for _k in (0, 1)]
check(pick_faults(t3), "red arm: the pick by a bit that never varies (the old row "
      "parity on fighter rows) is seen")
check(parley_faults(3, 3), "red arm: the parley cut back to the pirates is seen")
check(pair_faults(lambda f, s: NV.pilot_for(f, ((s >> 1) & 0x20)), NV.pick_enemy),
      "red arm: a pilot picked by the hull's bit (6) pairs pilot and hull, seen")
done("t_regulus_pilots")
