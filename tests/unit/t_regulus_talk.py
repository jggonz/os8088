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
  * THE ROLL (20.14): every outcome of every roll played (paths() forces
    each); the draw gives each outcome exactly its ceil share of the 256
    dice bytes, within one of w x 256 / T; MG2BARGE's and MG5CUSTOMS's
    PLACE rolls are the retired `branch`'s byte for every HERE, lanes
    crossed and seed; a board roll's lanes re-roll it; the mods' weights;
    a fitted utility's HELPED foot - each with its red arm;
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
    """every (key sequence, forced roll outcomes) from start to an end
    (choices 1..n, esc), bounded - a ROLL (20.14) walks every outcome"""
    out = []

    def walk(cur, keys, force):
        if len(keys) > depth:
            return
        nd = nodes[cur]
        chs = R.shown_choices(R.ctx_new(), nd)  # (21.15.7: the plays' flags are 0 -
        for k in list(range(1, len(chs) + 1)) + ["esc"]:    # ANY NEWS? hidden)
            ks = keys + [k]
            ch = chs[(len(chs) if k == "esc" else k) - 1]
            if k == "esc" and nd["esc_end"]:
                out.append((ks, force))
                continue
            rl = [v for n, v in ch[1] if n == "roll"]
            if rl:
                ways = [(force + [i + 1], o[3], [a for a, _ in o[2]])
                        for i, o in enumerate(rl[0][1])]
            else:
                ways = [(force, ch[2], [])]
            for fo, nxt, acts in ways:
                if nxt == R.END or any(n in R.ENDS for n, _ in ch[1]) or \
                        any(a in R.ENDS for a in acts):
                    out.append((ks, fo))
                else:
                    walk(nxt, ks, fo)
    walk(start, [], [])
    return out


def spread(ws):
    """-> [count]: how many of the 256 dice bytes pick each outcome"""
    T = sum(ws)
    n = [0] * len(ws)
    for h in range(256):
        n[R.roll_index(h * T >> 8, ws)] += 1
    return n


def exact(ws):
    """the closed form: an outcome takes ceil(acc*256/T) - ceil(acc'*256/T)
    of the bytes, acc the weights to it inclusive (T = 0: outcome 1 all)"""
    T = sum(ws)
    if not T:
        return [256] + [0] * (len(ws) - 1)
    cut, acc = [0], 0
    for w in ws:
        acc += w
        cut.append(min(256, -(-acc * 256 // T)))
    return [b - a for a, b in zip(cut, cut[1:])]


def rolls():
    """THE ROLL (REGULUS-SPEC 20.14): the draw's spread, PLACE as the old
    branch's byte, the lanes' mix, a held mod's weight and its HELPED foot"""
    import random
    import tempfile
    import rrenc as E
    import rrsite
    rnd = random.Random(144)
    sets = [[192, 64], [102, 154], [128, 128], [200, 56], [0, 0], [255, 255, 255, 255],
            [1, 0, 255], [0, 7], [208, 48]] + \
        [[rnd.randrange(256) for _ in range(rnd.randrange(2, 5))] for _ in range(300)]
    bad = [ws for ws in sets if spread(ws) != exact(ws)]
    eq(bad, [], "the draw: each outcome takes exactly its share of the 256 dice bytes")
    far = [ws for ws in sets if sum(ws) and
           any(abs(n - w * 256 / sum(ws)) > 1 for n, w in zip(spread(ws), ws))]
    eq(far, [], "...within one byte of w x 256 / T")
    keep = R.roll_index
    R.roll_index = lambda t, ws: next((i for i in range(len(ws)) if t <= sum(ws[:i + 1])), 0)
    try:
        check(any(spread(ws) != exact(ws) for ws in sets),
              "red arm: a draw testing t <= the cumulative weight is seen")
    finally:
        R.roll_index = keep
    # PLACE: the two missions' old `branch P NODE` - hi(in_hash(HERE << 8 |
    # NODE)) < P to NODE - bit for bit, whatever the lanes crossed
    ts = E.set_talks(E.msn_group("AUDITOR'S BAGS")) + E.set_talks(E.msn_group("PREFERRED CLIENT"))
    places = 0
    for ch in E.chunk_talks(ts):
        ids = E.chunk_ids(ch)
        for t in ch:
            if t["name"] not in ("MG2BARGE", "MG5CUSTOMS"):
                continue
            for nd in t["nodes"]:
                rd = R.read_node(bytes(R.node_bytes(t, nd, ids)), 0)
                for cho in rd["choices"]:
                    for on, ov in cho[1]:
                        if on != "roll":
                            continue
                        places += 1
                        check(ov[0] == 1, "%s: a PLACE roll" % t["name"])
                        p1, n1 = ov[1][0][0], ov[1][0][3]
                        eq(sum(o[0] for o in ov[1]), 256, "%s: the weights sum to 256"
                           % t["name"])
                        grid = [(gs, h, j) for gs in (0, 7, 0x2A17) for h in range(256)
                                for j in (0, 1, 9, 300)]
                        want = [0 if rrsite.site_seed(gs, h, n1) >> 8 < p1 else 1
                                for gs, h, j in grid]

                        def new():
                            return [R.roll(R.ctx_new(gseed=gs, here=h, jumps=j), ov)[0]
                                    for gs, h, j in grid]
                        eq(new(), want, "%s: PLACE is the old branch's byte, every HERE "
                           "and lanes crossed" % t["name"])
                        kk = R.roll_key
                        R.roll_key = lambda c, place, n: kk(c, 0, n)
                        try:
                            check(new() != want,
                                  "red arm: a PLACE roll mixed with the lanes is seen")
                        finally:
                            R.roll_key = kk
    eq(places, 2, "MG2BARGE and MG5CUSTOMS each roll by PLACE")
    # a board roll (PARSCW's NO DEAL): the lanes crossed move the dice
    pn = R.topic_nodes("PARLEY")
    pr = R.START("PARSCW")
    ov = next(v for n, v in pn[pr]["choices"][2][1] if n == "roll")
    eq(ov[0], 0, "PARSCW's NO DEAL rolls by the board, not the place")
    picks = {j: tuple(R.roll(R.ctx_new(gseed=7, here=h, jumps=j), ov)[0] for h in range(256))
             for j in range(8)}
    check(len(set(picks.values())) == 8, "the lanes crossed re-roll a board roll")
    # its mods: tier 4 adds 48 to REFUSED, ten kills 64 and a MASTIFF 32 to BLINKED
    # (and since RR_ABI 148, 20.15, the third outcome AMBUSHED: 32, +32 at tier 4)
    eq(R.roll_weights(R.ctx_new(), ov[1])[0], [192, 64, 32], "no mod held: the base odds")
    eq(R.roll_weights(R.ctx_new(tier=4, kills=10, cls=R.CLASSES["MASTIFF"]), ov[1])[0],
       [240, 160, 64], "every mod held: each its delta")
    eq(R.roll_weights(R.ctx_new(tier=3, kills=9), ov[1])[0], [192, 64, 32],
       "tier 3, nine kills: none held")
    # THE HELPED FOOT: a fitted utility's positive mod, held on the outcome
    # picked, is said (the KITE's stock COURSER)
    src = "\n".join(("talk ROLLT", "node A", "text TRY YOUR LUCK.",
                     "choice TRY -> ROLL", "roll 0 [+100 fitted COURSER] -> WIN",
                     "roll 100 [-50 ifcr 5] -> LOSE",
                     "node WIN", "text WON.", "choice BYE -> END",
                     "node LOSE", "text LOST.", "choice BYE -> END", ""))
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write(src)
    try:
        gt = R.load(f.name)
    finally:
        os.unlink(f.name)
    R.check(gt, quiet=True)
    ids = R.number(gt)
    gn = {ids[("ROLLT", nd["name"])]: R.read_node(bytes(R.node_bytes(gt[0], nd, ids)), 0)
          for nd in gt[0]["nodes"]}
    kite, wren = R.CLASSES["KITE"], R.CLASSES["WREN"]
    c, tr = R.play(0, [1, 1], R.ctx_new(cls=kite, force=[1]), nodes=gn)
    eq((c["rolled"], tr[1], tr[3]), ([1], ("take", 1), ("left", "COURSER HELPED")),
       "a KITE's COURSER raised WIN: COURSER HELPED in its foot")
    kw = R.roll_weights
    R.roll_weights = lambda c, outs: (kw(c, outs)[0], [0] * len(outs))
    try:
        c, tr = R.play(0, [1, 1], R.ctx_new(cls=kite, force=[1]), nodes=gn)
    finally:
        R.roll_weights = kw
    check(("left", "COURSER HELPED") not in tr, "red arm: a draw that forgets the help says none")
    c, tr = R.play(0, [1, 1], R.ctx_new(cls=kite, force=[2]), nodes=gn)
    check(not [x for x in tr if x[0] == "left"], "LOSE picked: nothing helped, nothing said")
    outs = next(v for n, v in gn[0]["choices"][0][1] if n == "roll")[1]
    eq(R.roll_weights(R.ctx_new(cls=kite, credits=5), outs)[0], [100, 50],
       "the mods: +100 fitted, -50 with five credits")
    got = {R.play(0, [1], R.ctx_new(cls=wren, gseed=3, here=h), nodes=gn)[0]["rolled"][0]
           for h in range(256)}
    eq(got, {2}, "a WREN has no COURSER: WIN weighs 0 and is never picked")


def defaults():
    """(20.8.2, the owner 2026-12-16: "make Refuse the default (selected)
    option") every shipped node - the store's and every encounter set's -
    where a choice pays credits beside a choice that fights: its default
    (the cursor's start, read back off the packed bytes) pays nothing, and
    a bare Enter there takes no credits; (20.8.1) THE DEMAND's curve cheap
    early and biting late; (20.8.3) C on every enemy pilot's hail opens its
    own faction's parley, the demand holding and BUSY not, each naming the
    pilot who hails - with red arms"""
    import rrenc
    import rrfac as F
    import rrnav as NV
    sets = [("store", R.load())]
    seen = set()
    for sd in rrenc.SETS:
        if sd["file"] not in seen:
            seen.add(sd["file"])
            sets.append((sd["file"], rrenc.set_talks(sd)))
    n = 0
    for name, ts in sets:
        ids = R.number(ts)
        for t in ts:
            names = {x["name"]: x for x in t["nodes"]}
            for nd in t["nodes"]:
                chs = nd["choices"]
                if not (any(R.pays(c) for c in chs) and any(R.fights(c, names) for c in chs)):
                    continue
                n += 1
                rn = R.read_node(R.node_bytes(t, nd, ids), 0)
                d = rn["dflt"]
                check(d == nd["dflt"] and not R.pays(chs[d]),
                      "%s %s.%s: the default %d (%s) pays nothing"
                      % (name, t["name"], nd["name"], d, R.shown(chs[d]["label"])))
                c, tr = R.play(0, ["enter"], R.ctx_new(credits=5000, v=[300, 300]), nodes={0: rn})
                check(c["credits"] == 5000, "%s %s.%s: a bare Enter took credits (%r)"
                      % (name, t["name"], nd["name"], tr))
    eq(n, 18, "the demands' nodes (6 parleys, 12 in the encounter sets)")
    # red arm: the reader's default ignored (the cursor on the first) - PAY
    pr = R.START("PARSCW")
    rn = dict(R.topic_nodes("PARLEY")[pr], dflt=0)
    c, tr = R.play(pr, ["enter"], R.ctx_new(credits=5000, v=[300, 0]), nodes={pr: rn})
    check(c["credits"] == 4700, "red arm: with the cursor on the first, Enter pays the pirate")
    # THE DEMAND (20.8.1)
    eq(NV.DEMAND, (25, 40, 75, 110, 155, 210, 260, 320), "the owner's table (2026-12-16)")
    eq(NV.demand_bad(), [], "the demand by tier: cheap early, rising, capped %r" % (NV.DEMAND,))
    check(NV.demand_bad((150, 200, 300, 400, 600, 800, 1100, 1500)),
          "red arm: the first demands (150 at tier 0) pass the curve's rule")
    check(NV.demand_bad((25, 40, 75, 125, 200, 350, 550, 850)),
          "red arm: the uncapped 25 .. 850 (rolled to 977) passes the cap")
    # THE ROLL (20.8.1): + 0..15%, a fact of the interception; every r met,
    # each tier within its band, and PAY takes exactly the rolled V0
    rs, varied = set(), 0
    pr = R.START("PARSCW")
    for g in range(0, 65536, 2311):
        for node in (0, 5, 17, 31):
            for j in (0, 1, 7, 40):
                for pid in F.ENEMY:
                    r = NV.demand_roll(g, node, j, pid)
                    rs.add(r)
                    eq(r, NV.demand_roll(g, node, j, pid), "the roll is the same twice")
                    t = (g >> 4 ^ node ^ j) & 7
                    d, base = NV.demand(t, g, node, j, pid), NV.DEMAND[t]
                    check(base <= d <= base + base * 15 // 100 and d == base + base * r // 100,
                          "tier %d: %d rolled %d to %d" % (t, base, r, d))
                    varied += d != base
    eq(sorted(rs), list(range(16)), "the roll meets every r 0..15")
    check(varied > 0, "the demand varies")
    for g in (0x1234, 0xBEEF, 7):
        v0 = NV.demand(7, g, 3, 2, 1)
        c, tr = R.play(pr, [1, 1], R.ctx_new(credits=1000, v=[v0, 0]), topic="PARLEY")
        eq(1000 - c["credits"], v0, "PAY takes exactly the rolled demand (%d)" % v0)
    off = [(g, NV.demand(5, g, 3, 2, 1), NV.demand(5, g, 3, 2, 1, roll=False)) for g in range(0, 65536, 997)]
    check(any(a != b for _, a, b in off), "red arm: the roll off reads as the rolled demand everywhere")
    # (20.8.4, the owner 2026-12-16: "When 'Any news' doesn't have any news,
    # can we move the default selection off it?") the cursor never STARTS on
    # a greyed choice: CLEARED's ANY NEWS? greyed (NOTHING NEW) -> DOCK; with
    # news to learn it stays; MG10MINER's TAKE THE DRILL greyed (no room)
    # starts on NO ROOM, LEAVE IT (its `default`, 2026-12-16); red arm: the
    # MG2LOCAL refusal's `default` dropped - the cursor could start on PAY
    hn = R.topic_nodes("HAILS")
    cl = hn[R.START(F.FACTIONS[1]["stn"], "CLEARED")]
    keep = R.cond
    try:
        R.cond = (lambda k: lambda c, nm, v: True if nm == "ifnews" else
                  (False if nm == "canlearn" else k(c, nm, v)))(keep)
        c0 = R.ctx_new(docked=True)
        eq(R.expand(R.shown_choices(c0, cl)[0][0], c0), "ANY NEWS?", "CLEARED: ANY NEWS? shown")
        eq(R.start_sel(c0, cl), 1, "ANY NEWS? greyed (NOTHING NEW): the cursor starts on DOCK")
        rows = R.page(cl, "lo", c0)[0]
        check(any(r.strip().startswith("> DOCK") for r in rows), "the page's > on DOCK: %r" % rows)
        R.cond = (lambda k: lambda c, nm, v: True if nm in ("ifnews", "canlearn") else k(c, nm, v))(keep)
        eq(R.start_sel(c0, cl), 0, "news to tell: the cursor stays on ANY NEWS?")
    finally:
        R.cond = keep
    for fn, tk, want in (("programme.txt", "MG10MINER", "NO ROOM, LEAVE IT"),):
        ts = [x for sd in rrenc.SETS if sd["file"] == fn for x in rrenc.set_talks(sd)
              if x["name"] == tk][:1]
        ids = R.number(ts)
        rn = R.read_node(R.node_bytes(ts[0], ts[0]["nodes"][0], ids), 0)
        c0 = R.ctx_new(credits=5000, hold=[], cls=0)
        c0["msn"] = type("M", (), {"talk_slot": None})()
        R.cond, keep = (lambda k: lambda c, nm, v: False if nm == "room" else
                        (True if nm == "ifnoroom" else k(c, nm, v)))(keep), R.cond
        try:
            st = R.start_sel(c0, rn)
            eq(R.expand(R.shown_choices(c0, rn)[st][0], c0), want, "%s: no room: the cursor" % tk)
        finally:
            R.cond = keep
    import copy
    g = [x for sd in rrenc.SETS if sd["file"] == "guild.txt" for x in rrenc.set_talks(sd)
         if x["name"] == "MG2LOCAL"][0]
    eq(R.default_bad(g, g["nodes"][0]), [], "MG2LOCAL: NO DEAL the default")
    red = copy.deepcopy(g)
    red["nodes"][0]["dflt"] = 0
    check(R.default_bad(red, red["nodes"][0]), "red arm: HAND THEM OVER (greys without the crate) "
          "the default, PAY next - passes")
    # (20.8.4, the owner 2026-12-16 on NO ROOM, LEAVE IT: "That is a good
    # default") every node with a NO ROOM, LEAVE IT (ifnoroom): no room -> the
    # cursor on it (the last); room (it hidden) -> the first not greyed, never
    # a PAY. Red arm: its `default` dropped, no room starts elsewhere
    import copy
    nr, moved = 0, set()
    for sd in rrenc.SETS:
        for t in rrenc.set_talks(sd):
            ids = R.number([t])
            for nd0 in t["nodes"]:
                if not any(n == "ifnoroom" for c in nd0["choices"] for n, _ in c["ops"]):
                    continue
                nr += 1
                rn = R.read_node(R.node_bytes(t, nd0, R.number([t])), 0)
                for room in (True, False):
                    keep = R.cond
                    R.cond = (lambda k, rm: lambda c, nm, v: rm if nm == "room" else
                              (not rm) if nm == "ifnoroom" else k(c, nm, v))(keep, room)
                    try:
                        c0 = R.ctx_new(credits=5000)
                        c0["msn"] = type("M", (), {"talk_slot": None})()
                        chs = R.shown_choices(c0, rn)
                        st = R.start_sel(c0, rn)
                        lab = R.expand(chs[st][0], c0)
                        if room:
                            check(len(chs) == len(rn["choices"]) - 1 and not any(
                                n == "takecr" for n, _ in chs[st][1]),
                                "%s.%s, room: the cursor on %s (not a PAY)" % (t["name"], nd0["name"], lab))
                        else:
                            eq(st, len(chs) - 1, "%s.%s, no room: the cursor on NO ROOM, LEAVE IT (%s)"
                               % (t["name"], nd0["name"], lab))
                            if R.start_sel(c0, dict(rn, dflt=0)) != st:    # (red arm: the
                                moved.add(t["name"])                    # mark dropped)
                    finally:
                        R.cond = keep
    check(nr >= 30, "%d NO ROOM, LEAVE IT nodes" % nr)
    check("MG10MINER" in moved, "red arm: the `default` marks dropped, a full hold's cursor still on "
          "LEAVE IT everywhere (MG10MINER's on LET HIM KEEP IT): %r" % sorted(moved))
    # THE SPEAKER (20.8.3): C on every enemy pilot's hail, holding and not
    pn = R.topic_nodes("PARLEY")
    ft = R.faction_talks()
    for pid in F.ENEMY:
        f = F.PILOTS[pid]["fac"]
        for hold in (True, False):
            node, sid = R.pirate_talk(pid, hold)
            check(node == ft[f][1] + (0 if hold else 1) and sid == pid,
                  "%s: %s talk %d (its faction's parley %d)" % (F.PILOTS[pid]["name"],
                                                                "hold" if hold else "busy", node, ft[f][1]))
            ctx = R.ctx_new(name=F.PILOTS[pid]["name"], v=[NV.DEMAND[0], 0], credits=1000)
            rows = R.page(pn[node], "lo", ctx)[0]
            body = " ".join(rows[1:])
            check(F.PILOTS[pid]["name"] in body or F.PILOTS[pid]["name"] in rows[0],
                  "%s: the %s page names its speaker" % (F.PILOTS[pid]["name"], "hold" if hold else "busy"))
            others = [F.PILOTS[q]["name"] for q in F.ENEMY if q != pid]
            check(not [o for o in others if o in body.split()],
                  "%s: the page names another pilot" % F.PILOTS[pid]["name"])
    check(R.pirate_talk(F.pilot_id("SPORK"), False)[0] != R.START("PARSCW"),
          "SPORK's busy hail is not the Scallywags' demand (the owner's report)")


def main():
    defaults()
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
          for ks, fo in paths(byt[tp], st):
            for cr in (0, 5000):
                for hold in ([], [(1, 3)], [(3, 2)], [(3, 10)]):
                    for j in range(1, len(ks) + 1):     # (a grey keeps the node: the
                        c, tr = R.play(st, ks[:j], R.ctx_new(       # walk's later keys are
                            credits=cr, hold=list(hold), v=[300, 0],    # another node's -
                            force=list(fo) or None), topic=tp)  # stop at the first)
                        if tr[-1][0] in ("grey", "end"):
                            break
                    n += 1
                    check(tr[-1][0] in ("end", "grey", "node"), "%s %s ends" % (t["name"], ks))
                    for x in tr:
                        if x[0] == "grey":
                            check(x[2] in R.REASONS or x[2].startswith("NEED "),
                                  "a grey's reason is a reason, or a requirement's: %r" % (x,))
                    if c["outcome"] == "leave" and c["credits"] != cr:
                        eq(abs(cr - c["credits"]), 300, "PAY took V0, or a SALE paid it "
                           "(%s %s)" % (t["name"], ks))
                    if [x for x in tr if x[0] == "take"][:2] == [("take", 2), ("take", 1)] \
                            and t["name"] == "PARSCW" and c["outcome"] == "leave":
                        eq(c["hold"], [], "the cargo handed over (%s)" % ks)
    check(n > 40, "%d plays" % n)
    pr = R.START("PARSCW")          # (the pirates' parley: SCALLYWAGS LOCAL 9's)
    pn = byt["PARLEY"]
    c, tr = R.play(pr, [1], R.ctx_new(credits=100, v=[300, 0]), topic="PARLEY")
    eq(tr[1], ("grey", 1, "NOT ENOUGH CREDITS"), "a broke player cannot pay")
    eq(c["credits"], 100, "...and nothing was taken")
    c, tr = R.play(pr, [3, 1], R.ctx_new(credits=100, v=[300, 0], force=[1]), topic="PARLEY")
    eq(c["outcome"], "fight", "NO DEAL refused (the roll's outcome 1), WEAPONS FREE: combat")
    c, tr = R.play(pr, [3, 1], R.ctx_new(credits=100, v=[300, 0], force=[2]), topic="PARLEY")
    eq(c["outcome"], "leave", "NO DEAL, the bluff called (outcome 2): they blink and leave")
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
    RS.hold_surrender = lambda h, hidden=None: [(0, 0)] * len(h)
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
        # (21.15.7, the owner 2026-12-13) THE STATION'S NEWS: on the first
        # hail's CLEARED, first, only where the station has news (TF_NEWS) -
        # hidden, not greyed, elsewhere - granting a neighbour and GREETING
        # (so it tells once a run); never on the RE-HAIL
        cl = R.START(name, "CLEARED")
        hn0 = byt["HAILS"]
        news = R.ctx_new(flags=1 << R.TF_NEWS)
        eq([R.expand(ch[0], news) for ch in R.shown_choices(R.ctx_new(), hn0[cl])], ["DOCK"],
           "%s CLEARED without news: DOCK alone, ANY NEWS? hidden" % name)
        eq(R.expand(R.shown_choices(news, hn0[cl])[0][0], news), "ANY NEWS?",
           "%s CLEARED with news: ANY NEWS? first" % name)
        check(all(R.expand(ch[0], news) != "ANY NEWS?" for ch in hn0[R.START(name, "REHAIL")]["choices"]),
              "%s REHAIL: no ANY NEWS? (once a station)" % name)
        import rrgal as G1
        gx = G1.galaxy(0x2A17)
        c, tr = R.play(R.START(name, "HAIL1"), [1, 1], R.ctx_new(
            flags=1 << R.TF_NEWS, gal=gx, gseed=0x2A17, here=gx["home"]), topic="HAILS")
        check(c["greeted"] and c["outcome"] is None and tr[-1][1].startswith("CHART: ")
              and tr[-2] == ("node", R.START(name, "NEWS")),
              "%s HAIL1 with news: REQUEST DOCKING, ANY NEWS?: its NEWS, greeted (%r)" % (name, tr))
        c, tr = R.play(R.START(name, "HAIL1"), [1, 1], R.ctx_new(), topic="HAILS")
        check(c["greeted"] and c["outcome"] == "dock",
              "%s HAIL1 without news: REQUEST DOCKING, DOCK as before" % name)
    # red arm: the hide undone - ANY NEWS? is on every station's CLEARED
    keep = R.hides
    R.hides = lambda c, nd: False
    try:
        c, tr = R.play(R.START("STNORG", "HAIL1"), [1, 1], R.ctx_new(), topic="HAILS")
    finally:
        R.hides = keep
    check(tr[-1] != ("end", "dock"), "red arm: without the hide a station with no news offers it")
    # (21.15.7) THE ROLL: per station and run, about one station in three
    import rrgal as G0
    nws = [R.station_news(G0.mix(sd, nd), p) for sd in (7, 0x2A17, 991) for nd in range(32)
           for p in range(1, 12)]
    check(0.25 < sum(nws) / float(len(nws)) < 0.42,
          "about one station in three has news (%d of %d)" % (sum(nws), len(nws)))
    eq(R.NEWS_RATE, 85, "the rate: 85/256 (REGULUS-ECONOMY-PLAN's balance knob)")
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
    top = RS.UPS_CAP[RS.UPS_CAPACITY]               # (12.7.5.3: CAPACITY's cap, 5)
    sh3 = RS.ship_fresh(0)
    sh3["upg"][4] = 0x10 | top
    c, tr = R.play(fits, [2], R.ctx_new(ship=sh3), nodes=gn)
    eq(tr[-1], ("grey", 2, "AT ITS MAX"), "at grade %d: TUNE THE SHIELD greyed, AT ITS MAX" % top)
    c, tr = R.play(fits, [3], R.ctx_new(ship=sh3), nodes=gn)
    eq((tr[-1], c["ship"]["upg"][4:6]), (("left", R.MAXED), [0x10 | top, 0]),
       "at grade %d unconditionally: nothing changed, UPGRADE AT ITS MAX said" % top)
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
    rolls()
    noroom()
    done("t_regulus_talk")


def noroom():
    """(REGULUS-SPEC 24.11.1, the owner 2026-12-14: "can those only appear
    when you have no room?") every shipped NO ROOM, LEAVE IT is its node's
    LAST choice behind `ifnoroom MCARGO n`: played with a hold that takes n
    crates it is HIDDEN (Esc the node's last other choice); with one that
    takes fewer it is offered last, Esc takes it and leaves the step OPEN
    (`mstep open`) - and the crate choice greys SHIP FULL. RED ARM: the
    condition read as `room` (not inverted) shows it with room"""
    import rrenc
    import rrship as RS

    class _M:                           # the mission model's half play() asks
        talk_slot = 0

        def __init__(self):
            self.ops = []

        def give_cargo(self, c, n):
            self.ops.append(("give", n))
            return 0

        def act(self, c, name, vals):
            self.ops.append((name, vals[0]))

        def cond(self, c, name, vals):
            return True
    n = 0
    for sd in rrenc.SETS:
        ts = rrenc.set_talks(sd)
        ids = R.number(ts)
        nodes = {ids[(t["name"], nd["name"])]: R.read_node(R.node_bytes(t, nd, ids), 0)
                 for t in ts for nd in t["nodes"]}
        for t in ts:
            for nd0 in t["nodes"]:
                if not any(o == "ifnoroom" for c in nd0["choices"] for o, _ in c["ops"]):
                    continue
                at = ids[(t["name"], nd0["name"])]
                nd = nodes[at]
                last = nd["choices"][-1]
                lab = R.expand(last[0], R.ctx_new())
                want = last[1][0][1][1]                 # (ifnoroom MCARGO n's n)
                eq(last[1][0][0], "ifnoroom", "%s.%s: %s is ifnoroom's" % (t["name"], nd0["name"], lab))
                check(lab.startswith("NO ROOM, LEAVE"), "%s.%s: the last choice %s"
                      % (t["name"], nd0["name"], lab))
                for free in (want, want - 1, 0):
                    hold = [(RS.I_ORE, 1)] * (RS.CELLS - free)
                    c = R.ctx_new(hold=hold, msn=_M())
                    shown = [R.expand(ch[0], c) for ch in R.shown_choices(c, nd)]
                    room = free >= want
                    check((lab in shown) != room and len(shown) == len(nd["choices"]) - room,
                          "%s.%s, %d free of %d: LEAVE shown %s" % (t["name"], nd0["name"], free,
                                                                     want, lab in shown))
                    c, tr = R.play(at, ["esc"], R.ctx_new(hold=hold, msn=_M()), nodes=nodes)
                    m = c["msn"]
                    if room:
                        check(tr[1] == ("take", len(shown)) and ("mstep", R.MSTEP_OPEN) not in m.ops,
                              "%s.%s with room: Esc the last other choice (%r)" % (t["name"], nd0["name"], tr))
                    else:
                        check(m.ops == [("mstep", R.MSTEP_OPEN)] and tr[-1] == ("end", None),
                              "%s.%s full: Esc leaves it, the step OPEN (%r %r)"
                              % (t["name"], nd0["name"], tr, m.ops))
                        for k, ch in enumerate(R.shown_choices(c, nd)):
                            if [o for o, _ in ch[1] if R.OPS[o][0] < 0x20] == ["room"]:
                                c2, tr2 = R.play(at, [k + 1], R.ctx_new(hold=hold, msn=_M()), nodes=nodes)
                                eq(tr2[1], ("grey", k + 1, R.REASON["room"]),
                                   "%s.%s full: the crate greys SHIP FULL" % (t["name"], nd0["name"]))
                    n += 1
    check(n >= 90, "NO ROOM, LEAVE IT: %d holds played" % n)
    keep = R.cond
    R.cond = lambda c, nm, v: keep(c, "room" if nm == "ifnoroom" else nm, v)
    try:
        ts = [x for sd in rrenc.SETS for x in [rrenc.set_talks(sd)]
              if any(t["name"] == "MG17BCN" for t in x)][0]
        ids = R.number(ts)
        t = [t for t in ts if t["name"] == "MG17BCN"][0]
        nd = R.read_node(R.node_bytes(t, t["nodes"][0], ids), 0)
        c = R.ctx_new(msn=_M())
        shown = [R.expand(ch[0], c) for ch in R.shown_choices(c, nd)]
    finally:
        R.cond = keep
    check("NO ROOM, LEAVE IT" in shown, "red arm: ifnoroom not inverted shows LEAVE IT with room")


if __name__ == "__main__":
    main()
