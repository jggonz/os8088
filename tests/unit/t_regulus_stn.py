#!/usr/bin/env python3
"""t_regulus_stn - Regulus Run's STN (apps/regulus/rrstn.asm, slot M4;
REGULUS-SPEC 19.14, Wave H4) as ASSEMBLED says what tools/rrship.py says, on
an 8086 emulated by unicorn: the INVENTORY and the STATION screen's every
text row, cell and detail line, and what their keys do to the RUN block.

Host only, no MartyPC. The module is laid at a paragraph with a STATE of its
own holding H4's staging of the RUN block v3 (rrabi.inc RRST_RUN3: the ship
record, the credits, the hold) and the head's seed, jumps and kills; the
geometry record is a 320 x 200 CGA's (the 'lo' form) or a lone Hercules's
('herc'). The drawing is a `ret` (st_blit, st_hrow, st_rcopy): every text
row reaches STN's ROW CACHES before it is put (st_tput writes the cache and
then the run), so the row reads the caches - the card's text, by
construction - and the cells' own text through st_cell's canvas words is
held by the MartyPC row (tests/regulushold.py).

For every class the generated tables hold (rrship.CLASSES - six today,
eight once LANTERN and MAGPIE land: nothing here counts them), both forms,
and several holds each (empty; a background's cargo; a random mix with
stacks, a breach, mission cargo; a full one) and hulls, routings, parts and
credits:

  * st_open: the panel equals rrship.inv_panel (text, the label/value split
    by attribute, the PWR letter inverted, SPD/TRN in warning ink under
    100%), the title inv_title, the detail line inv_detail for the first
    cell (inv_first);
  * every arrow from every cell of the mask: the cursor is inv_step's and
    the detail line inv_detail's;
  * E, Y (and the second Y for mission cargo and the pilot's own effects)
    on every stack: the hold, the loot records and RRSL_POD are
    rrship.eject_request's; the panel's CGO/SPD/TRN follow; and THE LOAD
    for the simulation (Wave H2's door): RRST_DSTAT is rrship.derive(class,
    stock, cargo) and RRSL_PSTAT 1;
  * the STATION form: the menu (stn_panel: the four greyed entries grey,
    the selection inverted), each entry's detail line (stn_detail) and NEW
    (stn_new); REPAIR's credits, hull, sections and breach count are
    rrship.repair's; SELL of every cell is rrship.sell's;
  * the SHIP and PARTS tabs' rows equal ship_page and parts_page;
  * RED ARMS: STN's load shift doctored (LOAD_SH 2 -> 1) makes SPD differ
    from inv_panel; REPAIR's 40 a section doctored makes repair differ; the
    cursor's tie to the left doctored (jae -> ja in st_step) makes an
    inv_step differ somewhere - the row can fail.

    python3 tests/unit/t_regulus_stn.py
"""
import os
import random
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import os88build                                            # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as RS                                         # noqa: E402
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR, UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_CS, UC_X86_REG_DS,  # noqa: E402
                               UC_X86_REG_ES, UC_X86_REG_IP, UC_X86_REG_SP,
                               UC_X86_REG_SS)

K = rrprobe.K
MOD, STATE, SCENE, TABLES, SPINE, STK, CARD = 0x1000, 0x3000, 0x5000, 0x6000, 0x7000, 0x8000, 0xB000
RET = 0xFFF0
SRC = os.path.join(ROOT, "apps", "regulus", "rrstn.asm")
STUBS = ("st_blit", "st_hrow", "st_rcopy")
KEYS = {"up": 0x4800, "down": 0x5000, "left": 0x4B00, "right": 0x4D00,
        "esc": 0x011B, "enter": 0x1C0D, "tab": 0x0F09, "e": 0x1265, "y": 0x1579, "n": 0x316E}
R = dict(BG=0, LAB=1, VAL=2, WARN=5, HOT=7, GREY=9)


class Lst(object):
    def __init__(self, path=None):
        self.L = open(path or os88build.at("build/rrstn.lst")).read().split("\n")

    def label(self, name):
        if not hasattr(self, "_lab"):       # (a scan of the listing each call
            self._lab = {}                  # was most of the row's time)
        if name not in self._lab:
            self._lab[name] = self._label(name)
        return self._lab[name]

    def _label(self, name):
        for k, ln in enumerate(self.L):
            if re.search(r"\s%s:" % re.escape(name), ln):
                for j in range(k, k + 8):
                    m = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", self.L[j])
                    if m:
                        return int(m.group(1), 16)
        raise SystemExit("t_regulus_stn: no label %s" % name)

    def line(self, pat, after):
        """The offset and bytes of the first line matching `pat` after label
        `after` (a red arm's site)."""
        start = None
        for ln in self.L:
            if re.search(r"\s%s:" % re.escape(after), ln):
                start = True
            if start and re.search(pat, ln):
                m = re.match(r"\s*\d+ ([0-9A-F]{8}) ([0-9A-F\[\]()]+)", ln)
                return int(m.group(1), 16), bytes.fromhex(re.sub(r"[\[\]()]", "", m.group(2)))
        raise SystemExit("t_regulus_stn: no %r after %s" % (pat, after))


def equs(img):
    env = {"rr_image_end": struct.unpack_from("<H", img, K["RRH_IMAGE"])[0]}
    for ln in open(SRC).read().split("\n"):
        m = re.match(r"^(\w+)\s+equ\s+([^;]+?)\s*(;.*)?$", ln)
        if m:
            try:
                env[m.group(1)] = int(eval(m.group(2), {"__builtins__": {}}, env))
            except (NameError, SyntaxError):
                pass
    return env


class Stn(object):
    def __init__(self, img, lst, form, patch=None):
        self.lst, self.form = lst, form
        self.E = equs(img)
        im = bytearray(img)
        for n in STUBS:
            im[lst.label(n)] = 0xC3
        for off, b in (patch or ()):
            im[off:off + len(b)] = b
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_16)
        mu.mem_map(0, 1 << 20)
        bss = struct.unpack_from("<H", img, K["RRH_BSS"])[0]
        mu.mem_write(MOD << 4, bytes(im) + bytes(bss + 64))
        ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
        c = (MOD << 4) + ctx
        mu.mem_write(c, struct.pack("<HHHHHHHH", STATE, SCENE, 0, TABLES, 0, 0, SPINE, SPINE))
        g = bytearray(K["RRG_SIZE"])
        if form == "herc":
            g[K["RRG_MODE"]], g[K["RRG_FMT"]], g[K["RRG_BANKS"]] = 1, K["RRF_1BPP"], 4
            geo = dict(RRG_SSTRIDE=90, RRG_VX=136, RRG_VY=16, RRG_VW=448, RRG_VH=208, RRG_SH=348,
                       RRG_SW=720, RRG_VSEG=CARD, RRG_VSEG1=CARD + 0x800)
        else:
            g[K["RRG_MODE"]], g[K["RRG_FMT"]], g[K["RRG_BANKS"]] = 4, K["RRF_2BPP"], 2
            geo = dict(RRG_SSTRIDE=80, RRG_VX=32, RRG_VY=8, RRG_VW=256, RRG_VH=128, RRG_SH=200,
                       RRG_SW=320, RRG_VSEG=CARD + 0x800, RRG_VSEG1=CARD + 0x800)
        for n, v in geo.items():
            struct.pack_into("<H", g, K[n], v)
        mu.mem_write(c + K["RRC_GEOM"], bytes(g))
        mu.mem_write(SPINE << 4, bytes([0xCD, 0x80, 0xCA, 0x02, 0x00]))
        self.svc = []
        mu.hook_add(UC_HOOK_INTR, self._svc)
        self.cells = []                     # every cell st_cell drew
        a = (MOD << 4) + lst.label("st_cell")
        mu.hook_add(UC_HOOK_CODE, lambda uc, ad, sz, ud: self.cells.append(
            uc.reg_read(UC_X86_REG_AX) & 0xFF), begin=a, end=a)

    def _svc(self, uc, n, ud):
        self.svc.append(uc.reg_read(UC_X86_REG_AX))
        uc.reg_write(UC_X86_REG_AX, 0)

    def near(self, name, ax=0):
        mu = self.mu
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, 0xFFF0 - 2)
        mu.mem_write((STK << 4) + 0xFFF0 - 2, struct.pack("<H", RET))
        for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, MOD), (UC_X86_REG_ES, 0),
                     (UC_X86_REG_AX, ax)):
            mu.reg_write(r, v)
        off = self.lst.label(name)
        mu.reg_write(UC_X86_REG_IP, off)
        mu.emu_start((MOD << 4) + off, (MOD << 4) + RET, count=20000000)

    def b(self, name, n):
        return bytes(self.mu.mem_read((MOD << 4) + self.E[name], n))

    def setb(self, name, v):
        self.mu.mem_write((MOD << 4) + self.E[name], bytes([v]))

    def state(self, off, n):
        return bytes(self.mu.mem_read((STATE << 4) + off, n))

    def poke(self, off, data):
        self.mu.mem_write((STATE << 4) + off, bytes(data))

    # the rows as the card shows them
    def row(self, cache, w, k=0):
        raw = self.b(cache, 2 * w * (k + 1))[2 * w * k:]
        return raw[:w].decode("latin-1"), raw[w:2 * w]

    def panel(self, k):
        return self.row("st_cpan", RS.VIEW_TEXT[self.form]["panel"], k)

    def detail(self):
        return self.row("st_cdet", RS.VIEW_TEXT[self.form]["detail"])[0]

    def foot(self):
        return self.row("st_cfoot", RS.FOOT_W)[0]

    def title(self):
        return self.row("st_ctit", RS.VIEW_TEXT[self.form]["title"])[0]

    def open(self, mode):
        self.mu.mem_write((SPINE << 4) + K["RR_DBG_OFF"] + K["RRDB_MODE"], bytes([mode]))
        self.setb("st_lmode", 0xFF)
        self.setb("st_scr", 1 if mode == K["RRMO_STATION"] else 0)
        self.setb("st_ask", 0)
        self.near("st_open")

    def key(self, k):
        self.svc = []
        self.near("st_key", KEYS[k])


def attr(ink, pap=0, grey=False):
    return ink | (pap << 4) | (0x80 if grey else 0)


def line_attrs(ln):
    """rrship's panel line -> the attributes STN gives its cells."""
    t, split, inv, warn, grey = ln
    w = len(t)
    if inv == -3:                   # the NAME PLATE: the line in the title's
        return bytes([attr(R["BG"], R["LAB"], grey)] * w)   # block
    if inv == -2:
        return bytes([attr(R["BG"], R["HOT"], grey)] * w)
    out = []
    for i in range(w):
        if i < split:
            a = attr(R["GREY"], 0, True) if grey else attr(R["LAB"])
        else:
            a = attr(R["WARN"] if warn else R["VAL"])
        if i == inv:
            a = attr(R["BG"], R["VAL"])
        out.append(a)
    return bytes(out)


def cmp_panel(s, want, what):
    bad = []
    for k, ln in enumerate(want):
        t, a = s.panel(k)
        if t != ln[0]:
            bad.append("line %d %r, rrship %r" % (k, t, ln[0]))
            continue
        wa = line_attrs(ln)
        for i in range(len(t)):     # (a blank cell's ink is nobody's business)
            if t[i] != " " and a[i] != wa[i] or t[i] == " " and (a[i] >> 4) != (wa[i] >> 4):
                bad.append("line %d %r cell %d attribute %02X, want %02X" % (k, t, i, a[i], wa[i]))
                break
    return check(not bad, "%s: %s" % (what, "; ".join(bad[:3])))


def run3(cls, hold, credits, hull, hdmg, route, parts, ammo1=None):
    b = bytearray(RS.RUN_SAVED)
    sh = RS.ship_fresh(cls, list(parts))
    sh.update(hull=hull, hdmg=hdmg, route=route,
              brk=RS.breach_due(hull, RS.CLASSES[cls]['hull_max']))
    if ammo1 is not None:
        sh['ammo'][1] = ammo1
    b[26:26 + RS.SHIP_SIZE] = RS.ship_pack(sh)
    struct.pack_into("<I", b, 66, credits)
    b[72:136] = RS.hold_bytes(hold)
    struct.pack_into("<H", b, 4, 0x2A17)     # THE HEAD (the block is one since
    b[6] = 3                                 # H1: RRST_RUN3 is RRST_RUN): the
    struct.pack_into("<HH", b, 14, 7, 4)     # seed, node, kills, jumps
    return b


def cases(rnd):
    """(class, hold, breached cells, credits, hull, routing, parts) - every
    class the tables hold, several holds each."""
    out = []
    for k, c in enumerate(RS.CLASSES):
        mask, hmax = c['mask'], c['hull_max']
        cells = [i for i in range(RS.CELLS) if mask >> i & 1]
        # empty, whole, no money
        out.append((k, RS.hold_empty(), 0, 0, hmax, 0, (0,) * 6))
        # the background's cargo (NEW RUN's)
        h = RS.hold_empty()
        for it, n in RS.BACKGROUNDS[0]['cargo']:
            h, _ = RS.hold_put(h, mask, 0, it, n)
        out.append((k, h, 0, 500, hmax * 3 // 4, 1, (0,) * 6))
        # a mix: stacks, a breach, mission cargo, parts fitted
        for _ in range(2):
            hd = 1 << rnd.choice(cells) if len(cells) > 2 else 0
            h = RS.hold_empty()
            for _ in range(rnd.randint(1, 8)):
                it = rnd.randint(1, RS.ITEM_N - 1)
                h, _ = RS.hold_put(h, mask, hd, it, rnd.randint(1, 12))
            parts = [0] * 6
            for pid in range(1, RS.PART_N):
                if rnd.random() < 0.3:
                    parts[RS.PARTS[pid]['slot']] = pid
            out.append((k, h, hd, rnd.choice((0, 39, 905, 12480, 9999999)),
                        rnd.randint(1, hmax), rnd.randint(0, 2), tuple(parts)))
        # full of the heaviest
        h, _ = RS.hold_put(RS.hold_empty(), mask, 0, RS.I_MACHINES, 99)
        out.append((k, h, 0, 9999990, 1, 2, (0,) * 6))
    return out


def simeq():
    out = {}
    for ln in open(os88build.at("build/rrgen/rrsimeq.inc")):
        m = re.match(r"^(\w+) equ (\d+)", ln)
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


FSQ = simeq()
REFUSED = [0]       # ejects refused (a full pod) over the run
LIVE = {}           # the live block's armour and routing, as last poked


def view(r3, gseed=0x2A17, jumps=4, kills=7):
    b = bytearray(r3)
    struct.pack_into("<H", b, 4, gseed)
    struct.pack_into("<H", b, 14, kills)
    struct.pack_into("<H", b, 16, jumps)
    v = RS.run_view(bytes(b))
    v.update(LIVE)
    return v


def setup(s, r3, gseed=0x2A17, jumps=4, kills=7, node=3):
    s.poke(K["RRST_RUN3"], r3)
    s.poke(K["RRST_RUN"] + 4, struct.pack("<H", gseed))
    s.poke(K["RRST_RUN"] + 6, bytes([node]))
    s.poke(K["RRST_RUN"] + 14, struct.pack("<HH", kills, jumps))
    s.mu.mem_write((SCENE << 4) + K["RRSL"], bytes(K["RRSL_SIZE"]))
    # THE LIVE BLOCK's armour and routing (FLT's pstat, proute): not the
    # ship record's, so the row sees which one the panel reads
    sh = RS.ship_unpack(bytes(r3[26:26 + RS.SHIP_SIZE]))
    LIVE['armour'] = (RS.fit_view(sh['cls'], sh['parts'])[0]['armour'] * 3 + 7) % 193
    LIVE['route'] = (sh['route'] + 1) % 3
    s.poke(FSQ["FS_pstat"] + FSQ["FSS_armour"], [LIVE['armour']])
    s.poke(FSQ["FS_proute"], [LIVE['route']])


def inventory(s, c, form):
    """The inventory of one case: open, every cursor step, every eject."""
    k, h, hd, cr, hull, route, parts = c
    r3 = run3(k, h, cr, hull, hd, route, parts)
    setup(s, r3)
    v = view(r3)
    tag = "%s %s %s" % (form, RS.CLASS_NAMES[k], RS.hold_view(h, RS.CLASSES[k]['mask'], hd)[0][:3])
    s.cells = []
    s.open(K["RRMO_HOLD"])
    m = RS.CLASSES[k]['mask']
    check(sorted(s.cells) == [i for i in range(RS.CELLS) if m >> i & 1],
          "%s: the open drew cells %r, the mask's %r" % (tag, sorted(s.cells),
                                                       [i for i in range(RS.CELLS) if m >> i & 1]))
    ok = cmp_panel(s, RS.inv_panel(v, form), "%s: the panel" % tag)
    t, _ = RS.inv_title(v, 0, form)
    ok &= check(s.title() == t, "%s: the title %r, rrship %r" % (tag, s.title(), t))
    mask = RS.CLASSES[k]['mask']
    cur = RS.inv_first(mask)
    ok &= check(s.b("st_cur", 1)[0] == cur and s.detail() == RS.inv_detail(v, cur, form),
                "%s: the start: cell %d %r, rrship %d %r" % (tag, s.b("st_cur", 1)[0], s.detail(),
                                                            cur, RS.inv_detail(v, cur, form)))
    # every arrow from every cell
    bad = []
    for i in range(RS.CELLS):
        if not mask >> i & 1:
            continue
        for d in ("up", "down", "left", "right"):
            s.setb("st_cur", i)
            s.near("st_detail")
            s.key(d)
            want = RS.inv_step(mask, i, d)
            got = s.b("st_cur", 1)[0]
            if got != want or s.detail() != RS.inv_detail(v, want, form):
                bad.append("%s from %d: %d %r, rrship %d %r" % (d, i, got, s.detail(), want,
                                                              RS.inv_detail(v, want, form)))
    ok &= check(not bad, "%s: the cursor: %s" % (tag, "; ".join(bad[:3])))
    # every stack ejected, one after the other: ONE POD AN AREA
    node = 3
    run = bytes(r3)
    for i in range(RS.CELLS):
        it = RS.hold_of(run[72:136])[i][0]
        if not it or not RS.usable(mask, hd, i):
            continue
        s.setb("st_cur", i)
        vv = view(run)
        s.mu.mem_write((SCENE << 4) + K["RRSL"] + K["RRSL_POD"], b"\0")
        s.key("e")
        ok &= check(s.detail() == RS.inv_eject_ask(vv, i, False, form),
                    "%s: E on %d asks %r, rrship %r" % (tag, i, s.detail(), RS.inv_eject_ask(vv, i, False, form)))
        s.key("y")
        if RS.eject_needs_second(it):
            ok &= check(s.detail() == RS.inv_eject_ask(vv, i, True, form),
                        "%s: the second question on %d %r" % (tag, i, s.detail()))
            s.key("y")
        run, pod, why = RS.eject_request(run, i, node)
        got = s.state(K["RRST_RUN3"], RS.RUN_SAVED)
        gpod = s.mu.mem_read((SCENE << 4) + K["RRSL"] + K["RRSL_POD"], 1)[0]
        ok &= check(got[72:136] == run[72:136] and got[140:204] == run[140:204] and gpod == pod,
                    "%s: eject %d: the hold, the loot, RRSL_POD %d (rrship %d %s)" % (tag, i, gpod, pod, why))
        if why:
            # REFUSED (one pod an area, POD_STACKS stacks): the reason, then
            # the area left - H6 clears HERE - so the next eject starts a pod
            ok &= check(s.detail() == RS.inv_refused(why, form),
                        "%s: eject %d refused: %r, rrship %r" % (tag, i, s.detail(), RS.inv_refused(why, form)))
            b = bytearray(run)
            for q in range(RS.LOOT_N):
                b[140 + 4 * q + 3] &= ~RS.LF_HERE & 0xFF
            run = bytes(b)
            s.poke(K["RRST_RUN3"], run)
            REFUSED[0] += 1
            continue
        # THE LOAD handed to FLT (RRSL_PSTAT, RRST_DSTAT): derive(class, stock,
        # cargo) - exact with stock parts, the parts' effects the join's (H5)
        if not any(parts):
            want = RS.derive(k, (0,) * 6, RS.hold_mass(RS.hold_of(run[72:136])))
            ok &= check(s.state(K["RRST_DSTAT"], len(want)) == want and
                        s.mu.mem_read((SCENE << 4) + K["RRSL"] + K["RRSL_PSTAT"], 1)[0] == 1,
                        "%s: eject %d: the derived block for FLT, RRSL_PSTAT" % (tag, i))
        ok &= check(s.detail() == RS.inv_ejected(vv['hold'][i][1], it, form),
                    "%s: after the eject %r" % (tag, s.detail()))
        vv = view(run)
        ok &= cmp_panel(s, RS.inv_panel(vv, form), "%s: the panel after ejecting %d" % (tag, i))
    # N takes a question back
    s.poke(K["RRST_RUN3"], r3)
    v = view(r3)
    st = [i for i in range(RS.CELLS) if h[i][0] and RS.usable(mask, hd, i)]
    if st:
        s.setb("st_cur", st[0])
        s.key("e")
        s.key("n")
        ok &= check(s.state(K["RRST_RUN3"] + 72, 64) == bytes(r3[72:136])
                    and s.detail() == RS.inv_detail(v, st[0], form),
                    "%s: E then N kept the hold %r" % (tag, s.detail()))
    return ok


def tabs(s, c, form):
    k, h, hd, cr, hull, route, parts = c
    r3 = run3(k, h, cr, hull, hd, route, parts)
    setup(s, r3)
    v = view(r3)
    s.open(K["RRMO_HOLD"])
    ok = True
    W = RS.body_w(form)
    # ONE ARMOUR: the panel's ARM and the SHIP tab's ARMOUR are the same
    # figure, read off the GUEST both (the live block poked apart from the
    # fitted ship's by setup: a panel reading FLT's block said 10% on an
    # ATLAS whose SHIP tab said 35%)
    arm = s.panel(2)[0].split()[-1]
    s.setb("st_tab", 1)
    rows = []
    for r in range(len(RS.ship_page(v, form))):
        s.mu.mem_write((MOD << 4) + s.E["st_t3"], struct.pack("<H", r))
        s.near("st_pgline")
        rows.append(s.b("st_tb", W).decode("latin-1"))
    sarm = [t.split()[1] for t in rows if t.startswith("ARMOUR")]
    s.setb("st_tab", 0)
    for tab in (1, 2, 0):           # THE FOOT's key line, tab by tab: E:EJECT
        s.key("tab")                # on the HOLD tab only
        ok &= check(s.foot() == RS.foot(tab=tab), "%s %s: tab %d's foot %r, rrship %r"
                    % (form, RS.CLASS_NAMES[k], tab, s.foot(), RS.foot(tab=tab)))
        if tab:                     # THE DETAIL LINE: the run on SHIP, PARTS'
            want = (RS.ship_detail if tab == 1 else RS.parts_detail)(v, form)   # fact
            ok &= check(s.detail() == want, "%s %s: tab %d's detail %r, rrship %r"
                        % (form, RS.CLASS_NAMES[k], tab, s.detail(), want))
        t, _ = RS.inv_title(v, tab, form)
        ok &= check(s.title() == t, "%s %s: tab %d's title %r, rrship %r"
                    % (form, RS.CLASS_NAMES[k], tab, s.title(), t))
    ok &= check(sarm == [arm], "%s %s: the panel's ARM %r, the SHIP tab's ARMOUR %r"
                % (form, RS.CLASS_NAMES[k], arm, sarm))
    bars = {r: (f, px) for r, f, px in RS.ship_bars(v, form)}
    sh = v['ship']
    d = RS.fit_view(k, sh['parts'])[0]
    want_b = {RS.BODY_ROWS[form] - 4: (sh['shield'], d['shield_max']),
              RS.BODY_ROWS[form] - 3: (sh['energy'], d['energy_max'])}
    for tab, cur in [(1, 0)] + [(2, c_) for c_ in range(RS.PSLOTS)]:
        s.setb("st_tab", tab)
        s.setb("st_pcur", cur)
        want = RS.ship_page(v, form) if tab == 1 else RS.parts_page(v, form, cur)
        for r, wt in enumerate(want):
            s.mu.mem_write((MOD << 4) + s.E["st_t3"], struct.pack("<H", r))
            s.near("st_pgline")
            got = s.b("st_tb", W).decode("latin-1")
            ok &= check(got == wt, "%s %s: tab %d (slot %d) row %d %r, rrship %r"
                        % (form, RS.CLASS_NAMES[k], tab, cur, r, got, wt))
            if tab == 1 and r in want_b:    # a BAR: its value and full
                vb = struct.unpack("<HH", s.b("st_bv", 4))
                ok &= check(vb == want_b[r], "%s %s: SHIP's bar %d %r, rrship %r"
                            % (form, RS.CLASS_NAMES[k], r, vb, want_b[r]))
            if tab == 2 and r < RS.PSLOTS:  # the cursor: its slot's label
                ta = s.b("st_ta", 7)
                sel = attr(R["BG"], R["HOT"])
                ok &= check((r == cur) == all(a_ == sel for a_ in ta),
                            "%s %s: PARTS' row %d with the cursor on %d: %r"
                            % (form, RS.CLASS_NAMES[k], r, cur, ta))
    s.setb("st_tab", 2)                 # the arrows move PARTS' cursor, and
    s.setb("st_pcur", 0)                # stop at the ends
    for key, want_c in (("down", 1), ("down", 2), ("up", 1), ("up", 0), ("up", 0)):
        s.key(key)
        ok &= check(s.b("st_pcur", 1)[0] == want_c, "%s: PARTS' cursor after %s: %d, want %d"
                    % (form, key, s.b("st_pcur", 1)[0], want_c))
    return ok


def station(s, c, form, svc=0):
    k, h, hd, cr, hull, route, parts = c
    r3 = run3(k, h, cr, hull, hd, route, parts)
    setup(s, r3)
    s.mu.mem_write((SCENE << 4) + K["RRSL"] + K["RRSL_SVC"], bytes([svc]))
    v = view(r3)
    tag = "%s %s station" % (form, RS.CLASS_NAMES[k])
    s.open(K["RRMO_STATION"])
    ok = check(s.foot() == RS.foot(station=True), "%s: the foot %r" % (tag, s.foot()))
    for sel in range(len(RS.STN_MENU)):
        s.setb("st_sel", sel)
        s.setb("st_foc", 0)
        s.near("st_panel")
        s.near("st_detail")
        ok &= cmp_panel(s, RS.stn_panel(v, sel, RS.stn_new(v, sel, svc=svc), form, svc), "%s: entry %d" % (tag, sel))
        ok &= check(s.detail() == RS.stn_detail(v, sel, None, form, svc),
                    "%s: entry %d's line %r, rrship %r" % (tag, sel, s.detail(), RS.stn_detail(v, sel, None, form, svc)))
    if svc & RS.SVC_REPAIR:             # NO REPAIRS HERE: Enter does nothing
        s.setb("st_sel", RS.M_REPAIR)
        before = bytes(s.mu.mem_read((STATE << 4) + K["RRST_RUN3"], 64))
        s.key("enter")
        ok &= check(bytes(s.mu.mem_read((STATE << 4) + K["RRST_RUN3"], 64)) == before,
                    "%s: a station without repairs repaired" % tag)
        return ok
    # REPAIR
    s.setb("st_sel", RS.M_REPAIR)
    s.cells = []
    s.key("enter")
    hd0 = v['ship']['hdmg']
    hmax = RS.CLASSES[k]['hull_max']
    crr, hl, sh = RS.repair(v['credits'], v['ship']['hull'], hmax, v['ship'])
    if not RS.repair_cost(v['ship']['hull'], hmax, v['ship']['hdmg']):
        crr, hl, sh = v['credits'], v['ship']['hull'], v['ship']
    g = s.state(K["RRST_RUN3"], RS.RUN_SAVED)
    gs = RS.ship_unpack(g[26:26 + RS.SHIP_SIZE])
    ok &= check((struct.unpack_from("<I", g, 66)[0], gs['hull'], gs['hdmg'], gs['brk'])
                == (crr, hl, sh['hdmg'], sh['brk']),
                "%s: REPAIR: credits, hull, sections, breaches %r, rrship %r"
                % (tag, (struct.unpack_from("<I", g, 66)[0], gs['hull'], gs['hdmg'], gs['brk']),
                   (crr, hl, sh['hdmg'], sh['brk'])))
    ok &= check(sorted(s.cells) == [i for i in range(RS.CELLS) if hd0 >> i & 1 and not sh['hdmg'] >> i & 1],
                "%s: REPAIR redrew cells %r, the mended %r" % (tag, sorted(s.cells),
                [i for i in range(RS.CELLS) if hd0 >> i & 1 and not sh['hdmg'] >> i & 1]))
    # SELL every cell, in turn
    v = view(bytes(g))
    s.setb("st_sel", RS.M_SELL)
    s.setb("st_foc", 1)
    mask = RS.CLASSES[k]['mask']
    for i in range(RS.CELLS):
        if not mask >> i & 1:
            continue
        s.setb("st_cur", i)
        s.near("st_detail")
        ok &= check(s.detail() == RS.stn_detail(v, RS.M_SELL, i, form),
                    "%s: SELL's line on %d %r, rrship %r" % (tag, i, s.detail(), RS.stn_detail(v, RS.M_SELL, i, form)))
        s.key("enter")
        crs, hh, sold = RS.sell(v['credits'], v['hold'], i)
        g = s.state(K["RRST_RUN3"], RS.RUN_SAVED)
        ok &= check(struct.unpack_from("<I", g, 66)[0] == crs and RS.hold_of(g[72:136]) == hh,
                    "%s: SELL %d: credits %d, rrship %d" % (tag, i, struct.unpack_from("<I", g, 66)[0], crs))
        v = view(bytes(g))
    s.setb("st_foc", 0)
    s.setb("st_sel", RS.M_LEAVE)
    s.key("enter")
    ok &= check(any((a >> 8) == K["RRSV_MODEREQ"] for a in s.svc),
                "%s: LEAVE asked for no mode" % tag)
    return ok


def red(img, lst, name, pat, after, new, fn):
    """A doctored image must DIFFER from rrship somewhere."""
    off, b = lst.line(pat, after)
    ok = True
    import harness
    n0 = len(harness._FAILED)
    s = Stn(img, lst, "lo", patch=[(off, new(b))])
    fn(s)
    caught = len(harness._FAILED) > n0
    del harness._FAILED[n0:]
    check(caught, "RED ARM %s: the doctored image still agrees with rrship" % name)
    return ok


def main():
    img = open(os88build.at("build/rrstn.bin"), "rb").read()
    lst = Lst()
    rnd = random.Random(0x5717)
    cs = cases(rnd)
    n = 0
    for form in ("lo", "herc"):
        s = Stn(img, lst, form)
        # THE FOOT STRIP is the cockpit's message slot to the pixel (rrpanel's
        # TS_MSG text, every adapter of the form and every ship's cockpit):
        # a strip a row low left the cockpit's top row showing under STN
        tab = lst.label("st_lyh" if form == "herc" else "st_lylo")
        mx, my = struct.unpack("<HH", s.mu.mem_read((MOD << 4) + tab + 24, 4))
        check((mx, my) == RS.msg_slot(form), "%s: STN's foot strip at %r, the cockpit's message slot at %r"
              % (form, (mx, my), RS.msg_slot(form)))
        for c in cs:
            inventory(s, c, form)
            station(s, c, form)
        for c in cs[::5]:
            station(s, c, form, RS.SVC_REPAIR)
            n += 1
        for c in cs:
            tabs(s, c, form)
    print("t_regulus_stn: %d cases x 2 forms, %d classes, %d ejects refused" % (len(cs), len(RS.CLASSES), REFUSED[0]))
    check(REFUSED[0] > 0, "no eject met a full pod: the refusal was never exercised")
    heavy = [c for c in cs if c[1][RS.inv_first(RS.CLASSES[c[0]]['mask'])][0]][:4]
    red(img, lst, "LOAD_SH", r"mov cl, STN_LOADSH", "st_fit",
        lambda b: b[:-1] + bytes([1]), lambda s: [inventory(s, c, "lo") for c in heavy])
    red(img, lst, "a section's price", r"sub word \[st_rcr\], STN_RCELL", "st_rdo",
        lambda b: b[:-1] + bytes([b[-1] + 1]),
        lambda s: [station(s, c, "lo") for c in cs if c[2]])
    red(img, lst, "a pod's loot flags", r"or al, ST_PODF", "st_eject",
        lambda b: b[:-1] + bytes([3]), lambda s: [inventory(s, c, "lo") for c in heavy])
    done("t_regulus_stn")


if __name__ == "__main__":
    main()
