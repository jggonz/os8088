#!/usr/bin/env python3
"""t_regulus_ship - Regulus Run's ships, hold, credits and save slots
(docs/REGULUS-SPEC.md 19, Phase 4a): the host references are what the guest
will be made equal to, so they are held here.

Host only, no build:

  * `rrship.py --selfcheck` passes: the classes and their stock derivation
    (CORSAIR = today's player fighter but its armour), the masks equal
    rrshipart's and the lattice the viewscreen's legible most, the bonus and
    the load, each part's effect, the hold, breach and repair, the enemy
    tier rule at tier 0, nine slots round-tripped, single-bit flips refused
    slot by slot, the meaning fence's RED ARMS, ABANDON paid as a death, the
    write window on four cluster sizes;
  * `rrsim.py --selfcheck` passes in LAYOUT 22 (RR_LAYOUT=22): the whole of
    it in the stat block 22, plus layout_selfcheck (19.16: today's ships fly
    alike in both layouts; its red arms part them);
  * RED ARM of this row: a derivation that forgets the load factor is seen
    (a loaded ATLAS would fly at full speed), so the row can fail;
  * THE ARMS' GUEST TABLE (RR_ABI 53, REGULUS-SPEC 12.7.7): rrarms.inc as
    `rrship.py emit-fence` writes it, assembled by nasm, is arms_bytes()
    byte for byte - the engine record of every weapon is rrsim's WEAPON22
    packing of its row - and a row changed in the table moves the bytes
    (its red arm);
  * THE ENEMY TABLE AND THE LADDERS (RR_SIMVER 42, REGULUS-SPEC 19.9.3,
    19.9.4): rows 0..15 enemies and 16..21 civil, each row's model its hull's
    prop id (rrmodel.PROP_IDS by name, R3D's own for 0..2); every ladder
    candidate an ENEMY row, a faction's own hull never in a livery, faction 0
    and a slot past 2 the row's ship; a spawn record's SPAWN_LIV taken to the
    block's elivery and FRAME's object 0 (rrsim.frame_objects) - its RED ARM
    the reference without the livery bit, and the table's (a model id one off)
    seen;
  * BUY AND SELL NEVER CROSS (REGULUS-SPEC 19.18.16.2, 2026-12-16): every
    equipment item's dearest sale anywhere is under its cheapest buy
    anywhere (rrship.price_cross); RED ARM: the old rule crosses by +72%;
  * A FITTED WEAPON'S PANEL IS COMBAT'S NUMBERS (the owner, 2026-12-12,
    REGULUS-SPEC 19.18.13): for every class, every weapon each mount takes
    (and the stock), bare and upgraded, the panel of what the slot holds
    (rrship.thing_panel, OUTFIT's and the PARTS popup's) says DAMAGE,
    RATE, RANGE, NRG, SPEED and DPS of the MOUNT'S RECORD IN
    derive_ship's BLOCK - what FLT flies, the class's damage bonus
    included - and OUTFIT's FIT row says the cell's weapon as it would fly
    on the hull, its comparison what the slot flies now; RED ARM: the
    panel made to say the weapon's base record (weapon_rec, no hull) is
    seen (the MASTIFF's bonus).
"""
import re
import tempfile
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as S                                           # noqa: E402
import rrnav as N                                           # noqa: E402
import rrmodel as M                                         # noqa: E402

OWN_HULLS = ("cutter", "picket", "frigate", "bigbox", "prowler", "warden", "jalopy", "talon")


def table_ok(ships):
    """-> the rows of rrsim's ENEMY_SHIPS (by SHIP_NAMES) whose model is not
    its hull's id"""
    ids = {v: k for k, v in M.PROP_IDS.items()}
    own = {"fighter": 0, "gunship": 1, "raider": 2}
    return [n for n in S.SHIP_NAMES if ships[n]["model"] != own.get(n, ids.get(n))]


def enemy_table():
    eq(S.ENEMY_N, 16, "rows 0..15 are enemies")
    eq(S.SHIP_NAMES[S.CIVIL_FIRST:], ["dropvan", "mattock", "skip", "jerrycan", "liner",
                                      "bulker"], "rows 16..21 are the civil hulls")
    eq(table_ok(S.ENEMY_SHIPS), [], "every row flies its own hull's model")
    red = dict(S.ENEMY_SHIPS, talon=dict(S.ENEMY_SHIPS["talon"], model=41))
    eq(table_ok(red), ["talon"], "red arm: a row with its model one off is seen")
    cands = [(f, b, c, r) for f, bands in N.LADDER.items() for b, cells in enumerate(bands)
             for c, pair in enumerate(cells) for r in pair]
    check(all(r & 0x7F < S.ENEMY_N for *_, r in cands), "every ladder candidate is an enemy row")
    bad = [(f, S.SHIP_NAMES[r & 0x7F]) for f, b, c, r in cands
           if r & S.SPAWN_LIV and S.SHIP_NAMES[r & 0x7F] in OWN_HULLS]
    eq(bad, [], "a faction's own hull is never in a livery (11.6.3)")
    eq([N.pick_enemy(0, 5, sl, 0x40) for sl in range(3)], [0, 1, 2],
       "faction 0 keeps the row's ship")
    eq(N.pick_enemy(3, 4, 3, 0), 3, "a slot past 2 keeps the row's ship")
    eq(N.pick_enemy(4, 6, 1, 0x00), S.SHIP_NAMES.index("warden"),
       "THE FEEDERATION's heavy at tier 6, pick 0: the warden")
    eq(N.pick_enemy(3, 0, 0, 0x00), S.SHIP_NAMES.index("fighter") | S.SPAWN_LIV,
       "SCALLYWAGS LOCAL 9's light at tier 0, pick 0: a fighter in their livery")
    eq(len(N.ladder_bytes()), N.LADDER_NFAC * 18, "NAV's table: 18 bytes a faction")
    # the spawn: SPAWN_LIV -> elivery -> FRAME's object 0
    st = S.new_state("corsair", "gunship@3", 5)
    eq(st.elivery, 3 << 2, "a Skirmish's 'gunship@3' flies livery 3 (the block's RRSOL_LIV bits)")
    o0 = S.frame_objects(st, 0, S.FrameState())["objs"][0]
    eq((o0["model"], o0.get("livery")), (1, 3), "FRAME's object 0: the gunship in livery 3")
    st2 = S.new_state("corsair", "gunship", 5)
    eq(st2.elivery, 0, "a Skirmish's plain 'gunship' is as authored")
    keep = S.enemy_class
    S.enemy_class = lambda ship, fac: (ship & 0x7F, 0)
    try:
        st3 = S.new_state("corsair", "gunship@3", 5)
    finally:
        S.enemy_class = keep
    check(S.pack(st3) != S.pack(st), "red arm: without the livery bit the block differs")
    eq(S.enemy_byte("talon.t4@6"), 15 | 6 << 5, "RRSN_ENEMY: the row, the livery in bits 5-7")
    # THE REACH (GENVER 6, REGULUS-SPEC 21.5): every rrfac faction's ladder
    # is flown in a generated galaxy - a table of its own in some system,
    # as a primary or a secondary; RED: every node rolled SCALLYWAGS alone
    import rrgal as G
    import rrfac as F

    def reach(g, body=True):
        out = set()
        for i in range(len(g["nodes"])):
            if not body and i == g["regulus"]:  # (THE REGULUS SYSTEM's tables
                continue                        # are authored: 18.26.1)
            sy = G.generate(G.node_context(g, i))
            out |= {f for t in sy["encs"] for (w, f, _, _) in t if w and f}
        return out
    eq(sorted(reach(G.galaxy(0x2A17))), list(range(1, F.F_N)),
       "every faction's ladder is reachable in a generated galaxy")
    keep = G.node_roll

    def scw(nd):
        keep(nd)
        nd["faction"], nd["sec"] = F.F_SCW, []
    G.node_roll = scw
    try:
        eq(sorted(reach(G.galaxy(0x2A17), body=False)), [F.F_SCW],
           "red arm: a galaxy of SCALLYWAGS reaches one ladder (its authored Regulus aside)")
    finally:
        G.node_roll = keep


def _says(rec):
    """The panel's numbers for an engine record (rrsim Rec of a mount):
    DAMAGE, RATE, RANGE, NRG, SPEED, DPS as rrship.item_panel words them."""
    t = lambda x: '%d.%d' % (x // 10, x % 10)
    # (REGULUS-SPEC 19.18.13.2, the arms audit of 2026-12-18) the record as
    # a PRESS flies it (rrship.wpanel: a missile's MSL_COOL, a bolt's reach,
    # a DRAW's full draw, a NOVA's least hit; a PAIR's DPS two missiles)
    rec = R.wpanel({f: getattr(rec, f) for f in ('kind', 'dmg', 'cool', 'energy', 'range', 'speed',
                                                 'life', 'lead')})
    pair = (R.PANEL_RULE and rec['kind'] & S.WK_MASK == S.WK_MSL
            and (rec['kind'] & S.WK_FXMASK) >> S.WK_FXSH == R.FX_PAIR)
    out = ['DAMAGE %d' % rec['dmg'], 'RATE %s/S' % t(364 // rec['cool']),
           'RANGE %sKM' % t(rec['range'] * 64 // 100),
           ('NRG %d/SHOT' % rec['energy']) if rec['energy'] else 'NO NRG',
           ('SPEED %dM/S' % (rec['speed'] * 3641 // 200)) if rec['speed'] else 'INSTANT HIT']
    return out, 'DPS %s' % t(min(65535, rec['dmg'] * (2 if pair else 1) * 364 // rec['cool']))


def _missing(want, txt):
    """The words of `want` the panel's text lacks - a line's RIGHT half
    (RATE, NRG) may be dropped where the line has no room (rrship._pl), so
    one whose key is nowhere in the text is not missing; a wrong number
    is."""
    return [x for x in want if x not in txt
            and not (x.split()[0] in ('RATE', 'NRG', 'NO') and x.split()[0] + ' ' not in txt)]


def panel_flown():
    """-> the mismatches between the panels of fitted weapons (and OUTFIT's
    FIT rows) and derive_ship's mount records, over every class, weapon,
    mount and an upgrade pair or two."""
    import random
    rnd = random.Random(1212)
    bad = []
    for k in range(len(R.CLASSES)):
        for n in (R.PS_GUN, R.PS_ALT):
            ws = [0] + [w for w in range(1, R.W_N) if R.mount_ok(k, n, w)]
            for w in ws:
                ups_l = [(0, 0)]
                if w:
                    st = [x for x in range(1, 13) if R.up_fits(w, x)]
                    for _ in range(3):
                        a, b = rnd.sample(st, 2) if len(st) > 1 else (st[0], None)
                        ups_l.append(((a << 4) | rnd.randint(1, R.UP_CAP.get(a, 3)),
                                      ((b << 4) | rnd.randint(1, R.UP_CAP.get(b, 3))) if b else 0))
                for ups in ups_l:
                    sh = R.ship_fresh(k)
                    sh['parts'][n] = w
                    sh['upg'][2 * n:2 * n + 2] = list(ups)
                    rec = R.stat_of(R.derive_ship(sh)).w[n]
                    if not R.mount_now(dict(ship=sh, cls=k), n):
                        continue
                    want, dps = _says(rec)
                    for form in ('lo', 'herc'):
                        v = dict(ship=sh, cls=k, hold=R.hold_empty(), arm=None)
                        _, L = R.thing_panel(v, None, n, form)
                        txt = ' '.join(L)
                        miss = _missing(want, txt)
                        if 'DPS' in txt and dps not in txt:
                            miss.append(dps)
                        if miss:
                            bad.append((R.CLASS_NAMES[k], n, w, ups, form, 'fitted', miss))
                        # OUTFIT's FIT row: the hold's weapon as it would fly
                        # on this hull, beside what the slot flies now
                        if w:
                            now = R.slot_thing(v, n)
                            _, L = R.item_panel(v, None, R.weapon_item(w), form, 'hold', ups, 0, now=now)
                            txt = ' '.join(L)
                            miss = _missing(want, txt)
                            pw = R.wpanel({f: getattr(rec, f) for f in ('kind', 'dmg', 'cool', 'energy',
                                                                        'range', 'speed', 'life', 'lead')})
                            d = 'DMG %d %d.%d/S' % ((pw['dmg'],) + divmod(364 // pw['cool'], 10))
                            if 'DMG' in L[-1] and d not in L[-1]:
                                miss.append(d)
                            if miss:
                                bad.append((R.CLASS_NAMES[k], n, w, ups, form, 'hold', miss))
    return bad


def never_rows():
    """(REGULUS-SPEC 12.7.5.6) -> the OUTFIT rows naming a stat the mount's
    weapon never takes, over every class, mount, weapon it takes and every
    never-taken stat sitting OWNED in a byte (an older save's) beside none,
    or the slot bare; and the stats OUTFIT's upgrade bought onto such a
    slot writes (it must reuse the dead byte)."""
    bad = []
    for k in range(len(R.CLASSES)):
        for n in (R.PS_GUN, R.PS_ALT):
            for w in [w for w in range(1, R.W_N) if R.mount_ok(k, n, w)]:
                for x in [0] + [x for x in range(1, 13) if not R.up_fits(w, x)]:
                    sh = R.ship_fresh(k)
                    sh['parts'][n] = w
                    sh['upg'][2 * n:2 * n + 2] = [x << 4 | 1 if x else 0, 0]
                    v = dict(ship=sh, cls=k, hold=R.hold_empty(), arm=None, credits=99999)
                    ups = [d for kd, d in R.outfit_rows(v, None, n) if kd == R.O_UP]
                    bad += [(R.CLASS_NAMES[k], R.WEAPONS[w]['name'], R.UP_NAMES[d]) for d in ups
                            if not R.up_fits(w, d)]
                    try:
                        tag = R.thing_panel(v, None, n, 'herc')[1][-1]
                    except AssertionError:      # (the panel refusing it outright)
                        tag = 'REFUSED ' + R.UP_LABEL[x] + '1'
                    if x and R.UP_LABEL[x] + '1' in tag:
                        bad.append((R.CLASS_NAMES[k], R.WEAPONS[w]['name'], 'tag ' + tag.strip()))
    return bad


def never_check():
    bad = never_rows()
    check(not bad, "OUTFIT lists or tags no stat a weapon never takes (12.7.5.6): %d" % len(bad), repr(bad[:4]))
    R.NEVER_HIDE = False
    try:
        red = never_rows()
    finally:
        R.NEVER_HIDE = True
    check(any(b[1] == 'LURCHER' and b[2] == 'RATE' for b in red)
          and any(b[1] == 'ARBALEST' and b[2] == 'PIERCING' for b in red),
          "red arm: an owned never-taken stat listed (NEVER_HIDE off) is seen on a LURCHER's RATE "
          "and ARBALEST's PIERCING", repr(red[:4]))


def flown_check():
    bad = panel_flown()
    check(not bad, "a fitted weapon's panel says derive_ship's mount record (%d mismatches)" % len(bad),
          repr(bad[:6]))
    keep = R.wflown
    R.wflown = lambda wid, ups=(0, 0), cls=None: R.weapon_rec(wid, ups)
    try:
        red = panel_flown()
    finally:
        R.wflown = keep
    check(any(b[0] == 'MASTIFF' for b in red),
          "red arm: the panel saying the weapon's base record (no hull bonus) is seen", repr(red[:3]))
    # (REGULUS-SPEC 19.18.13.2, the arms audit) red arm: the panel saying the
    # RAW record (wstats and wdps without wpanel - a missile's RATE 364 /
    # cool, a bolt's unread range) parts from the press's numbers
    keep = R.wstats, R.wdps

    def raw_stats(wid, ups=(0, 0), cls=None):
        w = R.wflown(wid, ups, cls)
        return w['dmg'], 364 // w['cool'], w['range'] * 64 // 100, w['speed'] * 3641 // 200, w['energy']

    def raw_dps(wid, ups=(0, 0), cls=None):
        w = R.wflown(wid, ups, cls)
        return min(65535, w['dmg'] * 364 // w['cool'])
    R.wstats, R.wdps = raw_stats, raw_dps
    try:
        red = panel_flown()
    finally:
        R.wstats, R.wdps = keep
    names = {R.WEAPONS[b[2]]['name'] for b in red if b[2]}
    check({'LURCHER', 'SAKER', 'ARBALEST', 'CORONA', 'STARLING'} <= names,
          "red arm: the panel saying the raw record (no wpanel) is seen on a missile, a bolt, the DRAW, "
          "the NOVA and the PAIR", repr(sorted(names)))


def size_check():
    """(REGULUS-SPEC 19.18.5, 19.18.7; the owner 2026-12-13) OUTFIT's mount
    rows carry the MOUNT's size letter in the label's seven cells (the name
    column where it was on every row, every form), and fits_ship is fit_why
    over every slot of the item's kind: a weapon bigger than both mounts, a
    LARGE utility on a small hull, a PANNIER with no room - each WILL NOT
    FIT THIS SHIP on the market's line, the buy still live."""
    seen = set()
    for k in range(len(R.CLASSES)):
        v = {'cls': k, 'ship': R.ship_fresh(k), 'arm': None}
        for form in ('lo', 'herc'):
            for sl in R.slot_list(v, True):
                t = R.slot_row(v, sl, form)
                if sl in (R.SL_GUN, R.SL_ALT):
                    want = R.SZ_NAMES[R.CLASSES[k]['mounts'][sl]] + ' ' + R.SL_LABEL[sl]
                    check(t.startswith(want + ' '), "%s %s: the mount row %r starts %r"
                          % (R.CLASS_NAMES[k], form, t, want))
                check(t[7:17].rstrip() == R.slot_name(v, sl)[:10],
                      "%s %s: the name column of %r" % (R.CLASS_NAMES[k], form, t))
        for it in range(1, R.ITEM_N):
            x = R.ITEMS[it]
            if not x or not x['flags'] & (R.ITF_WEAPON | R.ITF_UTIL):
                continue
            sls = ([R.SL_GUN, R.SL_ALT] if x['flags'] & R.ITF_WEAPON
                   else [R.SL_UT1 + n for n in range(R.CLASSES[k]['uslots'])])
            fits = any(R.fit_why(v, sl, it) is None for sl in sls)
            eq(R.fits_ship(v, it), fits, "%s %s: fits_ship" % (R.CLASS_NAMES[k], x['name']))
            if not fits:
                seen.add(R.fit_why(v, sls[-1], it))
    check({'TOO BIG FOR THIS MOUNT', 'LARGE HULLS ONLY', 'HULL HAS NO ROOM'} <= seen,
          "fits_ship's refusals met: %r" % seen)
    v = {'cls': R.WREN, 'ship': R.ship_fresh(R.WREN), 'arm': None}
    rook = next(i for i in range(1, R.ITEM_N) if R.ITEMS[i] and R.ITEMS[i]['flags'] & R.ITF_WEAPON
                and R.ITEMS[i]['part'] == R.WEAPONS.index(next(w for w in R.WEAPONS if w and w['name'] == 'ROOK')))
    check(not R.fits_ship(v, rook), "a WREN takes no ROOK (a heavy weapon, two small mounts)")
    # red arm: a fits_ship that asked only the GUN would miss a missile the
    # ALT takes - seen on some hull
    keep = R.fits_ship
    R.fits_ship = lambda v_, it_: (not R.ITEMS[it_]['flags'] & R.ITF_WEAPON
                                  or R.fit_why(v_, R.SL_GUN, it_) is None)
    try:
        diff = [(k, it) for k in range(len(R.CLASSES)) for it in range(1, R.ITEM_N)
                if R.ITEMS[it] and R.ITEMS[it]['flags'] & R.ITF_WEAPON
                and R.fits_ship({'cls': k, 'ship': R.ship_fresh(k), 'arm': None}, it)
                != keep({'cls': k, 'ship': R.ship_fresh(k), 'arm': None}, it)]
    finally:
        R.fits_ship = keep
    check(diff, "red arm: a fits_ship asking only the GUN differs somewhere")


def cross_check():
    """(REGULUS-SPEC 19.18.16.2, the owner 2026-12-16) BUY AND SELL NEVER
    CROSS: rrship.price_cross over every equipment item, tier, docking
    standing, variation, HAGGLER and the tanker finds no sale at or above
    the cheapest buy, and the dearest sale is at most 96% of it; RED ARM:
    the old rule (75% of the station's own price, no floor) crosses - the
    +72% of docs/plans/completed/REGULUS-WEAPON-PRICES-PLAN.md section 6"""
    rows, bad = R.price_cross()
    eq(bad, [], "no equipment item sells for its cheapest buy or more")
    worst = max(sl / by for it, by, sl in rows if R.ITEMS[it]['value'])
    check(worst <= 0.96, "the dearest sale is at most 96%% of the cheapest buy (%.3f)" % worst)
    # (19.10.3.3, RR_SIMVER 85) THE RARES' RESALE: CORONA and LODESTONE are
    # rare loot now - a value by the price rule (600 each; 0 until 85), so a
    # station pays for one (> 0, under the cheapest buy as every item), and
    # still RARE: in no station's shop pool
    rr = {it: (by, sl) for it, by, sl in rows if it in (R.weapon_item(R.W_CORONA),
                                                         R.weapon_item(R.W_LODESTONE))}
    eq([R.WEAPONS[w]['value'] for w in R.RARE_DROP], [600, 600], "the rares' value (CORONA, LODESTONE)")
    check(len(rr) == 2 and all(0 < sl < by for by, sl in rr.values()),
          "a station pays for a CORONA and a LODESTONE, under its cheapest buy (%r)" % rr)
    check(all(R.WEAPONS[w]['flags'] & R.WF_RARE for w in R.RARE_DROP)
          and not any(w in R.shop_weapons(t) for w in R.RARE_DROP for t in range(R.TIER_MAX + 1)),
          "the rares are WF_RARE and in no tier's shop pool")
    ri = R.weapon_item(R.W_CORONA)                  # RED ARM: CORONA's value 0 (the
    keep = R.ITEMS[ri]['value']                     # tree before 85) - a station
    R.ITEMS[ri]['value'] = 0                        # pays nothing for it
    try:
        z = max(R.sell_price(dict(seed=sd, level=lv, band=b), ri) for sd in range(0, 256, 17)
                for lv in (50, 200) for b in range(4))
    finally:
        R.ITEMS[ri]['value'] = keep
    check(z == 0, "red arm: CORONA at value 0 sells for nothing (%d)" % z)
    R.BUY_FLOOR = R.SELL_EQ_RULE = False
    try:
        rows2, bad2 = R.price_cross()
    finally:
        R.BUY_FLOOR = R.SELL_EQ_RULE = True
    old = max(sl / by for it, by, sl in rows2 if R.ITEMS[it]['value'])
    check(len(bad2) > 30 and old > 1.7, "red arm: the old rule crosses (%d items, the worst %+.0f%%)"
          % (len(bad2), (old - 1) * 100))


def run(tool, *args, env=None):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run([sys.executable, os.path.join(ROOT, "tools", tool)] + list(args),
                          capture_output=True, text=True, env=e)


def main():
    r = run("rrship.py", "--selfcheck")
    check(r.returncode == 0 and "rrship selfcheck OK" in r.stdout,
          "rrship.py --selfcheck (rc %d)" % r.returncode, r.stdout + r.stderr)
    r = run("rrsim.py", "--selfcheck", env={"RR_LAYOUT": "22"})     # (48: PIERCE 23, SPLIT 25)
    check(r.returncode == 0 and "selfcheck OK" in r.stdout and "stat block 48 bytes" in r.stdout,
          "rrsim.py --selfcheck in layout 22 (rc %d)" % r.returncode, r.stdout[-2000:] + r.stderr)
    # red arm: the load factor taken away, a loaded ATLAS's top speed is
    # its unladen one - the comparison below sees it
    s0 = R.stat_of(R.derive(R.ATLAS)).speed_max
    s1 = R.stat_of(R.derive(R.ATLAS, cargo=280)).speed_max
    check(s1 < s0, "cargo slows the ATLAS (%d -> %d)" % (s0, s1))
    keep = R.load_factor
    R.load_factor = lambda mass, cargo: 256
    try:
        s2 = R.stat_of(R.derive(R.ATLAS, cargo=280)).speed_max
    finally:
        R.load_factor = keep
    eq(s2, s0, "red arm: without the load factor the ATLAS flies unladen")
    with tempfile.TemporaryDirectory() as tmp:
        def asm():
            R.emit_fence(tmp)
            src = os.path.join(tmp, "t.asm")
            out = os.path.join(tmp, "t.bin")
            open(src, "w").write('%include "rrarms.inc"\n')
            r = subprocess.run(["nasm", "-f", "bin", "-I", tmp + "/", "-o", out, src],
                               capture_output=True, text=True)
            return r.returncode, (open(out, "rb").read() if r.returncode == 0 else r.stderr)
        rc, got = asm()
        want = b"".join(R.arms_bytes())
        check(rc == 0 and got == want, "rrarms.inc assembles to rrship.arms_bytes() (%d bytes)" % len(want),
              got if rc else "the guest's table is not the host's")
        keep = dict(R.WEAPONS[R.W_SAKER]['rec'])
        R.WEAPONS[R.W_SAKER]['rec']['dmg'] += 1
        try:
            rc, got2 = asm()
        finally:
            R.WEAPONS[R.W_SAKER]['rec'] = keep
        check(rc == 0 and got2 != got, "red arm: a row changed in the table moves the guest's bytes")
    enemy_table()
    flown_check()
    never_check()
    size_check()
    cross_check()
    done("t_regulus_ship")


if __name__ == "__main__":
    main()
