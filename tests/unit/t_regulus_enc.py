#!/usr/bin/env python3
"""t_regulus_enc - Regulus Run's ENCOUNTERS (docs/REGULUS-SPEC.md 23): the
host reference the guest is held to (tools/rrenc.py). This row keeps the
CONTRACT's model honest on its own; t_regulus_encmod (regulus-enc-exact)
holds NAV's assembled E1-E2 code to the same model.

Host only:

  * `rrenc.py --selfcheck` passes (the record's 16 bytes and its rules, the
    place classes and odds, the roll a pure function at its odds, the pack
    round-tripping, the set roll inside its budget, the entry table);
  * the ARRIVAL ROLL cannot be re-rolled: over every place of 4 galaxies the
    entry table built twice, and again after the run has been elsewhere, is
    the same; a place whose WHERE YOU HAVE BEEN bit is set gets nothing, and
    setting one bit changes no other place's entry;
  * the RUN-START ROLL is the galaxy seed's alone (CONTINUE loads the same
    sets) and every set it loads fits THE RUN'S RAM's least machine
    (23.6.4: 17,488 bytes);
  * every chunk of a synthetic pack unpacks to an 'RRK', 1 topic within the
    topic window (RRK_MAX), whose node entries are the talks' own bytes;
  * RED ARMS, watched go red: a roll that draws from a stream which moves
    between calls (the run's own) re-rolls a place; a pack with a byte
    changed is refused; a record placing an ITEM at a place is refused;
  * (E6, 23.17) THE FIFTY (seventy-five since 23.17.5's twenty-five short
    ones, a hundred since 23.17.6's good twenty-five, 164 with 23.17.7's
    sixty-four): the shipped pool is that many records over every
    faction and the factionless, the set roll on the real pack fits and
    loads the core sets, and every page of every talk renders inside the
    card in both forms at the narrowest and widest amounts - red arms: a
    set one record short, a page one cell too wide;
  * every shipped record's (chunk, node), read back out of REGULUS.ENC's
    bytes and unpacked as the guest does, is its OWN talk's first node -
    red arm: one record's ER_NODE moved one on;
  * (23.5.1.1) THE VERB RULE: over every generated POI of 40 galaxies a
    place is NOTHING TO DO (ODDS_NOTHING, 80%) exactly when arriving buys no
    verb - its interaction a SCAN or none (a scan is had from anywhere: a
    sun, a nebula, a comet, a BEACON, an unsettled planet) - and SOMETHING TO
    DO for a dock, a lane, a salvage or mine, a settled planet, a giant;
    NAV's PCM_NOTHING (rrenc.inc) names the host's kinds - red arm: the mask
    before 2026-12-13 (a beacon SOMETHING) breaks the rule.
  * (2026-12-16, the owner's 2-FOR-1 report) A GIVER'S PITCH: every shipped
    record whose talk names {0}/$0 ({1}/$1) carries that value
    (rrenc.value_bad) and every talk-given `mission N` names a mission with
    no offer talk, each such mission given by some talk (rrenc.given_bad) -
    red arms: MG5PITCH without its V0 ("0 CR ON DELIVERY"), MG59PITCH's
    `mission 1` (DIPLOMATIC BAG, the board's) as it shipped.
  * (23.18.7, AMENDED 2026-12-18) THE GUARANTEED MEETING: rrgal.pg_roll's
    D inside 1 .. the home's lanes from REGULUS less PG_IN, and
    rrenc.pg_lane over the path and random routes of 40 galaxies (a fresh
    slot, the three encounter pilots met): USED exactly once, at least
    PG_IN lanes in, at D's system; an encounter on a POI of its classes,
    never the gate arrived through nor a station; a mission on a station
    the cap gives a row. The pilot UNIFORM over the meetings left (200
    galaxies). pg_entry only at its POI - red arms: the encounter forced
    on the arrival gate, a guarantee never marked USED, the encounters
    drawn first.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import rrenc as E                                           # noqa: E402
import rrtext as X                                          # noqa: E402
import rrgal as G                                           # noqa: E402

eq(E.selfcheck(), 0, "rrenc.py --selfcheck",
   why="the record, the odds, the roll, the pack, the set roll and the entry table")

RAW = E.synth_pack(60)
PK, D = E.pack_dir(RAW)
BUDGET = 17504 - 16


def tables(gs, vis_of, roll=E.arrival_roll):
    g = G.galaxy(gs)
    order = E.roll_sets(gs, g, D, BUDGET)
    pool = E.pool_of(PK, order)
    placed = E.place_records(gs, g, pool)
    out = {}
    save = E.arrival_roll
    E.arrival_roll = roll
    try:
        for nd in range(len(g["nodes"])):
            _, pois = E.system_places(g, gs, nd)
            out[nd] = E.entry_table(gs, nd, pois, g["nodes"][nd]["faction"], g["nodes"][nd]["tier"],
                                    pool, placed, vis_of(nd))
    finally:
        E.arrival_roll = save
    return order, pool, out


for gs in (3, 11, 29, 40):
    g = G.galaxy(gs)
    o1, pool, t1 = tables(gs, lambda nd: 0)
    o2, _, t2 = tables(gs, lambda nd: 0)
    eq(o2, o1, "galaxy %d: the set roll twice" % gs, why="CONTINUE must load the same sets")
    check(sum(D[i]["bytes"] for i in o1) <= BUDGET, "galaxy %d: the sets fit the run's RAM" % gs)
    eq(t2, t1, "galaxy %d: every system's entry table twice" % gs,
       why="a place's event is a pure function: leaving and coming back cannot re-roll it")
    n_ev = sum(1 for t in t1.values() for x in t if x != 0xFF)
    check(n_ev > 0, "galaxy %d: some places have an event (%d)" % (gs, n_ev))
    # one bit set at every node: that place alone loses its event
    t3 = tables(gs, lambda nd: 1 << 2)[2]
    ok = all(t3[nd][2] == 0xFF and [x for k, x in enumerate(t3[nd]) if k != 2] ==
             [x for k, x in enumerate(t1[nd]) if k != 2] for nd in t1)
    check(ok, "galaxy %d: a place been to has no event, the rest unchanged" % gs)

# chunks: topics in the window
for s in PK["sets"]:
    for p, rl in s["chunks"]:
        u = E.unlzb(p, rl)
        check(u[10] == 1 and len(u) == rl, "set %d: a chunk is stored without its line lists "
              "(REGULUS-SPEC 19.11.7)" % s["id"])
        u = X.expand_lists(u)
        check(u[:4] == b"RRK\x01" and len(u) <= E.RRK_MAX and u[7] == E.ENC_TOPIC,
              "set %d: a chunk is an ENC topic in the window" % s["id"])
        n = u[6]
        offs = [struct.unpack_from("<BBH", u, 12 + 4 * k) for k in range(n)]
        check(all(kind == 1 and i == k for k, (kind, i, _) in enumerate(offs)),
              "set %d: the chunk's nodes are numbered from 0" % s["id"])

# RED ARM 1: a roll whose stream moves between calls (the run's own stream,
# not the place's) re-rolls a place: the entry tables differ
_n = [0]


def moving(gseed, node, poi_i, poi, through=False):
    _n[0] += 1
    st = G.Stream(G.mix(gseed, _n[0]))
    return st.draw() < E.odds(poi, through), st


a = tables(3, lambda nd: 0, moving)[2]
b = tables(3, lambda nd: 0, moving)[2]
check(a != b, "RED ARM: a roll from a moving stream re-rolls (the check above can fail)")

# RED ARM 2: a pack with one byte changed is refused
bad = bytearray(RAW)
bad[len(bad) // 2] ^= 0x40
try:
    E.pack_read(bytes(bad))
    check(False, "RED ARM: a damaged pack is refused")
except ValueError:
    check(True, "RED ARM: a damaged pack is refused")

# RED ARM 3: ONE ship and ONE big item - an ITEM at a place is refused
r = E.read_record(E.record_bytes(dict(trig=E.TRIG_ARRIVE, places=1 << 3, spawn=E.SP_ITEM, node=0)))
check(not E.rec_ok(r), "RED ARM: an ITEM spawned at a place is refused")

# (E6, REGULUS-SPEC 23.17) THE FIFTY as shipped: the records, the factions,
# the set roll on the REAL pack, and every page of every talk on the card
import rrtalk as R                                          # noqa: E402


def fifty(sets):
    """-> (records, factions met, problems): the shipped sets' pool, every
    talk's every node rendered in both forms at the narrowest and widest
    amounts, a row past the card's cells or rows a problem"""
    recs, facs, bad = 0, set(), []
    for sd in sets:
        recs += len(sd["recs"])
        for r in sd["recs"]:
            facs.add(r.get("sfac", 0))
        facs.update(k + 1 for k in range(6) if sd["facs"] >> k & 1)
        ts = E.set_talks(sd)
        raw = E.chunk_of(ts)
        nodes = {}
        for k in range(raw[6]):
            kind, i, off = struct.unpack_from("<BBH", raw, 12 + 4 * k)
            if kind == 1:
                nodes[i] = R.read_node(raw, off)
        ids = E.chunk_ids(ts)
        for t in ts:
            for nd in t["nodes"]:
                r = nodes[ids[(t["name"], nd["name"])]]
                for form, f in R.FORMS.items():
                    for v in ([10, 1], [99999, 99]):
                        rows = R.page(r, form, R.ctx_new(v=v, svc_not=8))[0]
                        if len(rows) > f["rows"] or any(len(x) > f["cells"] for x in rows):
                            bad.append("%s.%s %s" % (t["name"], nd["name"], form))
    return recs, facs, bad


_PITCH = E.MSN_ENC + E.MSN_ENC2 + E.MSN_ENC3 + E.MSN_ENC4 + E.MSN_ENC5B  # (23.19.9: MIXED -
STANDALONE = [dict(sd, recs=tuple(r for r in sd["recs"]     # a mission's giver is not a
                                  if not any(r is x for x in _PITCH)))     # standalone one,
              for sd in E.SETS if not sd.get("meet")        # nor are 23.18's meetings or
              and "endcard" not in sd]                      # 25.4's end missions)
n, facs, bad = fifty(STANDALONE)
eq(n, 167, "the shipped pool: 167 standalone encounters",
   why="wave E6's fifty (23.17), the twenty-five short ones (23.17.5), the good "
       "twenty-five (23.17.6), m41-m54's thirty-two and THE FEDS', THE ORG's and "
       "THE KLANG's thirty-two (23.17.7), C2's two patrols and the smuggler (28.16)")
eq(sorted(facs), list(range(7)), "the fifty: every faction and the factionless")
eq(bad, [], "the fifty: every page of every talk on the card, both forms, any amount")
SPK, SD = E.pack_dir(E.ship_pack())
CORE0 = {d["id"] for d in SD if d["flags"] & E.SF_CORE and E.end_card(d["flags"]) in (None, 0)}
for gs in (3, 11, 29, 40):
    o = E.roll_sets(gs, G.galaxy(gs), SD, BUDGET)
    full = E.roll_sets(gs, G.galaxy(gs), SD, 49232 - E.RAM_HEAD - E.enc_stage(SD))
    check(sum(SD[i]["bytes"] for i in o) <= BUDGET and CORE0 <= {SD[i]["id"] for i in o}
          and 0 < len(o) < len(full),
          "galaxy %d: the shipped sets' roll fits %d bytes, the CORE sets loaded and FEWER "
          "content groups than the least machine's %d (23.19.4: %d sets)" % (
              gs, BUDGET, len(full), len(o)))
# RED ARM 4: a set one record short is not fifty; a page one cell too wide
# is refused (the render is a check, not a dump)
short = [dict(sd, recs=sd["recs"][:-1]) if sd["id"] == 11 + E.MREG_EID else sd
         for sd in STANDALONE]          # (23.20: HALL's encounter part)
check(fifty(short)[0] != 167, "RED ARM: a set one record short is not the 167")
_page = R.page
R.page = lambda *a, **k: ([x + "#" * 40 for x in _page(*a, **k)[0]],) + _page(*a, **k)[1:]
try:
    check(fifty([E.SETS[-1]])[2] != [], "RED ARM: a page past the card is refused")
finally:
    R.page = _page

# (E6) EVERY RECORD'S TALK IS ITS OWN: read back out of the SHIPPED pack's
# bytes - the record's ER_CHUNK unpacked against the pack's own base, as the
# guest does (guest_unlzb), and its ER_NODE entry of that chunk - the node is
# the FIRST node of the talk the set names for the record (the owner's
# report, 2026-12-09: a C on an encounter's hail opened the tutorial; the
# fault was TLK's, but a record pointing into another talk would look the
# same on the glass, so the data is held to it too)


def own_talks(pack, sets):
    """-> [problem]: every authored record of every set whose (chunk, node)
    in `pack` is not its talk's first node"""
    pk = E.pack_read(pack)
    base = E.pack_base(pk)
    bad = []
    for sd in sets:
        s = next((x for x in pk["sets"] if x["id"] == sd["id"]), None)
        if s is None:
            bad.append("set %d not in the pack" % sd["id"])
            continue
        ts = E.set_talks(sd)
        byname = {t["name"]: t for t in ts}
        for k, c in enumerate(sd["recs"]):
            r = s["recs"][k]
            if r["chunk"] >= len(s["chunks"]):
                bad.append("%s: chunk %d of %d" % (c["talk"], r["chunk"], len(s["chunks"])))
                continue
            p, rl = s["chunks"][r["chunk"]]
            mem = bytearray(0x10000)
            mem[0:len(base)] = base
            E.guest_unlzb(p, 0, len(p), mem, len(base))
            u = X.expand_lists(bytes(mem[len(base):len(base) + rl]))
            ch = next(ch for ch in E.chunk_talks(ts) if any(t["name"] == c["talk"] for t in ch))
            ids = E.chunk_ids(ch)
            t = byname[c["talk"]]
            want = R.node_bytes(t, t["nodes"][0], ids)
            if r["node"] >= u[6]:
                bad.append("%s: node %d of %d" % (c["talk"], r["node"], u[6]))
                continue
            _, _, off = struct.unpack_from("<BBH", u, 12 + 4 * r["node"])
            if u[off:off + len(want)] != want:
                bad.append("%s: node %d is not its talk's first" % (c["talk"], r["node"]))
    return bad


SHIP = E.ship_pack()
eq(own_talks(SHIP, STANDALONE), [], "every shipped record's (chunk, node) is its own talk's "
   "first node, read back out of REGULUS.ENC's bytes")
# RED ARM 5: one record's ER_NODE moved one on (the next node - another talk's
# or its own second) is caught; the pack's key re-made so that pack_read takes it
_bad = bytearray(SHIP)
_last = [sd for sd in STANDALONE if sd["recs"]][-1]         # (a set whose records are
_s = next(x for x in E.pack_read(SHIP)["sets"] if x["id"] == _last["id"])  # all givers has none)
_at = _s["off"] + E.SET_HEAD + 11                           # (record 0's ER_NODE)
_bad[_at] = (_bad[_at] + 1) & 0xFF
struct.pack_into("<H", _bad, 6, E.crc16(bytes(_bad[E.PACK_HEAD:])))
_r5 = own_talks(bytes(_bad), [_last])
print("t_regulus_enc: red arm 5: %r" % _r5)
check(_r5 != [], "RED ARM: a record whose node is not its own "
      "talk's is caught")

# (REGULUS-SPEC 23.18) THE MEETINGS: five sets, a player pilot each (cards
# 1-5, VANCE known from the first run); three a RARE encounter flying the
# pilot (ERS_PILOT), two a mission whose last step is the pilot; each talk
# unlocks its own card and no other; every page on the card; the records'
# talks their own in the shipped pack
MEETS = list(E.MEET_SETS)
eq(sorted(sd["meet"] for sd in MEETS), [1, 2, 3, 4, 5], "a meeting set for each player pilot")
eq(sorted(sd["name"] for sd in MEETS if sd["recs"]), ["MEET BRAKA", "MEET MOREL", "MEET ODA"],
   "three meetings are a rare encounter", why="the owner: most on a rarer encounter")
check(all(r["pilot"] and r["weight"] <= 3 and r["spawn"] == E.SP_CIVIL
          for sd in MEETS for r in sd["recs"]),
      "a meeting encounter is RARE (weight 3 at most) and flies its pilot")
eq(sorted(sd["name"] for sd in MEETS if sd.get("msns")), ["MEET ISKRA", "MEET TALIA"],
   "two meetings are a mission", why="the owner: the rest on a mission")
check(all(m["steps"][-1].get("pilot") for sd in MEETS for m in sd.get("msns", ())),
      "a meeting mission's last step is the pilot")
for sd in MEETS:
    ul = [v[0] for t in E.set_talks(sd) for nd in t["nodes"] for c0 in nd["choices"]
          for c in R.variants(c0) for n, v in c["ops"] if n == "unlock"]
    check(ul and set(ul) == {sd["meet"]},
          "%s unlocks %s alone" % (sd["name"], R._RS.PILOTS[sd["meet"]]["name"]))
eq(fifty(MEETS)[2], [], "the meetings: every page of every talk on the card")
eq(own_talks(SHIP, [sd for sd in MEETS if sd["recs"]]), [],
   "every meeting record's (chunk, node) is its own talk's first node")
# THE CAP (the owner: "only roll 3 of them into a galaxy at a time") and
# THE PICK (the owner, 2026-12-10: the galaxy seed picks the three, FORCED
# into the load right after the CORE sets, before the weighted draw -
# 23.18.3): over forty galaxies and several META states, exactly
# min(3, the usable meetings of pilots not met) load, right after CORE,
# none of a pilot already met; with every pilot met, none
SPK2, SD2 = E.pack_dir(SHIP)
_ram = 49232 - E.RAM_HEAD - E.enc_stage(SD2)


def meetings(gs, known):
    return [E.meet_card(SD2[i]["flags"]) for i in E.roll_sets(gs, G.galaxy(gs), SD2, _ram, known)
            if E.meet_card(SD2[i]["flags"])]


def picked(gs, known):
    """-> (the meetings forced right after CORE?, how many there should be)"""
    g = G.galaxy(gs)
    facs, tiers = E.galaxy_facts(g)
    order = [i for i in E.roll_sets(gs, g, SD2, _ram, known) if not SD2[i]["flags"] & E.SF_CORE]
    usable = [d for d in SD2 if E.meet_card(d["flags"]) and not known >> E.meet_card(d["flags"]) & 1
              and (not d["facs"] or d["facs"] & facs)
              and any(d["tlo"] <= t <= d["thi"] for t in tiers)]
    n = min(3, len(usable))
    return all(E.meet_card(SD2[i]["flags"]) for i in order[:n]) and not any(
        E.meet_card(SD2[i]["flags"]) for i in order[n:]), n


most, seen = 0, set()
for gs in range(40):
    for kn in (0, 1, 0x05, 0x3F):
        m = meetings(gs, kn)
        most = max(most, len(m)) if kn == 0 else most
        seen.update(m)
        first, n = picked(gs, kn)
        check(len(m) == n and first and not any(kn >> c & 1 for c in m)
              and (kn != 0x3F or not m),
              "galaxy %d, known %02X: the %d meetings PICKED, right after CORE, none known (%r)"
              % (gs, kn, n, m))
eq(most, 3, "some galaxy rolls the full three", why="the cap binds, not just bounds")
eq(sorted(seen), [1, 2, 3, 4, 5], "every meeting rolls in some galaxy")
# RED ARM 6: the cap lifted - some galaxy then loads more than three
_ff = E.FORCED
E.FORCED = ((E.SF_MEET, 99),)
try:
    check(max(len(meetings(gs, 0)) for gs in range(40)) > 3,
          "RED ARM: without the cap a galaxy loads more than three meetings")
finally:
    E.FORCED = _ff
# RED ARM 7: the pick undone (no FORCED class: the meetings in the weighted
# draw with the rest) - the meetings no longer come right after CORE
E.FORCED = ()
try:
    check(not all(picked(gs, 0)[0] for gs in range(40)),
          "RED ARM: meetings drawn among the rest are not the forced pick")
finally:
    E.FORCED = _ff

# CONTENT GROUPS (REGULUS-SPEC 23.19; the owner, 2026-12-10: "The only
# 'always loaded' are the tutorial, whatever 3 pilots get chosen, and the
# character's end game mission. For the rest ... first roll for 'content
# groups', then roll within those"). THE ALWAYS-LOADED SETS are THE BASE,
# the pilot sets; ARRIVALS and the six mixed groups are groups (23.19.9).
# Under a budget that cannot hold every group, the GROUP ROLL is felt: a
# mission set loads in some galaxies and not in others, and where it is not
# loaded no header of it is in the pool - so no board offers it and no talk
# gives it (the within-roll walks the pool alone) - while the CORE sets and
# the meetings load in every one. CONTINUE rolls the same pool.
eq(sorted(d["id"] for d in SD2 if d["flags"] & E.SF_CORE),
   [0] + [E.PEND0 + c for c in range(len(E.R_PILOTS))],
   "the always-loaded sets: the base, the six pilot sets (one a run)",
   why="23.19.1, 23.19.9: every other set is a content group - E2's intercepts too")
MSNIDS = tuple(sd["id"] for sd in E.MSN_GROUPS)     # (23.19.9: the MIXED groups)
eq(len(MSNIDS), 25, "twenty-five mission groups: two a faction (23.19.9, 24.14's twenty-five), "
   "m41-m54's five, two more each for THE FEDS, THE ORG and THE KLANG (m55-m68), and "
   "24.14.5's two GENERIC groups (ODDJOBS, ERRANDS: factionless, missions alone)")
check(not any(d["flags"] & E.SF_CORE for d in SD2 if d["id"] in (1,) + MSNIDS),
      "ARRIVALS and the mixed groups are content groups, not SF_CORE")
_ess = E.essential_charge(SD2)
_half = _ess + (_ram - _ess) // 3


def groups(sd, gs, budget, known=0):
    """-> (ids loaded, the pool's mission headers' set ids)"""
    o = E.roll_sets(gs, G.galaxy(gs), sd, budget, known)
    return {sd[i]["id"] for i in o}, o


inn, out_ = set(), set()
ENCIDS = tuple(d["id"] for d in SD2 if d["id"] - E.MREG_EID in MSNIDS)   # (23.20: the
for gs in range(40):                                                     # encounter parts)
    ids, o = groups(SD2, gs, _half)
    check(CORE0 <= ids and any(E.meet_card(SD2[i]["flags"]) for i in o),
          "galaxy %d at %d bytes: the CORE sets and the meetings load" % (gs, _half))
    ld = E.ram_load(gs, G.galaxy(gs), SHIP, _half + E.RAM_HEAD + E.enc_stage(SD2))
    hdr = {r["set"] for r in ld["pool"] if r["trig"] == E.TRIG_MISSION}
    check(hdr <= ids | set(MSNIDS) and set(MSNIDS) <= hdr
          and ld["image"] == E.ram_load(gs, G.galaxy(gs), SHIP, _half + E.RAM_HEAD
                                        + E.enc_stage(SD2))["image"],
          "galaxy %d: every mission group's headers in the pool (23.20: THE MISSION REGION, "
          "every run), the rest the loaded sets', the same on CONTINUE" % gs)
    for m in ENCIDS:
        (inn if m in ids else out_).add(m)
eq(sorted(inn & out_), sorted(ENCIDS), "at %d bytes every mixed group's ENCOUNTER part loads in "
   "some galaxies and not in others" % _half, why="the group roll is felt (23.19.2, 23.20)")
# RED ARM 8: MISSIONS back to SF_CORE - it loads in every galaxy, the group
# roll no longer decides it
_sd3 = [dict(d, flags=d["flags"] | E.SF_CORE) if d["id"] == MSNIDS[0] else d for d in SD2]
check(all(MSNIDS[0] in groups(_sd3, gs, _half)[0] for gs in range(40)),
      "RED ARM: the GUILD's group as SF_CORE loads in every galaxy (not a group)")
# THE ESSENTIALS fit the least machine with room for groups; less RAM loads
# fewer groups (summed over the galaxies), never fewer CORE sets


def ngroups(budget):
    n = 0
    for gs in range(20):
        ids, o = groups(SD2, gs, budget)
        check(CORE0 <= ids, "galaxy %d at %d bytes: the CORE sets loaded" % (gs, budget))
        n += len([i for i in o if not SD2[i]["flags"] & E.SF_CORE
                  and not E.meet_card(SD2[i]["flags"])])
    return n


check(_ess < _ram, "the essentials (%d bytes) fit the least machine's %d" % (_ess, _ram))
_ng = [ngroups(b) for b in (_ess, _half, _ram)]
check(_ng[0] < _ng[1] < _ng[2], "less RAM, fewer groups: %r over twenty galaxies at %d / %d / %d "
      "bytes" % (_ng, _ess, _half, _ram))


# (23.5.1.1) THE VERB RULE: NOTHING TO DO exactly where arriving buys no verb
import re                                                   # noqa: E402
import rrnav as N                                           # noqa: E402
import rrship as S                                          # noqa: E402


def verb_rule(mask, seeds=range(1, 41)):
    """-> (POIs seen, bad): a POI's odds under PCM_NOTHING = `mask` against
    the rule - ODDS_NOTHING exactly when its interaction is SCAN or NONE (or
    an unsettled planet's LAND, 28.12.7: no landing there) and no planet verb
    (settled, giant) stands"""
    save, E.PCM_NOTHING = E.PCM_NOTHING, mask
    n, bad = 0, []
    try:
        for gs in seeds:
            tr = S.gal_trade(gs)
            for nd, t in enumerate(tr["nodes"]):
                for i, p in enumerate(t["sy"]["pois"]):
                    vb = E.place_verb(p, S.settled(t, i))
                    want = E.ODDS_GATE if p["kind"] == N.K_GATE else \
                        E.ODDS_SOMETHING if vb or p["ia"] not in (N.IA_SCAN, N.IA_NONE, N.IA_LAND) else E.ODDS_NOTHING
                    n += 1
                    if E.odds(p, verb=vb) != want:
                        bad.append("galaxy %d node %d POI %d (%s, ia %d)" % (
                            gs, nd, i, E.CLASS_NAMES[p["kind"] - 1], p["ia"]))
    finally:
        E.PCM_NOTHING = save
    return n, bad


_n, _bad = verb_rule(E.PCM_NOTHING)
check(_n > 5000 and not _bad, "the verb rule over %d POIs: NOTHING TO DO (80%%) exactly where "
      "arriving buys no verb%s" % (_n, (": " + _bad[0]) if _bad else ""))
_old = E.PCM_NOTHING & ~(1 << (N.K_BEACON - 1))
check(verb_rule(_old, range(1, 11))[1], "RED ARM: the mask with a BEACON SOMETHING TO DO breaks "
      "the verb rule")
_inc = open(os.path.join(ROOT, "apps", "regulus", "rrenc.inc")).read()
_m = re.search(r"^PCM_NOTHING\s+equ\s+(.*)$", _inc, re.M)
_kinds = {"SUN": N.K_SUN, "PLANET": N.K_PLANET, "NEBULA": N.K_NEBULA, "STATION": N.K_STATION,
          "GATE": N.K_GATE, "BELT": N.K_BELT, "BEACON": N.K_BEACON, "WRECK": N.K_WRECK,
          "COMET": N.K_COMET}
_gm = sum(1 << (_kinds[k] - 1) for k in re.findall(r"NVK_([A-Z]+)", _m.group(1))) if _m else -1
eq(_gm, E.PCM_NOTHING, "NAV's PCM_NOTHING (rrenc.inc) names the host's NOTHING TO DO kinds",
   why="ne_entry rolls the guest's mask; regulus-enc-exact compares only the galaxies it walks")


# ---- (2026-12-16) A GIVER'S PITCH NAMES ITS PAY, AND GIVES ITS OWN MISSION
def _set(name):
    return next(sd for sd in E.SETS if sd["name"] == name)


_vbad = [(sd["name"], E.value_bad(sd["recs"], E.set_talks(sd)) or E.given_bad(sd, E.set_talks(sd))
          or E.pitch_bad(sd, E.set_talks(sd))) for sd in E.SETS]
_vbad = [x for x in _vbad if x[1]]
check(not _vbad, "every record names a value it carries; every talk-given mission is its "
      "pitch's own%s" % ((": %s: %s" % _vbad[0]) if _vbad else ""))
_pg = _set("PROGRAMME")
_rec = next(r for r in _pg["recs"] if r["talk"] == "MG5PITCH")
_pcv = next(m for m in _pg["msns"] if m["name"] == "PREFERRED CLIENT")["v0"]
eq(_rec.get("v0", 0), E.pitch_v0(_pcv), "MG5PITCH's V0 is PREFERRED CLIENT's LEAST pay (pitch_v0)",
   why="its pitch reads {0} CR ON DELIVERY, and a pitch promises no more than the mission pays")
# (24.8, 2026-12-18) THE PITCH'S {0} IS A FLOOR: at every tier its scale is at
# most the mission's pay at the worst draw (r = 0), and one more is not
import rrmsn as _M  # noqa: E402
for _v in sorted({m["v0"] for sd in E.SETS for m in sd.get("msns", ()) if m.get("v0")}):
    _p = E.pitch_v0(_v)
    check(all(_M.scale(_p, _t) <= _M.pay(_v, _t, 0) for _t in range(8))
          and any(_M.scale(_p + 1, _t) > _M.pay(_v, _t, 0) for _t in range(8)),
          "pitch_v0(%d) = %d is the largest V0 no tier's pitch overstates the pay of" % (_v, _p))
_red = E.pitch_bad(_pg, E.set_talks(_pg)) or E.pitch_bad(
    dict(_pg, recs=[dict(r, v0=_pcv) if r is _rec else r for r in _pg["recs"]]), E.set_talks(_pg))
check(_red and "MG5PITCH" in _red, "RED ARM: MG5PITCH carrying the mission's own V0 (the round "
      "number the pay draws under, as shipped until 2026-12-18) is refused", got=_red)
_red = E.value_bad([dict(r, v0=0) if r is _rec else r for r in _pg["recs"]], E.set_talks(_pg))
check(_red and "MG5PITCH" in _red, "RED ARM: MG5PITCH with no V0 (the owner's 0 CR) is refused",
      got=_red)
_cp = _set("CHECKPOINT")
_ts = E.set_talks(_cp)
for _t in _ts:
    if _t["name"] == "MG59PITCH":
        for _nd in _t["nodes"]:
            for _c in _nd.get("choices", ()):
                _c["ops"] = [(o, [1] if o in ("mission", "canmsn") else a) for o, a in _c["ops"]]
_red = E.given_bad(_cp, _ts)
check(_red and "DIPLOMATIC BAG" in _red, "RED ARM: MG59PITCH's `mission 1` (the board's "
      "DIPLOMATIC BAG, as shipped until 2026-12-16) is refused", got=_red)


# ---- (23.18.7, the owner 2026-12-18, AMENDED the same day: "We still want it
# to FEEL like they discovered it") THE GUARANTEED MEETING: at NEW RUN the run
# rolls D (rrgal.pg_roll) - 1 <= D <= the home's lanes from REGULUS less
# PG_IN - and the FIRST system a lane enters at D lanes from REGULUS takes a
# pilot drawn UNIFORMLY among the meetings left (encounters and missions
# alike) and PLACES it (rrenc.pg_lane): an encounter on a random POI of the
# system (never the gate arrived through), a mission on a random station's
# board the cap gives a row. Over routes of every shape it is USED EXACTLY
# ONCE, never sooner than PG_IN lanes in and never at REGULUS
import random                                               # noqa: E402
import rrnav as NV                                          # noqa: E402
import rrmsn as MS                                          # noqa: E402
_SYS = {}


def _rec(g, gs, n):
    k = (gs, n)
    if k not in _SYS:
        _SYS[k] = G.system_bytes(G.generate(G.node_context(g, n)))
    return _SYS[k]


def _gate(g, gs, n, came):
    rec = _rec(g, gs, n)
    sy = G.generate(G.node_context(g, n))
    return [i for i, p in enumerate(sy["pois"]) if p["kind"] == NV.K_GATE
            and G.gate_node(g, n, p["name"]) == came][0]


def pg_routes(gs, known, model=E.pg_lane, routes=4):
    """-> [(uses: [(lanes, node, dist, pguar, pgsel, arrival gate)], D, home's
    dist, pool)] - each route walked until REGULUS (or 80 lanes): the first
    forward, the rest random walks"""
    g = G.galaxy(gs)
    pool = E.ram_load(gs, g, SHIP, E.RUN_BUDGET, known)["pool"]
    to = G.hops(g, g["regulus"])
    d0 = G.pg_roll(gs, g)
    rng = random.Random(gs * 7919 + known)
    out = []
    for k in range(routes):
        pg, sel, node, lanes, uses = d0, 0, g["home"], 0, []
        while node != g["regulus"] and lanes < 80:
            nb = g["nodes"][node]["nb"]
            fw = [j for j in nb if to[j] < to[node]]
            came, node = node, (rng.choice(fw) if k == 0 or rng.random() < 0.6 else rng.choice(nb))
            lanes += 1
            here = _gate(g, gs, node, came)
            p2, s2 = model(pg, sel, gs, node, to[node], pool, 0, _rec(g, gs, node), here)
            if p2 != pg and p2 & G.PG_USED:
                uses.append((lanes, node, to[node], p2, s2, here))
            pg, sel = p2, s2
        out.append((uses, d0, to[g["home"]], pool))
    return out


def pg_check(gs, kn, model=E.pg_lane, routes=4):
    bad, n, kinds = [], 0, {}
    for uses, d0, dh, pool in pg_routes(gs, kn, model, routes):
        n += 1
        if not 1 <= d0 <= dh - G.PG_IN:
            bad.append("galaxy %d: D %d outside 1..%d" % (gs, d0, dh - G.PG_IN))
        if len(uses) != 1:
            bad.append("galaxy %d known %02X: used %d times %r" % (gs, kn, len(uses), uses))
            continue
        la, nd, di, p2, s2, here = uses[0]
        card, poi = s2 & 7, s2 >> 3
        rec = _rec(G.galaxy(gs), gs, nd)
        kind = rec[16 + 16 * poi + 5] if poi < rec[3] else None
        if la < G.PG_IN or not 1 <= di <= d0 or p2 & G.PG_NODE != nd or not card:
            bad.append("galaxy %d: used %d lanes in at node %d, %d from REGULUS (D %d), %02X %02X"
                       % (gs, la, nd, di, d0, p2, s2))
        elif p2 & G.PG_BOARD:
            st = [i for i in range(rec[3]) if rec[16 + 16 * i + 5] == NV.K_STATION]
            s_ = ((MS.in_hash(gs, MS.w_cap(nd)) >> 8) * len(st)) >> 8
            if poi not in [st[(s_ + j) % len(st)] for j in range(min(len(st), MS.BOARD_CAP))]:
                bad.append("galaxy %d: the mission on POI %d, no station the cap gives a row" % (gs, poi))
            kinds["msn"] = kinds.get("msn", 0) + 1
        else:
            r = next(x for x in pool if x["trig"] == E.TRIG_ARRIVE and E.set_card(x["set"]) == card)
            cls = [i for i in range(min(rec[3], 16)) if i != here and rec[16 + 16 * i + 5] != NV.K_STATION
                   and r["places"] >> E.place_class(rec[16 + 16 * i:32 + 16 * i]) & 1]
            if poi == here or kind == NV.K_STATION or poi >= 16 or (cls and poi not in cls):
                bad.append("galaxy %d: the encounter on POI %d (the gate arrived through %d, kind %r, its "
                           "classes' POIs %r)" % (gs, poi, here, kind, cls))
            kinds["enc"] = kinds.get("enc", 0) + 1
        kinds.setdefault("cards", {})
        kinds["cards"][card] = kinds["cards"].get(card, 0) + 1
    return bad, n, kinds


_bad, _n, _enc, _msn, _cards = [], 0, 0, 0, {}
for gs in range(1, 41):
    for kn in (0, 0x0E):
        b_, n_, k_ = pg_check(gs, kn)
        _bad += b_
        _n += n_
        _enc += k_.get("enc", 0)
        _msn += k_.get("msn", 0)
check(not _bad, "THE GUARANTEED MEETING: over 40 galaxies x 4 routes x 2 slots (%d runs) used EXACTLY "
      "ONCE, at least %d lanes in, at D's system (a lane nearer with no place), never REGULUS; an "
      "encounter on a POI of its classes - never the gate arrived through, never a station - a mission "
      "on a station the cap gives a row (%d encounters, %d missions)" % (_n, G.PG_IN, _enc, _msn),
      got=_bad[:3])
check(_enc and _msn, "both kinds are placed", got=(_enc, _msn))


def _forced_gate(pg, sel, gs, node, dist, pool, pmeet, rec, here):   # RED ARM: the gate
    p2, s2 = E.pg_lane(pg, sel, gs, node, dist, pool, pmeet, rec, here)
    return (p2, (s2 & 7) | here << 3) if p2 != pg and s2 and not p2 & G.PG_BOARD else (p2, s2)


check(any(pg_check(gs, 0, _forced_gate, 1)[0] for gs in range(1, 21)),
      "RED ARM: an encounter forced on the gate arrived through is refused")


def _never_used(pg, sel, gs, node, dist, pool, pmeet, rec, here):    # RED ARM: no USED mark
    p2, s2 = E.pg_lane(pg, sel, gs, node, dist, pool, pmeet, rec, here)
    return (pg if p2 & G.PG_USED else p2), s2


check(any(pg_check(gs, 0, _never_used, 2)[0] for gs in range(1, 21)),
      "RED ARM: a guarantee never marked USED is placed again at a second system at D")

# WHICH PILOT: UNIFORM among the meetings left - every kind alike. Over 200
# galaxies (a fresh slot, the path's system at D), each of the five is drawn,
# none more than twice as often as another, and where an encounter AND a
# mission are both loaded the mission is drawn in some of them. RED ARM: the
# encounters first (a mission only when none is left) draws no mission there


def picks(pick=None):
    cnt, mixed_msn, mixed = {}, 0, 0
    for gs in range(1, 201):
        g = G.galaxy(gs)
        pool = E.ram_load(gs, g, SHIP, E.RUN_BUDGET, 0)["pool"]
        c = E.pg_cands(pool, 0)
        k = (pick or E._pg_pick)(gs, 7, c)
        cnt[k[1]] = cnt.get(k[1], 0) + 1
        if any(x[2] for x in c) and not all(x[2] for x in c):
            mixed += 1
            mixed_msn += k[2]
    return cnt, mixed, mixed_msn


_cnt, _mx, _mm = picks()
check(sorted(_cnt) == [1, 2, 3, 4, 5] and max(_cnt.values()) <= 2 * min(_cnt.values()) and _mm,
      "WHICH PILOT: uniform over the meetings left - each of the five drawn, none twice another (%r); a "
      "mission drawn in %d of the %d galaxies that load both kinds" % (_cnt, _mm, _mx))


def _enc_first(gseed, node, c):
    e = [x for x in c if not x[2]] or c
    return e[E._hi_pick(gseed, node << 8 | E.PG_WPILOT, len(e))]


check(picks(_enc_first)[2] == 0, "RED ARM: the encounters first draw no mission where both are loaded")
_g = G.galaxy(5)
_pool = E.ram_load(5, _g, SHIP, E.RUN_BUDGET, 0)["pool"]
_k = next(k for k, r in enumerate(_pool) if r["trig"] == E.TRIG_ARRIVE and E.set_card(r["set"]))
_c = E.set_card(_pool[_k]["set"])
eq(E.pg_entry((G.PG_USED | 7, _c | 4 << 3, 0), 7, 4, _pool), _k,
   "the guaranteed encounter waits at its POI (pg_entry: the card's ARRIVE)")
eq([E.pg_entry(x, 7, 4, _pool) for x in ((G.PG_USED | 7, _c | 4 << 3, 1 << _c), (G.PG_USED | 7, _c | 5 << 3, 0),
                                          (G.PG_USED | 6, _c | 4 << 3, 0), (0xC0 | 7, _c | 4 << 3, 0),
                                          (3, _c | 4 << 3, 0), (G.PG_USED | 7, 4 << 3, 0))],
   [None] * 6, "...and nowhere else: its pilot met, another POI, another node, the board's arm, pending, "
   "spent")

done("t_regulus_enc")
