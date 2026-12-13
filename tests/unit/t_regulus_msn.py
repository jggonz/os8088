#!/usr/bin/env python3
"""t_regulus_msn - Regulus Run's MISSIONS (docs/REGULUS-SPEC.md 24): the host
reference (tools/rrmsn.py) and the pack's mission records (tools/rrenc.py).
regulus-msn-exact holds the guest to the same model.

Host only:

  * `rrmsn.py --selfcheck` passes (the records, the names, the rivals, pay
    and the one tier rule, standing, placement forward over 39 galaxies with
    the rare backward draw, the log's lanes, lapse, the in-system failure,
    the sweep, only ACTIVE missions counting, the talk's end);
  * the MISSIONS set builds: every mission's HEADER is followed by its
    MD_STEPS steps, the names sit at the set's end reversed, a pack holding
    the set reads back (pack_read: the names inside the set's length), every
    step talk passes decision 7's path rule;
  * the hold's FLAG test: no mission crate (232..238), EFFECTS or CRATE is
    trade goods; every mission crate is CRATE's row;
  * the RUN block holds RRRN_MSN at 650 for 80 bytes and the save is v14;
  * every shipped mission placed from every station of 4 galaxies: step 1
    placed forward unless the draw is under BACK_P, and its pay inside the
    tier's window;
  * FORWARD ONLY (24.4.1.1): every shipped mission of MISSIONS, B and C
    accepted at every node of 4 galaxies and advanced through its steps on
    the model's draws - its systems a path, none left and met again (the
    giver's included), three at most; RED: the old placement (the giver's
    node a candidate) sends THE LONG TABLE and CUTTER 9 back;
  * RED ARMS, watched go red: a `giver dock` after a move is refused, as
    is a fourth system; a step talk with an END that passes no mstep
    is refused (and accepted with failend); a mission whose step count is 0
    is refused; a draw after a KILL step is refused; a name past 16 cells is
    refused; a pirate's takecargo taking a mission crate would be goods;
  * THE STAR (24.14.4): at most rrmsn.SUN_MAX_PCT of the class-placed
    steps may resolve to the sun, a SUN-only step only where SUN_MEANT
    names it; RED: SUN back on the 48 old masks fails the build.
"""
import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import rrenc as E                                           # noqa: E402
import rrgal as G                                           # noqa: E402
import rrmsn as M                                           # noqa: E402
import rrship as S                                          # noqa: E402

try:
    M.selfcheck()
    ok = True
except AssertionError as e:
    ok = str(e)
eq(ok, True, "rrmsn.py --selfcheck")

# ---- the sets: (23.19.9) the twenty-three MIXED groups, a faction's encounters
# and its missions, and (24.14.5) the two GENERIC groups, missions alone;
# every one of the seventy-eight (24.14: m1-m15, the twenty-five, m41-m54,
# m55-m68 and the generics g1-g10) in exactly one
ALL_MSNS = E.MSNS + E.MSNS2 + E.MSNS3 + E.MSNS4 + E.MSNS5A + E.MSNS5B + E.MSNS6
eq(sorted(m['name'] for sd in E.MSN_GROUPS for m in sd['msns']),
   sorted(m['name'] for m in ALL_MSNS), "the seventy-eight, each in one group")
eq(len(ALL_MSNS), 78, "seventy-eight missions (24.14: m1-m40, m41-m54 of MERIDIAN, GORSE CO "
   "and the SCALLYWAGS, m55-m68 of THE FEDS, THE ORG, THE KLANG, 24.14.5's ten generics)")
for sd in E.MSN_GROUPS:
    raw, recs = E.build_set(sd, drafts=True)
    trigs = [r['trig'] for r in recs]
    k = 0
    hdrs = []
    while k < len(recs):
        if trigs[k] == E.TRIG_MISSION:
            n = recs[k]['msn']['steps']
            hdrs.append(k)
            eq(trigs[k + 1:k + 1 + n], [E.TRIG_STEP] * n, "a header's %d steps follow it" % n)
            k += 1 + n
        else:
            check(trigs[k] < E.TRIG_STEP and not hdrs, "a step lies after a header, the "
                  "encounters before the missions")
            k += 1
    eq([M.name_of(raw, i) for i in range(len(hdrs))], [m['name'] for m in sd['msns']],
       "%s: the names, at the set's end, reversed (24.2.2)" % sd['name'])
    check(raw[7] & M.SF_MSN and len(hdrs) == len(sd['msns'])
          and (len(sd['recs']) or sd in E.MSN_SETS6),
          "%s carries SF_MSN, its missions and encounters (a GENERIC group its "
          "missions alone, 24.14.5)" % sd['name'])
    for r in recs:
        check(not r['flags'] & E.EF_PLACED or r['trig'] < E.TRIG_STEP,
              "no mission record is EF_PLACED")

# ---- (24.14, 2026-12-11) THE TWENTY-FIVE ARE POSITIVE: the owner's "these
# should generally be positive, with negatives either rolled for at a low
# rate or not present". In m16-m40's groups' talks a NEGATIVE op (a cost
# said in the foot, 20.15/20.16, a standing loss, a failure) stands only in
# a ROLL's outcome whose base weight is at most 32 of 256 and that no mod
# raises; never on a choice itself. A PRICE the player chooses is not one:
# a `takecr` on a choice that buys something with it (`give`, `upgrade`,
# fuel, intel, a site) is a trade - 23.17.6's GOODWILL pairs, which share
# these groups since the merge, sell (MERFAIR's medicine)
_NEG = ("hurt", "drain", "lose", "takecr", "track", "jam", "debt", "pinch", "unrack")
_BUYS = ("give", "upgrade", "givefuel", "learn", "site")


def neg_ops(ops):
    trade = any(n in _BUYS for n, v in ops)
    return [n for n, v in ops if (n in _NEG and not (n == "takecr" and trade))
            or (n == "rep" and v[1] < 0) or (n == "mstep" and v[0] == 0xFF)]


def positive_bad(sets):
    import rrtalk as R_
    bad, nroll = [], 0
    for sd in sets:
        for t in E.set_talks(sd):
            for nd in t["nodes"]:
                for c in nd["choices"]:
                    own = [(n, v) for n, v in c["ops"] if n != "roll"]
                    if neg_ops(own):
                        bad.append("%s.%s %s: %r" % (t["name"], nd["name"], c["label"], neg_ops(own)))
                    for n, v in c["ops"]:
                        if n != "roll":
                            continue
                        tot = sum(o[0] for o in v[1])
                        for w, mods, ops, to in v[1]:
                            if neg_ops(ops):
                                nroll += 1
                                if w * 8 > tot or any(m[0] > 0 for m in mods):
                                    bad.append("%s.%s -> %s: %d of %d" % (t["name"], nd["name"],
                                                                           to, w, tot))
    return bad, nroll


_P4 = [sd for sd in E.MSN_GROUPS if any(m in E.MSNS4 + E.MSNS5A for m in sd["msns"])]
_pb, _pn = positive_bad(_P4)
eq((len(_P4), _pb), (11, []), "m16-m54: every negative a roll's outcome of 1 in 8 at most, "
   "none raised by a mod, none on a choice (%d such outcomes)" % _pn)
# (24.14, m55-m68) THE FEDS', THE ORG's and THE KLANG's six groups of
# 2026-12-11 (56-61) are held to the same rule
_P5B = [sd for sd in E.MSN_GROUPS if any(m in E.MSNS5B for m in sd["msns"])]
_pb5, _pn5 = positive_bad(_P5B)
eq((len(_P5B), _pb5), (6, []), "m55-m68: every negative a roll's outcome of 1 in 8 at most, "
   "none raised by a mod, none on a choice (%d such outcomes)" % _pn5)
check(positive_bad([E.msn_group("DEAD AIR")])[0],
      "RED ARM: m7's DEAD AIR (a 14%% jam, a `rep -1` on LEAVE IT DARK) is not held to it")
check(neg_ops([("takecr", None)]) == ["takecr"] and not neg_ops([("takecr", None), ("give", None)]),
      "RED ARM: a bare `takecr` on a choice is a negative; one that buys goods is a trade")

# ---- (24.14.2, 2026-12-11) IN-SYSTEM AND CROSS-SYSTEM: the owner's "a good
# number that start and end within the same system". The regular missions
# (not the meetings', not the end missions) keep each side at
# rrmsn.BALANCE_MIN_PCT at least, and every faction that gives missions
# gives an in-system one (BALANCE_WAIVED, empty since m55-m68) - the build's rule
# (rrenc.ship_pack). Every scope says what its route does. RED ARMS: the
# shipped missions with the in-system ones of the m41-m54 (or the m55-m68)
# groups flipped to cross-system fall under the floor; a faction's every in-system mission
# flipped leaves it with none; one mission's scope flipped is refused
_RG = E.regular_groups()
_ni, _nx, _per = M.scope_counts(_RG)
eq((_ni, _nx, M.scope_balance(_RG)), (44, 34, []),
   "the regular missions: 44 in-system, 34 cross-system, the balance kept",
   why="m1-m68: m41-m54 and m55-m68 each ten in-system, and m19/m21/m24 and "
       "STAMP DUTY/THE GIFT BASKET/THE INVITATION converted (24.14.2): 34 and 34; "
       "24.14.5's ten generics all in-system")
eq((M.BALANCE_MIN_PCT, M.BALANCE_WAIVED), (40, ()),
   "the floor 40%, no faction waived (24.14.2: m55-m68 brought THE ORG its in-system missions)")
check(all(_per[f][0] for f in range(1, 7)), "every faction (MERIDIAN, GORSE, SCALLYWAGS, FEDS, "
      "ORG, KLANG) gives an in-system mission")


def _flip(groups, pick):
    return [dict(sd, msns=tuple(dict(m, scope=m["scope"] | M.SC_CROSS) if pick(sd, m) else m
                                for m in sd["msns"])) for sd in groups]


# (the shares' red arms over the faction groups alone: 24.14.5's ten generic
# in-system missions would hold either share's flip over the floor)
_RG0 = [sd for sd in _RG if sd not in E.MSN_SETS6]
_new = {sd["id"] for sd in E.MSN_SETS5A}
check(M.scope_balance(_flip(_RG0, lambda sd, m: sd["id"] in _new)),
      "RED ARM: m41-m54's in-system missions flipped to cross-system fall under the floor")
check(M.scope_balance(_flip(_RG, lambda sd, m: (m.get("facs") or sd["facs"]) == 1 << 2)),
      "RED ARM: every SCALLYWAGS mission cross-system leaves a faction with no in-system one")
_new5b = {sd["id"] for sd in E.MSN_SETS5B}
check(M.scope_balance(_flip(_RG0, lambda sd, m: sd["id"] in _new5b)),
      "RED ARM: m55-m68's in-system missions flipped to cross-system fall under the floor")
check(M.scope_balance(_flip(_RG, lambda sd, m: (m.get("facs") or sd["facs"]) == 1 << 4)),
      "RED ARM: every ORG mission cross-system is refused - THE ORG is waived no longer")
try:
    E.ship_pack([dict(sd, msns=_flip([sd], lambda sd, m: sd["id"] in _new)[0]["msns"])
                 if sd in _RG else sd for sd in E.SETS if sd not in E.MSN_SETS6])
    _red = False
except ValueError as e:
    _red = "balance" in str(e) or "scope" in str(e)
check(_red, "RED ARM: the build (ship_pack) refuses the flipped pack")
_m = E.MSN_BYNAME["THE CANARY"]
check(any("scope" in b for b in M.check_mission(
    dict(_m, scope=M.SC_CROSS, steps=[dict(x, where=M.where_byte(x["where"])) for x in _m["steps"]]),
    E.set_talks(E.msn_group("THE CANARY")))),
    "RED ARM: THE CANARY (in-system) marked cross-system is refused")

# ---- (24.4.1.4, the mission fuel pass 2026-12-13) A MISSION'S JUMP FUEL IS A
# REFUND OF ITS WAY: a CROSS-SYSTEM mission's alone, at its END (`mstep
# done`), MSN_JF_MAX (1) unit; a FUEL RUN (REFUEL) its cargo, 2 at most. The
# shipped grants: eight cross-system missions 1 unit each, THE DRY FEAST 2,
# no in-system mission any. RED ARMS: THE CONSIGNMENT's 2 units back, STAMP
# DUTY's (in-system) 2 units back, THE SURVEY LINE's unit as an ADVANCE in
# its offer - each refused, and the build refuses the first
import rrtalk as _R                                         # noqa: E402


def _mtalks(name):
    return E.set_talks(E.msn_group(name))


def _mchk(m, ts):
    return M.check_mission(dict(m, steps=[dict(x, where=M.where_byte(x["where"]))
                                          for x in m["steps"]]), ts)


def _grants(m, ts):
    names = {x.get("talk") for x in m["steps"]} | {m.get("offer")}
    return [v[1] for t in ts if t["name"] in names for nd in t["nodes"]
            for c0 in nd["choices"] for c in _R.variants(c0)
            for o, v in c["ops"] if o == "give" and v[0] == _R.R_JFUEL]


_fuel = {}
for _nm, _m in sorted(E.MSN_BYNAME.items()):
    _g = _grants(_m, _mtalks(_nm))
    if _g:
        _fuel[_nm] = (max(_g), bool(_m.get("scope", 0) & M.SC_CROSS))
eq(sorted(_fuel.items()), sorted({
    "THE CONSIGNMENT": (1, True), "THE ASSAY": (1, True), "SOLIDARITY RUN": (1, True),
    "THE SURVEY LINE": (1, True), "DIPLOMATIC BAG": (1, True), "THE GRAND PRIZE": (1, True),
    "DUEL OF SONGS": (1, True), "THE FEAST ROAD": (1, True), "THE DRY FEAST": (2, True),
    "THE SKIMMER RUN": (1, False)}.items()),
   "the shipped missions' jump fuel: eight cross-system refunds of 1 unit, THE DRY FEAST's 2, "
   "and 24.14.5's in-system FUEL RUN (THE SKIMMER RUN, its own skim) 1",
   why="before the mission fuel pass: 14 missions, 5 of them in-system, 9 of them 2 units")
eq((M.MSN_JF_MAX, M.MSN_JF_RUN), (1, 2), "a refund 1 unit at most, a fuel run's cargo 2")


def _doctor(ts, talk, n, into=None):
    """the talks with talk's every `give JFUEL` made n units - or, into
    another talk, a `give JFUEL n` added to its first accepting choice"""
    ts = copy.deepcopy(ts)
    for t in ts:
        for nd in t["nodes"]:
            for c in nd["choices"]:
                if into is None and t["name"] == talk:
                    c["ops"] = [(o, [v[0], n]) if o == "give" and v[0] == _R.R_JFUEL else (o, v)
                                for o, v in c["ops"]]
                elif t["name"] == into and any(o == "mission" for o, _ in c["ops"]):
                    c["ops"] = list(c["ops"]) + [("give", [_R.R_JFUEL, n])]
                    into = ""
    return ts


_c = E.MSN_BYNAME["THE CONSIGNMENT"]
check(any("1..1 units" in b for b in _mchk(_c, _doctor(_mtalks("THE CONSIGNMENT"), "MG43DESK", 2))),
      "RED ARM: THE CONSIGNMENT's 2 units back is refused")
_sd = E.MSN_BYNAME["STAMP DUTY"]
check(any("IN-SYSTEM" in b for b in _mchk(_sd, [dict(t, nodes=[dict(nd, choices=[dict(
    c, ops=list(c["ops"]) + [("give", [_R.R_JFUEL, 1])]) if ("mstep", [0]) in c["ops"] else c
    for c in nd["choices"]]) for nd in t["nodes"]]) if t["name"] == "MG29DESK" else t
    for t in _mtalks("STAMP DUTY")])),
      "RED ARM: STAMP DUTY (in-system) with a unit of jump fuel back is refused")
_sl = E.MSN_BYNAME["THE SURVEY LINE"]
check(any("advance" in b for b in _mchk(_sl, _doctor(_mtalks("THE SURVEY LINE"), None, 1,
                                                      into="MG54OFFER"))),
      "RED ARM: THE SURVEY LINE's unit paid in its OFFER (an advance) is refused")
_orig_load = E.set_talks
try:
    E.set_talks = lambda sd, *a, **k: (_doctor(_orig_load(sd, *a, **k), "MG43DESK", 2)
                                       if any(m["name"] == "THE CONSIGNMENT" for m in sd.get("msns", ()))
                                       else _orig_load(sd, *a, **k))
    E.build_set(E.msn_group("THE CONSIGNMENT"), drafts=True)
    _red = False
except ValueError as e:
    _red = "24.4.1.4" in str(e)
finally:
    E.set_talks = _orig_load
check(_red, "RED ARM: the build (build_set) refuses THE CONSIGNMENT with 2 units back")

# ---- (24.14.4, 2026-12-11) THE STAR: "a lot of missions are sending me to
# the sun". Of the steps placed by class (no DOCK, no END MISSION's FIXED
# body) at most rrmsn.SUN_MAX_PCT carry SUN, and a SUN-only step is named in
# SUN_MEANT. Shipped: m67's blessing alone. RED ARMS: SUN put back on the
# 48 other masks that carried it before (by mission and step) is refused by
# the build; m67's step unnamed is refused
_SUN_WAS = (("DEAD AIR", 1), ("THE PICKET LINE", 1), ("HOT CARGO", 1), ("HOT CARGO", 2),
            ("WANTED: 1 PIRATE", 1), ("PREFERRED CLIENT", 2), ("REPOSSESSION", 1),
            ("THE DRY FEAST", 1), ("THE THIN MEAD", 1), ("PRICE OF SALT", 1), ("A GOOD OMEN", 1),
            ("THE STRIKE FUND", 2), ("SCAB WATCH", 1), ("THE NEW MEMBER", 1), ("THE CENSUS", 1),
            ("SAFE CONDUCT", 1), ("PLATINUM TOP-UP", 1), ("THE BOAST", 1), ("THE INVITATION", 1),
            ("THE BRASS SCALES", 1), ("MARKET DAY", 1), ("MARKET DAY", 3), ("MARKET DAY", 4),
            ("THE SAFETY DRILL", 1), ("THE RAFFLE PRIZE", 1), ("THE BALLOT BOX", 1),
            ("SOLIDARITY RUN", 1), ("SOLIDARITY RUN", 2), ("SOLIDARITY RUN", 3), ("THE FORTUNE", 1),
            ("THE TEA URN", 1), ("THE SURVEY LINE", 1), ("THE SPEED TRAP", 1),
            ("THE AUDIT TRAIL", 1), ("THE AUDIT TRAIL", 2), ("FORM 7B", 1), ("THE MANIFEST", 1),
            ("LOYALTY SURVEY", 2), ("THE WELCOME PACK", 1), ("THE GRAND PRIZE", 1),
            ("THE GRAND PRIZE", 4), ("DUEL OF SONGS", 1), ("THE CHALLENGE", 1),
            ("THE FEAST ROAD", 1), ("THE DESERTER", 1), ("THE DESERTER", 2), ("EXIT INTERVIEW", 1),
            ("EXIT INTERVIEW", 2))
_PG = E.placed_groups()
_sn, _ss = M.sun_steps(_PG)
eq((_sn, _ss, M.sun_bad(_PG)), (93, [("THE LONGSHIP", 3, 1)], []),
   "93 class-placed steps, one at the SUN (m67's blessing, SUN_MEANT), the cap kept",
   why="before 2026-12-11: 49 of the 81 carried SUN; 24.14.5's generics twelve more, none")
eq((M.SUN_MAX_PCT, M.SUN_MEANT), (5, (("THE LONGSHIP", 3),)), "the cap 5%, one step meant")


def _sunback(sets, which):
    return [dict(sd, msns=tuple(dict(m, steps=[dict(s, places=s["places"] | 1)
                                               if (m["name"], k + 1) in which else s
                                               for k, s in enumerate(m["steps"])])
                                for m in sd["msns"]))
            if sd.get("msns") and "endcard" not in sd else sd for sd in sets]


_back = _sunback(E.SETS, set(_SUN_WAS))
check(len(M.sun_steps(E.placed_groups(_back))[1]) == 49 and M.sun_bad(E.placed_groups(_back)),
      "RED ARM: SUN back on the 48 old masks - 49 of 81 at the star, over the cap")
try:
    E.ship_pack(_back)
    _red = False
except ValueError as e:
    _red = "places" in str(e)
check(_red, "RED ARM: the build (ship_pack) refuses the pack with SUN back on the old masks")
check(M.sun_bad(E.placed_groups(_sunback(E.SETS, set(_SUN_WAS[:4])))),
      "RED ARM: SUN back on four of them (5 of 81, 6%) is over the 5% cap")
check(M.sun_bad(_PG, meant=()), "RED ARM: m67's SUN-only step not named in SUN_MEANT is refused")

raw, recs = E.build_set(E.msn_group("THE SPARE PUMP"), drafts=True)
base = E.base_build()
pk = E.pack_build([E.base_set(base), raw])
rd = E.pack_read(pk)
eq(len(rd['sets'][1]['recs']), len(recs), "the pack reads the set back, names and all")

# ---- red arms: the pack's rules
def refused(sd, what):
    try:
        E.build_set(sd, drafts=True)
    except (ValueError, SystemExit):
        return
    check(False, "RED ARM passed: " + what)


def grp(name):
    """(23.19.9) a deep copy of the mixed group holding mission `name`, and
    that mission's dict in it"""
    sd = copy.deepcopy(E.msn_group(name))
    return sd, next(m for m in sd['msns'] if m['name'] == name)


bad, m_ = grp("THE SPARE PUMP")
m_['steps'] = []
refused(bad, "a mission of 0 steps")
bad, m_ = grp("WANTED: 1 PIRATE")
m_['steps'][1]['where'] = 'near 2'
refused(bad, "a draw after a KILL step")
bad, m_ = grp("WANTED: 1 PIRATE")
m_['steps'][1]['where'] = 'giver dock'
refused(bad, "WANTED's claim back at the giver after the rival's node (24.4.1.1: forward only)")
bad, m_ = grp("THE LONG TABLE")
m_['steps'][2]['where'] = 'near 1'
import rrtalk as R                                          # noqa: E402
refused(bad, "THE LONG TABLE's feast a lane on from the ice: a fourth system (24.4.1.1)")
_lt = E.MSN_BYNAME["THE LONG TABLE"]
eq(M.check_mission(dict(_lt, steps=[dict(x, where=M.where_byte(x['where'])) for x in _lt['steps']]),
                   R.load(os.path.join(E.ENCDIR, E.msn_group("THE LONG TABLE")['file']))), [],
   "...and THE LONG TABLE as shipped passes")
bad, m_ = grp("THE SPARE PUMP")
m_['name'] = 'X' * 17
refused(bad, "a name past 16 cells")
bad, m_ = grp("THE SPARE PUMP")
m_['steps'][0]['talk'] = 'MG1OFFER'
refused(bad, "a step talk with an END that passes no mstep (MG1OFFER's NOT TODAY)")
import rrtalk as R                                          # noqa: E402
ts = R.load(os.path.join(E.ENCDIR, E.msn_group("THE SPARE PUMP")['file']))
t = [x for x in ts if x['name'] == 'MG1OFFER'][0]
check(M._talk_covers(t) is not None, "MG1OFFER reaches END with no mstep")
t['failend'] = True
eq(M.check_mission(dict(name='A', steps=[dict(kind=0, where=0, places=2, talk='MG1OFFER')]), ts),
   [], "...and failend says it is meant")

# ---- the hold's flag test (24.12)
for i in range(M.I_MSN0, M.I_MSN0 + M.LOG_N):
    check(not S.is_goods(i), "mission crate %d is not trade goods" % i)
    eq(S.ITEMS[i], S.ITEMS[S.I_CRATE], "mission crate %d is CRATE's row" % i)
check(not S.is_goods(S.I_EFFECTS) and not S.is_goods(S.I_CRATE), "EFFECTS and CRATE are not goods")
check(S.is_goods(S.I_FOOD), "FOOD is goods")
eq(S.hold_surrender([(M.I_MSN0, 1), (S.I_FOOD, 4)]), [(M.I_MSN0, 1), (0, 0)],
   "takecargo leaves a mission crate")
# RED ARM: the old range test would take it
check(0 < M.I_MSN0 and not (1 <= M.I_MSN0 <= 9), "the old 1..9 range never named a crate id")

# ---- the RUN block
eq(G.run_at('run_msn'), 650, "RRRN_MSN at 650")
eq(G.run_at('run_talkx') - G.run_at('run_msn'), 80, "...80 bytes")
eq(S.SL_VER, 21, "REGULUS.SAV v21 (RR_ABI 183: the real perks and upgrades, run_perks re-meant - REGULUS-SPEC 15.10.2)")

# ---- every shipped mission from every station of 4 galaxies
pool = [dict(set=sd['id'], raw=r['raw'] if 'raw' in r else E.record_bytes(r), name=r.get('name'))
        for sd in E.MSN_GROUPS for r in E.build_set(sd, drafts=True)[1]]
nback = nall = 0
for seed in (3, 77, 1234, 40001):
    g = G.galaxy(seed)
    dep = M.depth(g)
    run = M.Run(g, seed, pool)
    for node in range(len(g['nodes'])):
        tier = g['nodes'][node]['tier']
        for pi in run.headers():
            for poi in range(3):
                x = M.in_hash(seed, M.w_board(node, poi, 1))
                o = run.offer(pi, node, poi, x, tier)
                if o is None:
                    continue
                nall += 1
                nback += o['back']
                h = run.header(pi)
                lo = M.scale(h['v0'], tier) * 28 // 32
                hi = M.scale(h['v0'], tier) * 35 // 32 * (M.BACK_MULT if o['back'] else 1)
                check(lo <= o['pay'] <= hi, "the pay inside the tier's window", got=o['pay'])
                check(o['back'] == (dep[o['tnode']] > dep[node]), "backward means deeper")
check(nall > 500 and nback * 8 < nall, "most offers forward (%d of %d backward)" % (nback, nall))


# ---- FORWARD ONLY (24.4.1.1): every shipped mission of the three sets,
# accepted at every node of 4 galaxies on three draws and advanced through
# every step on Run.advance's own draws - its systems a PATH (none left and
# met again, the giver's included) of at most three
def _front():
    """[(set id, record)] of every mixed group, as the pool orders them
    (23.19.9): every set's MISSION records first, then every other record -
    so a header's index stays a byte now the groups' records pass 255"""
    rs = [(sd['id'], E.build_set(sd, drafts=True)[1]) for sd in E.MSN_GROUPS]
    return ([(sid, r) for sid, x in rs for r in x if E.msn_rec(r)]
            + [(sid, r) for sid, x in rs for r in x if not E.msn_rec(r)])


def walk(place=None):
    """-> (routes walked, [the first few that went back or past three])"""
    keep = M.place
    if place is not None:
        M.place = place
    try:
        allp = [dict(set=sid, raw=r['raw'] if 'raw' in r else E.record_bytes(r))
                for sid, r in _front()]
        n, bad = 0, []
        for seed in (3, 77, 1234, 40001):
            g = G.galaxy(seed)
            for node in range(len(g['nodes'])):
                tier = g['nodes'][node]['tier']
                for pi in [i for i, r in enumerate(allp) if r['raw'][0] & 7 == M.TRIG_MISSION]:
                    run = M.Run(g, seed, allp)
                    for poi in range(3):
                        o = run.offer(pi, node, poi, M.w_board(node, poi, 1), tier)
                        if o is None:
                            continue
                        k = run.accept(o, node, poi)
                        path = [node, o['tnode']]
                        for st in range(2, run.header(pi)['steps'] + 1):
                            run.advance(k, st)
                            path.append(run.m[k * M.ML_SIZE + M.ML_TNODE])
                        n += 1
                        back = [x for i, x in enumerate(path) if x in path[:i] and x != path[i - 1]]
                        # (24.4.1.2) a MOVE never to REGULUS, never past MOVE_MAX lanes
                        # (a giver AT REGULUS - every node is walked - stays `here`)
                        far = [x for i, x in enumerate(path[1:]) if x != path[i] and (
                               x == g['regulus'] or M.hops(g, path[i])[x] > M.MOVE_MAX)]
                        if (back or far or len(set(path)) > M.MAX_SYSTEMS) and len(bad) < 4:
                            bad.append((seed, M.name_of(_names[allp[pi]['set']],
                                                         _hk[pi]), path))
        return n, bad
    finally:
        M.place = keep


_names, _hk = {}, {}
for sd in E.MSN_GROUPS:
    _names[sd['id']] = E.build_set(sd, drafts=True)[0]
_kk = {}
for _pi, (sid, r) in enumerate(_front()):
    if r['trig'] == E.TRIG_MISSION:
        _hk[_pi] = _kk.get(sid, 0)
        _kk[sid] = _hk[_pi] + 1
nw, bad = walk()
check(nw > 1000 and not bad, "%d routes walked over 4 galaxies, every one a forward path of at "
      "most %d systems, never REGULUS, no move past %d lanes: %r"
      % (nw, M.MAX_SYSTEMS, M.MOVE_MAX, bad))


# RED ARM: the placement as it was (the giver's node a candidate) - CUTTER 9's
# `faction FEDS` from a FEDS giver's next system finds the giver's own node
def _old_place(g, where, origin, giver, gfac, h, d, d2):
    return _keep_place(g, where, origin, origin, gfac, h, d, d2) if (where >> 5) in M.MOVES \
        else _keep_place(g, where, origin, giver, gfac, h, d, d2)


_keep_place = M.place
_nw, bad = walk(_old_place)
print("t_regulus_msn: %d forward routes; the old placement: %r" % (nw, bad[:2]))
check(bad, "RED ARM: the giver's node a candidate again - a route goes back (%r)" % bad[:1])


# RED ARM (24.4.1.2): the candidates as they were before 2026-12-11 - REGULUS
# and any distance a candidate - and the owner's report comes back: a board
# mission's `faction`/`rival`/`near` step on REGULUS, or many lanes ahead
def _far_place(g, where, origin, giver, gfac, h, d, d2):
    rel, arg = where >> 5, where & 31
    if rel not in M.MOVES:
        return _keep_place(g, where, origin, giver, gfac, h, d, d2)
    dist, dep, n = M.hops(g, origin), M.depth(g), len(g['nodes'])
    if rel == M.W_NEAR:
        cand = [i for i in range(n) if 1 <= dist[i] <= arg]
    else:
        f = arg if rel == M.W_FACTION else M.rival_of(h, gfac)
        cand = [i for i in range(n) if i != origin and g['nodes'][i]['faction'] == f]
    cand = [i for i in cand if i != giver]
    if not cand:
        return None
    back = [i for i in cand if dep[i] > dep[origin]]
    fwd = [i for i in cand if dep[i] <= dep[origin]]
    pick, isback = (back, True) if (d < M.BACK_P and back) or not fwd else (fwd, False)
    if rel == M.W_NEAR:
        return pick[(d2 * len(pick)) >> 8], isback
    return min(pick, key=lambda i: (dist[i], i)), isback


_nw, bad = walk(_far_place)
print("t_regulus_msn: the old candidates: %r" % bad[:2])
check(bad, "RED ARM: REGULUS and any distance candidates again - a route lands on REGULUS "
      "or runs far ahead (%r)" % bad[:1])
# ...and the pack refuses a `near` past the cap
check(any('24.4.1.2' in b for b in M._route('X', [dict(where=M.W_NEAR << 5 | (M.MOVE_MAX + 1))])),
      "a `near %d` refused by the pack" % (M.MOVE_MAX + 1))


# (24.4.1.3, the owner 2026-12-12) ONE LANE BACK: every move step of every
# shipped mission placed from every node of 4 galaxies on BACKWARD draws (d <
# BACK_P) and forward ones - a backward target is never more than BACK_MAX
# deeper than its origin
def back_sweep(place):
    steps = [M.read_step(r['raw'] if 'raw' in r else E.record_bytes(r))
             for _sid, r in _front() if r['trig'] == E.TRIG_STEP]
    wheres = sorted({st['where'] for st in steps if st['where'] >> 5 in M.MOVES})
    nb = nf = 0
    bad = []
    for seed in (3, 77, 1234, 40001):
        g = G.galaxy(seed)
        dep = M.depth(g)
        for node in range(len(g['nodes'])):
            gfac = g['nodes'][node]['faction']
            for wh in wheres:
                for d in (0, M.BACK_P - 1, 128):
                    for d2 in (0, 85, 170, 255):
                        p = place(g, wh, node, node, gfac, dict(rival=0), d, d2)
                        if p is None:
                            continue
                        t, back = p
                        nb += back
                        nf += not back
                        if back and not dep[node] < dep[t] <= dep[node] + M.BACK_MAX \
                                and len(bad) < 4:
                            bad.append((seed, node, wh, t, dep[node], dep[t]))
    return nb, nf, bad


_nb, _nf, bad = back_sweep(M.place)
check(_nb > 100 and not bad, "%d backward placements (and %d forward): every one exactly %d lane "
      "deeper than its origin, never further back: %r" % (_nb, _nf, M.BACK_MAX, bad))
_nb, _nf, bad = back_sweep(_far_place)
check(bad, "RED ARM: the backward rule as it was (any depth within the move's lanes) - a "
      "backward target 2 or 3 lanes deeper (%r)" % bad[:1])
# ---- (24.14.5) THE GENERICS: ten factionless in-system missions in two
# groups (ODDJOBS, ERRANDS) rolled at rrenc.GEN_WEIGHT, so that a station of
# EVERY faction, in EVERY galaxy, has in-system work to post. Over 60
# galaxies rolled at the build's run RAM, a tier-0 station of each faction a
# galaxy holds offers its in-system row among at least rrenc.GEN_MIN_INSYS
# loaded headers. Each generic header is factionless (`facs` 0: the board's
# "any", 24.9), in-system, offered at every tier, at a board weight under
# every faction mission's. RED ARM: the same galaxies on the pack without
# the two groups - a faction falls to 0 (THE KLANG on galaxy 784E had 1)
_LEAST = E.build_least()
_GSEEDS = list(range(0, 60 * 7, 7))
_fl = E.insys_floor(E.ship_pack(), E.SETS, _GSEEDS, _LEAST)
_flmin = min(min(v) for v in _fl.values() if v)
check(_flmin >= E.GEN_MIN_INSYS == 10,
      "every faction's tier-0 station offers among %d in-system headers at least, in every "
      "galaxy of 60 (want %d; per faction %r)" % (_flmin, E.GEN_MIN_INSYS,
                                                {f: min(v) for f, v in _fl.items() if v}))
_bw = min(m["weight"] for sd in E.MSN_GROUPS if sd not in E.MSN_SETS6 for m in sd["msns"]
          if m["givers"] & 8 and not m["scope"] & M.SC_CROSS)
check(len(E.MSNS6) == 10 and all(
    not m["facs"] and m["givers"] & 8 and not m["scope"] and (m["tlo"], m["thi"]) == (0, 7)
    and 0 < m["weight"] == E.GEN_BOARDW < _bw for m in E.MSNS6)
    and all(sd["weight"] == E.GEN_WEIGHT and not sd["facs"] and not sd["flags"] & E.SF_CORE
            for sd in E.MSN_SETS6),
      "the ten generics: factionless, in-system, every tier, board weight %d under a faction "
      "mission's %d; their groups rolled (never SF_CORE) at %d" % (E.GEN_BOARDW, _bw, E.GEN_WEIGHT))
_SETS0 = tuple(sd for sd in E.SETS if sd not in E.MSN_SETS6)
_fl0 = E.insys_floor(E.ship_pack(_SETS0), _SETS0, _GSEEDS, _LEAST)
check(min(min(v) for v in _fl0.values() if v) < E.GEN_MIN_INSYS,
      "RED ARM: without the generic groups a faction's station falls under the floor "
      "(per faction %r)" % {f: min(v) for f, v in _fl0.items() if v})
_g784 = E.insys_floor(E.ship_pack(_SETS0), _SETS0, [0x784E], _LEAST)
check(_g784[6] == [1], "RED ARM: galaxy 784E without them - THE KLANG's one in-system mission "
      "(%r)" % _g784[6])
done("t_regulus_msn")
