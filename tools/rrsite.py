#!/usr/bin/env python3
"""rrsite.py - Regulus Run's SITES: encounter locations and high-value points
of interest (docs/REGULUS-SPEC.md 22). NOT tools/rrsites.py, which is R3D's
self-patched code sites - an older and unrelated use of the word.

This module is NORMATIVE for:

  * the KINDS (22.2) and the site's POI bytes (`site_poi`, 22.3);
  * GENERATION from the node alone (`node_sites`, 22.5) - the guest's twin
    is `si_gen` in apps/regulus/rrsite.inc;
  * the run's SITE TABLE (`RRRN_SITES`, 22.4): `state_get`, `state_put`,
    `add`, `list_sites`, `learn`;
  * the ANCHOR and the place (`place`, 22.6), the append (`append`), and
    the ENTRY (`enter`, 22.9) - LOUD sites known, known sites shown, the
    hidden ones' anchors.

    python3 tools/rrsite.py --selfcheck
    python3 tools/rrsite.py census [GALAXIES]
    python3 tools/rrsite.py --emit DIR          # DIR/rrsitet.inc for the guest
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rrnav as N       # noqa: E402

# ---------------------------------------------------------------- the kinds
K_CIVILIAN, K_DISCUSSION, K_FIGHT, K_SALVAGE, K_MINE = 1, 2, 3, 4, 5
K_DISTRESS, K_DERELICT, K_FUEL, K_STASH, K_DEPOT, K_RICH = 6, 7, 8, 9, 10, 11
K_MSN = 12              # (22.2, 24.4.5; RR_ABI 150) a MISSION SITE: made by a mission's
#                         placement alone - never generated, never a talk's `site`
HV_FIRST = K_DISTRESS
MDL_POD = 4             # R3D's own (RRMDL_POD): leaves the guest slot to a ship
MDL_BEACON, MDL_WRECK, MDL_ROCK = 18, 21, 19
DERELICT_MODEL = (50, 51, 52)
# id: (kind, list name, scan word, POI kind, model, LOUD, action)
KINDS = {
    K_CIVILIAN:   ('CIVILIAN', 'TRAFFIC', 'CIVIL TRAFFIC', N.K_BEACON, MDL_POD, 1, N.IA_NONE),
    K_DISCUSSION: ('DISCUSSION', 'CONTACT', 'A CONTACT', N.K_BEACON, MDL_POD, 1, N.IA_NONE),
    K_FIGHT:      ('FIGHT', 'HOSTILES', 'HOSTILES', N.K_BEACON, MDL_POD, 0, N.IA_NONE),
    K_SALVAGE:    ('SALVAGE', 'WRECKAGE', 'WRECKAGE', N.K_WRECK, MDL_WRECK, 0, N.IA_SALVAGE),
    K_MINE:       ('MINE', 'ORE SEAM', 'ORE SEAM', N.K_BELT, MDL_ROCK, 0, N.IA_SALVAGE),
    K_DISTRESS:   ('DISTRESS', 'DISTRESS', 'DISTRESS CALL', N.K_BEACON, MDL_POD, 1, N.IA_NONE),
    K_DERELICT:   ('DERELICT', 'DERELICT', 'DERELICT SHIP', N.K_WRECK, DERELICT_MODEL[0], 0, N.IA_SALVAGE),
    K_FUEL:       ('FUEL CACHE', 'FUELDUMP', 'FUEL CACHE', N.K_BEACON, MDL_POD, 0, N.IA_NONE),
    K_STASH:      ('STASH', 'STASH', 'SMUGGLERS CACHE', N.K_BEACON, MDL_POD, 0, N.IA_NONE),
    K_DEPOT:      ('DEPOT', 'STORES', 'FACTION DEPOT', N.K_BEACON, MDL_BEACON, 1, N.IA_NONE),
    K_RICH:       ('RICH ROCK', 'RICHVEIN', 'RICH ORE', N.K_BELT, MDL_ROCK, 0, N.IA_SALVAGE),
    # (24.4.5) its MODEL is the record's seed's low byte (the step's MS_MODEL),
    # not this column's: the wreck stands for it in the tables
    K_MSN:        ('MISSION', 'MISSION', 'MISSION', N.K_WRECK, MDL_WRECK, 0, N.IA_NONE),
}
# (24.4.5, 22.3; the owner, 2026-12-12: "it spawned a MISSION2") a MISSION
# SITE's POI is NAMED by what it stands as - its MS_MODEL (rrmsn.SITE_MODELS)
# - never the bare word MISSION: these models, in order, their names; any
# other (the derelicts, 50-52) MSN_ELSE. NAV's si_mmdl and si_knames' rows
# past the kinds'; '2' when the name is taken (site_name), as any site's
MSN_NAMES = ((MDL_BEACON, 'BEACON'), (MDL_ROCK, 'ROCK'), (MDL_WRECK, 'WRECK'),
             (27, 'LANCER'), (28, 'CORVETTE'))
MSN_ELSE = 'DERELICT'
assert all(len(v) <= 8 for _, v in MSN_NAMES)


def msn_name(model):
    """(24.4.5) a MISSION SITE's POI name by its model"""
    return dict(MSN_NAMES).get(model, MSN_ELSE)
NKIND = len(KINDS)
NGEN = K_RICH           # the GENERATED kinds 1..NGEN: the weights, the tilt, the
#                         digest, the words (SI_NKIND); K_MSN past them
assert sorted(KINDS) == list(range(1, NKIND + 1)) and NGEN == NKIND - 1
assert all(len(v[1]) <= 8 for v in KINDS.values())
# the short scan's THREAT word (22.3): what the map says of the place
THREAT = {K_CIVILIAN: 'NONE', K_DISCUSSION: 'LOW', K_FIGHT: 'HIGH', K_SALVAGE: 'LOW',
          K_MINE: 'LOW', K_DISTRESS: 'UNKNOWN', K_DERELICT: 'UNKNOWN', K_FUEL: 'LOW',
          K_STASH: 'UNKNOWN', K_DEPOT: 'NONE', K_RICH: 'LOW', K_MSN: 'UNKNOWN'}
THREAT_WORDS = ['NONE', 'LOW', 'UNKNOWN', 'HIGH']
# a kind IN WORDS (the joining of INTEL and SITES, 21.15.6, 22.14): the list
# name with its space - the galaxy map's INTEL page line 3 and the talk's
# foot (`KIKELYR: FUEL DUMP`); 9 cells at most
WORDS = {K_CIVILIAN: 'TRAFFIC', K_DISCUSSION: 'CONTACT', K_FIGHT: 'HOSTILES',
         K_SALVAGE: 'WRECKAGE', K_MINE: 'ORE SEAM', K_DISTRESS: 'DISTRESS',
         K_DERELICT: 'DERELICT', K_FUEL: 'FUEL DUMP', K_STASH: 'STASH', K_DEPOT: 'STORES',
         K_RICH: 'RICH VEIN'}
assert sorted(WORDS) == list(range(1, NGEN + 1)) and max(len(w) for w in WORDS.values()) <= 9
# a kind as a talk writes it (`site FUEL_CACHE near 2`): its name, '_' for a space
# (a MISSION SITE is a mission's alone: no talk names it)
TALKNAMES = {v[0].replace(' ', '_'): k for k, v in KINDS.items() if k <= NGEN}
# the kinds whose arrival opens a TALK (22.10): their talks, STORY topic
TALK_OF = {K_DISCUSSION: 'SITECON', K_DISTRESS: 'SITEDIS', K_FUEL: 'SITEFUE',
           K_STASH: 'SITESTA', K_DEPOT: 'SITEDEP', K_CIVILIAN: 'SITECIV'}
SPAWN_KINDS = (K_CIVILIAN, K_DISCUSSION, K_FIGHT)  # (22.15.5: a civil ship at the first two)
TAKE_KINDS = (K_SALVAGE, K_MINE, K_DERELICT, K_RICH)

SITEF_SPENT = 0x80      # POI byte 9: spent this visit
SITE_RUNTIME = 0x80     # POI byte 11 / an id: a run-time record
ST_HIDDEN, ST_KNOWN, ST_VISITED, ST_SPENT = range(4)
STATE_WORDS = ['HIDDEN', 'KNOWN', 'VISITED', 'SPENT']

# ---------------------------------------------------------------- capacity
GEN_MAX = 3             # a node generates at most this many
RT_N = 8                # run-time records
RT_BYTES = 6
GEN_BYTES = 32          # a byte a node
TABLE_BYTES = GEN_BYTES + RT_N * RT_BYTES          # 80: RRRN_SITES
ANCH_N = GEN_MAX        # RRLN_SANCH: (db id, db anchor) x 3

# ---------------------------------------------------------------- generation
SITE_SALT = 0x5174
# the COUNT by tier band: n is the first k whose cumulative bound is past
# range(16) (PROVISIONAL)
SITE_N = ((2, 11, 16, 16),          # tiers 0-2: none 2/16, one 9/16, two 5/16
          (1, 8, 14, 16),           # tiers 3-4: 1, 7, 6, 2
          (0, 6, 13, 16))           # tiers 5-7: -, 6, 7, 3
BAND_OF_TIER = (0, 0, 0, 1, 1, 2, 2, 2)
# the KIND's weights by band, kinds 1..11 (PROVISIONAL; each row 64)
SITE_W = ((12, 10, 6, 10, 8, 4, 3, 3, 3, 3, 2),
          (9, 8, 9, 9, 7, 5, 4, 3, 4, 3, 3),
          (6, 6, 13, 9, 6, 6, 5, 3, 4, 3, 3))
# the primary faction's tilt (rrfac ids 1..6), added to the band's weights
SITE_TILT = {1: {K_CIVILIAN: 6, K_DISCUSSION: 4},           # MERIDIAN
             2: {K_MINE: 6, K_RICH: 3},                      # GORSE CO
             3: {K_STASH: 6, K_FIGHT: 4},                    # SCALLYWAGS
             4: {K_DEPOT: 6, K_DISCUSSION: 2},               # THE FEDS
             5: {K_CIVILIAN: 4, K_DEPOT: 4},                 # THE ORG
             6: {K_FIGHT: 8}}                                # THE KLANG
# a FUEL CACHE where jump fuel is scarce: + this by the node's fuel class (21.10)
FUEL_TILT = (4, 4, 2, 2, 0, 0, 0, 0)
KIND_TRIES = 4
F_SCW = 3               # rrfac SCALLYWAGS: a STASH's holder
for _w in SITE_W:
    assert sum(_w) == 64 and len(_w) == NGEN
assert all(sum(_w) + max(sum(t.values()) for t in SITE_TILT.values()) + max(FUEL_TILT) < 256
           for _w in SITE_W)


def _gal():
    import rrgal
    return rrgal


def weights(tier, primary, fclass):
    w = list(SITE_W[BAND_OF_TIER[min(tier, 7)]])
    for k, a in SITE_TILT.get(primary, {}).items():
        w[k - 1] += a
    w[K_FUEL - 1] += FUEL_TILT[fclass]
    return w


def node_sites(gseed, node, tier, primary, sec1, froll, jcache=False):
    """22.5: the node's GENERATED sites -> [dict(k, kind, seed, faction)].
    `jcache` (GALVER 4, REGULUS-SPEC 27.6: the node's NF_JCACHE): a FUEL
    CACHE is its FIRST site - a drawn one moved to the front, else one made
    with two more draws (its seed), the last site dropped past GEN_MAX."""
    G = _gal()
    st = G.Stream(G.mix(gseed, node) ^ SITE_SALT)
    r = st.range(16)
    cum = SITE_N[BAND_OF_TIER[min(tier, 7)]]
    n = next(i for i, c in enumerate(cum) if r < c)
    w = weights(tier, primary, G.fuel_class(tier, primary, froll) if primary else 0)
    tot = sum(w)
    out, taken = [], set()
    for _ in range(n):
        kind = 0
        for _t in range(KIND_TRIES):
            x = st.range(tot)
            k = 0
            while x >= w[k]:
                x -= w[k]
                k += 1
            if k + 1 not in taken:
                kind = k + 1
                break
        seed = st.draw() << 8
        seed |= st.draw()
        if not kind:
            continue
        taken.add(kind)
        fac = F_SCW if kind == K_STASH else (sec1 if sec1 and seed & 1 else primary)
        out.append(dict(k=len(out), kind=kind, seed=seed, faction=fac))
    if jcache:
        c = next((d for d in out if d['kind'] == K_FUEL), None)
        if c is None:
            seed = st.draw() << 8
            seed |= st.draw()
            c = dict(kind=K_FUEL, seed=seed, faction=sec1 if sec1 and seed & 1 else primary)
        else:
            out.remove(c)
        out = ([c] + out)[:GEN_MAX]
        for k, d in enumerate(out):
            d['k'] = k
    return out


def node_of(run, node):
    """The node record's fields, from the RUN block's cache (21.5)."""
    G = _gal()
    o = G.run_at('run_nodes') + 8 * node
    b2, b3 = run[o + 2], run[o + 3]
    return dict(tier=b2 & 7, sec2=(b2 >> 4) & 7, primary=b3 & 7, sec1=(b3 >> 3) & 7, froll=b3 >> 6,
                jcache=bool(b2 & 0x80))     # (GALVER 4: b2's bits 3 and 7 the fuel flags)


def run_gseed(run):
    return struct.unpack_from('<H', run, 4)[0]


def gen_sites(run, node):
    nd = node_of(run, node)
    return node_sites(run_gseed(run), node, nd['tier'], nd['primary'], nd['sec1'], nd['froll'],
                      nd['jcache'])


# ---------------------------------------------------------------- the table
def _toff():
    return _gal().run_at('run_sites')


def state_get(run, node, sid):
    o = _toff()
    if sid & SITE_RUNTIME:
        return run[o + GEN_BYTES + (sid & 0x7F) * RT_BYTES + 1] >> 6
    return (run[o + node] >> (2 * sid)) & 3


def state_put(run, node, sid, s):
    """Raise a site's state to s (states only rise)."""
    o = _toff()
    if state_get(run, node, sid) >= s:
        return
    if sid & SITE_RUNTIME:
        a = o + GEN_BYTES + (sid & 0x7F) * RT_BYTES + 1
        run[a] = (run[a] & 0x3F) | s << 6
    else:
        run[o + node] = (run[o + node] & ~(3 << 2 * sid) & 0xFF) | s << 2 * sid


def rt_records(run):
    o = _toff() + GEN_BYTES
    out = []
    for i in range(RT_N):
        a = o + i * RT_BYTES
        node, ks, fac, pay, seed = struct.unpack_from('<BBBBH', run, a)
        if ks & 15:
            out.append(dict(i=i, node=node, kind=ks & 15, state=ks >> 6, faction=fac, payload=pay,
                            seed=seed))
    return out


def list_sites(run, node):
    """si_list (22.8): the node's sites, generated then run-time ->
    [(id, kind, state, faction, seed)]."""
    out = []
    for s in gen_sites(run, node):
        out.append((s['k'], s['kind'], state_get(run, node, s['k']), s['faction'], s['seed']))
    for r in rt_records(run):
        if r['node'] == node:
            out.append((SITE_RUNTIME | r['i'], r['kind'], r['state'], r['faction'], r['seed']))
    return out


def learn(run, node, sid):
    """si_learn: -> False when no such site."""
    if not any(s[0] == sid for s in list_sites(run, node)):
        return False
    state_put(run, node, sid, ST_KNOWN)
    return True


def room(run, node, kind):
    """(22.14) the run can take a site of `kind` at node: a free run-time
    record, and no unspent site of that kind there (si_new's refusals)."""
    if any(s[1] == kind and s[2] != ST_SPENT for s in list_sites(run, node)):
        return False
    o = _toff() + GEN_BYTES
    return any(not run[o + i * RT_BYTES + 1] & 15 for i in range(RT_N))


def add(run, node, kind, faction, payload, seed, state=ST_KNOWN):
    """si_new (22.7): -> the id, or None (the table full, or the node holds an
    unspent site of that kind). `state` KNOWN, or HIDDEN (a talk's `site`
    without `known`, 22.14)."""
    if not room(run, node, kind):
        return None
    o = _toff() + GEN_BYTES
    for i in range(RT_N):
        a = o + i * RT_BYTES
        if not run[a + 1] & 15:
            struct.pack_into('<BBBBH', run, a, node, kind | state << 6, faction, payload,
                             seed & 0xFFFF)
            return SITE_RUNTIME | i
    return None


def hidden(run, node):
    """(21.15.3) the node's sites in state HIDDEN, counted (a SITE kind lacks)"""
    return sum(1 for s in list_sites(run, node) if s[2] == ST_HIDDEN)


def learn_kinds(run, node, alls):
    """(21.15.3, 22.14) `learn site` / `learn sites` at node: ONE hidden site
    - the first HIGH-VALUE one in id order, else the first - or EVERY hidden
    one, made KNOWN -> [(id, kind)] learned, in id order."""
    hid = [s for s in list_sites(run, node) if s[2] == ST_HIDDEN]
    if not alls:
        hv = [s for s in hid if s[1] >= HV_FIRST]
        hid = (hv or hid)[:1]
    for s in hid:
        state_put(run, node, s[0], ST_KNOWN)
    return [(s[0], s[1]) for s in hid]


def said(place, learned):
    """(22.14) the talk's foot for sites learned or made at `place`:
    `KIKELYR: FUEL DUMP`, or `KIKELYR: 2 SITES` (20 cells)"""
    if len(learned) == 1:
        return (place + ': ' + WORDS[learned[0][1]])[:20]
    return (place + ': %d SITES' % len(learned))[:20]


def site_seed(gseed, node, kind):
    """(22.14) a talk-made site's SEED: one LCG step of mix(gseed, node << 8
    | kind) - the intel draw's hash, the whole word"""
    s = _gal().mix(gseed & 0xFFFF, node << 8 | kind)
    return (s * 25173 + 13849) & 0xFFFF


def site_faction(run, node, kind):
    """(22.14) a talk-made site's holder: a STASH the SCALLYWAGS', else the
    node's primary"""
    return F_SCW if kind == K_STASH else node_of(run, node)['primary']


# THE DIGEST (RRRN_SDIG, 22.14): a word a node, its generated sites' kinds
# (site k's in bits 4k..4k+3, 0 past the last) - NAV's si_dig writes it at
# NEW RUN and CONTINUE, so a module without the generator (TLK's talk, SCR's
# map) can list any node's sites
def node_digest(run, node):
    w = 0
    for s in reversed(gen_sites(run, node)):
        w = w << 4 | s['kind']
    return w


def digest(run, n=None):
    n = run[_gal().run_at('run_gal')] if n is None else n
    return [node_digest(run, i) for i in range(n)] + [0] * (32 - n)


def known_words(run, node, cap=48):
    """(21.15.6, 22.14) the INTEL page's line 3: the node's KNOWN and
    VISITED sites by kind in kind order, a count before a kind held more
    than once, as many as the line holds (an entry begun at most at cell
    `cap`) -> the line"""
    from collections import Counter
    c = Counter(s[1] for s in list_sites(run, node)
                if s[2] in (ST_KNOWN, ST_VISITED) and s[1] <= NGEN)    # (no K_MSN)
    t = 'SITES  '
    if not c:
        return t + 'NONE KNOWN'
    for k in sorted(c):
        if len(t) > cap:
            break
        t += ('%d ' % c[k] if c[k] > 1 else '') + WORDS[k] + '  '
    return t


# ---------------------------------------------------------------- the record
def rec_counts(rec):
    return rec[3], rec[4], rec[5]


def rec_poi(rec, i):
    return rec[N.SYS_HEAD + i * N.POI_BYTES:N.SYS_HEAD + (i + 1) * N.POI_BYTES]


def rec_len(rec):
    n, z, e = rec_counts(rec)
    return N.SYS_HEAD + n * (N.POI_BYTES + N.NAME_BYTES) + z * N.ZONE_BYTES + e * N.ENC_BYTES


def rec_names_at(rec):
    n, z, e = rec_counts(rec)
    return N.SYS_HEAD + n * N.POI_BYTES + z * N.ZONE_BYTES + e * N.ENC_BYTES


def rec_name(rec, i):
    a = rec_names_at(rec) + i * N.NAME_BYTES
    return bytes(rec[a:a + N.NAME_BYTES]).rstrip(b'\0').decode()


def is_site(poi):
    return poi[5] not in N.BODIES and poi[9] & 15 != 0


def anchor_of(rec, kind, seed):
    """22.6: the anchor POI - the seed's pick among the record's PLANETS and
    its BELT (not a site's), a MINE or a RICH ROCK the belt when there is one;
    none: the sun (POI 0)."""
    n = rec[3]
    cands, belt = [], None
    for i in range(n):
        p = rec_poi(rec, i)
        if is_site(p):
            continue
        if p[5] == N.K_PLANET:
            cands.append(i)
        elif p[5] == N.K_BELT:
            cands.append(i)
            belt = i if belt is None else belt
    if kind in (K_MINE, K_RICH) and belt is not None:
        return belt
    if not cands:
        return 0
    return cands[((seed >> 4) & 0xFF) % len(cands)]


SITE_OFF = 1800
SITE_TRIES = 8
SITE_TURN = 128


def _stand(p):
    r = struct.unpack_from('<H', p, 6)[0]
    if p[5] == N.K_SUN:
        return (r << 12) // N.T_SUN_NEAR + 1
    if p[5] == N.K_PLANET:
        return (r << 12) // N.T_PLANET_NEAR + 1
    return 0


def place(rec, anchor, seed):
    """22.6: -> (x, y, z) or None. The anchor + polar(SITE_OFF + (seed >> 8 &
    511), seed & 1023), z the anchor's; clear of every local POI by
    SEP_LOCAL and of every body's stand by SEP_LB (a nebula ignored), else
    turned SITE_TURN and tried again, SITE_TRIES times."""
    G = _gal()
    ap = rec_poi(rec, anchor)
    ax, ay, az = struct.unpack_from('<hhb', ap, 0)
    off = SITE_OFF + ((seed >> 8) & 511)
    a = seed & 1023
    for _ in range(SITE_TRIES):
        dx, dy = G.polar(off, a)
        x = max(-16000, min(16000, ax + dx))
        y = max(-16000, min(16000, ay + dy))
        ok = True
        for i in range(rec[3]):
            p = rec_poi(rec, i)
            k = p[5]
            if k == N.K_NEBULA:
                continue
            need = _stand(p) + G.SEP_LB if k in N.BODIES else G.SEP_LOCAL
            px, py, pz = struct.unpack_from('<hhb', p, 0)
            ex, ey, ez = x - px, y - py, (az - pz) << N.ZSH
            if abs(ex) >= need or abs(ey) >= need:
                continue
            if ex * ex + ey * ey + ez * ez < need * need:
                ok = False
                break
        if ok:
            return x, y, az
        a = (a + SITE_TURN) & 1023
    return None


def site_name(rec, kind, seed=0):
    nm = msn_name(seed & 0xFF) if kind == K_MSN else KINDS[kind][1]
    taken = {rec_name(rec, i) for i in range(rec[3])}
    if nm in taken:
        nm = nm[:7] + '2' if len(nm) == 8 else nm + '2'
    return nm


def site_poi(rec, kind, sid, faction, seed, pos, idx):
    """22.3: the site's 16 POI bytes."""
    _, _, _, pk, model, _, ia = KINDS[kind]
    r, form = 0, 0
    if kind == K_DERELICT:
        v = (0, 1, 2, 0)[(seed >> 12) & 3]
        model, r, form = DERELICT_MODEL[v], N.DERELICT_R, N.FORM_DERELICT | v << N.FORM_VSH
    elif kind == K_RICH:
        r, form = N.ROCKS_R, N.FORM_ROCKS
    elif kind == K_MSN:
        model = seed & 0xFF             # (24.4.5) the step's MS_MODEL
    x, y, z = pos
    return struct.pack('<hhbBHBBBBBBBB', x, y, z, pk, r, model, kind, faction, sid, ia, 0xFF, idx,
                       form)


def append(rec, kind, sid, faction, seed):
    """Put a site into a record (22.3) -> the new record, or None: no room
    (16 POIs) or no place (22.6)."""
    rec = bytearray(rec)
    n, z, e = rec_counts(rec)
    if n >= N.MAX_POI:
        return None
    anc = anchor_of(rec, kind, seed)
    pos = place(rec, anc, seed)
    if pos is None:
        return None
    nm = site_name(rec, kind, seed)
    pb = site_poi(rec, kind, sid, faction, seed, pos, n)
    at = N.SYS_HEAD + n * N.POI_BYTES
    end = rec_len(rec)
    out = rec[:at] + pb + rec[at:end] + nm.encode().ljust(N.NAME_BYTES, b'\0')
    out[3] = n + 1
    assert len(out) <= 512
    return bytes(out)


def enter(run, rec, node):
    """22.9: the ENTRY - LOUD sites HIDDEN -> KNOWN; every KNOWN or VISITED
    site appended in id order; the hidden ones' anchors -> (record, run,
    anchors [(id, anchor)]). (24.4.5) A MISSION SITE released while HERE
    held it (SPENT, rrmsn.Run.site_release) is FREED first: its kind 0."""
    run = bytearray(run)
    for r in range(RT_N):
        a = _toff() + GEN_BYTES + r * RT_BYTES + 1
        if run[a] == K_MSN | ST_SPENT << 6:
            run[a] = 0
    anchors = []
    for sid, kind, st, fac, seed in list_sites(run, node):
        if st == ST_HIDDEN and KINDS[kind][5]:
            state_put(run, node, sid, ST_KNOWN)
            st = ST_KNOWN
        if st in (ST_KNOWN, ST_VISITED):
            r2 = append(rec, kind, sid, fac, seed)
            if r2 is not None:
                rec = r2
        elif st == ST_HIDDEN and not sid & SITE_RUNTIME:
            anchors.append((sid, anchor_of(rec, kind, seed)))
    return rec, bytes(run), anchors


def found(run, rec, node, here, anchors):
    """22.9: a drop-out ends at POI `here` - every HIDDEN site anchored there
    KNOWN and appended -> (record, run, [ids found])."""
    run = bytearray(run)
    ids = []
    for sid, a in anchors:
        if a != here or state_get(run, node, sid) != ST_HIDDEN:
            continue
        state_put(run, node, sid, ST_KNOWN)
        s = next(s for s in list_sites(run, node) if s[0] == sid)
        r2 = append(rec, s[1], sid, s[3], s[4])
        if r2 is not None:
            rec = r2
        ids.append(sid)
    return rec, bytes(run), ids


def arrive(run, rec, node, here, seed):
    """22.10, 22.15.5: NAV's si_tick at a jump's ARRIVAL at POI `here` (the
    sim's seed word `seed`) -> (record, run, spawn): a site not SPENT is
    VISITED; a FIGHT's is SPENT too and spawn is 'FIGHT' (si_fight's record:
    the ladder's, not modelled here); a TRAFFIC's or CONTACT's spawn is its
    CIVIL ship's 11-byte record (rrnav.civil_spawn); otherwise None."""
    run, rec = bytearray(run), bytearray(rec)
    poi = rec_poi(rec, here)
    if not is_site(poi) or poi[9] & SITEF_SPENT:
        return bytes(rec), bytes(run), None
    kind, sid = poi[9] & 15, poi[11]
    state_put(run, node, sid, ST_VISITED)
    holder = (poi[10] or rec[14]) & 15
    spawn = None
    if kind == K_FIGHT:
        state_put(run, node, sid, ST_SPENT)
        rec[N.SYS_HEAD + here * N.POI_BYTES + 9] |= SITEF_SPENT
        spawn = 'FIGHT'
    elif kind in (K_CIVILIAN, K_DISCUSSION):
        spawn = N.civil_spawn(holder, rec[13], seed)
    return bytes(rec), bytes(run), spawn


def provoked(run, flags, edisp):
    """22.15.4: NAV's si_tick at a run's tick start - with SF_PROV in the
    block's `flags`, the provoked ship's faction (edisp's low four bits,
    1..8) recorded in RRRN_CIVF -> (run, flags, recorded?)."""
    import rrsim as S
    if not flags & S.SF_PROV:
        return bytes(run), flags, False
    run = bytearray(run)
    f = edisp & 15
    if 1 <= f <= 8:
        run[_gal().run_at('run_civf')] |= 1 << (f - 1)
    return bytes(run), flags & ~S.SF_PROV & 0xFF, True


# (REGULUS-SPEC 22.15.8, the owner, 2026-12-11) A CIVIL SHIP KILLED costs
# STANDING with its faction: CIVK_REP once a kill, down to the scale's
# own floor (REP_MIN) - so enough kills BAR you at its stations (the
# owner, 2026-12-11: killing its ships is a direct action against it).
# The knobs.
CIVK_REP = 2
CIVK_FLOOR = -16                # rrmsn.REP_MIN (asserted in selfcheck)
CIVK_NOTE = 'STANDING DOWN'     # NAV's line (the link's RRSL_LOSS, < 20)


def civil_kill(run, events, edisp):
    """22.15.8: NAV's si_tick at a run's tick start, after the civil fact -
    with the block's events holding EV_E_DEAD (the kill, the tick it
    happened: once) and edisp's SPAWN_CIVIL, the dead ship's faction
    (edisp's low four bits) 1..6 has its STANDING less CIVK_REP, floored
    at CIVK_FLOOR (a standing already there or under: unchanged), and its
    bit in RRRN_CIVF (a ship killed in one blow was never PROVOKED), and
    the segment's recording LOST -> (run, seen?, said?): said when the
    standing moved (NAV's line, CIVK_NOTE, the link's RRSL_LOSS)."""
    import rrsim as S
    G = _gal()
    f = edisp & 15
    if not (events & S.EV_E_DEAD and edisp & S.SPAWN_CIVIL and 1 <= f <= 6):
        return bytes(run), False, False
    run = bytearray(run)
    run[G.run_at('run_civf')] |= 1 << (f - 1)
    at = G.run_at('run_msn') + 70 + f - 1
    v = run[at] - 256 if run[at] & 0x80 else run[at]
    if v <= CIVK_FLOOR:
        return bytes(run), True, False
    run[at] = max(CIVK_FLOOR, v - CIVK_REP) & 0xFF
    return bytes(run), True, True


def visited(run, here):
    """17.12.1.4: NAV's si_tick's WHERE YOU HAVE BEEN at a run's tick (after
    the civil fact) - rrnav.visit_tick on the run's node's word of run_vmap
    (RR_ABI 130: a dw a node, kept a run) and HERE -> run."""
    G = _gal()
    run = bytearray(run)
    wo = vmap_at(run[G.run_at('run_node')])
    struct.pack_into('<H', run, wo, N.visit_tick(struct.unpack_from('<H', run, wo)[0], here))
    return bytes(run)


def vmap_at(node):
    """17.12.1.4: the offset in the RUN block of node's BEEN-AT word."""
    return _gal().run_at('run_vmap') + 2 * (node & 0xFF)


def vmap_word(run, node):
    """17.12.1.4: node's BEEN-AT word (bit i, POI i was HERE this run)."""
    return struct.unpack_from('<H', run, vmap_at(node))[0]


def take_spent(run, rec, node, here):
    """22.16: a site's content TAKEN at POI `here` (R's take, SCR's nv_kwork;
    or a take talk's TF_TAKEN, nv_sitet) - the POI's SITEF_SPENT and the
    table's state SPENT -> (record, run). Not a site: unchanged."""
    run, rec = bytearray(run), bytearray(rec)
    poi = rec_poi(rec, here)
    if is_site(poi):
        rec[N.SYS_HEAD + here * N.POI_BYTES + 9] |= SITEF_SPENT
        state_put(run, node, poi[11], ST_SPENT)
    return bytes(rec), bytes(run)


# ---------------------------------------------------------------- the census
def census(ngal=30, quiet=False):
    G = _gal()
    from collections import Counter, defaultdict
    by_tier = defaultdict(Counter)
    per_sys = defaultdict(Counter)
    nodes = 0
    for gs in range(1, ngal + 1):
        g = G.galaxy(gs)
        for i, nd in enumerate(g['nodes']):
            nodes += 1
            sec1 = nd['sec'][0] if nd['sec'] else 0
            ss = node_sites(gs, i, nd['tier'], nd['faction'], sec1, nd['froll'], nd['jcache'])
            per_sys[nd['tier']][len(ss)] += 1
            for s in ss:
                by_tier[nd['tier']][s['kind']] += 1
    if not quiet:
        print('rrsite census: %d galaxies, %d nodes' % (ngal, nodes))
        gk = range(1, NGEN + 1)         # (the generated kinds: K_MSN is a mission's)
        print('tier  nodes  sites/system (0 1 2 3)   ' + ' '.join('%-8s' % KINDS[k][1] for k in gk))
        tot = Counter()
        for t in sorted(per_sys):
            nn = sum(per_sys[t].values())
            print('%4d  %5d  %-22s %s' % (t, nn, ' '.join('%3d' % per_sys[t][c] for c in range(4)),
                                         ' '.join('%-8d' % by_tier[t][k] for k in gk)))
            tot.update(by_tier[t])
        allsites = sum(tot.values())
        print('all   %5d  %.2f a system           %s' % (nodes, allsites / nodes,
                                                       ' '.join('%-8d' % tot[k] for k in gk)))
        hv = sum(tot[k] for k in gk if k >= HV_FIRST)
        print('high value %d of %d (%.0f%%); fuel caches %d (%.1f a galaxy)' % (
            hv, allsites, 100.0 * hv / allsites, tot[K_FUEL], tot[K_FUEL] / ngal))
    return by_tier, per_sys


# ---------------------------------------------------------------- the guest's tables
def _db(label, vals):
    return '%-11s db %s' % (label, ', '.join(str(v) for v in vals))


def _str8(t):
    return "'%s'%s" % (t, ', 0' * (8 - len(t)) if len(t) < 8 else '')


def emit(d):
    """DIR/rrsitet.inc: the constants for both modules; under SI_NAV the
    generator's and the append's tables (NAV, rrsite.inc), under SI_SCR the
    map's and the scan's words and the talks' kinds (SCR, rrnavp3.inc)."""
    import rrmodel as RM            # (P1: no site names an empty PROPS row)
    RM.refuse_empty({v[4] for v in KINDS.values()} | set(DERELICT_MODEL), "the sites' kinds")
    L = ['; rrsitet.inc - GENERATED by tools/rrsite.py --emit (REGULUS-SPEC 22). Never edit.']
    for k, v in (('SI_SALT', SITE_SALT), ('SI_NKIND', NGEN), ('SI_MSN', K_MSN),
                 ('SI_GENMAX', GEN_MAX),
                 ('SI_RTN', RT_N), ('SI_RTB', RT_BYTES), ('SI_GENB', GEN_BYTES),
                 ('SI_TABLE', TABLE_BYTES), ('SI_TRIES', KIND_TRIES), ('SI_OFF', SITE_OFF),
                 ('SI_PTRIES', SITE_TRIES), ('SI_TURN', SITE_TURN), ('SI_FUEL', K_FUEL),
                 ('SI_STASH', K_STASH), ('SI_MINE', K_MINE), ('SI_RICH', K_RICH),
                 ('SI_DERELICT', K_DERELICT), ('SI_FIGHT', K_FIGHT), ('SI_CIVIL', K_CIVILIAN),
                 ('SI_HVFIRST', HV_FIRST), ('SI_FSCW', F_SCW), ('SIF_SPENT', SITEF_SPENT),
                 ('SI_RT', SITE_RUNTIME), ('SI_DERR', N.DERELICT_R), ('SI_ROCKR', N.ROCKS_R),
                 ('SI_FDER', N.FORM_DERELICT), ('SI_FROCK', N.FORM_ROCKS),
                 ('SI_MDER', DERELICT_MODEL[0]), ('SI_MROCK', MDL_ROCK),
                 ('SI_HIDDEN', ST_HIDDEN), ('SI_KNOWN', ST_KNOWN), ('SI_VISITED', ST_VISITED),
                 ('SI_SPENT', ST_SPENT), ('SI_CIVKREP', CIVK_REP)):
        L.append('%-11s equ %d' % (k, v))
    L.append('SI_CIVKFLR  equ %d' % CIVK_FLOOR)          # (22.15.8: signed)
    L.append('%ifdef SI_NAV')
    L.append("si_s_civk:  db '%s', 0" % CIVK_NOTE)
    L.append('SI_S_CIVKN  equ $ - si_s_civk')
    L.append(_db('si_bandt', BAND_OF_TIER))
    L.append(_db('si_ncum', [c for row in SITE_N for c in row]))
    L.append(_db('si_w', [c for row in SITE_W for c in row]))
    L.append(_db('si_tilt', [SITE_TILT.get(f, {}).get(k, 0) for f in range(1, 7)
                             for k in range(1, NGEN + 1)]))
    L.append(_db('si_ftilt', FUEL_TILT))
    L.append(_db('si_kpoi', [KINDS[k][3] for k in KINDS]))
    L.append(_db('si_kmdl', [KINDS[k][4] for k in KINDS]))
    L.append(_db('si_kloud', [KINDS[k][5] for k in KINDS]))
    L.append(_db('si_kia', [KINDS[k][6] for k in KINDS]))
    L.append('si_knames:')
    for k in KINDS:
        if k != K_MSN:
            L.append('            db %s' % _str8(KINDS[k][1]))
    for _, v in MSN_NAMES:                  # (24.4.5) K_MSN's rows: by model,
        L.append('            db %s' % _str8(v))       # MSN_ELSE past them
    L.append('            db %s' % _str8(MSN_ELSE))
    L.append(_db('si_mmdl', [m for m, _ in MSN_NAMES]))
    L.append('SI_MMN      equ %d' % len(MSN_NAMES))
    L.append('%endif')
    L.append('%ifdef SI_WORDS')
    L.append('si_iwords:                  ; (22.14) a kind in words, NUL-ended, by kind')
    for k in sorted(WORDS):
        L.append("            db '%s', 0" % WORDS[k])
    L.append('%endif')
    L.append('%ifdef SI_SCR')
    L.append('si_swords:                  ; the short scan\'s SITE word, NUL-ended, by kind')
    for k in KINDS:
        L.append("            db '%s', 0" % KINDS[k][2])
    L.append('si_twords:                  ; ...its THREAT word')
    for t in THREAT_WORDS:
        L.append("            db '%s', 0" % t)
    L.append(_db('si_kthr', [THREAT_WORDS.index(THREAT[k]) for k in KINDS]))
    L.append('; a kind\'s TALK (22.10): its node in the STORY topic, 0FFh none')
    L.append('%macro SI_TALKS 0')
    L.append('si_ktalk    db ' + ', '.join(('RRTK_%s' % TALK_OF[k]) if k in TALK_OF else '0FFh'
                                         for k in KINDS))
    L.append('%endmacro')
    L.append('%endif')
    txt = '\n'.join(L) + '\n'
    p = os.path.join(d, 'rrsitet.inc')
    old = open(p).read() if os.path.exists(p) else None
    if old != txt:
        with open(p, 'w') as f:
            f.write(txt)


# ---------------------------------------------------------------- the selfcheck
def selfcheck():
    G = _gal()
    bad = []

    def check(c, what):
        if not c:
            bad.append(what)

    # (22.15.8) the civil kill's floor is the bar's, its note fits the line
    import rrmsn as M_
    check(CIVK_FLOOR == M_.REP_MIN and 0 < CIVK_REP and len(CIVK_NOTE) < 20,
          'the civil kill: its floor not REP_MIN, or its note past RRSL_LOSS')
    # the run block has the table, and a fresh run's is all HIDDEN and free
    g, blk, rec = G.new_run(0x2A17)
    run = bytearray(G.run_at(G.RUN_KEPT))
    run[:len(blk)] = blk
    check(G.run_at('run_sites') + TABLE_BYTES <= G.run_at('run_nodes'), 'the table is in the saved part')
    home = g['home']
    ss = list_sites(run, home)
    check(all(s[2] in (ST_HIDDEN, ST_KNOWN) for s in ss), 'a new run: hidden or loud-known')
    # generation is the node's alone and deterministic
    for i in range(len(g['nodes'])):
        a = gen_sites(run, i)
        check(a == gen_sites(run, i), 'deterministic')
        check(len(a) <= GEN_MAX and len({s['kind'] for s in a}) == len(a), 'one of a kind, <= 3')
    # states rise only; run-time records
    r2 = bytearray(run)
    nf = next(i for i in range(len(g['nodes'])) if all(s['kind'] != K_FUEL for s in gen_sites(r2, i)))
    sid = add(r2, nf, K_FUEL, 3, 0, 0x1234)
    check(sid == SITE_RUNTIME, 'the first record')
    check(add(r2, nf, K_FUEL, 3, 0, 0x99) is None, 'one unspent of a kind a node')
    state_put(r2, nf, sid, ST_SPENT)
    state_put(r2, nf, sid, ST_KNOWN)
    check(state_get(r2, nf, sid) == ST_SPENT, 'states only rise')
    check(add(r2, nf, K_FUEL, 3, 0, 0x99) == SITE_RUNTIME | 1, 'a spent kind may come again')
    k = 0
    while len(rt_records(r2)) < RT_N:
        add(r2, k % len(g['nodes']), 1 + k // len(g['nodes']), 1, 0, k)
        k += 1
    check(add(r2, 0, K_RICH, 1, 0, 1) is None, 'the table full')
    # (24.4.5) a MISSION SITE: shown as a WRECK whose model is its seed's low
    # byte, no salvage; never a talk's kind, never on the INTEL page's line 3
    r4 = bytearray(run)
    sid = add(r4, home, K_MSN, 2, 3, 0x9A1C)
    sy = G.system_bytes(G.generate(G.node_context(g, home)))
    r5, _, _ = enter(r4, sy, home)
    p = rec_poi(r5, r5[3] - 1)
    check(p[5] == N.K_WRECK and p[8] == 0x1C and p[9] == K_MSN and p[11] == sid
          and p[12] == N.IA_NONE and rec_name(r5, r5[3] - 1) == 'CORVETTE', 'a mission site\'s POI')
    check(K_MSN not in TALKNAMES.values() and known_words(r4, home) == known_words(run, home),
          'a mission\'s own')
    import rrmsn
    check({m for m, _ in MSN_NAMES} | set(DERELICT_MODEL) == set(rrmsn.SITE_MODELS)
          and msn_name(DERELICT_MODEL[2]) == MSN_ELSE, 'every SITE_MODEL named')
    r6 = bytearray(r4)          # released while HERE held it: freed at an entry
    r6[_toff() + GEN_BYTES + (sid & 7) * RT_BYTES + 1] = K_MSN | ST_SPENT << 6
    _, r7, _ = enter(r6, sy, home)
    check(not r7[_toff() + GEN_BYTES + (sid & 7) * RT_BYTES + 1], 'a held site freed at an entry')
    # the append: every generated system of 6 galaxies takes its sites
    shown = noroom = noplace = 0
    for gs in range(1, 7):
        g = G.galaxy(gs)
        _, blk, _ = G.new_run(gs)
        run = bytearray(G.run_at(G.RUN_KEPT))
        run[:len(blk)] = blk
        for i in range(len(g['nodes'])):
            sy = G.system_bytes(G.generate(G.node_context(g, i)))
            check(sy[3] <= G.MAX_POI_GEN, 'the generator leaves room')
            for s in gen_sites(run, i):
                state_put(run, i, s['k'], ST_KNOWN)
            r3, run2, anc = enter(run, sy, i)
            check(not anc, 'all known: no anchors')
            nsite = r3[3] - sy[3]
            shown += nsite
            check(nsite >= min(2, len(gen_sites(run, i))) or r3[3] == 16, 'two always fit')
            check(rec_len(r3) <= 512, 'the record fits')
            # the generated record's bytes are kept, in place
            n0 = sy[3]
            check(r3[:3] == sy[:3] and r3[4:N.SYS_HEAD + n0 * 16] == sy[4:N.SYS_HEAD + n0 * 16],
                  'the POIs before are kept')
            names = [rec_name(r3, j) for j in range(r3[3])]
            check(len(set(names)) == len(names), 'names unique')
            for j in range(n0, r3[3]):
                p = rec_poi(r3, j)
                check(is_site(p) and p[14] == j, 'a site POI')
    check(shown > 200, 'sites shown (%d)' % shown)
    # discovery: a quiet site found at its anchor
    g = G.galaxy(3)
    _, blk, _ = G.new_run(3)
    run = bytearray(G.run_at(G.RUN_KEPT))
    run[:len(blk)] = blk
    hit = 0
    for i in range(len(g['nodes'])):
        sy = G.system_bytes(G.generate(G.node_context(g, i)))
        r3, run2, anc = enter(run, sy, i)
        for sid, a in anc:
            r4, run3, ids = found(run2, r3, i, a, anc)
            check(sid in ids and r4[3] >= r3[3], 'found at its anchor')
            check(state_get(bytearray(run3), i, sid) == ST_KNOWN, 'found: KNOWN')
            r5, _, ids2 = found(run3, r4, i, a, anc)
            check(not ids2 and r5 == r4, 'found once')
            hit += 1
    check(hit > 10, 'quiet sites met (%d)' % hit)
    for b in bad[:10]:
        print('rrsite: FAILED', b)
    print('rrsite: selfcheck %s (%d failures)' % ('ok' if not bad else 'FAILED', len(bad)))
    return not bad


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == '--selfcheck':
        sys.exit(0 if selfcheck() else 1)
    if a and a[0] == 'census':
        census(int(a[1]) if len(a) > 1 else 30)
        sys.exit(0)
    if a and a[0] == '--emit':
        emit(a[1])
        sys.exit(0)
    print(__doc__)
