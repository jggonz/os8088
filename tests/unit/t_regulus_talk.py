#!/usr/bin/env python3
"""t_regulus_talk - Regulus Run's CONVERSATIONS (docs/REGULUS-SPEC.md 20):
the host reference every guest conversation is held to.

Host only:

  * `rrtalk.py --check` and `--selfcheck` pass: every talk's graph walked
    (every node reachable, a way to END from each, no node whose choices can
    all be greyed, every op one the guest has code for, every page inside
    both forms' rows and every line inside its width), the packed nodes read
    back as written, the wrap's tokens counted at their widest, four red arms
    in rrtalk itself;
  * the PLAYER: every path of every talk played to its end with credits and
    without, cargo and without - a greyed choice is refused with its reason
    and changes nothing, PAY takes exactly V0 and the pirate LEAVEs, the
    hold handed over is empty after, NO DEAL FIGHTs, the station's DOCK
    marks it greeted, JUST PASSING does not, Esc ends the backstory at once
    and takes a hail's last choice;
  * the build's STORY part (build/rrgen/rrtopic2.bin, when built) is the
    reference's bytes and rrtopic.inc carries the talks' starts and the op
    codes;
  * RED ARMS: an op code shifted in the packed bytes reads as another op (the
    reader is exact, not lenient); a choice's condition dropped lets a
    broke player pay.
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import subprocess                                           # noqa: E402
import rrtalk as R                                          # noqa: E402
import rrtext as X                                          # noqa: E402


def paths(nodes, start, depth=8):
    """every key sequence from start to an end (choices 1..n, esc), bounded"""
    out = []

    def walk(cur, keys):
        if len(keys) > depth:
            return
        nd = nodes[cur]
        for k in list(range(1, len(nd["choices"]) + 1)) + ["esc"]:
            ks = keys + [k]
            ch = nd["choices"][(len(nd["choices"]) if k == "esc" else k) - 1]
            if k == "esc" and nd["esc_end"]:
                out.append(ks)
                continue
            if ch[2] == R.END or any(n in R.ENDS for n, _ in ch[1]):
                out.append(ks)
            else:
                walk(ch[2], ks)
    walk(start, [])
    return out


def main():
    for arg in ("--check", "--selfcheck"):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "rrtalk.py"), arg],
                           capture_output=True, text=True)
        check(r.returncode == 0, "rrtalk.py %s (rc %d)" % (arg, r.returncode), r.stdout + r.stderr)
    talks = R.load()
    byt = {tp: R.topic_nodes(tp) for tp in R.TOPIC_IDS}     # (21.3: a topic each)
    nodes = byt["STORY"]
    n = 0
    for t in talks:
        tp = t.get("topic", "STORY")
        for st in [R.START(t["name"])] + [R.START(t["name"], k) for k in t.get("starts", [])]:
          for ks in paths(byt[tp], st):
            for cr in (0, 5000):
                for hold in ([], [(1, 3)], [(3, 2)], [(3, 10)]):
                    c, tr = R.play(st, ks, R.ctx_new(credits=cr, hold=list(hold), v=[300, 0]),
                                   topic=tp)
                    n += 1
                    check(tr[-1][0] in ("end", "grey", "node"), "%s %s ends" % (t["name"], ks))
                    for x in tr:
                        if x[0] == "grey":
                            check(x[2] in R.REASONS or x[2].startswith("NEED "),
                                  "a grey's reason is a reason, or a requirement's: %r" % (x,))
                    if c["outcome"] == "leave" and c["credits"] != cr:
                        eq(abs(cr - c["credits"]), 300, "PAY took V0, or a SALE paid it "
                           "(%s %s)" % (t["name"], ks))
                    if any(x == ("take", 2) for x in tr[:2]) and t["name"] == "PARSCW" and \
                            c["outcome"] == "leave":
                        eq(c["hold"], [], "the cargo handed over (%s)" % ks)
    check(n > 40, "%d plays" % n)
    pr = R.START("PARSCW")          # (the pirates' parley: SCALLYWAGS LOCAL 9's)
    pn = byt["PARLEY"]
    c, tr = R.play(pr, [1], R.ctx_new(credits=100, v=[300, 0]), topic="PARLEY")
    eq(tr[1], ("grey", 1, "NOT ENOUGH CREDITS"), "a broke player cannot pay")
    eq(c["credits"], 100, "...and nothing was taken")
    c, tr = R.play(pr, [3, 1], R.ctx_new(credits=100, v=[300, 0]), topic="PARLEY")
    eq(c["outcome"], "fight", "NO DEAL, WEAPONS FREE: combat engaged")
    c, tr = R.play(pr, [2], R.ctx_new(credits=100, v=[300, 0]), topic="PARLEY")
    eq(tr[1], ("grey", 2, "NO CARGO ABOARD"), "cargo greyed without cargo")
    # THE KLANG's FEAST (REGULUS-SPEC 20.13): a REQUIREMENT - 3 FOOD - greyed
    # with its reason short of it, consumed when met; credits refused
    import rrship as RS
    kl = R.START("PARKLA")
    F = RS.I_FOOD
    c, tr = R.play(kl, [2], R.ctx_new(credits=9000, v=[300, 0], hold=[(F, 2), (RS.I_ORE, 9)]),
                   topic="PARLEY")
    eq(tr[1], ("grey", 2, "NEED 3 FOOD"), "two FOOD and ore: the feast greyed, NEED 3 FOOD")
    eq((c["credits"], c["hold"]), (9000, [(F, 2), (RS.I_ORE, 9)]), "...and nothing taken")
    rows, _, _, chs = R.page(pn[kl], "lo", R.ctx_new(hold=[(F, 2)]))
    eq(chs[1][2], "  FEED THEM (NEED 3 FOOD)", "the greyed row says why")
    rows, _, _, chs = R.page(pn[kl], "lo", R.ctx_new(hold=[(F, 3)]))
    eq((chs[1][2], chs[1][3]), ("  FEED THEM", None), "three FOOD: the row plain, not greyed")
    c, tr = R.play(kl, [2, 1], R.ctx_new(credits=9000, v=[300, 0], hold=[(F, 10), (F, 2)]),
                   topic="PARLEY")
    eq((c["outcome"], c["credits"], [x for x in c["hold"] if x[1]]), ("leave", 9000, [(F, 9)]),
       "FED: 3 FOOD eaten (the last cell first), credits untouched, the Klang leave")
    c, tr = R.play(kl, [1, 1], R.ctx_new(hold=[(F, 10)]), topic="PARLEY")
    eq((c["outcome"], c["hold"]), ("fight", [(F, 10)]), "ACCEPT THE DUEL: combat, the food kept")
    # red arm: the requirement dropped (the old `ifcargo` feast) feeds them ore
    keep = R.cond
    R.cond = lambda c, n, v: True if n == "has" else keep(c, n, v)
    try:
        c, tr = R.play(kl, [2], R.ctx_new(hold=[(RS.I_ORE, 9)]), topic="PARLEY")
    finally:
        R.cond = keep
    check(tr[1][0] != "grey", "red arm: a dropped requirement lets a player with no food feed them")
    # ONLY CARGO (the owner, 2026-12-08): trade goods, the ITF_GOODS items
    # (REGULUS-SPEC 19.18.16) - a weapon, a utility, a part, an instance,
    # the pilot's EFFECTS or mission CRATE in the hold is not cargo
    import rrship as RS
    gun = RS.weapon_item(1)
    c, tr = R.play(pr, [2], R.ctx_new(credits=100, v=[300, 0], hold=[(gun, 1), (RS.I_ARMOURY, 1)]),
                   topic="PARLEY")
    eq(tr[1], ("grey", 2, "NO CARGO ABOARD"), "a hold of only a weapon and an instance "
       "cannot hand over cargo")
    c, tr = R.play(pr, [2, 1, 1], R.ctx_new(credits=100, v=[300, 0],
                                         hold=[(gun, 1), (RS.I_ORE, 5), (RS.I_ARMOURY, 1)]),
                   topic="PARLEY")
    eq((c["outcome"], c["hold"]), ("leave", [(gun, 1), (RS.I_ARMOURY, 1)]),
       "goods and a weapon: the goods handed over, the weapon and the instance kept")
    eq(RS.hold_surrender([(RS.I_ROCK, 2), (RS.I_ROCK + 1, 1), (RS.I_BOOTLEG, 3), (RS.I_EFFECTS, 1),
                          (RS.I_CRATE, 1), (0, 0)]),
       [(0, 0), (RS.I_ROCK + 1, 1), (0, 0), (RS.I_EFFECTS, 1), (RS.I_CRATE, 1), (0, 0)],
       "hold_surrender: the ITF_GOODS items only")
    # RED ARM: the old rule (every cell emptied) loses the weapon - caught
    keep = RS.hold_surrender
    RS.hold_surrender = lambda h: [(0, 0)] * len(h)
    try:
        c, _ = R.play(pr, [2, 1, 1], R.ctx_new(credits=100, v=[300, 0],
                                            hold=[(gun, 1), (RS.I_ORE, 5)]), topic="PARLEY")
    finally:
        RS.hold_surrender = keep
    check(c["hold"] != [(gun, 1)], "red arm: the old rule (the whole hold) loses the weapon")
    for name in R.rrfac.talk_tables()[0][1:]:      # every faction's station
        for v in range(R.rrfac.HAILS):
            sh = R.START(name, "HAIL%d" % (v + 1))
            c, _ = R.play(sh, [1, 1], R.ctx_new(), topic="HAILS")
            check(c["greeted"] and c["outcome"] == "dock",
                  "%s HAIL%d: its docking, DOCK: greeted, docked" % (name, v + 1))
            c, _ = R.play(sh, [3, 1], R.ctx_new(), topic="HAILS")
            check(not c["greeted"] and c["outcome"] is None, "%s HAIL%d: passing by: not greeted"
                  % (name, v + 1))
            c, tr = R.play(sh, ["esc", 1], R.ctx_new(), topic="HAILS")
            eq(tr[1], ("take", 3), "%s: Esc takes a hail's last choice" % name)
        c, _ = R.play(R.START(name, "REHAIL"), [1], R.ctx_new(), topic="HAILS")
        check(c["outcome"] == "dock", "%s REHAIL: REQUEST DOCKING docks" % name)
    # (21.3) THE FACTIONS' TABLES: a faction's station HAIL1..3 and REHAIL
    # are rrtk_fstn's + 0..3 in topic HAILS, its parley rrtk_fpar's in
    # PARLEY, and every enemy pilot's faction parleys in its own talk
    import rrfac as F
    hn, pv = byt["HAILS"], byt["PARLEY"]
    ft = R.faction_talks(talks)
    stn, par = F.talk_tables()
    for f in range(F.F_N):
        a, b = ft[f]
        eq([R.START(stn[f], k) for k in ("HAIL1", "HAIL2", "HAIL3", "REHAIL")],
           [a, a + 1, a + 2, a + 3], "faction %d: HAIL1..3 and REHAIL are rrtk_fstn's + 0..3" % f)
        eq(b, R.START(par[f]), "faction %d: rrtk_fpar is %s's" % (f, par[f]))
        check(all(x in hn for x in range(a, a + 4)) and b in pv,
              "faction %d: its nodes are in their topics' parts" % f)
    for i in F.ENEMY:
        eq(par[F.PILOT_FAC[i]], F.FACTIONS[F.PILOTS[i]["fac"]]["par"],
           "%s parleys in %s" % (F.PILOTS[i]["name"], par[F.PILOT_FAC[i]]))
    # THE VARIANT (SCR's nv_tkstn): HAIL1 + (mix(seed, poi + 1) >> 8) mod 3,
    # the scan templates' hash - every variant met over generated systems
    import rrgal as G
    import rrnav as NV
    seen, facs = set(), set()
    for seed in (7, 0x2A17):
        g = G.galaxy(seed)
        for k in range(len(g["nodes"])):
            sy = G.generate(G.node_context(g, k))
            for i, p in enumerate(sy["pois"]):
                if p["kind"] == NV.K_STATION:
                    seen.add((G.mix(sy["seed"], i + 1) >> 8) % F.HAILS)
                    if k != g["regulus"]:   # (THE REGULUS SYSTEM's are
                        facs.add(p["faction"])  # authored: KEYSTONE is NOBODY's, 18.26.1)
    eq(seen, set(range(F.HAILS)), "the stations' hashes pick all three hails")
    eq(facs, set(range(1, F.F_N)), "two galaxies' stations are of all six factions")
    c, tr = R.play(R.START("STORY0"), [1, "esc"], R.ctx_new())
    eq(tr[-1], ("end", None), "Esc ends the backstory")
    # (17.8.2, RR_SIMVER 53) THE GAS CLOUD: every way through its talk - the
    # choices or Esc - ends in FILLSUB, the guest's EVT_TALK 3
    for keys in ([1, 1], ["esc", "esc"], [1, "esc"], ["esc", 1]):
        c, tr = R.play("GAS", keys, R.ctx_new())
        eq(tr[-1], ("end", "fillsub"), "GAS %s: the tank filled" % keys)
    # the services paragraph is made from the record: one line an offered one
    nodes = byt["HAILS"]
    off = [x for x in nodes if nodes[x]["paras"] and nodes[x]["paras"][-1][0] == bytes([R.T_SVC])]
    check(len(off) == F.F_N - 1, "a node a faction's station makes the services (%d)" % len(off))
    rows, side, lines, chs = R.page(nodes[off[0]], "lo", R.ctx_new(svc_not=1 | 8 | 64))
    eq([t for _, _, t in lines][1:], ["MUNITIONS", "SUBSPACE FUEL", "OUTFITTING", "MARKET"],
       "the offered services, REPAIRS and JUMP FUEL not offered (and no yard: 64)")
    rows, side, lines, chs = R.page(nodes[off[0]], "lo", R.ctx_new(svc_not=1 | 8))
    eq([t for _, _, t in lines][-1], "SCRAP RECYCLING",
       "a RECYCLING YARD (RR_ABI 95, 64 clear) says so last")
    # the build
    f = os.path.join(ROOT, "build", "rrgen", "rrtopic2.bin")
    if os.path.exists(f):
        eq(open(f, "rb").read(), X.topic_bytes("STORY"), "the build's STORY part is the reference's")
        for tp in ("HAILS", "PARLEY"):
            g = os.path.join(ROOT, "build", "rrgen", "rrtopic%d.bin" % R.TOPIC_IDS[tp])
            eq(open(g, "rb").read(), X.topic_bytes(tp), "the build's %s part is the reference's" % tp)
        inc = open(os.path.join(ROOT, "build", "rrgen", "rrtopic.inc")).read()
        for t in talks:
            check("RRTK_%s equ %d" % (t["name"], R.START(t["name"])) in inc, "rrtopic.inc: %s" % t["name"])
        for lab, col in (("rrtk_fstn", 0), ("rrtk_fpar", 1)):     # (21.3) SCR's tables
            want = "%s:  db %s " % (lab, ", ".join(str(x[col]) for x in ft))
            check(want in inc, "rrtopic.inc's %s is the faction talks' (%s)" % (lab, want.strip()))
        check("rrtk_pfac:  db %s " % ", ".join(str(f) for f in F.PILOT_FAC) in inc,
              "rrtopic.inc's rrtk_pfac is rrfac's pilots' factions")
    # red arm 1: the reader is exact - an op code shifted reads as another
    b = bytearray(R.node_bytes([t for t in talks if t["name"] == "PARSCW"][0],
                               [t for t in talks if t["name"] == "PARSCW"][0]["nodes"][0],
                               R.number(talks)))
    nd = R.read_node(bytes(b), 0)
    at = b.index(R.OPS["ifcr"][0], len(b) - 40)
    b[at] = R.OPS["ifcargo"][0]
    try:
        bad = R.read_node(bytes(b), 0)
        check(bad["choices"] != nd["choices"], "red arm: a shifted op code is seen")
    except (KeyError, IndexError, ValueError):
        check(True, "red arm: a shifted op code is refused")
    # red arm 2: without its condition a broke player pays
    ch = pn[pr]["choices"][0]
    nodes2 = dict(pn)
    nodes2[pr] = dict(pn[pr], choices=[(ch[0], [o for o in ch[1] if o[0] != "ifcr"], ch[2])]
                      + pn[pr]["choices"][1:])
    c, tr = R.play(pr, [1], R.ctx_new(credits=100, v=[300, 0]), nodes=nodes2, topic="PARLEY")
    check(tr[1] == ("take", 1), "red arm: the condition dropped, the broke player pays")
    # THINGS AS RESOURCES (REGULUS-SPEC 20.13.1): a mission's pay written,
    # compiled and read back, then PLAYED - a rack weapon granted as an
    # instance with its first rack, a part bare, a give that does not fit
    # SAID on the next node; --check passes it, and refuses the ending give
    # without its room
    import tempfile
    src = "\n".join((
        "talk GRANTT", "node OFFER", "text WELL FLOWN. TAKE YOUR PAY.",
        "choice TAKE THE LURCHER -> PAID",
        "choice TAKE THE PLATING : give PLATING 2 -> SAID",
        "choice BEG : need SHIELD_MK2 1; give CR 50 -> SAID",
        "choice NO THANKS -> FITS",
        "node PAID", "text IT IS YOURS.", "choice ON YOUR WAY : room LURCHER 1; give LURCHER 1; leave -> END",
        "choice LEAVE IT -> END",
        "node SAID", "text LOADED.", "choice BYE -> END",
        "node FITS", "text OR FITTED.",
        "choice FIT THE LURCHER : room LURCHER 1 fit; give LURCHER 1 fit -> SAID",
        "choice TUNE THE SHIELD : canup SHIELD_CAPACITY; upgrade SHIELD_CAPACITY -> SAID",
        "choice TUNE IT ANYWAY : upgrade SHIELD_CAPACITY -> SAID",
        "choice BYE -> END", ""))
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write(src)
    try:
        gt = R.load(f.name)
        R.check(gt, quiet=True)
        ids = R.number(gt)
        gn = {ids[("GRANTT", nd["name"])]: R.read_node(bytes(R.node_bytes(gt[0], nd, ids)), 0)
              for nd in gt[0]["nodes"]}
        bad = [dict(t, nodes=[dict(nd, choices=[dict(c, ops=[o for o in c["ops"] if o[0] != "room"])
                                                for c in nd["choices"]]) for nd in t["nodes"]])
               for t in gt]
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                R.check(bad, quiet=True)
            check(False, "red arm: an ending give without its room passed --check")
        except SystemExit:
            check("without its room" in out.getvalue(), "red arm: the ending give refused: %s"
                  % out.getvalue().strip())
    finally:
        os.unlink(f.name)
    LU, PL, SH = (R.RES[x][0] for x in ("LURCHER", "PLATING", "SHIELD_MK2"))
    AR = RS.I_ARMOURY
    first = RS.first_rack(LU)
    c, tr = R.play(0, [1, 1], R.ctx_new(hold=[(RS.I_ORE, 3)]), nodes=gn)
    eq((c["outcome"], c["hold"][:2], c["arm"][0]), ("leave", [(RS.I_ORE, 3), (AR, 1)],
                                                     (RS.ITEMS[LU]["part"], 0, 0, first)),
       "the LURCHER granted as a purchase lands: an instance with its first rack")
    eq(R.have(c, LU), 1, "...and counted as a LURCHER")
    c, tr = R.play(0, [1, 1], R.ctx_new(arm=[(1, 0, 0, 0)] * RS.ARMOURY_N), nodes=gn)
    eq(tr[-1], ("grey", 1, "SHIP FULL"), "the armoury full: the LURCHER's room greyed, SHIP FULL")
    c, tr = R.play(0, [2], R.ctx_new(mask=3, hold=[(RS.I_ORE, 3)]), nodes=gn)
    eq((tr[-1], [x for x in c["hold"] if x[1]], c["left"]),
       (("left", R.LEFT), [(RS.I_ORE, 3), (PL, 1)], 1),
       "two PLATING into one free cell: one landed, one LEFT BEHIND and said")
    c, tr = R.play(0, [2], R.ctx_new(), nodes=gn)
    eq((tr[-1], R.have(c, PL)), (("node", 2), 2), "two PLATING with room: both bare, nothing said")
    c, tr = R.play(0, [3], R.ctx_new(), nodes=gn)
    eq(tr[1], ("grey", 3, "NEED 1 SHIELD MK2"), "no shield aboard: BEG greyed, NEED 1 SHIELD MK2")
    sh_inst = R.ctx_new(hold=[(AR + 5, 1)], arm=[RS.ARM_EMPTY] * 5 + [(RS.ARM_PART | RS.ITEMS[SH]["part"], 2, 0, 0)]
                        + [RS.ARM_EMPTY] * 2)
    c, tr = R.play(0, [3], sh_inst, nodes=gn)
    eq((c["credits"], R.have(c, SH), c["arm"][5], c["hold"][0]), (50, 0, RS.ARM_EMPTY, (0, 0)),
       "an upgraded SHIELD MK2 instance counts, is taken, and its entry freed")
    # (20.13.1) A TAKE SPENDS THE BARE FIRST, then the least upgraded
    c, tr = R.play(0, [3], R.ctx_new(hold=[(AR + 5, 1), (SH, 1)], arm=[RS.ARM_EMPTY] * 5 + [
        (RS.ARM_PART | RS.ITEMS[SH]["part"], 2, 0, 0)] + [RS.ARM_EMPTY] * 2), nodes=gn)
    eq((R.have(c, SH), c["hold"][0], c["hold"][1]), (1, (AR + 5, 1), (0, 0)),
       "a bare SHIELD MK2 and an upgraded one: the bare one taken, the upgrades kept")
    # (20.13.1) INSTALL: `give LURCHER 1 fit` into a FREE slot, fitted as
    # OUTFIT fits it; the hold when none is free or in flight; never a
    # displacement; `room ... fit` true exactly when it lands
    fits = ids[("GRANTT", "FITS")]
    def ship(alt=RS.W_EMPTY, cls=0):
        sh = RS.ship_fresh(cls)
        sh["parts"][RS.SL_ALT] = alt
        return sh
    c, tr = R.play(fits, [1], R.ctx_new(ship=ship()), nodes=gn)
    eq((c["ship"]["parts"][RS.SL_ALT], c["ship"]["ammo"][RS.SL_ALT], R.have(c, LU), tr[-1]),
       (RS.ITEMS[LU]["part"], first, 0, ("node", ids[("GRANTT", "SAID")])),
       "docked, the ALT free: the LURCHER INSTALLED there with its first rack, nothing in the hold")
    c, tr = R.play(fits, [1], R.ctx_new(ship=ship(), docked=False), nodes=gn)
    eq((c["ship"]["parts"][RS.SL_ALT], R.have(c, LU)), (RS.W_EMPTY, 1),
       "in flight: the LURCHER into the hold (an install waits for a dock)")
    c, tr = R.play(fits, [1], R.ctx_new(ship=ship(0)), nodes=gn)
    eq((c["ship"]["parts"][RS.SL_ALT], R.have(c, LU)), (0, 1),
       "the ALT holding its stock: never displaced, the LURCHER into the hold")
    full = [(1, 0, 0, 0)] * RS.ARMOURY_N
    c, tr = R.play(fits, [1], R.ctx_new(ship=ship(), arm=full), nodes=gn)
    eq((tr[1], c["ship"]["parts"][RS.SL_ALT]), (("take", 1), RS.ITEMS[LU]["part"]),
       "the armoury full but the ALT free: room fit true, installed")
    c, tr = R.play(fits, [1], R.ctx_new(ship=ship(0), arm=full), nodes=gn)
    eq(tr[-1], ("grey", 1, "SHIP FULL"), "the ALT taken and the armoury full: greyed, SHIP FULL")
    # (20.13.2) A SHIP UPGRADE: a grade as OUTFIT buys it, free; `canup`
    # greys it at its max; unconditional at its max, said
    c, tr = R.play(fits, [2], R.ctx_new(), nodes=gn)
    eq(c["ship"]["upg"][4:6], [0x11, 0], "SHIELD CAPACITY granted: grade 1")
    sh3 = RS.ship_fresh(0)
    sh3["upg"][4] = 0x13
    c, tr = R.play(fits, [2], R.ctx_new(ship=sh3), nodes=gn)
    eq(tr[-1], ("grey", 2, "AT ITS MAX"), "at grade 3: TUNE THE SHIELD greyed, AT ITS MAX")
    c, tr = R.play(fits, [3], R.ctx_new(ship=sh3), nodes=gn)
    eq((tr[-1], c["ship"]["upg"][4:6]), (("left", R.MAXED), [0x13, 0]),
       "at grade 3 unconditionally: nothing changed, UPGRADE AT ITS MAX said")
    # red arms: an install that displaces; a room that forgets the slots
    real = RS.slot_thing
    RS.slot_thing = lambda v, sl: None
    try:
        c, tr = R.play(fits, [1], R.ctx_new(ship=ship(0)), nodes=gn)
    finally:
        RS.slot_thing = real
    check(c["ship"]["parts"][RS.SL_ALT] != 0, "red arm: an install into an occupied slot is seen")
    real = RS.give_room
    RS.give_room = lambda v, it, m, h, d=True: RS.hold_room(v["hold"], v["arm"], m, h, it)
    try:
        c, tr = R.play(fits, [1], R.ctx_new(ship=ship(), arm=full), nodes=gn)
    finally:
        RS.give_room = real
    check(tr[-1][0] == "grey", "red arm: a fit-mode room counting the hold alone is seen")
    # red arm: a hold_give that forgets the rack grants a bare LURCHER
    real = RS.first_rack
    RS.first_rack = lambda it: 0
    try:
        c, tr = R.play(0, [1, 1], R.ctx_new(hold=[(RS.I_ORE, 3)]), nodes=gn)
    finally:
        RS.first_rack = real
    check(c["hold"][1] != (AR, 1), "red arm: a grant without its rack is seen")
    done("t_regulus_talk")


if __name__ == "__main__":
    main()
