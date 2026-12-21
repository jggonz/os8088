#!/usr/bin/env python3
"""rrnewrun.py - Regulus Run's NEW RUN pages, the HOST MODEL (a PROPOSAL for
the owner's approval: REGULUS-SPEC 15.10 is rewritten from it once
he has seen it; the guest is held to it as rows regulus-newrun / -title hold
SHL to rrtitle.py today).

    python3 tools/rrnewrun.py --check          # every text inside its box
    python3 tools/rrnewrun.py --png DIR        # the storyboard, the pages

THE GRID. Every page is 40 cells x 24 rows plus the title's foot bar: a
cell is 8 x 8 on 320 x 200 (CGA, VGA mode 0Dh) and 16 x 13 on a Hercules
(the glyph twice across, its last row repeated below it - SHL's SH_TALL -
so a panel's edge runs on down), the grid 640 x 312 at (40, 8). So ONE
design serves the three adapters, and SHL's existing row mechanism (15.8:
a row a line, drawn once, then only the cells that change) draws it.

THE SHIP IN VIEW is R3D's: a SUB-WINDOW of the title's view (17.9's
RRSNX_SUB*: x, w in view bytes, y a multiple of 4), so it must lie inside
the view on both screens - cells 6..34 x rows 2..17 - and the cells over
it are the row's SKIP cells. Everything else is SHL's cells.

A page is built by placing TEXT in a BOX of a declared width: put() raises
when a string - any catalogue name, price, story line - would run over its
box, so --check over every page in every state is the build-time proof the
owner asked for ("keep the text inside its boxes").
"""
import argparse
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rrship as S             # noqa: E402
import rrtitle as TT           # noqa: E402
import rrtables as T           # noqa: E402
import rrrender as R           # noqa: E402
import rrnrart as ART          # noqa: E402

COLS, ROWS = 40, 24
ZTEXTS = ("A", "B")             # the packed texts (emit, REGULUS-SPEC 15.10.8)
SL = TT.SLOT
DIM = TT.SHA_DIM
# the pages, in the proposed ORDER of the first walk (then the HUB)
P_SHIPS, P_PILOT, P_UPG, P_PERKS, P_HUB = range(5)
SEQ = [P_SHIPS, P_PILOT, P_UPG, P_PERKS]
STRIP = [(P_SHIPS, "SHIPS"), (P_PILOT, "PILOT"), (P_UPG, "UPGRADES"), (P_PERKS, "PERKS")]
KIND_OF = {P_SHIPS: S.CK_SHIP, P_UPG: S.CK_UPG, P_PERKS: S.CK_PERK}
# the ship views (cells c0, r0, c1, r1 exclusive): inside the view on both
# screens; c0 even (mode 0Dh: x an even view byte, 16 pixels)
SUB = {"hub": (10, 3, 18, 9), "ships": (22, 3, 34, 11)}
BAR_NAMES = [("SPD", 0), ("TRN", 1), ("SHD", 2), ("HUL", 3), ("ARM", 4), ("HLD", 7)]


class Overrun(Exception):
    pass


class Page:
    """A page's cells: (character or ('own', name) or ('pic', key, x, y),
    attribute) by (row, col); the sub-window; the heading; the foot"""

    def __init__(self, name):
        self.name = name
        self.cells = {}
        self.sub = None
        self.subcls = 0
        self.head = None
        self.foot = ""
        self.pics = {}
        self.boxes = []

    def put(self, r, c, text, attr, w=None):
        """TEXT IN A BOX: `text` at (r, c) in a box of w cells (its length
        when None) - longer raises Overrun. A string's items: a character,
        or ('own', glyph name)."""
        items = list(text) if isinstance(text, str) else text
        w = len(items) if w is None else w
        if len(items) > w:
            raise Overrun("%s: %r is %d cells in a box of %d at row %d col %d"
                          % (self.name, "".join(i if isinstance(i, str) else "#" for i in items),
                             len(items), w, r, c))
        if c + w > COLS or r >= ROWS:
            raise Overrun("%s: a box past the grid at row %d col %d" % (self.name, r, c))
        for k, it in enumerate(items):
            a = attr[k] if isinstance(attr, list) else attr
            self.cells[(r, c + k)] = (it, a)
        for k in range(len(items), w):
            self.cells.setdefault((r, c + k), (" ", 0))

    def own(self, r, c, name, attr):
        self.cells[(r, c)] = (("own", name), attr | TT.SHA_OWN)

    def box(self, r0, c0, r1, c1, label=None, lattr=None, edge=None):
        """A panel: rows r0..r1, cols c0..c1 inclusive, its label in the top"""
        e = SL["EDGE"] if edge is None else edge
        self.own(r0, c0, "NTL", e)
        self.own(r0, c1, "NTR", e)
        self.own(r1, c0, "NBL", e)
        self.own(r1, c1, "NBR", e)
        for c in range(c0 + 1, c1):
            self.own(r0, c, "NH", e)
            self.own(r1, c, "NH", e)
        for r in range(r0 + 1, r1):
            self.own(r, c0, "NV", e)
            self.own(r, c1, "NV", e)
        if label:
            self.put(r0, c0 + 2, " %s " % label, SL["LAB"] if lattr is None else lattr, c1 - c0 - 3)
            # (the box's own run of NH after the label stays)
            n = len(label) + 2
            for c in range(c0 + 2 + n, c1):
                self.own(r0, c, "NH", e)

    def pic(self, r, c, key, cw, ch):
        """A picture (a portrait, an icon in colour) over cw x ch cells"""
        self.pics[(r, c)] = (key, cw, ch)
        for y in range(ch):
            for x in range(cw):
                self.cells[(r + y, c + x)] = (("pic",), 0)

    def icon(self, r, c, name, attr):
        """a 16 x 16 icon: four of SHL's own glyphs, 2 x 2 cells"""
        for k in range(4):
            self.own(r + k // 2, c + k % 2, "I_%s%d" % (name.upper(), k), attr)

    def ship(self, r, c, cls, attr):
        """a class's silhouette: 3 x 2 own glyphs"""
        for k in range(6):
            self.own(r + k // 3, c + k % 3, "S%d_%d" % (cls, k), attr)

    def view(self, key, cls):
        self.sub = SUB[key]
        self.subcls = cls
        c0, r0, c1, r1 = self.sub
        for r in range(r0, r1):
            for c in range(c0, c1):
                self.cells[(r, c)] = (("skip",), 0)


# =====================================================================
# THE STATE and the words
# =====================================================================
def state(meta=None, cls=0, pil=0, picks=(), page=P_SHIPS, cur=None, hcur=4, seed=0x2A17,
          debug=False, msg=None, ask=False, seq=True):
    m = meta or S.meta_new()
    return dict(meta=m, cls=cls, pil=pil, picks=list(picks), page=page, cur=cur, hcur=hcur,
                seed=seed, debug=debug, msg=msg, ask=ask, seq=seq)


def coin_price(p, attr):
    """the coin and a price: 5 cells, the price right-aligned"""
    t = "%4d" % p
    return [("own", "NCOIN")] + list(t), [SL["COIN"] | TT.SHA_OWN] + [attr] * 4


def bars_pair(cls, i, j):
    b = TT.class_bars(cls) if False else [S.bars(cls)[k] for _n, k in BAR_NAMES]
    out, at = [], []
    for n in (i, j):
        lab, v = BAR_NAMES[n][0], b[n]
        out += list(lab) + [" "]
        at += [SL["LAB"]] * 4
        for k in range(4):
            lit = v - 2 * k
            if lit <= 0:
                out.append(("own", "UU"))
                at.append(SL["BAROFF"] | TT.SHA_OWN)
            else:
                out.append(("own", "BB" if lit >= 2 else "BU"))
                at.append((SL["BAR0"] + k) | TT.SHA_OWN)
        if n == i:
            out.append(" ")
            at.append(0)
    return out, at


def bar_one(cls, i):
    b = [S.bars(cls)[k] for _n, k in BAR_NAMES]
    out, at = list(BAR_NAMES[i][0]) + [" "], [SL["LAB"]] * 4
    for k in range(4):
        lit = b[i] - 2 * k
        out.append(("own", "UU" if lit <= 0 else "BB" if lit >= 2 else "BU"))
        at.append((SL["BAROFF"] if lit <= 0 else SL["BAR0"] + k) | TT.SHA_OWN)
    return out, at


def owned_n(meta):
    return bin(meta["unlocked"] & ((1 << S.CLASS_N) - 1)).count("1")


def ship_owned(meta, c):
    return bool(meta["unlocked"] >> c & 1)


def pilot_story(p, w):
    if p == 0:
        import rrtext as X
        return X.topic_page("SHIPS", "PILOT", 0, 0)[2]
    return list(S.PILOTS[p]["story"])


BRIEF = {0: ("COMPANY FOLDED. HE", "HAS A SHIP ON LOAN", "AND A RUMOUR."),
         2: ("SHE PRICES A WRECK", "BY ITS SMELL, AND", "STRIPS IT CLEANER."),   # (25.2.2)
         5: ("SHE STOLE IT. NOW", "EVERY SYSTEM ONE", "LANE ON IS KNOWN.")}   # (25.2.1)


def pilot_brief(p):
    """the hub's three lines of 18: VANCE's written, the rest the story's"""
    if p in BRIEF:
        return list(BRIEF[p])
    return wrap(" ".join(pilot_story(p, 18)), 18)[:3]


def wrap(text, w):
    out, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > w:
            out.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    if line:
        out.append(line)
    return out


def start_words(p):
    """a pilot's STARTING DIFFERENCE, out of its op"""
    q = S.PILOTS[p]
    if q["op"] == S.OP_CREDITS:         # (the background's credits: the whole
        return "%d CREDITS" % q["arg"]   # start, not a sum on top of one - 25.2)
    if q["op"] == S.OP_UTIL:
        return "A %s FITTED" % S.UTILITIES[q["arg"]]["name"]
    if q["op"] == S.OP_JTANK:
        return "+%d JUMP TANK" % (S.JTANK_CROWN * q["arg"])
    if q["op"] == S.OP_CHART:           # (25.2.1) ISKRA's map: a lane on charted
        return "THE ORG'S MAP"
    return "NOTHING EXTRA YET"


def can_start(st):
    """START RUN's rule: -> (True, '') or (False, the reason)"""
    m = st["meta"]
    if not ship_owned(m, st["cls"]) and not st["debug"]:
        return False, "BUY THE %s OR PICK AN OWNED SHIP" % S.CLASSES[st["cls"]]["name"]
    if not S.pilot_met(m, st["pil"]):
        return False, "%s HAS NOT SIGNED ON" % S.PILOTS[st["pil"]]["name"]
    if len([p for p in st["picks"] if p]) > S.meta_pslots(m):
        return False, "MORE PERKS THAN PERK SLOTS"
    for q in st["picks"]:                       # (15.10.5) a pick that no
        nf = q and nofit(st, S.PERK_IDS[q - 1])  # longer fits (SPARE HARDPOINT
        if nf:                                  # unpicked, another pilot or ship)
            return False, "NO SLOT FITS IT ON %s" % nf
    return True, ""


def walk_next(st, p):
    """THE WALK (the owner, 2026-12-08: "we can skip them if they don't have
    enough crowns to buy anything on the screen, and if they don't have any
    perk unlocked to pick for their slot"): the page after p on the first
    walk - UPGRADES skipped when nothing on it is affordable, PERKS when no
    perk is owned and none is affordable; both stay the hub's to open."""
    m = st["meta"]
    k = SEQ.index(p) + 1 if p in SEQ else len(SEQ)
    while k < len(SEQ):
        q = SEQ[k]
        if q == P_UPG and not any(S.CATALOGUE[i]["kind"] == S.CK_UPG for i in affordable(m)):
            k += 1
            continue
        if q == P_PERKS and not any(S.cat_owned(m, i) for i in S.PERK_IDS) \
                and not any(S.CATALOGUE[i]["kind"] == S.CK_PERK for i in affordable(m)):
            k += 1
            continue
        return q
    return P_HUB


def ships_pick(st, cur):
    """SHIPS' cursor (the owner: "the cursor on an owned ship can select it;
    or on an unowned ship, they haven't selected one yet"): -> the run's
    class, or None (nothing selected: the hub greys START RUN with the
    reason, the browsed class shown NOT OWNED)"""
    c = S.CATALOGUE[S.cat_page(S.CK_SHIP)[cur]]["arg"]
    return c if ship_owned(st["meta"], c) or st["debug"] else None


def affordable(m):
    return [i for i in range(S.CAT_N) if not S.cat_owned(m, i) and S.cat_open(m, i)
            and S.CATALOGUE[i]["price"] <= m["pts"]]


# =====================================================================
# THE STRIP (row 0 of every page but the hub): the walk's four steps, the
# step shown inverse, and the slot's CROWNS
# =====================================================================
def strip(pg, st):
    c = 0
    for p, n in STRIP:
        a = SL["SEL"] if p == st["page"] else SL["LAB"]
        pg.put(0, c, " %s " % n, a)
        c += len(n) + 2
    t, a = coin_price(st["meta"]["pts"], SL["VAL"])
    pg.put(0, 34, t, a, 6)
    for c in range(COLS):
        pg.own(1, c, "NH", SL["EDGE"])


def msg_row(pg, st):
    if st["msg"]:
        t = st["msg"]
        pg.put(23, (COLS - len(t)) // 2 if len(t) <= COLS else 0, t, SL["VAL"], min(COLS, max(len(t), 1)))


# =====================================================================
# THE HUB (design B, the owner's choice): four panels, START RUN
# =====================================================================
HUB_TGT = ["SHIP", "PILOT", "PERKS", "UPGRADES", "START RUN"]


def page_hub(st):
    m, cls, pil = st["meta"], st["cls"], st["pil"]
    pg = Page("hub")
    pg.head = "NEW RUN"
    lab = lambda k: SL["SEL"] if st["hcur"] == k else SL["LAB"]     # noqa: E731
    # the selected panel's outline in VAL (the owner, 2026-12-08: "change
    # the color of the selected box's outline" - white on CGA and mode 0Dh;
    # lit as every edge is on Hercules, whose mark stays the label)
    hed = lambda k: SL["VAL"] if st["hcur"] == k else SL["EDGE"]    # noqa: E731
    # SHIP: the name, its role, four bars on the left, the ship turning right
    pg.box(2, 0, 10, 19, "SHIP", lab(0), edge=hed(0))
    pg.put(3, 1, S.CLASSES[cls]["name"], SL["NAME"], 9)
    pg.put(4, 1, S.CLASSES[cls]["role"], SL["LAB"], 9)
    for k, i in enumerate((0, 2, 3, 5)):
        t, a = bar_one(cls, i)
        pg.put(5 + k, 1, t, a, 9)
    pg.view("hub", cls)
    if ship_owned(m, cls):
        pg.put(9, 1, "SHIPS OWNED %d OF %d" % (owned_n(m), S.CLASS_N), SL["LAB"], 18)
    else:
        pg.put(9, 1, [("own", "LOCK")] + list(" NOT OWNED"), [SL["VAL"] | TT.SHA_OWN] + [SL["VAL"]] * 10, 18)
    # PILOT: the portrait, the name, the title, the start, a brief
    pg.box(2, 20, 10, 39, "PILOT", lab(1), edge=hed(1))
    pg.pic(3, 21, ("port", pil), 3, 4)
    q = S.PILOTS[pil]
    pg.put(3, 25, q["name"], SL["NAME"], 14)
    pg.put(4, 25, q["title"], SL["LAB"], 14)
    pg.put(5, 25, "STARTS WITH", SL["LAB"], 14)
    pg.put(6, 25, start_words(pil), SL["VAL"], 14)
    for k, ln in enumerate(pilot_brief(pil)):
        pg.put(7 + k, 21, ln, SL["VAL"], 18)
    # PERKS: the run's slots
    pg.box(11, 0, 18, 19, "PERKS", lab(2), edge=hed(2))
    fitting(pg, st, 12, 1, 18)
    # UPGRADES (the CROWNS' panel, renamed: the owner)
    pg.box(11, 20, 18, 39, "UPGRADES", lab(3), edge=hed(3))
    t, a = coin_price(m["pts"], SL["VAL"])
    pg.put(12, 21, t[:1] + list(" %d CROWNS" % m["pts"]), a[:1] + [SL["VAL"]] * 12, 18)
    if m["last"]:
        pg.put(13, 21, "LAST RUN PAID %d" % m["last"], SL["LAB"], 18)
    pg.put(14, 21, "JUMP TANK      %d/%d" % (S.meta_jtank(m), S.JTANK_LEVELS), SL["LAB"], 18)
    pg.put(15, 21, "PERK SLOTS     %d/%d" % (S.meta_pslots(m), S.PERK_SLOTS_MAX), SL["LAB"], 18)
    n = len(affordable(m))
    pg.put(17, 21, ("YOU CAN BUY %d" % n) if n else "NOTHING TO BUY YET",
           SL["NODE"] if n else SL["LAB"], 18)
    # the seed, START RUN, the reason
    pg.put(20, 0, list("SEED ") + list("%04X" % st["seed"]),
           [SL["LAB"]] * 5 + [SL["VAL"]] * 4, 10)
    ok, why = can_start(st)
    a = SL["SEL"] if st["hcur"] == 4 else SL["VAL"]
    if not ok:
        a = (SL["LAB"] | DIM) if st["hcur"] != 4 else (SL["SEL"] | DIM)
    pg.put(20, 13, ("< START RUN >" if st["hcur"] == 4 else "  START RUN  ").center(14), a, 14)
    if st["debug"]:
        pg.put(20, 34, "DEBUG", SL["NODE"], 6)
    if not ok:
        pg.put(21, (COLS - len(why)) // 2, why, SL["VAL"], len(why))
    msg_row(pg, st)
    pg.foot = "|ARROWS| MOVE  |ENTER| OPEN  |ESC| BACK"   # (S STARTS gone: REGULUS-SPEC 19.12.2)
    return pg


def fitting(pg, st, r0, c0, w):
    """the run's PERK SLOTS, two rows each: owned slots with their perk or
    EMPTY, the locked ones with the price of the slot in UPGRADES"""
    m = st["meta"]
    have = S.meta_pslots(m)
    picks = [p for p in st["picks"] if p]
    for s in range(S.PERK_SLOTS_MAX):
        r = r0 + 2 * s
        if s < len(picks):
            e = S.CATALOGUE[S.PERK_IDS[picks[s] - 1]]
            pg.icon(r, c0, e["icon"], SL["CYAN"])
            pg.put(r, c0 + 3, e["name"], SL["VAL"], w - 3)
            pg.put(r + 1, c0 + 3, "SLOT %d" % (s + 1), SL["LAB"], w - 3)
        elif s < have:
            pg.own(r, c0, "BOX", SL["LAB"])
            pg.put(r, c0 + 3, "EMPTY SLOT %d" % (s + 1), SL["LAB"], w - 3)
        else:
            pg.own(r, c0, "LOCK", SL["BAROFF"])
            i = [k for k in S.cat_page(S.CK_UPG) if S.CATALOGUE[k]["op"] == S.OP_PSLOT
                 and S.CATALOGUE[k]["arg"] == s + 1][0]
            pg.put(r, c0 + 3, "SLOT %d LOCKED" % (s + 1), SL["LAB"] | DIM, w - 3)
            t, a = coin_price(S.CATALOGUE[i]["price"], SL["LAB"])
            pg.put(r + 1, c0 + 3, t + list(" UPGRADES"), a + [SL["LAB"]] * 9, w - 3)


# =====================================================================
# THE COMBINED PAGES (store layout B): SHIPS, UPGRADES, PERKS - each both
# "buy it for CROWNS" and "pick it for this run"
# =====================================================================
def nofit(st, i):
    """(the owner, 2026-12-08: "Grey with a reason, and refuse enter";
    REGULUS-SPEC 15.10.5) a perk the run's class cannot take -> the class's
    name, else None: SPARE HARDPOINT on a two-slot hull (two is the most);
    a UTILITY perk with no slot left for it once the pilot's KIT is fitted
    (first) - SPARE HARDPOINT's second slot counted when it is picked -
    and none that takes it (a PANNIER where the hull has no room, 19.4.1).
    rrship.run_start_terms' rule, so a pick never drops silently."""
    e = S.CATALOGUE[i]
    cls = st["cls"]
    if e["kind"] != S.CK_PERK or cls is None:
        return None
    name = S.CATALOGUE[cls]["name"]            # (the ships are entries 0..7, by class)
    if e["op"] == S.OP_RULE and S.PERK_IDS.index(i) == S.PK_SPARE:
        return name if S.CLASSES[cls]["uslots"] >= 2 else None
    if e["op"] != S.OP_UTIL:
        return None
    spare = S.PK_SPARE + 1 in st.get("picks", ())
    utils = [0, 0]
    kit = S.pilot_kit(st.get("pil", 0))[0]
    if kit:
        k = S.util_free(cls, utils, kit, spare)
        if k is not None:
            utils[k] = kit
    return None if S.util_free(cls, utils, e["arg"], spare) is not None else name


def entry_state(st, i):
    """-> (state word, owned, open, dear): the list's right column"""
    m = st["meta"]
    e = S.CATALOGUE[i]
    own = S.cat_owned(m, i) or (e["kind"] == S.CK_SHIP and e["arg"] == 0)
    opn = S.cat_open(m, i)
    dear = not own and e["price"] > m["pts"]
    return own, opn, dear


# THE STORE'S LIST (REGULUS-SPEC 15.10.9): two rows an entry from row 2, the
# description box at row 18 - so eight entries show. PERKS and UPGRADES have
# ten: the list is a window kept round the cursor, its first entry a function
# of the cursor alone (no state, nothing saved): four above it where it can,
# never past the list's end.
LIST_VIS = 8
LIST_MARK_C = 10


def list_top(cur, n):
    """The first entry the store's list shows for cursor CUR of N"""
    return max(0, min(cur - LIST_VIS // 2, n - LIST_VIS))


def page_store(st):
    p = st["page"]
    kind = KIND_OF[p]
    m = st["meta"]
    lst = S.cat_page(kind)
    cur = st["cur"] if st["cur"] is not None else 0
    pg = Page(S.CK_NAMES[kind].lower())
    strip(pg, st)
    picked = [S.PERK_IDS[q - 1] for q in st["picks"] if q]
    top = list_top(cur, len(lst))
    for k in range(min(LIST_VIS, len(lst) - top)):
        i = lst[top + k]
        e = S.CATALOGUE[i]
        r = 2 + 2 * k
        own, opn, dear = entry_state(st, i)
        sel = top + k == cur
        ia = SL["VAL"] if own else (SL["BAROFF"] if not opn or dear else SL["LAB"])
        if kind == S.CK_SHIP:
            pg.ship(r, 0, e["arg"], ia if own else (ia | DIM if not own and dear else ia))
        else:
            pg.icon(r, 0, e["icon"], SL["CYAN"] if own else ia)
        na = SL["SEL"] if sel else (SL["VAL"] if own or (opn and not dear) else SL["LAB"])
        pg.put(r, 3, e["name"], na, 13)
        if own:
            t, a = [("own", "TICK")] + list(" OWN"), [SL["NODE"] | TT.SHA_OWN] + [SL["NODE"]] * 4
        elif not opn:
            t, a = coin_price(e["price"], SL["LAB"] | DIM)
            t[0], a[0] = ("own", "LOCK"), SL["LAB"] | TT.SHA_OWN
        else:
            t, a = coin_price(e["price"], SL["BAROFF"] if dear else SL["VAL"])
        if sel:
            a = [SL["SEL"] | (x & TT.SHA_OWN) for x in a]
        pg.put(r, 16, t, a, 5)
        # the second line
        if kind == S.CK_SHIP:
            sub = S.CLASSES[e["arg"]]["role"]
            if e["arg"] == st["cls"] and own:
                pg.put(r + 1, 4, list(sub.ljust(9)) + [("own", "TICK")] + list(" PICKED"),
                       [SL["LAB"]] * 9 + [SL["NODE"] | TT.SHA_OWN] + [SL["NODE"]] * 7, 17)
            else:
                pg.put(r + 1, 4, sub, SL["LAB"], 17)
        elif kind == S.CK_PERK:
            if i in picked:
                pg.put(r + 1, 4, [("own", "TICK")] + list(" FITTED, SLOT %d" % (picked.index(i) + 1)),
                       [SL["NODE"] | TT.SHA_OWN] + [SL["NODE"]] * 16, 17)
            elif own:
                pg.put(r + 1, 4, "OWNED, NOT FITTED", SL["LAB"], 17)
        else:
            if not opn:
                pn = S.CATALOGUE[e["pre_i"]]["name"]
                pg.put(r + 1, 4, [("own", "LOCK")] + list(" " + pn),
                       [SL["LAB"] | TT.SHA_OWN] + [SL["LAB"] | DIM] * (1 + len(pn)), 17)
    # the right panel
    i = lst[cur]
    e = S.CATALOGUE[i]
    own, opn, dear = entry_state(st, i)
    pg.box(2, 21, 17, 39)
    if kind == S.CK_SHIP:
        pg.view("ships", e["arg"])
        pg.put(11, 22, list(e["name"].ljust(8)) + list(" " + S.CLASSES[e["arg"]]["role"]),
               [SL["NAME"]] * 8 + [SL["LAB"]] * 9, 17)
        for k, (a_, b_) in enumerate(((0, 1), (2, 3), (4, 5))):
            t, a = bars_pair(e["arg"], a_, b_)
            pg.put(12 + k, 22, t, a, 17)
        detail_state(pg, st, i, 15, 22, 17)
    elif kind == S.CK_PERK:
        have = S.meta_pslots(m)
        pg.put(3, 22, "FITTING  %d OF %d" % (len(picked), have), SL["LAB"], 17)
        fitting(pg, st, 4, 22, 17)
        pg.own(10, 22, "NH", SL["EDGE"])
        for c in range(23, 39):
            pg.own(10, c, "NH", SL["EDGE"])
        pg.icon(11, 22, e["icon"], SL["CYAN"] if own else SL["LAB"])
        pg.put(11, 25, e["name"], SL["NAME"], 14)
        pg.put(12, 25, "PERK", SL["LAB"], 14)
        detail_state(pg, st, i, 14, 22, 17)
    else:
        pg.icon(3, 22, e["icon"], SL["CYAN"] if own else SL["LAB"])
        pg.put(3, 25, e["name"], SL["NAME"], 14)
        pg.put(4, 25, "UPGRADE", SL["LAB"], 14)
        detail_state(pg, st, i, 6, 22, 17)
        pg.put(10, 22, "THIS SLOT HAS", SL["LAB"], 17)
        pg.put(11, 22, "JUMP TANK  %d OF %d" % (S.meta_jtank(m), S.JTANK_LEVELS), SL["VAL"], 17)
        pg.put(12, 22, "PERK SLOTS %d OF %d" % (S.meta_pslots(m), S.PERK_SLOTS_MAX), SL["VAL"], 17)
        pg.put(13, 22, "PURSE      %s" % ("YES" if S.meta_upf(m) & S.UPF_PURSE else "NO"), SL["VAL"], 17)
    # the description box
    pg.box(18, 0, 22, 39)
    if kind == S.CK_SHIP:
        import rrtext as X
        lines = X.topic_page("SHIPS", "CLASS", e["arg"], 0)[2]
    else:
        lines = [ln for ln in e["desc"] if ln]
    for k, ln in enumerate(lines[:3]):
        pg.put(19 + k, 2, ln, SL["VAL"], 36)
    # the scroll marks (15.10.9): rows above on the strip's edge, rows below
    # on the description box's
    if top:
        pg.put(1, LIST_MARK_C, "^", SL["VAL"], 1)
    if top + LIST_VIS < len(lst):
        pg.put(18, LIST_MARK_C, "V", SL["VAL"], 1)
    msg_row(pg, st)
    on = "|TAB| HUB" if p == P_PERKS or not st["seq"] else "|TAB| ON"
    if st["ask"]:
        pg.foot = "|ENTER| BUY %s FOR %d  |ESC| NO" % (e["name"], e["price"])
    elif kind == S.CK_SHIP:
        pg.foot = "|^V| SHIP  |ENTER| %s  %s  |ESC| BACK" % ("TAKE" if own else "BUY", on)
    elif kind == S.CK_PERK:
        pg.foot = "|^V| PERK  |ENTER| %s  %s  |ESC| BACK" % ("FIT" if own else "BUY", on)
    else:
        pg.foot = "|^V| ITEM  |ENTER| BUY  %s  |ESC| BACK" % on
    return pg


def detail_state(pg, st, i, r, c, w):
    m = st["meta"]
    e = S.CATALOGUE[i]
    own, opn, dear = entry_state(st, i)
    if own:
        if e["kind"] == S.CK_SHIP:
            t = "THIS RUN'S SHIP" if e["arg"] == st["cls"] else "ENTER TAKES IT"
        elif e["kind"] == S.CK_PERK:
            picked = [S.PERK_IDS[q - 1] for q in st["picks"] if q]
            nf = nofit(st, i)
            if nf and i not in picked:
                pg.put(r, c, "NO SLOT FITS IT", SL["LAB"] | DIM, w)
                pg.put(r + 1, c, "ON %s" % nf, SL["LAB"] | DIM, w)
                return
            t = "FITTED THIS RUN" if i in picked else "ENTER FITS IT"
        else:
            t = "OWNED"
        pg.put(r, c, [("own", "TICK")] + list(" " + t), [SL["NODE"] | TT.SHA_OWN] + [SL["NODE"]] * (1 + len(t)), w)
        return
    if not opn:
        pg.put(r, c, [("own", "LOCK")] + list(" FIRST BUY"), [SL["LAB"] | TT.SHA_OWN] + [SL["LAB"]] * 10, w)
        pg.put(r + 1, c, S.CATALOGUE[e["pre_i"]]["name"], SL["VAL"], w)
        return
    t, a = coin_price(e["price"], SL["BAROFF"] if dear else SL["VAL"])
    pg.put(r, c, t + list(" CROWNS"), a + [SL["LAB"]] * 7, w)
    if dear:
        pg.put(r + 1, c, "NEED %d MORE" % (e["price"] - m["pts"]), SL["VAL"], w)
    else:
        pg.put(r + 1, c, "LEAVES %d" % (m["pts"] - e["price"]), SL["LAB"], w)


# =====================================================================
# THE PILOT page (design A): the roster's cards, the chosen one below
# =====================================================================
def page_pilot(st):
    m = st["meta"]
    cur = st["cur"] if st["cur"] is not None else st["pil"]
    pg = Page("pilot")
    strip(pg, st)
    for k in range(S.PILOT_N):
        c0 = 2 + 6 * k
        met = S.pilot_met(m, k)
        edge = SL["CYAN"] if k == cur else SL["EDGE"]
        pg.box(2, c0, 7, c0 + 5, edge=edge)
        pg.pic(3, c0 + 1, ("port", k, met), 3, 4)
        if k == st["pil"] and met:
            pg.own(3, c0 + 4, "TICK", SL["NODE"])
        elif not met:
            pg.own(3, c0 + 4, "LOCK", SL["LAB"])
        nm = S.PILOTS[k]["name"]
        if len(nm) > 5:         # (a card is 6 cells: a name of 6 meets the next)
            raise Overrun("pilot: the name %r is over 5 cells" % nm)
        na = SL["SEL"] if k == cur else (SL["NAME"] if met else SL["LAB"] | DIM)
        pg.put(8, c0, nm.center(6), na, 6)
    q = S.PILOTS[cur]
    met = S.pilot_met(m, cur)
    pg.box(10, 0, 19, 39)
    pg.pic(11, 2, ("port", cur, met), 3, 4)
    pg.put(11, 6, q["name"], SL["NAME"], 32)
    pg.put(12, 6, q["title"], SL["LAB"], 32)
    pg.put(13, 6, list("STARTS WITH ") + list(start_words(cur)), [SL["LAB"]] * 12 + [SL["VAL"]] * 20, 32)
    if met and cur == st["pil"]:
        pg.put(14, 6, [("own", "TICK")] + list(" THIS RUN'S PILOT"), [SL["NODE"] | TT.SHA_OWN] + [SL["NODE"]] * 17, 32)
    elif met:
        pg.put(14, 6, "ENTER TAKES THIS PILOT", SL["NODE"], 32)
    else:
        pg.put(14, 6, [("own", "LOCK")] + list(" MEET THEM IN A RUN"),
               [SL["LAB"] | TT.SHA_OWN] + [SL["LAB"]] * 19, 32)
    for k, ln in enumerate(pilot_story(cur, 36)[:3]):
        pg.put(16 + k, 2, ln, SL["VAL"], 36)
    msg_row(pg, st)
    on = "|TAB| ON" if st["seq"] else "|TAB| HUB"
    pg.foot = "|< >| PILOT  |ENTER| TAKE  %s  |ESC| BACK" % on
    return pg


def page(st):
    p = st["page"]
    if p == P_HUB:
        return page_hub(st)
    if p == P_PILOT:
        return page_pilot(st)
    return page_store(st)


# =====================================================================
# THE KEYS (the owner's, 2026-12-08: "Tab can switch, enter to act is
# good"): press(st, key) -> the state after it - the guest's sh_nkey is held
# to this. Keys: up down left right tab enter esc s, '0'..'F' (debug: the
# seed on the hub). -> (state, leave): leave None, 'title' or 'run'
# =====================================================================
HUB_MOVE = {"up": (0, 1, 0, 1, 2), "down": (2, 3, 4, 4, 4),
            "left": (0, 0, 2, 2, 2), "right": (1, 1, 3, 3, 3)}   # (the owner: Left and
# Right leave START RUN too, to the lower panel on that side)
PAGE_N = {P_SHIPS: S.CLASS_N, P_PILOT: S.PILOT_N}


def msg_need(m, i):
    return "NEED %d MORE CROWNS" % (S.CATALOGUE[i]["price"] - m["pts"])


def page_entries(p):
    return S.cat_page(KIND_OF[p]) if p in KIND_OF else []


def open_page(st, p):
    """a page opens: its cursor where the page says (SHIPS the run's class,
    PILOT the run's pilot, a list its first entry, the hub START RUN)"""
    st["page"] = p
    st["ask"] = False
    if p == P_SHIPS:
        st["cur"] = st["cls"]
    elif p == P_PILOT:
        st["cur"] = st["pil"]
    elif p == P_HUB:
        st["seq"] = False
        st["hcur"] = 4
    else:
        st["cur"] = 0
    return st


def on_page(st, p):
    """Tab (and Enter's take): the walk's next page, or the hub once it is reached"""
    return open_page(st, walk_next(st, p) if st["seq"] else P_HUB)


CHEAT = "XYZZY"         # REGULUS-SPEC 15.10.1: the hub's TEST CHEAT (the owner,
CHEAT_GIFT = 5000       # 2026-12-13) - typed in order, any case: +5000 CROWNS


def cheat_step(i, key):
    """the cheat's letters matched after KEY: any other key starts again, its
    first letter as the word's first (nr_khub)"""
    c = key.upper() if len(key) == 1 else ""
    if c and c == CHEAT[i]:
        return i + 1
    return 1 if c and c == CHEAT[0] else 0


def press(st, key):
    st = dict(st, picks=list(st["picks"]), meta=dict(st["meta"]))
    st["msg"] = None
    p, m = st["page"], st["meta"]
    if p == P_HUB:
        i = cheat_step(st.get("cht", 0), key)
        st["cht"] = 0 if i == len(CHEAT) else i
        if i == len(CHEAT):         # (written now: RRRQ_META, DL 1)
            m["pts"] = min(0xFFFF, m["pts"] + CHEAT_GIFT)
            st["msg"] = "+%d CROWNS" % CHEAT_GIFT
            return st, None
        if key == "esc":
            return st, "title"
        if key in HUB_MOVE:
            st["hcur"] = HUB_MOVE[key][st["hcur"]]
        elif key == "enter" and st["hcur"] < 4:
            open_page(st, (P_SHIPS, P_PILOT, P_PERKS, P_UPG)[st["hcur"]])
        elif key == "enter" and st["hcur"] == 4:      # (S too until 19.12.2)
            if can_start(st)[0]:
                return st, "run"
        elif st["debug"] and len(key) == 1 and key in "0123456789ABCDEF":
            st["seed"] = (st["seed"] << 4 | int(key, 16)) & 0xFFFF
        return st, None
    if st["ask"]:                       # the buy question (REGULUS-SPEC 19.12.2):
        if key in ("enter", "y"):       # Y or Enter buys, any other key not
            i = page_entries(p)[st["cur"]]
            st["meta"], _w = S.cat_buy(m, i)
            st["msg"] = "%s BOUGHT. %d CROWNS LEFT" % (S.CATALOGUE[i]["name"], st["meta"]["pts"])
        st["ask"] = False
        return st, None
    if key == "esc":
        if not st["seq"]:
            return open_page(st, P_HUB), None
        if p == SEQ[0]:
            return st, "title"
        return open_page(st, SEQ[SEQ.index(p) - 1]), None
    if key == "tab":
        return on_page(st, p), None
    n = PAGE_N.get(p) or len(page_entries(p))
    step = {P_PILOT: {"left": -1, "right": 1}}.get(p, {"up": -1, "down": 1})
    if key in step:
        st["cur"] = max(0, min(n - 1, st["cur"] + step[key]))
        if p == P_SHIPS:
            st["cls"] = S.CATALOGUE[page_entries(p)[st["cur"]]]["arg"]
        return st, None
    if key != "enter":
        return st, None
    if p == P_PILOT:
        if S.pilot_met(m, st["cur"]):
            st["pil"] = st["cur"]
            return on_page(st, p), None
        return st, None
    i = page_entries(p)[st["cur"]]
    own, opn, dear = entry_state(st, i)
    if p == P_SHIPS and (own or st["debug"]):
        return on_page(st, p), None
    if p == P_PERKS and own:
        k = S.PERK_IDS.index(i) + 1
        nf = nofit(st, i)
        if nf and k not in st["picks"]:
            st["msg"] = "NO SLOT FITS IT ON %s" % nf
            return st, None
        if k in st["picks"]:
            st["picks"].remove(k)
        elif len(st["picks"]) < S.meta_pslots(m):
            st["picks"].append(k)
        else:
            st["msg"] = "NO FREE PERK SLOT"
        return st, None
    if own:
        st["msg"] = "ALREADY OWNED"
    elif not opn:
        st["msg"] = "FIRST BUY %s" % S.CATALOGUE[S.CATALOGUE[i]["pre_i"]]["name"]
    elif dear:
        st["msg"] = msg_need(m, i)
    else:
        st["ask"] = True
    return st, None


def first(meta, cls=0, pil=0, seed=0x2A17, debug=False):
    """NEW RUN chosen on the title: SHIPS, the slot's last class and pilot"""
    st = state(meta, cls=cls, pil=pil, seed=seed, debug=debug)
    return open_page(st, P_SHIPS)


# =====================================================================
# THE PICTURE
# =====================================================================
LAY = {"lo": dict(W=320, H=200, cw=8, ch=8, x0=0, y0=0, view=(32, 8, 256, 128), sx=1),
       "herc": dict(W=720, H=348, cw=16, ch=13, x0=40, y0=8, view=(136, 16, 448, 208), sx=2)}
_FONT = None


def font():
    global _FONT
    if _FONT is None:
        roms = sorted(glob.glob(os.path.join(HERE, "..", "build", "martypc", "src", "install", "media", "roms",
                                             "GLaBIOS", "GLABIOS_0.4.0_8XC.ROM"))
                      + glob.glob("/home/user/os8088/build/martypc/src/install/media/roms/GLaBIOS/"
                                  "GLABIOS_0.4.0_8XC.ROM"))
        b = open(roms[0], "rb").read()
        _FONT = {c: list(b[0x1A6E + 8 * c: 0x1A6E + 8 * c + 8]) for c in range(128)}
    return _FONT


_OWN = None


def own_glyph(name):
    global _OWN
    if _OWN is None:
        _OWN = dict(TT.OWN)
        _OWN.update(dict(ART.nr_own()))
    return _OWN[name]


def lay(ad):
    return LAY["herc" if ad == "herc" else "lo"]


def rgb_of(ad, v):
    if ad == "cga":
        return T.CGA_RGB[v]
    if ad == "herc":
        return (240, 236, 220) if v else (0, 0, 0)
    return tuple(x * 255 // 63 for x in T.DAC[v])


def sub_rect(ad, key):
    """the R3D SUB-WINDOW for a page's view cells: (x, y, w, h) on the
    screen, and the packet's (xb, y, wb, h) - inside the skip cells"""
    L = lay(ad)
    c0, r0, c1, r1 = SUB[key]
    px0, px1 = L["x0"] + L["cw"] * c0, L["x0"] + L["cw"] * c1
    py0, py1 = L["y0"] + L["ch"] * r0, L["y0"] + L["ch"] * r1
    vx, vy, vw, vh = L["view"]
    ppb = 4 if ad == "cga" else 8
    xb0 = -(-(px0 - vx) // ppb)
    xb0 += xb0 & 1
    xb1 = (px1 - vx) // ppb
    xb1 -= (xb1 - xb0) & 1
    y0 = -(-(py0 - vy) // 4) * 4
    y1 = py1 - vy
    assert px0 >= vx and px1 <= vx + vw and py0 >= vy and py1 <= vy + vh, (ad, key, "outside the view")
    return (vx + xb0 * ppb, vy + y0, (xb1 - xb0) * ppb, y1 - y0), (xb0, y0, xb1 - xb0, y1 - y0)


def ship_pixels(ad, key, cls, tick=40):
    """R3D's frame of the class in the sub-window (rrrender, the hub's and the
    ships page's own distance: the whole turn's box fits)"""
    g = T.ADAPTERS[TT.GEO[ad]]
    (x, y, w, h), sub = sub_rect(ad, key)
    gs = R.sub_geom(g, sub)
    assert gs is not None, (ad, key, sub)
    dist = SHIP_DIST[key]
    sc = {"objects": [{"model": S.CLASSES[cls]["model"], "level": 0, "centre": (0, 0, dist),
                       "basis": TT.basis((tick >> 1) & 255), "range": dist}], "light": TT.LIGHT}
    fr = R.render(sc, gs)
    return x, y, [[fr.pixel(i, j) for i in range(gs["w"])] for j in range(gs["h"])]


SHIP_DIST = {"hub": 560, "ships": 420}


def port_pixels(ad, p, met):
    """a pilot's portrait in its 3 x 4 cells: a MET pilot's own face
    (rrface's art, rrship.PILOTS' `art` - REGULUS-SPEC 25.3), a pilot not met
    the shared silhouette, dimmed by the checker"""
    import rrface as F
    L = lay(ad)
    w, h = 3 * L["cw"], 4 * L["ch"]
    out = [[0] * w for _ in range(h)]
    q = S.PILOTS[p]
    ps = [f for f in F.pilots() if met and q.get("art") and f.name == q["art"]]
    if ps:
        img = F.frame_pixels(ps[0], {"vga": "p16", "cga": "cga", "herc": "herc"}[ad], "neutral")
        oy = (h - len(img)) // 2
        ox = (w - len(img[0])) // 2
        for y, row in enumerate(img):
            for x, v in enumerate(row):
                if 0 <= y + oy < h and 0 <= x + ox < w:
                    out[y + oy][x + ox] = v
    else:
        bm = ART.silhouette_bitmap()
        ink = {"cga": 2, "vga": TT.ROLE["grey1"], "herc": 1}[ad]
        for y in range(h):
            for x in range(w):
                sy, sx_ = y * 32 // h, x * 24 // w
                if bm[sy][sx_]:
                    out[y][x] = ink
    if not met:
        for y in range(h):
            for x in range(w):
                if (x + y) & 1:
                    out[y][x] = 0
    return out


LAY_H = {"lo": 200, "herc": 348}


def render(ad, pg, tick=40):
    """the page's pixels, an RGB image (PIL)"""
    from PIL import Image
    L = lay(ad)
    img = render_px(ad, pg, tick)
    im = Image.new("RGB", (L["W"], L["H"]))
    im.putdata([rgb_of(ad, v) for row in img for v in row])
    return im


def view_rect(ad, pg):
    """the ship's sub-window on the screen (x, y, w, h), or None"""
    if not pg.sub:
        return None
    return sub_rect(ad, "hub" if pg.name == "hub" else "ships")[0]


def render_px(ad, pg, tick=40, ship=True, fnt=None):
    """the page's pixels: rows of card values (CGA 0..3, Hercules 0/1, mode
    0Dh the Regulus-16 index) - what SHL and R3D put on the card"""
    L = lay(ad)
    W, H = L["W"], L["H"]
    cm = TT._cmap(ad)
    img = [[0] * W for _ in range(H)]
    F = font()
    if fnt is not None:         # (the guest's own 64 glyphs, ' '..'_': TABLES')
        F = dict(F)
        F.update({32 + k: g for k, g in enumerate(fnt)})

    def glyph_rows(ch):
        if isinstance(ch, tuple):
            return own_glyph(ch[1])
        o = ord(ch.upper())
        return F[o] if 32 <= o < 128 else F[ord("?")]

    def cell(x0, y0, rows8, ink, pap, grey, sx, h, ramp=None):
        """a glyph cell as SHL's sh_run draws it (rrtitle.render_page's
        rule): a TALL row (h not a multiple of 8) its glyph's last row
        repeated, a greyed row the 55h / AAh checkerboard BY GLYPH ROW, the
        title's ramp by glyph row (a Hercules greys rows 5-7)"""
        for yy in range(h):
            gr = min(yy, 7) if h % 8 else yy * 8 // h
            bits = rows8[gr]
            ik = ink if ramp is None else ramp[gr]
            gy = grey or (ramp is not None and ad == "herc" and TT.RAMP_HERC[gr])
            row = []
            for b in range(8):
                row += [bits >> (7 - b) & 1] * sx
            if gy:
                pat = 0x55 if gr % 2 == 0 else 0xAA
                row = [v & (pat >> (7 - (k % 8)) & 1) for k, v in enumerate(row)]
            for k, v in enumerate(row):
                img[y0 + yy][x0 + k] = (ik if v else pap) if ad != "herc" else (1 if (ik if v else pap) else 0)

    # the cells
    for (r, c), (ch, at) in pg.cells.items():
        x0, y0 = L["x0"] + L["cw"] * c, L["y0"] + L["ch"] * r
        if isinstance(ch, tuple) and ch[0] in ("skip", "pic"):
            continue
        ink, pap = cm[at & 15]
        cell(x0, y0, glyph_rows(ch), ink, pap, bool(at & DIM), L["sx"], L["ch"])
    # the pictures
    for (r, c), (key, cw, chh) in pg.pics.items():
        x0, y0 = L["x0"] + L["cw"] * c, L["y0"] + L["ch"] * r
        px = port_pixels(ad, key[1], key[2] if len(key) > 2 else True)
        for y, row in enumerate(px):
            for x, v in enumerate(row):
                img[y0 + y][x0 + x] = v
    # the ship in its sub-window
    if pg.sub and ship:
        x0, y0, rows = ship_pixels(ad, "hub" if pg.name == "hub" else "ships", pg.subcls, tick)
        for y, row in enumerate(rows):
            for x, v in enumerate(row):
                img[y0 + y][x0 + x] = v
    # the heading (the title's: crowns, the ramp, 2 x 2 / 4 x 3)
    if pg.head:
        tsx, tsy = (4, 3) if ad == "herc" else (2, 2)
        ramp = {"cga": TT.RAMP_CGA, "herc": [1] * 8, "vga": [TT.ROLE[v] for v in TT.RAMP_P16]}[ad]
        t = pg.head
        n = len(t) + 4
        x = (W - n * 8 * tsx) // 2
        y = 8 if ad == "herc" else 0
        cr = TT.crown_pixels(ad)
        for k in range(n):
            gx = x + k * 8 * tsx
            if k in (0, n - 1):
                for yy, row in enumerate(cr):
                    for xx, v in enumerate(row):
                        img[y + yy][gx + xx] = v
            elif k in (1, n - 2):
                continue
            else:
                cell(gx, y, F[ord(t[k - 2])], 0, 0, False, tsx, 8 * tsy, ramp=ramp)
    # the foot bar (the title's: its band the paper of FWORD)
    # - NEW RUN's own (L_NFY, L_NFS, REGULUS-SPEC 15.8.6): 192..199 unpadded
    # on CGA (the grid takes 0..191), PADDED on Hercules - 320..328, the
    # band's paper over all nine, the glyphs from 321
    fl = TT.ad_lay(ad)
    fy, fd = fl["nfy"], fl["nfd"]
    fh = (fd & 0x3F) if fd & 0x80 else 8 * fd
    pap = cm[SL["FWORD"]][1]
    for y in range(fy, fy + fh):
        for x in range(W):
            img[y][x] = pap if ad != "herc" else (1 if pap else 0)
    gy = fy + 1 if fd & TT.SH_PAD else fy
    cells = TT.foot_line(ad, pg.foot)
    fx = (fl["cells"] - fl["foot"]) // 2 * 8
    for k, (ch, at) in enumerate(cells):
        ink, pp = cm[at & 15]
        if gy != fy:                        # (the pad: each cell's paper)
            for xx in range(8):
                img[fy][fx + 8 * k + xx] = pp if ad != "herc" else (1 if pp else 0)
        cell(fx + 8 * k, gy, F[ord(ch)], ink, pp, False, 1, 8)
    return img


# =====================================================================
# THE CHECK: every page, every state - text inside its boxes
# =====================================================================
def all_states():
    """every page in states that reach every entry, cursor and slot count"""
    out = []
    for meta in sample_metas():
        for p in (P_SHIPS, P_UPG, P_PERKS):
            n = len(S.cat_page(KIND_OF[p]))
            for cur in range(n):
                for ask in (False, True):
                    for picks in ((), (1,), (1, 2, 3), (5, 6)):
                        out.append(state(meta, cls=S.CLASS_N - 1, page=p, cur=cur, ask=ask, picks=picks))
        for cur in range(S.PILOT_N):
            out.append(state(meta, page=P_PILOT, cur=cur))
        for cls in range(S.CLASS_N):
            for h in range(5):
                out.append(state(meta, cls=cls, page=P_HUB, hcur=h, picks=(1, 2, 3)))
    return out


def sample_metas():
    a = S.meta_new()
    b = dict(S.meta_new(), pts=9999, last=999, unlocked=0xFF, perks_owned=0x3F, perk_slots=3,
             store=bytes([4, 1]) + bytes(14))
    c = dict(S.meta_new(), pts=420, last=120, unlocked=0x03, perks_owned=0x05, perk_slots=1)
    return [a, b, c]


def check():
    n = 0
    for st in all_states():
        pg = page(st)
        vis = len(pg.foot.replace("|", ""))
        if vis > COLS:
            raise Overrun("%s: the foot bar %r is %d cells (%d)" % (pg.name, pg.foot, vis, COLS))
        n += 1
    for ad in ("cga", "vga", "herc"):
        for key in SUB:
            (x, y, w, h), sub = sub_rect(ad, key)
            # the whole turn of every model inside the window
            g = R.sub_geom(T.ADAPTERS[TT.GEO[ad]], sub)
            for m in sorted({c["model"] for c in S.CLASSES}):
                for ang in range(0, 256, 8):
                    sc = {"objects": [{"model": m, "level": 0, "centre": (0, 0, SHIP_DIST[key]),
                                       "basis": TT.basis(ang), "range": SHIP_DIST[key]}], "light": TT.LIGHT}
                    b = R.render(sc, g).slots[1]
                    assert b is not None, (ad, key, m, ang, "the ship is not in its window")
    first = state(S.meta_new())
    assert walk_next(first, P_PILOT) == P_HUB, "a first run skips UPGRADES and PERKS"
    rich = state(dict(S.meta_new(), pts=150))
    assert walk_next(rich, P_PILOT) == P_UPG and walk_next(rich, P_UPG) == P_PERKS
    print("rrnewrun: %d page states - every text inside its box; the ship views hold" % n)
    return True


# =====================================================================
# THE GUEST'S DATA (build/rrgen/rrnewrun.inc, SHL's RRNEWRUN_DATA): the
# words the pages show that are not SHL's own literals, the icons by entry,
# the ship views' sub-windows by card. A ship's three lines are the SHIPS
# topic's (sh_nrprep), not copied here.
# =====================================================================
def emit(outdir):
    L = ["; rrnewrun.inc - GENERATED by tools/rrnewrun.py --emit (REGULUS-SPEC 15.10). DO NOT EDIT.",
         "NR_COLS equ %d" % COLS, "NR_ROWS equ %d" % ROWS,
         "NR_DHUB equ %d" % SHIP_DIST["hub"], "NR_DSHIPS equ %d" % SHIP_DIST["ships"],
         "%macro RRNEWRUN_DATA 0"]
    strs = []
    zof = {}                        # string index -> its packed text (ZTEXTS)

    def sref(t):
        strs.append(t)
        return "nr_s%d" % (len(strs) - 1)

    def block(lines, z=None):
        lab = "nr_s%d" % len(strs)
        for ln in lines + [""]:
            if z:
                zof[len(strs)] = z
            strs.append(ln)
        return lab
    L.append("nr_cname: dw " + ", ".join(sref(e["name"]) for e in S.CATALOGUE))
    L.append("nr_cdesc: dw " + ", ".join(block([x for x in e["desc"] if x][:3], "A") if e["kind"] != S.CK_SHIP
                                        else "0" for e in S.CATALOGUE))
    import rrtitle as TTL
    own = {n: i for i, (n, _g) in enumerate(TTL.OWN + TTL.nr_own())}
    L.append("nr_cicon: db " + ", ".join(
        "%d" % (own["S%d_0" % e["arg"]] if e["kind"] == S.CK_SHIP else own["I_%s0" % e["icon"].upper()])
        for e in S.CATALOGUE))
    L.append("nr_role: dw " + ", ".join(sref(c["role"]) for c in S.CLASSES))
    L.append("nr_pname: dw " + ", ".join(sref(q["name"]) for q in S.PILOTS))
    L.append("nr_ptitle: dw " + ", ".join(sref(q["title"]) for q in S.PILOTS))
    L.append("nr_pstart: dw " + ", ".join(sref(start_words(k)) for k in range(S.PILOT_N)))
    L.append("nr_pstory: dw " + ", ".join(block(pilot_story(k, 36)[:3], "B") for k in range(S.PILOT_N)))
    L.append("nr_pbrief: dw " + ", ".join(block(pilot_brief(k), "B") for k in range(S.PILOT_N)))
    L.append("nr_jcap: db " + ", ".join("%d" % v for v in S.JTANK))   # (rrship.jtank_of's level 0: sh_nset's capacity)
    L.append("nr_pn6: db " + ", ".join("'%s'" % q["name"].center(6) for q in S.PILOTS))
    psl = {e["arg"]: i for i, e in enumerate(S.CATALOGUE) if e["op"] == S.OP_PSLOT}
    L[1:1] = ["NR_PSL2 equ %d" % psl[2], "NR_PSL3 equ %d" % psl[3]]
    assert all(len(q["name"].center(6)) == 6 for q in S.PILOTS)
    # the sub-windows (RRSNX_SUBX..H): CGA, mode 0Dh, Hercules; hub, ships
    sub = []
    for ad in ("cga", "vga", "herc"):
        for key in ("hub", "ships"):
            sub += list(sub_rect(ad, key)[1])
    L.append("nr_sub: db " + ", ".join("%d" % v for v in sub))
    # THE PACKED TEXTS (REGULUS-SPEC 15.10.8): the descriptions (A) and the
    # pilots' story and brief (B) kept as LZB streams (rrpack.py's, read by
    # RRSV_UNLZB) and unpacked by nr_txt into sh_ntxt, NEW RUN's block's
    # tail - so their labels are equs into it, the tables' words unchanged
    import rrpack
    zraw = {z: b"" for z in ZTEXTS}
    for k, t in enumerate(strs):
        assert all(32 <= ord(c) < 96 for c in t), t
        if k in zof:
            L.append("nr_s%d equ sh_ntxt + %d" % (k, len(zraw[zof[k]])))
            zraw[zof[k]] += t.encode("ascii") + b"\0"
        else:
            L.append("nr_s%d: db %s0" % (k, ("'%s', " % t.replace("'", "', 39, '")) if t else ""))
    os.makedirs(outdir, exist_ok=True)
    for z in ZTEXTS:
        zs = rrpack.pack(zraw[z])
        L.append("nr_z%s: incbin \"rrnrz%s.lzb\"" % (z.lower(), z.lower()))
        L.append("%%if $ - nr_z%s != NRZ%s_PACKED" % (z.lower(), z))
        L.append(' %%error "nr_z%s: rrnewrun.inc is not its stream"' % z.lower())
        L.append("%endif")
        L[1:1] = ["NRZ%s_RAW equ %d" % (z, len(zraw[z])), "NRZ%s_PACKED equ %d" % (z, len(zs))]
        zp = os.path.join(outdir, "rrnrz%s.lzb" % z.lower())
        if not os.path.exists(zp) or open(zp, "rb").read() != zs:
            open(zp, "wb").write(zs)    # (before the .inc: the Makefile's target)
    L[1:1] = ["NRZ_RAW equ %d" % max(len(v) for v in zraw.values())]
    L.append("%endmacro")
    path = os.path.join(outdir, "rrnewrun.inc")
    data = "\n".join(L) + "\n"
    if not os.path.exists(path) or open(path).read() != data:
        open(path, "w").write(data)
    print("rrnewrun: %s" % path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--emit")
    a = ap.parse_args()
    ok = check() if a.check else True
    if a.emit:
        emit(a.emit)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
