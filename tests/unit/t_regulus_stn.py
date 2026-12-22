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
  * the SHIP and PARTS tabs' rows equal ship_page and parts_page (a
    mount's row its SIZE letter first, `M GUN`, 19.18.5);
  * the market's line WILL NOT FIT THIS SHIP for a weapon or utility no
    slot takes (rrship.fits_ship), the buy still live (19.18.7);
  * (21.15.7) THE STATION'S NEWS: st_tdraw over the built HAILS topic keeps
    rrtalk.shown_choices for every station node, TF_NEWS clear and set -
    CLEARED's ANY NEWS? hidden or first (red arms: the hide's jump made
    unconditional, IFNEWS's flag doctored);
  * (24.11.1, 2026-12-14) NO ROOM, LEAVE IT HIDDEN WITH ROOM: st_tdraw
    over every shipped node with an `ifnoroom MCARGO n` keeps
    rrtalk.shown_choices over random holds, and `ifnoroom` (st_tconds) is
    `room`'s inverse (red arms: the hide's jump made unconditional, the
    cmc NOPped);
  * (23.18.8) THE MEETING SAID AND HELD: `unlock P` (st_tact's .a10) for
    every card over every RRRN_PMEET ORs the card's bit, says
    rrtalk.MEET_SAID in st_s_tlrn and leaves st_tleft 4 | 8 (held), and
    THE LEDGER a `+1 PILOT: NAME` entry and row when the bit is new (red
    arms: the held mark NOPped, the ledger's `not al` NOPped);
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
from harness import check, eq, done                             # noqa: E402
import os88build                                            # noqa: E402
import rrprobe                                              # noqa: E402
import rrship as RS                                         # noqa: E402
import rrsim as S                                          # noqa: E402
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR, UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_CS, UC_X86_REG_DS,  # noqa: E402
                               UC_X86_REG_ES, UC_X86_REG_IP, UC_X86_REG_SP,
                               UC_X86_REG_SS)

K = rrprobe.K
MOD, STATE, SCENE, TABLES, SPINE, STK, CARD = 0x1000, 0x3000, 0x5000, 0x6000, 0x7000, 0x8000, 0xB000
SCRSEG = 0x2000         # (28.14) SCR's image: the price engine STN far-calls (RRC_LSCR)
NAVSEG = 0x9000         # (size pass) NAV's image: its state and peer rows STN far-calls (RRC_LNAV)
RET = 0xFFF0
SRC = os.path.join(ROOT, "apps", "regulus", "rrstn.asm")
STUBS = ("st_blit", "st_hrow", "st_rcopy")
KEYS = {"up": 0x4800, "down": 0x5000, "left": 0x4B00, "right": 0x4D00,
        "esc": 0x011B, "enter": 0x1C0D, "tab": 0x0F09, "e": 0x1265, "y": 0x1579, "n": 0x316E,
        "f": 0x2166, "d": 0x2064}
R = dict(BG=0, LAB=1, VAL=2, WARN=5, HOT=7, GREY=9)


class Lst(object):
    def __init__(self, path=None):
        self.L = open(path or os88build.at("build/rrstn.lst")).read().split("\n")

    def has(self, name):
        return any(re.search(r"\s%s:" % re.escape(name), ln) for ln in self.L)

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


def equs(img, lst):
    """the bss chain's names (rrstnb.inc, REGULUS-SPEC 19.13.4: one chain off
    the image's end, ST_B0) and the code's constants"""
    env = {"rr_image_end": struct.unpack_from("<H", img, K["RRH_IMAGE"])[0],
           "rr_hdr": 0}     # (ST_B0 rounds the image's end up from the header)
    src = ""
    for gen in ("build/rrgen/rrstn.inc", "build/rrgen/rrarms.inc"):   # (STN's
        src += open(os88build.at(gen)).read() + "\n"     # generated constants)
    for inc in ("rrtalk.inc", "rrstnpan.inc", "rrstnce.inc"):   # (the panel's
        src += open(os.path.join(ROOT, "apps", "regulus", inc)).read() + "\n"  # PX_*)
    src += open(SRC).read() + "\n"
    src += open(os.path.join(ROOT, "apps", "regulus", "rrstnb.inc")).read()
    arm = []                    # (a %if over equates - THE UNION's ST_UNSZ:
    for ln in src.split("\n"):   # its arm taken, the other skipped)
        c = re.match(r"^%(if|else|endif)\b\s*([^;]*)", ln)
        if c:
            if c.group(1) == "if":
                try:
                    arm.append(bool(eval(c.group(2), {"__builtins__": {}}, env)))
                except (NameError, SyntaxError):
                    arm.append(None)
            elif c.group(1) == "else" and arm:
                arm[-1] = None if arm[-1] is None else not arm[-1]
            elif arm:
                arm.pop()
            continue
        if False in arm:
            continue
        m = re.match(r"^\s*(\w+)\s+equ\s+([^;]+?)\s*(;.*)?$", ln)
        if m:
            try:
                env[m.group(1)] = int(eval(m.group(2), {"__builtins__": {}}, env))
            except (NameError, SyntaxError):
                pass
    return env


class Stn(object):
    def __init__(self, img, lst, form, patch=None):
        self.lst, self.form = lst, form
        self.E = equs(img, lst)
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
        scr = open(os88build.at("build/rrscr.bin"), "rb").read()    # (28.14) THE LINK
        sb = struct.unpack_from("<H", scr, K["RRH_BSS"])[0]       # TO SCR: its image
        mu.mem_write(SCRSEG << 4, scr + bytes(sb + 64))           # (the engine's rows)
        jt = struct.unpack_from("<H", scr, K["RRH_VERBS"] + 2 * K["RRV_SCR_XJT"])[0]
        mu.mem_write(c + K["RRC_LSCR"], struct.pack("<HHH", jt, SCRSEG, SCRSEG))
        import rrnavx                       # (size pass) NAV beside it: sr_find,
        rrnavx.link(mu.mem_write, img, MOD, NAVSEG,     # sr_make, in_hash, ms_end
                    os.path.dirname(os88build.at("build/rrnav.bin")), peer=True,
                    navctx=struct.pack("<HHHHHHHH", STATE, SCENE, 0, TABLES, 0, 0, SPINE, SPINE))
        mu.mem_write(SPINE << 4, bytes([0xCD, 0x80, 0xCA, 0x02, 0x00]))
        self.svc = []
        mu.hook_add(UC_HOOK_INTR, self._svc)
        self.cells = []                     # every cell st_cell drew
        a = (MOD << 4) + lst.label("st_cell")
        mu.hook_add(UC_HOOK_CODE, lambda uc, ad, sz, ud: self.cells.append(
            uc.reg_read(UC_X86_REG_AX) & 0xFF), begin=a, end=a)

    def _svc(self, uc, n, ud):
        if n == 0:      # a DIVIDE FAULT is no service (REGULUS-SPEC 19.10.11)
            check("no divide in STN overflows", False)
        self.svc.append(uc.reg_read(UC_X86_REG_AX))
        uc.reg_write(UC_X86_REG_AX, 0)

    def near(self, name, ax=0, es=0, bx=None):
        mu = self.mu
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, 0xFFF0 - 2)
        mu.mem_write((STK << 4) + 0xFFF0 - 2, struct.pack("<H", RET))
        for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, MOD), (UC_X86_REG_ES, es),
                     (UC_X86_REG_AX, ax)):
            mu.reg_write(r, v)
        if bx is not None:
            from unicorn.x86_const import UC_X86_REG_BX
            mu.reg_write(UC_X86_REG_BX, bx)
        off = self.lst.label(name)
        mu.reg_write(UC_X86_REG_IP, off)
        mu.emu_start((MOD << 4) + off, (MOD << 4) + RET, count=20000000)

    def at(self, name):
        """a bss equate's offset, or (a db in the image) a label's"""
        return self.E[name] if name in self.E else self.lst.label(name)

    def b(self, name, n):
        return bytes(self.mu.mem_read((MOD << 4) + self.at(name), n))

    def setb(self, name, v):
        self.mu.mem_write((MOD << 4) + self.at(name), bytes([v]))

    def setw(self, name, v):
        self.mu.mem_write((MOD << 4) + self.E[name], struct.pack("<H", v))

    def sel(self, v):
        """The menu's cursor put on entry v as a move puts it: REARM's
        quantity at its start, ALL (19.18.15)"""
        self.setb("st_sel", v)
        self.setw("st_qty", 0xFFFF)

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
    if inv == -2:                   # the selection; GREYED too: AT_GSEL, solid
        return bytes([attr(R["BG"], R["VAL"] if grey else R["HOT"])] * w)   # (19.14)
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


class Fit(tuple):
    """A case's six part ids, and the fitted ship's other bytes: the
    upgrades, the utility slots, the ARMOURY (an instance in the hold)."""
    upg = (0,) * 8
    util = (0, 0)
    arm = (RS.ARM_EMPTY,) * RS.ARMOURY_N
    dup = 0                 # (12.7.5.2) the DRIVE's grades, RRSH_DRVUP


def run3(cls, hold, credits, hull, hdmg, route, parts, ammo1=None):
    b = bytearray(RS.RUN_SAVED)
    sh = RS.ship_fresh(cls, list(parts))
    sh.update(hull=hull, hdmg=hdmg, route=route, upg=list(getattr(parts, 'upg', (0,) * 8)),
              util=list(getattr(parts, 'util', (0, 0))), dup=getattr(parts, 'dup', 0),
              brk=RS.breach_due(hull, RS.CLASSES[cls]['hull_max']))
    for n, e in enumerate(getattr(parts, 'arm', ())):
        a0 = RS.run3_at('run_armoury')     # (284 since RR_ABI 104; 236 before)
        b[a0 + RS.ARM_SIZE * n:a0 + RS.ARM_SIZE * (n + 1)] = RS.armoury_bytes([e])
    if ammo1 is not None:
        sh['ammo'][1] = ammo1
    b[26:26 + RS.SHIP_SIZE] = RS.ship_pack(sh)
    b[RS.run3_at('run_talkx')] = getattr(parts, 'talkx', 0)    # (20.16)
    struct.pack_into("<I", b, 66, credits)
    b[72:136] = RS.hold_bytes(hold)
    struct.pack_into("<H", b, 4, 0x2A17)     # THE HEAD (the block is one since
    b[6] = 3                                 # H1: RRST_RUN3 is RRST_RUN): the
    struct.pack_into("<HH", b, 14, 7, 4)     # seed, node, kills, jumps
    return b


def hmask(k, parts):
    """The case's hold (19.4.1): the class's cells, a PANNIER's with them."""
    return RS.hold_mask(k, getattr(parts, 'util', (0, 0)))


def pannier_cases(rnd):
    """PANNIER (REGULUS-SPEC 19.4.1): on every class whose hull has room, a
    PANNIER fitted with its bay FULL (taking it off refused, `EMPTY THE BAY
    FIRST`), with its bay empty and a second PANNIER in the hold, and two
    fitted where the class has two slots that take one (either may go); on
    the ATLAS a PANNIER in the hold and a free slot (the
    fit refused, `HULL HAS NO ROOM`)."""
    out = []
    pi = RS.util_item(RS.U_PANNIER)
    for k, c in enumerate(RS.CLASSES):
        hmax = c['hull_max']
        q = [n for n in (0, 1) if n < c['uslots'] and RS.util_ok(k, n, RS.U_PANNIER)]
        if not RS.PANNIER_PMASK[k]:
            if c['uslots']:
                f = Fit((0,) * 6)
                f.util = tuple(RS.U_EMPTY if n < c['uslots'] else 0 for n in (0, 1))
                h, _ = RS.hold_put(RS.hold_empty(), c['mask'], 0, pi, 1)
                out.append((k, h, 0, 5000, hmax, 0, f))
            continue
        for full in (True, False):
            f = Fit((0,) * 6)
            u = [RS.U_EMPTY if n < c['uslots'] else 0 for n in (0, 1)]
            u[q[0]] = RS.U_PANNIER
            f.util = tuple(u)
            m = RS.hold_mask(k, f.util)
            h = RS.hold_empty()
            if full:
                h, _ = RS.hold_put(h, m, 0, RS.I_FOOD, 99)
            else:
                h, _ = RS.hold_put(h, c['mask'], 0, pi, 1)
                h, _ = RS.hold_put(h, c['mask'], 0, RS.I_ORE, rnd.randint(1, 9))
            out.append((k, h, 0, rnd.choice((0, 900, 99999)), hmax, 0, f))
        if len(q) == 2:
            f = Fit((0,) * 6)
            f.util = (RS.U_PANNIER, RS.U_PANNIER)
            h, _ = RS.hold_put(RS.hold_empty(), RS.hold_mask(k, f.util), 0, RS.I_ORE, 99)
            out.append((k, h, 0, 900, hmax, 0, f))
    return out


def never_cases():
    """(REGULUS-SPEC 12.7.5.6, the owner 2026-12-18: "we shouldn't show
    options they can never pick") a ship per class whose mounts each NAME a
    weapon carrying, in one byte, a stat it NEVER takes (an older save's
    RATE on a missile, PIERCING on the DRAW, RATE on VIGIL, FOCUS on an ARC
    ...) beside one it does: OUTFIT must list no row of the never-taken
    stat, and its cursor must never land on one."""
    out = []
    for k in range(len(RS.CLASSES)):
        parts, upg = [0] * 6, [0] * 8
        for n in (0, 1):
            ws = [w for w in range(1, RS.W_N) if RS.mount_ok(k, n, w)
                  and any(not RS.up_fits(w, x) for x in range(1, 13))]
            if not ws:
                continue
            w = ws[(k * 5 + n * 3) % len(ws)]
            if n == 1 and parts[0] and RS.WEAPONS[parts[0]]['flags'] & RS.WF_GAUGE and RS.WEAPONS[w]['flags'] & RS.WF_GAUGE:
                continue
            nev = [x for x in range(1, 13) if not RS.up_fits(w, x)]
            yes = [x for x in range(1, 13) if RS.up_fits(w, x)]
            parts[n] = w
            upg[2 * n] = nev[k % len(nev)] << 4 | 1
            upg[2 * n + 1] = yes[k % len(yes)] << 4 | 1
        f = Fit(parts)
        f.upg = tuple(upg)
        out.append((k, RS.hold_empty(), 0, 99999, RS.CLASSES[k]['hull_max'], 0, f))
    return out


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
                        rnd.randint(1, hmax), rnd.randint(0, 2), fitted_case(rnd, k, parts, h, hd)))
        # full of the heaviest
        h, _ = RS.hold_put(RS.hold_empty(), mask, 0, RS.I_MACHINES, 99)
        out.append((k, h, 0, 9999990, 1, 2, (0,) * 6))
    return out


def fitted_case(rnd, k, parts, h, hd):
    """A FITTED ship (19.18.5): mounts a weapon each (mount_ok, one gauge
    weapon) or EMPTY or the stock, upgrades that weapon takes, utilities,
    the SHIELD's and PLANT's upgrades; and in the hold a weapon or two, a
    utility and an UPGRADED INSTANCE (its ARMOURY entry)."""
    c = RS.CLASSES[k]
    upg = [0] * 8
    for n in (0, 1):
        r = rnd.random()
        ws = [w for w in range(1, RS.W_N) if RS.mount_ok(k, n, w)]
        if r < 0.5 and ws:
            w = rnd.choice(ws)
            other = RS.mount_fit(k, 1 - n, parts[1 - n])
            if RS.gauge_ok(k, [(w, (0, 0), None), other]):
                parts[n] = w
                st = [x for x in range(1, 13) if RS.up_fits(w, x)]
                for j in range(rnd.randint(0, 2)):
                    x = rnd.choice(st)
                    if all(u >> 4 != x for u in upg[2 * n:2 * n + 2]):
                        upg[2 * n + j] = x << 4 | rnd.randint(1, RS.UP_CAP.get(x, 3))
        elif r < 0.6:
            parts[n] = RS.W_EMPTY
    upg[4] = rnd.choice((0, 0x12, 0x23))
    upg[6] = rnd.choice((0, 0x11, 0x23))
    util = [rnd.choice([0, 0, RS.U_EMPTY] + [u for u in range(1, RS.U_N) if RS.util_ok(k, q, u)])
            if q < c['uslots'] else 0 for q in (0, 1)]
    arm = [RS.ARM_EMPTY] * RS.ARMOURY_N
    mask = c['mask']
    for it in (RS.weapon_item(rnd.randrange(1, RS.W_N - 1)), RS.util_item(rnd.randrange(1, RS.U_N)),
               RS.weapon_item(RS.W_FLINT)):
        if rnd.random() < 0.6:
            h[:], _ = RS.hold_put(h, mask, hd, it, 1)
    if rnd.random() < 0.6:
        w = rnd.choice([1, 2, 3, 5, 6])
        e = rnd.randrange(RS.ARMOURY_N)
        arm[e] = (w, 0x11, 0x81 if RS.up_fits(w, 8) else 0,     # (and ROUNDS:
                  rnd.choice((0, 1, RS.WEAPONS[w]['rack'], 3 * RS.WEAPONS[w]['rack'] + 1)))   # RR_ABI 88)
        h[:], _ = RS.hold_put(h, mask, hd, RS.I_ARMOURY + e, 1)
    if rnd.random() < 0.7:          # (19.18.5.1, 2026-12-11) a PART in the
        h[:], _ = RS.hold_put(h, mask, hd, RS.part_item(rnd.randrange(1, RS.PART_N)), 1)   # hold: FIT
    f = Fit(parts)
    f.upg, f.util, f.arm = tuple(upg), tuple(util), tuple(arm)
    # (REGULUS-SPEC 20.16) THE TALKS' LASTING COSTS on some: a tracker, a
    # jammed slot or two - the panel's TRK and JAM lines, the derivation's
    # none (out of the case's own draws: the stream after it is unmoved)
    f.talkx = (0, 1, 4, 8, 5, 12, 0, 13)[(upg[4] ^ upg[6] ^ util[0] ^ k) & 7]
    # (12.7.5.2) THE DRIVE's grades on some, a hostile nibble now and then
    # (the last draw of the case: the stream before it is unmoved)
    f.dup = rnd.choice((0, 0, 0x01, 0x03, 0x20, 0x31, 0x12, 0x33, 0x4F, 0xC2))
    return f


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
    tag = "%s %s %s" % (form, RS.CLASS_NAMES[k], RS.hold_view(h, hmask(k, parts), hd)[0][:3])
    s.cells = []
    s.open(K["RRMO_HOLD"])
    m = hmask(k, parts)
    check(sorted(s.cells) == [i for i in range(RS.CELLS) if m >> i & 1],
          "%s: the open drew cells %r, the mask's %r" % (tag, sorted(s.cells),
                                                       [i for i in range(RS.CELLS) if m >> i & 1]))
    ok = cmp_panel(s, RS.inv_panel(v, form), "%s: the panel" % tag)
    t, _ = RS.inv_title(v, 0, form)
    ok &= check(s.title() == t, "%s: the title %r, rrship %r" % (tag, s.title(), t))
    mask = hmask(k, parts)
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
        # THE DERIVED SHIP handed to FLT (RRSL_PSTAT, RRST_DSTAT, RR_ABI 72):
        # derive_ship - the record's fit, upgrades and parts, the hold's cargo
        if True:
            want = RS.derive_ship(RS.run_ship(run), RS.run_cargo(run))
            ok &= check(s.state(K["RRST_DSTAT"], len(want)) == want and
                        s.mu.mem_read((SCENE << 4) + K["RRSL"] + K["RRSL_PSTAT"], 1)[0] == 1,
                        "%s: eject %d: the derived block for FLT, RRSL_PSTAT" % (tag, i))
        ok &= check(s.detail() == RS.inv_ejected(vv['hold'][i][1], it, form, vv.get('arm')),
                    "%s: after the eject %r" % (tag, s.detail()))
        vv = view(run)
        ok &= cmp_panel(s, RS.inv_panel(vv, form), "%s: the panel after ejecting %d" % (tag, i))
    # THE POPUP (19.18.14): D on every cell - the panel as rrship.inv_popup
    # says, the foot's own line, and D again puts back EVERY BYTE it covered
    s.poke(K["RRST_RUN3"], r3)
    v = view(r3)
    ok &= popups(s, v, form, tag, [i for i in range(RS.CELLS) if mask >> i & 1], 0)
    # N takes a question back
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
    s.setb("st_pg", 1)
    rows = []
    for r in range(len(RS.ship_page(v, form))):
        s.mu.mem_write((MOD << 4) + s.E["st_t3"], struct.pack("<H", r))
        s.near("st_pgline")
        rows.append(s.b("st_tb", W).decode("latin-1"))
    sarm = [t.split()[1] for t in rows if t.startswith("ARMOUR")]
    s.setb("st_tab", 0)
    s.setb("st_pg", 0)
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
    d = RS.fit_view(k, sh['parts'], sh['upg'])[0]
    want_b = {RS.BODY_ROWS[form] - 4: (sh['shield'], d['shield_max']),
              RS.BODY_ROWS[form] - 3: (sh['energy'], d['energy_max'])}
    nsl = len(RS.slot_list(v))
    for tab, cur in [(1, 0)] + [(2, c_) for c_ in range(nsl)]:
        s.setb("st_tab", tab)
        s.setb("st_pg", tab)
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
            if tab == 2 and r < nsl:        # the cursor: its slot's label
                ta = s.b("st_ta", 7)
                sel = attr(R["BG"], R["HOT"])
                ok &= check((r == cur) == all(a_ == sel for a_ in ta),
                            "%s %s: PARTS' row %d with the cursor on %d: %r"
                            % (form, RS.CLASS_NAMES[k], r, cur, ta))
    s.setb("st_tab", 2)                 # (19.18.14) PARTS' popup, every slot
    s.setb("st_pg", 2)
    s.near("st_foot")
    ok &= popups(s, v, form, "%s %s PARTS" % (form, RS.CLASS_NAMES[k]), list(range(nsl)), 2)
    s.setb("st_tab", 2)                 # the arrows move PARTS' cursor, and
    s.setb("st_pg", 2)
    s.setb("st_pcur", 0)                # stop at the ends
    for key, want_c in (("down", 1), ("down", 2), ("up", 1), ("up", 0), ("up", 0)):
        s.key(key)
        ok &= check(s.b("st_pcur", 1)[0] == want_c, "%s: PARTS' cursor after %s: %d, want %d"
                    % (form, key, s.b("st_pcur", 1)[0], want_c))
    return ok


POPUPS = [0, 0]


def card(s):
    """Both pages' bytes (CGA's one, a lone Hercules' two)."""
    return bytes(s.mu.mem_read(CARD << 4, 0x10000))


ENTERS = [0, 0]     # popups opened by ENTER, closed by ENTER
QTYS = [0, 0, 0]    # (19.18.15) sales of part of a stack, buys of more than
                    # one unit, REARMs of less than all


def popups(s, v, form, tag, where, tab, st=None):
    """THE INVENTORY'S POPUP (19.18.14) on each of `where` (cells on the HOLD
    tab or SELL's grid, slots on PARTS): ENTER (D until 19.12.2) opens
    rrship.inv_popup's panel or nothing, the icon it says, the popup's foot;
    Esc, an unbound key (D), or - on the inventory, where it only closes -
    Enter closes it with the card's page 0 as it was before, byte for byte."""
    ok = True
    W = RS.body_w(form)
    vs = 0 if form == "herc" else 0x800 * 16    # (page 0: RRG_VSEG)
    for n, i in enumerate(where):
        s.setb("st_cur" if tab == 0 else "st_pcur", i)
        want = RS.inv_popup(v, form, tab, cell=i if tab == 0 else None, cur=i, st=st)
        before = card(s)
        f0 = s.foot()
        # ENTER, where rrship.pop_opens says it opens (every place here)
        ent = RS.pop_opens("ENTER", st is not None, tab)
        s.key("enter")
        up = s.b("st_popu", 1)[0]
        if want is None:
            ok &= check(up == 0 and card(s) == before, "%s: %s on %d opened a popup for nothing"
                        % (tag, "ENTER" if ent else "D", i))
            continue
        ENTERS[0] += ent
        POPUPS[0] += 1
        rows = [s.row("st_cpop", W, r)[0] for r in range(RS.PANEL_ROWS)]
        kn = "ENTER" if ent else "D"
        ok &= check(up == 1 and rows == want[1], "%s: %s on %d: the popup %r, rrship %r" % (tag, kn, i, rows, want[1]))
        ok &= check(s.b("st_picon", 1)[0] == want[0], "%s: %s on %d: the icon %d, rrship %d"
                    % (tag, kn, i, s.b("st_picon", 1)[0], want[0]))
        ok &= check(ent and s.foot() == RS.foot(station=st is not None, pop=True),
                    "%s: the popup's foot %r" % (tag, s.foot()))
        cl = ("esc", "d", "enter")[n % 3]
        if cl == "enter" and not RS.pop_closes_only("ENTER", st is not None):
            cl = "esc"
        ENTERS[1] += cl == "enter"
        s.key(cl)
        after = card(s)
        bad = [a for a in range(len(before)) if before[a] != after[a] and (form == "herc" or a >= vs)]
        bad = [a for a in bad if form != "herc" or a < 0x8000]
        ok &= check(s.b("st_popu", 1)[0] == 0 and not bad and s.foot() == f0,
                    "%s: the popup's close on %d left %d bytes of the card changed (first %r), the foot %r"
                    % (tag, i, len(bad), bad[:1], s.foot()))
        POPUPS[1] += not bad
    return ok


SYSTEMS = []        # (system record bytes, its station POIs) - generated


def systems(rnd, n=24):
    """Generated systems (rrgal.generate) of every tier and faction: the
    records the station tests dock in."""
    import rrgal as G
    import rrnav as N
    while len(SYSTEMS) < n:
        t = rnd.randint(0, RS.TIER_MAX)
        sy = G.generate(G.context(rnd.randint(0, 0xFFFF), t, rnd.choice((0, 1, 2, 3, 4)),
                                  fuel=rnd.choice((0, G.JSTOCK2, G.JSTOCK2))))  # (27.5: fuel nodes)
        b = G.system_bytes(sy)
        assert len(b) <= 512
        SYSTEMS.append((b, [i for i, p in enumerate(sy['pois']) if p['kind'] == N.K_STATION]))


def dock(s, sysb, spoi, node, home, svc, stands=None):
    """The station STN opens on: the system record at RRST_SYS, the link's
    RRSL_STN and RRSL_SVC, the run's node and home -> rrship's record.
    `stands` (REGULUS-SPEC 24.10, M4R): IN A RUN (RRSNF_RUN set) with these
    six STANDING bytes - else the six 0 and the run flag left as it is"""
    s.poke(K["RRST_RUN"] + K["RRRN_STAND"], bytes(stands or 6))  # (none: 0, so
    if stands is not None:                     # a later run-flagged dock reads 0)
        fl = s.state(K["RRST_SCEN"] + K["RRSN_FLAGS"], 1)[0]
        s.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [fl | K["RRSNF_RUN"]])
    s.poke(K["RRST_SYS"], bytes(sysb).ljust(512, b"\0"))
    s.poke(K["RRST_RUN"] + 6, bytes([node]))
    s.poke(K["RRST_RUN"] + K["RRRN_GAL"] + 1, bytes([home]))
    s.mu.mem_write((SCENE << 4) + K["RRSL"] + K["RRSL_STN"], bytes([spoi]))
    s.mu.mem_write((SCENE << 4) + K["RRSL"] + K["RRSL_SVC"], bytes([svc]))
    run = s.state(K["RRST_RUN"], K["RRRN_SIZE"])      # (28.14: HERE's trade)
    st = RS.with_link(RS.sys_station(sysb, spoi, node, home, stands, run=run), svc)
    inrun = bool(s.state(K["RRST_SCEN"] + K["RRSN_FLAGS"], 1)[0] & K["RRSNF_RUN"])
    return dict(st, broom=RS.back_hint(st, run, sysb, inrun))    # (28.11.3: st_kbh's)


TRADED = [0, 0]         # (28.5) buys and sales of a trade good, their records held


def traded(s, st, it, delta, what):
    """(28.5) a trade good bought (delta < 0) or sold: the guest's trade
    records equal rrship.here_deal's; -> the host's record with the market
    made again from them"""
    if not st.get('trade') or it not in st['trade'] or not delta:
        return st, True
    run, sysb = st['_ctx']
    wrun = RS.here_deal(run, sysb, st['poi'], it, delta)
    g = s.state(K["RRST_RUN"] + K["RRRN_TRADE"], 64)
    ok = check(g == RS.trade_tbl(wrun), "%s: the trade records after %+d %s: %s, rrship %s"
               % (what, delta, RS.ITEMS[it]['name'], g.hex(), RS.trade_tbl(wrun).hex()))
    TRADED[delta > 0] += 1
    return RS.with_trade(st, wrun, sysb), ok


def records(s, rnd):
    """THE STATION RECORD (st_srec) equals rrship.sys_station's - the
    services, the level and the units, the stock, the name - over generated
    systems: every station of each, the first (RRSL_STN 0), a POI that is
    no station, the home's first station, and the link's own services -
    and (REGULUS-SPEC 24.10, M4R) most IN A RUN with random STANDING, the
    level moved by the station's faction's"""
    n = moved = 0
    fl0 = s.state(K["RRST_SCEN"] + K["RRSN_FLAGS"], 1)[0]
    s.setb("st_scr", 1)
    for sysb, sts in SYSTEMS:
        for spoi in [0] + [i + 1 for i in sts] + [1]:
            for home in (0, 1):
                svc = rnd.choice((0, 0, RS.SVC_REPAIR, RS.SVC_REFUEL | RS.SVC_REARM))
                node = 5
                stands = (None if rnd.random() < 0.3 else      # (24.10: in a run,
                          [rnd.randrange(-16, 16) & 255 for _ in range(6)])  # standing)
                st = dock(s, sysb, spoi, node, node if home else 9, svc, stands)
                s.near("st_srec")
                n_ = s.b("st_stkn", 1)[0]
                got = dict(svc=s.b("st_svc", 1)[0], lvl=struct.unpack("<H", s.b("st_lvl", 2))[0],
                           stock=list(s.b("st_stk", min(n_, RS.STOCK_N))),
                           name=s.b("st_sname", 10).split(b"\0")[0].decode("latin-1"),
                           units=list(struct.unpack("<5H", s.b("st_uhull", 10))),
                           jamt=s.b("st_jamt", 1)[0])
                want = dict(svc=st['svc'], lvl=st['level'], stock=st['stock'], name=' ' + st['name'],
                            jamt=st['jamt'],
                            units=[RS.price(st, RS.STN_NUM[k]) for k in
                                   ('repair_hull', 'repair_cell', 'flare', 'jfuel', 'sfuel')])
                check(got == want, "the station record of system %04X, RRSL_STN %d, home %d, "
                      "standing %r: %r, rrship %r" % (struct.unpack_from("<H", sysb, 10)[0], spoi,
                                                      home, stands, got, want))
                moved += stands is not None and st['level'] != RS.STN_NUM['level'][st['tier']]
                n += 1
    s.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [fl0])     # (the run flag as found)
    dock(s, SYSTEMS[0][0], 0, 5, 9, 0)
    check(moved > n // 4, "24.10: %d of %d station records with their level moved by "
          "standing" % (moved, n))
    return n


def crossing(s, rnd, n=160):
    """(REGULUS-SPEC 19.18.16.2, the owner 2026-12-16) BUY AND SELL NEVER
    CROSS, on the guest: docked IN A RUN at stations of every tier with
    random STANDING (the dockable -7..15; a third of them trusted, where
    the floor binds), [st_spct] is rrship.sell_eq's, and for every
    equipment item st_iprice (the ask) and st_sunit (the sale) are
    rrship.item_price's and sell_price's - and over all of them each
    item's dearest sale is under its cheapest buy. -> the docks made"""
    from unicorn.x86_const import UC_X86_REG_AX
    lo, hi, floored, n_ = {}, {}, 0, 0
    fl0 = s.state(K["RRST_SCEN"] + K["RRSN_FLAGS"], 1)[0]
    s.setb("st_scr", 1)
    for _ in range(n):
        sysb, sts = rnd.choice([x for x in SYSTEMS if x[1]])
        sv = [rnd.randrange(12, 16) if rnd.random() < 0.35 else rnd.randrange(-7, 16) for _ in range(6)]
        st = dock(s, sysb, rnd.choice(sts) + 1, 5, 9, 0, [x & 255 for x in sv])
        st.pop('trade', None)           # (equipment: no role prices it)
        s.near("st_srec")
        got = s.b("st_spct", 1)[0]
        if not check(got == RS.sell_eq(st), "standing %r at %r: [st_spct] %d, rrship.sell_eq %d"
                     % (sv, st['name'], got, RS.sell_eq(st))):
            break
        for it in range(RS.I_EQ0, RS.I_EQ1):
            v = RS.ITEMS[it]['value']
            s.near("st_iprice", ax=v, bx=it)
            b = s.mu.reg_read(UC_X86_REG_AX)
            s.near("st_sunit", bx=it)
            p = s.mu.reg_read(UC_X86_REG_AX)
            wb, wp = RS.item_price(st, it), RS.sell_price(st, it)
            if not check((b, p) == (wb, wp), "%s at %r (tier %d, level %d, standing %r): asks %d pays %d, "
                         "rrship %d %d" % (RS.ITEMS[it]['name'], st['name'], st['tier'], st['level'], sv,
                                           b, p, wb, wp)):
                break
            floored += wb == v * RS.STN_NUM['buy_floor'] // 100 and v
            lo[it] = min(lo.get(it, b), b)
            hi[it] = max(hi.get(it, p), p)
        n_ += 1
    s.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [fl0])
    dock(s, SYSTEMS[0][0], 0, 5, 9, 0)
    cross = [RS.ITEMS[it]['name'] for it in lo if RS.ITEMS[it]['value'] and hi[it] >= lo[it]]
    check(not cross, "19.18.16.2: these sell for their cheapest buy or more: %r" % cross[:6])
    check(floored > 20, "19.18.16.2: the buy floor met %d times - too rarely to say anything" % floored)
    return n_


def consumables(rnd, r3, k):
    """The ship's racks, reserves, flares and tanks somewhere between empty
    and full - or all full, nothing to buy (the services' cases)."""
    b = bytearray(r3)
    sh = RS.ship_unpack(bytes(b[26:26 + RS.SHIP_SIZE]))
    c = RS.CLASSES[k]
    if rnd.random() < 0.25:
        v = RS.run_view(bytes(b))
        for f, need, _ in RS.rearm_list(v):
            if f.startswith("rack"):
                sh['ammo'][int(f[-1])] += need
            elif f.startswith("rsv"):
                sh['rsv'][int(f[-1])] += need
        sh.update(flares=c['flares'], jfuel=c['jtank'], sfuel=c['stank'])
    else:
        sh['ammo'] = [rnd.randint(0, x) for x in sh['ammo']]
        sh['rsv'] = [rnd.randint(0, x) for x in sh['rsv']]
        sh.update(flares=rnd.randint(0, c['flares']), jfuel=rnd.randint(0, c['jtank']),
                  sfuel=rnd.randint(0, c['stank']))
    b[26:26 + RS.SHIP_SIZE] = RS.ship_pack(sh)
    return bytes(b)


def station(s, c, form, svc=0, rnd=None):
    rnd = rnd or random.Random(1)
    k, h, hd, cr, hull, route, parts = c
    r3 = consumables(rnd, run3(k, h, cr, hull, hd, route, parts), k)
    setup(s, r3)
    sysb, sts = rnd.choice(SYSTEMS)
    spoi = rnd.choice([0] + [i + 1 for i in sts])
    home = rnd.random() < 0.3
    st = dock(s, sysb, spoi, 3, 3 if home else 7, svc)
    v = view(r3)
    tag = "%s %s station %r svc %02X" % (form, RS.CLASS_NAMES[k], st['name'], st['svc'])
    s.open(K["RRMO_STATION"])
    ok = check(s.foot() == RS.foot(station=True, broom=st['broom']), "%s: the foot %r" % (tag, s.foot()))
    ok &= check(s.title() == RS.stn_title(v, st, form), "%s: the title %r, rrship %r"
                % (tag, s.title(), RS.stn_title(v, st, form)))
    for sel in range(len(RS.STN_MENU)):
        s.sel(sel)
        s.setb("st_foc", 0)
        s.near("st_panel")
        s.near("st_detail")
        ok &= cmp_panel(s, RS.stn_panel(v, st, sel, form), "%s: entry %d" % (tag, sel))
        ok &= check(s.detail() == RS.stn_detail(v, st, sel, None, form),
                    "%s: entry %d's line %r, rrship %r" % (tag, sel, s.detail(),
                                                         RS.stn_detail(v, st, sel, None, form)))
        s.near("st_foot")                   # (19.18.15: a live REARM's keys)
        want = RS.foot(station=True, arm=sel == RS.M_REARM and RS.stn_entry(v, st, sel)[0], broom=st['broom'])
        ok &= check(s.foot() == want, "%s: entry %d's foot %r, rrship %r" % (tag, sel, s.foot(), want))
    # (19.18.14) THE POPUP on SELL's grid: the goods' prices are this station's
    s.setb("st_foc", 1)
    s.near("st_foot")
    msk = hmask(k, c[6])
    ok &= popups(s, v, form, tag + " SELL", [i for i in range(RS.CELLS) if msk >> i & 1], 0, st=st)
    s.setb("st_foc", 0)
    # ENTER on every entry in turn (a greyed one changes nothing): the RUN
    # block is rrship.stn_take's, the link's RRSL_REFIT set by a purchase
    for sel in (RS.M_MISSIONS, RS.M_REPAIR, RS.M_REARM):
        s.sel(sel)
        s.setb("st_foc", 0)
        s.mu.mem_write((SCENE << 4) + K["RRSL"] + K["RRSL_REFIT"], b"\0")
        before = s.state(K["RRST_RUN3"], RS.RUN_SAVED)
        hd0 = v['ship']['hdmg']
        s.cells = []
        live = RS.stn_entry(v, st, sel)[0]
        q = None                            # (19.18.15) REARM's QUANTITY: LEFT
        if sel == RS.M_REARM and live and rnd.random() < 0.6:   # and RIGHT, a
            m = RS.rearm_max(v, st)         # tenth of its MAX a press
            for kk in rnd.choice((["left"] * rnd.randint(1, 12), ["left"] * 6 + ["right"] * 2,
                                  ["right", "left", "left"], ["left"] * 15 + ["right"])):
                s.key(kk)
                q = RS.qty_key(q, kk[0], m, RS.rearm_step(m))
                ok &= check(s.detail() == RS.stn_detail(v, st, sel, None, form, q)
                            and s.panel(10)[0].strip() == '%d' % RS.stn_entry(v, st, sel, None, q)[2],
                            "%s: REARM's %s: the line %r NEW %r, rrship %r" % (
                                tag, kk, s.detail(), s.panel(10)[0].strip(),
                                RS.stn_detail(v, st, sel, None, form, q)))
            QTYS[2] += q < m
        s.key("enter")
        v2 = RS.stn_take(v, st, sel, None, q)
        g = s.state(K["RRST_RUN3"], RS.RUN_SAVED)
        gs = RS.ship_unpack(g[26:26 + RS.SHIP_SIZE])
        gv = (struct.unpack_from("<I", g, 66)[0], gs['hull'], gs['hdmg'], gs['brk'], gs['ammo'], gs['rsv'],
              gs['flares'], gs['jfuel'], gs['sfuel'])
        ws = v2['ship']
        wv = (v2['credits'], ws['hull'], ws['hdmg'], ws['brk'], ws['ammo'], ws['rsv'], ws['flares'],
              ws['jfuel'], ws['sfuel'])
        ok &= check(gv == wv, "%s: ENTER on %s: %r, rrship %r" % (tag, RS.STN_MENU[sel], gv, wv))
        refit = s.mu.mem_read((SCENE << 4) + K["RRSL"] + K["RRSL_REFIT"], 1)[0]
        ok &= check(refit == (1 if live else 0) and (live or g == before),
                    "%s: ENTER on %s (live %d): RRSL_REFIT %d" % (tag, RS.STN_MENU[sel], live, refit))
        if sel == RS.M_REPAIR and live:
            ok &= check(sorted(s.cells) == [i for i in range(RS.CELLS) if hd0 >> i & 1 and not ws['hdmg'] >> i & 1],
                        "%s: REPAIR redrew cells %r" % (tag, sorted(s.cells)))
        v = view(bytes(g))
        s.near("st_panel")                  # ...and the panel after it
        ok &= cmp_panel(s, RS.stn_panel(v, st, sel, form, None, q), "%s: after ENTER on %s" % (tag, RS.STN_MENU[sel]))
    # SELL every cell, in turn (where there is a market)
    g = s.state(K["RRST_RUN3"], RS.RUN_SAVED)
    v = view(bytes(g))
    if not st['svc'] & RS.SVC_MARKET:
        mask = hmask(k, c[6])

        def qstart(what):               # (19.18.15) SELL's quantity at its
            cu = s.b("st_cur", 1)[0]    # start: the stack's MAX (0FFFFh, held
            n = v['hold'][cu][1]        # to the stack by the detail's clamp)
            sold = RS.stn_detail(v, st, RS.M_SELL, cu, form).split()[:1] == ['SELL']
            got = struct.unpack("<H", s.b("st_qty", 2))[0]
            return check(got == (n if sold else 0xFFFF),
                         "%s: SELL's quantity after %s on %d: %d, want %d"
                         % (tag, what, cu, got, n if sold else 0xFFFF))
        s.sel(RS.M_SELL)
        s.setw("st_qty", 3)             # (a stale quantity: the entry sets its own)
        s.key("enter")
        ok &= check(s.b("st_foc", 1)[0] == 1, "%s: Enter on SELL left the menu" % tag)
        ok &= qstart("Enter")
        c0 = s.b("st_cur", 1)[0]
        for kk in ("right", "down", "left", "up"):
            s.setw("st_qty", 3)
            s.key(kk)
            if s.b("st_cur", 1)[0] != c0:
                ok &= qstart(kk)        # (a cursor's move: the new stack's MAX)
                break
        for i in range(RS.CELLS):
            if not mask >> i & 1:
                continue
            s.setb("st_cur", i)
            s.setw("st_qty", 0xFFFF)    # (as a cursor's move leaves it, 19.18.15)
            s.near("st_detail")
            ok &= check(s.detail() == RS.stn_detail(v, st, RS.M_SELL, i, form),
                        "%s: SELL's line on %d %r, rrship %r" % (tag, i, s.detail(),
                                                                RS.stn_detail(v, st, RS.M_SELL, i, form)))
            s.key("enter")              # (19.12.2: the popup first, its
            q = None                    # Enter the sale; none to show: sold -
            if s.b("st_popu", 1)[0]:    # the whole stack, SELL's start)
                n = v['hold'][i][1]     # (19.18.15) THE QUANTITY: LEFT, RIGHT
                for kk in rnd.choice((["left"] * rnd.randint(1, 12), ["left"] * 4 + ["right"],
                                      ["right", "left", "left"], [])):
                    s.key(kk)
                    q = RS.qty_key(q, kk[0], n)
                    ok &= check(s.b("st_popu", 1)[0] == 1 and
                                s.detail() == RS.stn_detail(v, st, RS.M_SELL, i, form, q) and
                                s.foot() == RS.foot(station=True, pop=True),
                                "%s: SELL's %s on %d: the popup %d, the line %r, rrship %r, the foot %r"
                                % (tag, kk, i, s.b("st_popu", 1)[0], s.detail(),
                                   RS.stn_detail(v, st, RS.M_SELL, i, form, q), s.foot()))
                    new = RS.stn_entry(v, st, RS.M_SELL, i, q)[2]
                    ok &= check(s.panel(10)[0].strip() == ('' if new is None else '%d' % new),
                                "%s: SELL's NEW %r, rrship %r" % (tag, s.panel(10)[0].strip(), new))
                s.key("enter")
            crs, hh, sold = RS.sell(v['credits'], v['hold'], i, st, v.get('arm'), q)
            QTYS[0] += sold and 1 < RS.qty_clamp(q, v['hold'][i][1]) < v['hold'][i][1]
            g = s.state(K["RRST_RUN3"], RS.RUN_SAVED)
            ok &= check(struct.unpack_from("<I", g, 66)[0] == crs and RS.hold_of(g[72:136]) == hh,
                        "%s: SELL %d: credits %d, rrship %d" % (tag, i, struct.unpack_from("<I", g, 66)[0], crs))
            it0, n0 = v['hold'][i]
            nleft = hh[i][1] if hh[i][0] == it0 else 0
            st, tok = traded(s, st, it0, (n0 - nleft) if sold else 0, tag)
            ok &= tok
            v = view(bytes(g))
    s.setb("st_foc", 0)
    s.sel(RS.M_LEAVE)
    s.key("enter")
    ok &= check(any((a >> 8) == K["RRSV_MODEREQ"] for a in s.svc),
                "%s: LEAVE asked for no mode" % tag)
    return ok


REFUELS = [0, 0, 0]


def refuel(s, c, form, rnd):
    fl = s.state(K["RRST_SCEN"] + K["RRSN_FLAGS"], 1)[0]
    try:
        return _refuel(s, c, form, rnd)
    finally:                            # (the run's flag off again: the other
        s.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [fl])  # rows' st_dock)


def _refuel(s, c, form, rnd):
    """REFUEL's PAGE and the STOCK (19.18.10, RR_ABI 83): in a run, the
    stations' run records random with this station's lanes sold among
    them; Enter on REFUEL opens the page with refuel_fill's amounts; every
    key (Up, Down, Left, Right, F) leaves the rows, the cursor, the detail
    line, the foot and NEW rrship.refuel_page / refuel_entry's; Enter buys
    refuel_take's - the bank, the tanks, the records (fsold_add) - and the
    page refills; Esc back to the menu."""
    k, h, hd, cr, hull, route, parts = c
    r3 = bytearray(consumables(rnd, run3(k, list(h), rnd.choice((0, 9, 40, 300, 2500, 99999)),
                                         hull, hd, route, parts), k))
    r3[26] = 0                          # (no SET record: st_dock leaves it)
    sh_ = RS.ship_unpack(bytes(r3[26:26 + RS.SHIP_SIZE]))   # (15.10.4: the tanks are
    if sh_['jfuel'] >= RS.JTANK[k] and rnd.random() < 0.7:  # small - 3 to 6 - so a
        sh_['jfuel'] = rnd.randrange(RS.JTANK[k])           # random fill is often
        r3[26:26 + RS.SHIP_SIZE] = RS.ship_pack(sh_)        # full: room, mostly)
    setup(s, bytes(r3))
    fl = s.state(K["RRST_SCEN"] + K["RRSN_FLAGS"], 1)[0]
    s.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [fl | K["RRSNF_RUN"]])
    sysb, sts = rnd.choice([x for x in SYSTEMS if x[1]])
    spoi = rnd.choice([0] + [i + 1 for i in sts])
    home = rnd.random() < 0.5
    if home and len(sts) > 1 and rnd.random() < 0.8:    # (27.6.1: the home's stock is
        spoi = rnd.choice(sts[1:]) + 1                  # past its first station)
    st = dock(s, sysb, spoi, 3, 3 if home else 7, 0)
    tbl = bytes(RS.STNREC_BYTES)
    for _ in range(rnd.randrange(RS.STNREC_N + 3)):
        tbl = RS.fsold_add(tbl, rnd.randrange(32), rnd.randrange(16), rnd.randrange(4))
    if rnd.random() < 0.7:
        tbl = RS.fsold_add(tbl, 3, st['poi'], rnd.randrange(16))
    s.poke(K["RRST_RUN"] + K["RRRN_STNS"], tbl)
    st = RS.with_sold(st, RS.fsold_get(tbl, 3, st['poi']))
    v = view(bytes(r3))
    tag = "%s %s REFUEL at %r (stock %d, left %d)" % (form, RS.CLASS_NAMES[k], st['name'], st['jamt'], st['jrem'])
    s.open(K["RRMO_STATION"])
    tbl = RS.greet(tbl, 3, st['poi'])   # (DOCKED is GREETED: st_dock, REGULUS-SPEC 20.7)
    ok = check(s.state(K["RRST_RUN"] + K["RRRN_STNS"], len(tbl)) == tbl,
               "%s: the open greets the station: %s, rrship %s" % (
                   tag, s.state(K["RRST_RUN"] + K["RRRN_STNS"], len(tbl)).hex(), tbl.hex()))
    ok &= check(s.b("st_jrem", 1)[0] == st['jrem'], "%s: st_jrem %d" % (tag, s.b("st_jrem", 1)[0]))
    s.sel(RS.M_REFUEL)
    s.setb("st_foc", 0)
    s.key("enter")
    live = RS.stn_entry(v, st, RS.M_REFUEL)[0]
    if not live:
        return check(s.b("st_foc", 1)[0] == 0, "%s: Enter on a greyed REFUEL opened its page" % tag) & ok
    REFUELS[0] += 1
    W = RS.body_w(form)
    sel_a = attr(R["BG"], R["HOT"])
    cur, (ja, sa) = 0, RS.refuel_fill(v, st)

    def page(what):
        good = True
        for r, (t, inv) in enumerate(RS.refuel_page(v, st, form, cur, ja, sa)):
            gt, ga = s.row("st_cpg", W, r)
            if gt != t:
                return check(False, "%s %s: row %d %r, rrship %r" % (tag, what, r, gt, t))
            want = [inv is not None and inv[0] <= i < inv[1] for i in range(W)]
            if [a == sel_a for a in ga] != want:
                return check(False, "%s %s: row %d's cursor %r, rrship %r" % (tag, what, r, list(ga), inv))
        d = RS.refuel_detail(v, st, form, cur, ja, sa)
        good &= check(s.detail() == d, "%s %s: the line %r, rrship %r" % (tag, what, s.detail(), d))
        f = RS.REF_FOOT
        f = (' ' * ((RS.FOOT_W - len(f)) // 2) + f).ljust(RS.FOOT_W)
        good &= check(s.foot() == f, "%s %s: the foot %r" % (tag, what, s.foot()))
        new = RS.refuel_entry(v, st, cur, ja, sa)[2]
        pn = s.panel(10)[0].strip()       # (19.14.5: CR>NEW, the bank, NEW)
        good &= check(pn == ('' if new is None else '%d' % new), "%s %s: NEW %r, rrship %r" % (tag, what, pn, new))
        return good
    ok &= page("open")
    for n in range(rnd.randrange(4, 14)):
        key = rnd.choice(("up", "down", "left", "right", "right", "f", "enter"))
        s.mu.mem_write((SCENE << 4) + K["RRSL"] + K["RRSL_REFIT"], b"\0")
        s.key(key)
        if key == "enter":
            v2, lanes = RS.refuel_take(v, st, ja, sa)
            if lanes:
                tbl = RS.fsold_add(tbl, 3, st['poi'], lanes)
                REFUELS[2] += 1
            bought = v2 is not v
            REFUELS[1] += bought
            v = v2
            st = RS.with_sold(st, RS.fsold_get(tbl, 3, st['poi']))
            if bought:                  # (refilled after a purchase only)
                ja, sa = RS.refuel_fill(v, st)
            g = s.state(K["RRST_RUN3"], RS.RUN_SAVED)
            gs = RS.ship_unpack(g[26:26 + RS.SHIP_SIZE])
            gv = (struct.unpack_from("<I", g, 66)[0], gs['jfuel'], gs['sfuel'],
                  s.state(K["RRST_RUN"] + K["RRRN_STNS"], RS.STNREC_BYTES))
            wv = (v['credits'], v['ship']['jfuel'], v['ship']['sfuel'], tbl)
            ok &= check(gv == wv, "%s: Enter %d: %r, rrship %r" % (tag, n, gv, wv))
            refit = s.mu.mem_read((SCENE << 4) + K["RRSL"] + K["RRSL_REFIT"], 1)[0]
            ok &= check(refit == bought, "%s: Enter %d: RRSL_REFIT %d (bought %d)" % (tag, n, refit, bought))
        else:
            cur, ja, sa = RS.refuel_key(v, st, cur, ja, sa, {"up": "u", "down": "d", "left": "l",
                                                            "right": "r", "f": "f"}[key])
        if not page("key %d (%s)" % (n, key)):
            return False
    s.key("esc")
    return check(s.b("st_foc", 1)[0] == 0, "%s: Esc left the page's focus" % tag) & ok


def outfit(s, c, form, rnd):
    """OUTFIT (19.18.5) at a home station (every service): every slot's
    page, form cursor, detail line, foot and NEW equal rrship.outfit_page,
    outfit_detail, outfit_foot, outfit_entry; then live rows taken, the RUN
    block - the ship's mounts, upgrades, utilities, racks, the hold, the
    ARMOURY, the bank - rrship.outfit_take's, and RRSL_REFIT set."""
    k, h, hd, cr, hull, route, parts = c
    r3 = consumables(rnd, run3(k, list(h), max(cr, rnd.choice((300, 2500, 99999))), hull, hd, route, parts), k)
    setup(s, r3)
    sysb, sts = rnd.choice([x for x in SYSTEMS if x[1]])
    st = dock(s, sysb, 0, 3, 3, 0)
    v = view(r3)
    tag = "%s %s OUTFIT" % (form, RS.CLASS_NAMES[k])
    s.open(K["RRMO_STATION"])
    s.sel(RS.M_OUTFIT)
    s.key("enter")
    W = RS.body_w(form)
    sel_a = attr(R["BG"], R["HOT"])
    ok = True

    def page(cur, fcur, what):
        good = True
        for r, (t, inv) in enumerate(RS.outfit_page(v, st, form, cur, fcur)):
            gt, ga = s.row("st_cpg", W, r)
            if gt != t:
                return check(False, "%s %s: row %d %r, rrship %r" % (tag, what, r, gt, t))
            want = [inv is not None and inv[0] <= i < inv[1] for i in range(W)]
            if [a == sel_a for a in ga] != want:
                return check(False, "%s %s: row %d's cursor %r, rrship %r" % (tag, what, r, list(ga), inv))
        ic = RS.outfit_panel(v, st, form, cur, fcur)[0]     # (19.18.13: the panel's icon)
        good &= check(s.b("st_picon", 1)[0] == ic, "%s %s: the panel's icon %d, rrship %d"
                      % (tag, what, s.b("st_picon", 1)[0], ic))
        d = RS.outfit_detail(v, st, form, cur, fcur)
        good &= check(s.detail() == d, "%s %s: the line %r, rrship %r" % (tag, what, s.detail(), d))
        f = RS.outfit_foot(v, st, cur, fcur)
        good &= check(s.foot() == f, "%s %s: the foot %r, rrship %r" % (tag, what, s.foot(), f))
        sl = RS.slot_list(v, True)[cur]
        new = RS.outfit_entry(v, st, sl, RS.outfit_sel(v, st, sl, fcur))[2] if fcur is not None else None
        pn = s.panel(10)[0].strip()       # (19.14.5: CR>NEW, the bank, NEW)
        good &= check(pn == ('' if new is None else '%d' % new), "%s %s: NEW %r, rrship %r" % (tag, what, pn, new))
        return good

    sls = RS.slot_list(v, True)
    takes = 0
    for cur in range(len(sls)):
        if cur:
            s.key("down")
        ok &= page(cur, None, "slot %d" % cur)
        sl = sls[cur]
        nsel = sum(1 for r in RS.outfit_rows(v, st, sl) if r[0] in RS.O_PICK)
        if not nsel:
            continue
        s.key("enter")
        fc = 0
        for f in range(nsel):
            if f:
                s.key("down")
            fc = f
            ok &= page(cur, f, "slot %d row %d" % (cur, f))
        for _ in range(3):
            nsel = sum(1 for r in RS.outfit_rows(v, st, sl) if r[0] in RS.O_PICK)
            lives = [f for f in range(nsel) if RS.outfit_entry(v, st, sl, RS.outfit_sel(v, st, sl, f))[0]]
            if not lives or s.b("st_foc", 1)[0] != 4:
                break
            f = rnd.choice(lives)
            while fc < f:
                s.key("down")
                fc += 1
            while fc > f:
                s.key("up")
                fc -= 1
            s.mu.mem_write((SCENE << 4) + K["RRSL"] + K["RRSL_REFIT"], b"\0")
            row = RS.outfit_sel(v, st, sl, f)
            KINDS[row[0]] = KINDS.get(row[0], 0) + 1
            if sl in RS.SL_PART and row[0] in (RS.O_FIT, RS.O_REMOVE, RS.O_SELL):
                PARTK[row[0]] = PARTK.get(row[0], 0) + 1    # (19.18.5.1: a PART slot)
            if sl == RS.SL_DRIVE and row[0] == RS.O_UP:
                KINDS['drive'] = KINDS.get('drive', 0) + 1  # (12.7.5.2)
            if row[0] == RS.O_FIT and RS.item(v['hold'][row[1]][0], v.get('arm')).get('rounds'):
                KINDS['rounds'] = KINDS.get('rounds', 0) + 1
            s.key("enter")
            v = RS.outfit_take(v, st, sl, row)
            takes += 1
            g = s.state(K["RRST_RUN3"], RS.RUN_SAVED)
            gv = RS.run_view(bytes(g))
            want = (v['credits'], v['ship']['parts'], v['ship']['upg'], v['ship']['util'], v['ship']['ammo'],
                    v['ship']['rsv'], v['hold'], [tuple(e) for e in v['arm']], v['ship'].get('dup', 0))
            got = (gv['credits'], gv['ship']['parts'], gv['ship']['upg'], gv['ship']['util'], gv['ship']['ammo'],
                   gv['ship']['rsv'], gv['hold'], gv['arm'], gv['ship']['dup'])
            ok &= check(got == want, "%s: slot %d row %d %r taken: %r, rrship %r" % (tag, cur, f, row, got, want))
            refit = s.mu.mem_read((SCENE << 4) + K["RRSL"] + K["RRSL_REFIT"], 1)[0]
            ok &= check(refit == 1, "%s: a take left RRSL_REFIT %d" % (tag, refit))
            v = dict(view(bytes(g)))
            nsel = sum(1 for r in RS.outfit_rows(v, st, sl) if r[0] in RS.O_PICK)
            fc = min(fc, nsel - 1)
            if fc < 0:
                ok &= check(s.b("st_foc", 1)[0] == 3, "%s: an empty form kept its focus" % tag)
                break
            ok &= check(s.b("st_fcur", 1)[0] == fc, "%s: the form's cursor %d after a take, want %d"
                        % (tag, s.b("st_fcur", 1)[0], fc))
            ok &= page(cur, fc, "slot %d after a take" % cur)
        if s.b("st_foc", 1)[0] == 4:
            s.key("esc")
            ok &= page(cur, None, "slot %d, Esc" % cur)
    OUTFITS[0] += takes
    s.key("esc")
    ok &= check(s.b("st_foc", 1)[0] == 0, "%s: Esc left OUTFIT's focus" % tag)
    return ok


OUTFITS = [0]
BOUGHT = [0]
WARNED = [0]         # (19.18.7, 2026-12-13) market rows met WILL NOT FIT THIS SHIP
KINDS = {}
PARTK = {}           # a part slot's FIT, REMOVE and SELL takes (19.18.5.1)


def market(s, c, form, rnd, nofit=False):
    """THE MARKET (19.18.7) at stations of every tier: BUY's page (the
    stock, its prices), each row's line, foot and NEW equal rrship's
    market_page, market_detail, market_entry; units bought until the bank
    or the hold says no - the bank and the hold rrship.market_take's.
    `nofit`: the bank made rich and the station sought (up to 40 draws)
    whose stock has a row rrship.market_entry calls MKT_NOFIT, and the
    cursor's first move made to it - so the WON'T FIT red arm meets one
    by construction rather than by the random stream's luck"""
    k, h, hd, cr, hull, route, parts = c
    cr = rnd.choice((cr, 150, 3000, 50000))
    r3 = run3(k, list(h), 50000 if nofit else cr, hull, hd, route, parts)
    setup(s, r3)
    v = view(r3)
    first = None
    for _ in range(40 if nofit else 1):
        sysb, sts = rnd.choice([x for x in SYSTEMS if x[1]])
        st = dock(s, sysb, rnd.choice(sts) + 1, 3, 3, 0)
        nf = [i for i in range(len(st['stock'])) if RS.market_entry(v, st, i)[1] == RS.MKT_NOFIT]
        if nf:
            first = rnd.choice(nf) if nofit else None
            break
    tag = "%s %s MARKET %r" % (form, RS.CLASS_NAMES[k], st['name'])
    s.open(K["RRMO_STATION"])
    s.sel(RS.M_BUY)
    live = RS.stn_entry(v, st, RS.M_BUY)[0]
    s.key("enter")
    if not live:
        return check(s.b("st_foc", 1)[0] == 0, "%s: a greyed BUY opened the market" % tag)
    W = RS.body_w(form)
    sel_a = attr(R["BG"], R["HOT"])
    ok = True

    def page(cur, what, q=1):
        for r, (t, inv) in enumerate(RS.market_page(v, st, form, cur)):
            gt, ga = s.row("st_cpg", W, r)
            if gt != t:
                return check(False, "%s %s: row %d %r, rrship %r" % (tag, what, r, gt, t))
            want = [inv is not None and inv[0] <= i < inv[1] for i in range(W)]
            if [a == sel_a for a in ga] != want:
                return check(False, "%s %s: row %d's cursor" % (tag, what, r))
        good = check(s.detail() == RS.market_detail(v, st, form, cur, q), "%s %s: the line %r, rrship %r"
                     % (tag, what, s.detail(), RS.market_detail(v, st, form, cur, q)))
        ic = RS.market_panel(v, st, form, cur)[0]           # (19.18.13: the panel's icon)
        good &= check(s.b("st_picon", 1)[0] == ic, "%s %s: the panel's icon %d, rrship %d"
                      % (tag, what, s.b("st_picon", 1)[0], ic))
        good &= check(s.foot().strip() == RS.MKT_FOOT, "%s %s: the foot %r" % (tag, what, s.foot()))
        new = RS.market_entry(v, st, cur, q)[2]
        WARNED[0] += RS.market_entry(v, st, cur, q)[1] == RS.MKT_NOFIT
        pn = s.panel(10)[0].strip()       # (19.14.5: CR>NEW, the bank, NEW)
        good &= check(pn == ('' if new is None else '%d' % new), "%s %s: NEW %r, rrship %r" % (tag, what, pn, new))
        return good

    cur = 0
    q = 1                               # (19.18.15) THE QUANTITY, 1 on a new row
    ok &= page(0, "open")
    for n_ in range(12):
        if not st['stock']:
            break
        f = rnd.randrange(len(st['stock'])) if first is None or n_ else first
        while cur < f:
            s.key("down")
            cur += 1
            q = 1
        while cur > f:
            s.key("up")
            cur -= 1
            q = 1
        for kk in rnd.choice((["right"] * rnd.randint(1, 14), ["right"] * 3 + ["left"],
                              ["left"], [], [])):
            s.key(kk)
            q = RS.qty_key(q, kk[0], RS.market_max(v, st, cur))
            ok &= page(cur, "%s to %d on row %d" % (kk, q, cur), q)
        s.key("enter")
        QTYS[1] += RS.market_entry(v, st, cur, q)[0] and RS.qty_clamp(q, RS.market_max(v, st, cur)) > 1
        live_, it_ = RS.market_entry(v, st, cur, q)[0], st['stock'][cur]
        qn = RS.qty_clamp(q, RS.market_max(v, st, cur)) if live_ else 0
        v = RS.market_take(v, st, cur, q)
        st, tok = traded(s, st, it_, -qn, tag)
        ok &= tok
        cur = max(0, min(cur, len(st['stock']) - 1))
        g = s.state(K["RRST_RUN3"], RS.RUN_SAVED)
        gv = RS.run_view(bytes(g))
        wa = [tuple(e) for e in (v.get('arm') or [RS.ARM_EMPTY] * RS.ARMOURY_N)]
        ok &= check((gv['credits'], gv['hold'], gv['arm']) == (v['credits'], v['hold'], wa),
                    "%s: a buy of row %d: %r, rrship %r" % (tag, cur, (gv['credits'], gv['hold'], gv['arm']),
                                                           (v['credits'], v['hold'], wa)))
        BOUGHT[0] += 1
        # (19.18.15) q is CLAMPED TO THE NEW MAX after every trade - the
        # draws after the buy hold st_qty to the row under the cursor (the
        # same good, its stock less, or the next once it sold out), so a
        # second Enter trades what is left rather than the old amount
        mx = RS.market_max(v, st, cur) if st['stock'] else 0
        if mx:
            q = RS.qty_clamp(q, mx)
        ok &= page(cur, "after a buy of row %d" % cur, q)
    s.key("esc")
    return ok & check(s.b("st_foc", 1)[0] == 0, "%s: Esc left the market" % tag)


LEAVES = [0]


class _Fs(object):
    def __init__(self):
        self.uprev, self.jc, self.unote, self.unoten = [0, 0], 0, 0, 0


def cockpit(s, want, nav, sx0, form):
    """THE COCKPIT WHILE DOCKED (REGULUS-SPEC 19.18.9, RR_ABI 82): st_hud's
    RRSI / RRSX cells - written at the purchase, here at st_leave's
    st_pstat - are what FLT's FRAME (rrsim.frame_publish) and NAV's
    (rrnav.fuel_inst) will write once LEAVE has put the record on the
    blocks: the values clamped, the maxima, the racks, the flares, ARM, the
    lamps (cooldowns cleared), the tanks (RRFU_SLOW as it stood)."""
    ps = want.pstat
    si = bytes(s.mu.mem_read((SCENE << 4) + K["RRSI"], K["RRSI_SIZE"]))
    sx = bytes(s.mu.mem_read((SCENE << 4) + K["RRSX"], K["RRSX_SIZE"]))
    w = {"RRSI_SHIELD": (want.pshield, ps.shield_max), "RRSI_HULL": (want.phull, ps.hull_max),
         "RRSI_ENERGY": (want.penergy, ps.energy_max)}
    ok = True
    for n, v in w.items():
        ok &= check(struct.unpack_from("<HH", si, K[n]) == v, "%s leave %d: st_hud's %s %r, want %r"
                    % (form, LEAVES[0], n, struct.unpack_from("<HH", si, K[n]), v))
    ok &= check(struct.unpack_from("<H", si, K["RRSI_SPEED"] + 2)[0] == ps.speed_max,
                "%s leave %d: st_hud's speed maximum" % (form, LEAVES[0]))
    pam = [want.pammo[n] if ps.w[n].ammo else 0xFF for n in range(2)]
    lamps = S.frame_util(want, _Fs())[0]
    got = (list(sx[K["RRSX_PAMMO"]:K["RRSX_PAMMO"] + 2]), sx[K["RRSX_PFLARE"]],
           sx[K["RRSX_PARM"]], sx[K["RRSX_UTIL"]])
    exp = (pam, want.pflare, S.stat_armour(ps), lamps)
    ok &= check(got == exp, "%s leave %d: st_hud's racks, flares, ARM, lamps %r, want %r"
                % (form, LEAVES[0], got, exp))
    o = S.nvb()
    if nav[o['FLAGS']] & 64:
        rsh = RS.run_ship(s.state(K["RRST_RUN"], RS.RUN_SAVED))
        jf = min(rsh.get('jfuel', 0), nav[o['JCAP']])
        sf = min(rsh.get('sfuel', 0), nav[o['JCAP'] + 1])
        sc = nav[o['JCAP'] + 1]
        # (17.8.2) RRFU_SLOW as it stood - dropped once the record's sub tank
        # is above NAV's (sub fuel BOUGHT: SLOW stood for NAV's old tank)
        sl = 0 if rsh.get('sfuel', 0) > nav[o['SFUEL']] else sx0[K["RRSX_FUELF"]] & K["RRFU_SLOW"]
        fl = sl | (K["RRFU_JLOW"] if jf < RS.FUEL['jlow'] else 0)     # (27.5: units)
        exp = (jf, nav[o['JCAP']], sf * 255 // sc if sc else 0, fl)
        got = tuple(sx[K["RRSX_JFUEL"]:K["RRSX_JFUEL"] + 4])
    else:
        exp = got = tuple(sx[K["RRSX_JFUEL"]:K["RRSX_JFUEL"] + 4])
        ok &= check(got == tuple(sx0[K["RRSX_JFUEL"]:K["RRSX_JFUEL"] + 4]),
                    "%s leave %d: st_hud wrote the tanks with NVF_FUEL clear" % (form, LEAVES[0]))
    ok &= check(got == exp, "%s leave %d: st_hud's tanks %r, want %r" % (form, LEAVES[0], got, exp))
    COCKPITS[0] += 1
    return ok


COCKPITS = [0]


def leave(s, form, rnd):
    """THE LEAVE (REGULUS-SPEC 19.18.6; RR_ABI 72): after OUTFIT's takes the
    record is ahead of the flight; st_leave with RRSL_REFIT 1 puts the
    DERIVED SHIP and the record's values on FLT's block - equal to
    rrship.launch_refit on the same block - and their two events into the
    ring as (0, 6) + 24 records and (0, 10) + 5 records after what it held;
    RRSL_REFIT 0, RRSL_PSTAT 0, RRSL_LAUNCH the station + 1. With REFIT 0
    the block is untouched. Called with STN's state as outfit() left it."""
    run = s.state(K["RRST_RUN"], RS.RUN_SAVED)
    blk0 = bytearray(rnd.randrange(256) for _ in range(S.STATE_SIZE))
    st = S.unpack_into(S.Rec(S.STATE), S.STATE, bytes(blk0))
    st.pstat = RS.stat_of(RS.derive(RS.run_ship(run)['cls']))
    blk0 = bytearray(S.pack(st))
    s.poke(0, blk0)
    nrec = rnd.randrange(40)
    s.poke(K["RRST_REC"], struct.pack("<HB", nrec, 0))
    s.setb("st_spoi", 2)
    refit = LEAVES[0] % 4 != 3
    s.mu.mem_write((SCENE << 4) + K["RRSL"] + K["RRSL_REFIT"], bytes([refit]))
    s.mu.mem_write((SCENE << 4) + K["RRSL"] + K["RRSL_LAUNCH"], b"\0")
    o = S.nvb()                         # THE NAV BLOCK's tanks, counting or not
    nav = bytearray(rnd.randrange(256) for _ in range(o['SIZE']))
    nav[o['FLAGS']] = (nav[o['FLAGS']] & ~64) | (64 if LEAVES[0] % 3 else 0)
    nav[o['JCAP']] = rnd.choice((30, 40, 60, 80, 120))
    nav[o['JCAP'] + 1] = rnd.choice((0, 40, 60, 80))
    s.poke(K["RRST_NAV"], nav)
    st.nav = bytes(nav)
    sx0 = bytearray(rnd.randrange(256) for _ in range(K["RRSX_SIZE"]))
    s.mu.mem_write((SCENE << 4) + K["RRSX"], bytes(sx0))
    s.mu.mem_write((SCENE << 4) + K["RRSI"], bytes(K["RRSI_SIZE"]))
    s.setb("st_live", 1)
    s.near("st_leave")
    LEAVES[0] += 1
    want = st.copy()
    ev = RS.launch_refit(want, run) if refit else []
    if refit:
        cockpit(s, want, nav, sx0, form)
    got = s.state(0, S.STATE_SIZE)
    ok = check(got == S.pack(want), "%s leave %d (refit %d): FLT's block differs from "
               "launch_refit at byte %s" % (form, LEAVES[0], refit,
                                           next((i for i in range(len(got)) if got[i] != S.pack(want)[i]), None)))
    ring = s.state(K["RRST_REC"] + K["RRSR_DATA"] + 3 * nrec, 3 * 32)
    wr = b""
    for eid, d in ev:
        wr += bytes([0, eid, 0])
        d = bytes(d) + b"\0" * (len(d) & 1)
        for j in range(0, len(d), 2):
            wr += bytes([0]) + d[j:j + 2]
    n = struct.unpack("<H", s.state(K["RRST_REC"], 2))[0]
    link = bytes(s.mu.mem_read((SCENE << 4) + K["RRSL"], K["RRSL_SIZE"]))
    ok &= check(ring[:len(wr)] == wr and n == nrec + len(wr) // 3,
                "%s leave %d: the ring's events %s, want %s" % (form, LEAVES[0], ring[:len(wr)].hex(), wr.hex()))
    ok &= check(link[K["RRSL_REFIT"]] == 0 and (link[K["RRSL_PSTAT"]] == 0 or not refit)
                and link[K["RRSL_LAUNCH"]] == 3,
                "%s leave %d: the link's REFIT %d PSTAT %d LAUNCH %d (want 0, 0, 3)"
                % (form, LEAVES[0], link[K["RRSL_REFIT"]], link[K["RRSL_PSTAT"]], link[K["RRSL_LAUNCH"]]))
    return ok


def red(img, lst, name, pat, after, new, fn):
    """A doctored image must DIFFER from rrship somewhere."""
    off, b = lst.line(pat, after)       # (the station core is STN's own
    pa = [(off, new(b))]                # source since 19.13.4)
    ok = True
    import harness
    n0 = len(harness._FAILED)
    s = Stn(img, lst, "lo", patch=pa)
    try:
        fn(s)
        refused = False
    except AssertionError:              # (the reference refusing the doctored
        refused = True                  # state outright - a part in another
    caught = refused or len(harness._FAILED) > n0   # slot's - differs too)
    del harness._FAILED[n0:]
    check(caught, "RED ARM %s: the doctored image still agrees with rrship" % name)
    return ok


def cargo(s, rnd):
    """ONLY CARGO (REGULUS-SPEC 20.5; the owner, 2026-12-08): the talk's
    `ifcargo` (st_tcargo) and `takecargo` (st_tact) on the guest equal
    rrship.hold_goods / hold_surrender over random holds of goods, weapons,
    utilities, parts and instances - a hold of only a weapon has no cargo,
    goods and a weapon hand over the goods and keep the weapon"""
    from unicorn.x86_const import UC_X86_REG_SI, UC_X86_REG_EFLAGS
    hold = K["RRST_RUN"] + K["RRRN_HOLD"]
    arm = K["RRST_RUN"] + K["RRRN_ARMOURY"]
    pool = [i for i in range(1, RS.ITEM_N) if RS.ITEMS[i]] + [RS.I_ARMOURY, RS.I_ARMOURY + 3]
    gun = RS.weapon_item(1)
    fixed = [[(gun, 1)], [(gun, 1), (RS.I_ORE, 5)], [(RS.I_ARMOURY, 1)], []]
    n = 0
    for k in range(60):
        h = fixed[k] if k < len(fixed) else [(rnd.choice(pool), rnd.randrange(1, 4))
                                             for _ in range(rnd.randrange(0, 8))]
        cells = (h + [(0, 0)] * RS.CELLS)[:RS.CELLS]
        rnd.shuffle(cells)
        abytes = bytes(range(1, 1 + 5 * 8))
        s.poke(hold, RS.hold_bytes(cells))
        s.poke(arm, abytes)
        s.near("st_tcargo")
        got = bool(s.mu.reg_read(UC_X86_REG_EFLAGS) & 1)
        eq(got, RS.hold_goods(cells), "st_tcargo on %r: the hold holds cargo %s"
           % (h, RS.hold_goods(cells)))
        s.mu.mem_write(0x500, bytes([0x22, 0, 0]))        # RRTO_TAKECARGO
        s.mu.reg_write(UC_X86_REG_SI, 0x500)
        s.near("st_tact")
        eq(RS.hold_of(s.state(hold, 2 * RS.CELLS)), RS.hold_surrender(cells),
           "st_tact takecargo on %r: the goods only (rrship.hold_surrender)" % (h,))
        eq(s.state(arm, 40), abytes, "takecargo leaves the armoury alone (%r)" % (h,))
        n += 1
    check(not RS.hold_goods([(gun, 1)]) and RS.hold_surrender([(gun, 1), (RS.I_ORE, 5)])
          == [(gun, 1), (0, 0)], "only a weapon: no cargo; goods and a weapon: the weapon kept")
    return n


CONTRA_SEEN = {}        # (28.11.7) what the contraband cases met


def nm_hold_diff(diff):
    return any(d[0] == "hold" for d in diff)


BHINT = [0] * 5


def contraband(s, rnd, n=400):
    """CONTRABAND ON THE GUEST (REGULUS-SPEC 28.11, C1): over NEW RUNs of
    random galaxies, docked at a station of HERE (its back room's talk
    speaking, RRTS_BACK) with random holds of contraband (a PRIESTHOLE now
    and then), trade records, run records (RRFS_LOW) and standing - the six
    ops on the guest (st_tcond: ifcontra, iflaw, ifback, iflot and its
    greys; st_tact: scan, backroom) equal tools/rrtalk.py's cond / scan /
    backroom (rrship's contra_find, scan_rep, backroom_sale, br_capleft,
    lie_low): the hold, V0 and V1, the credits, the trade records, the
    standing, RRFS_LOW, the node next and the foot's words; and the
    hidden cell's skips in `ifcargo`, `takecargo` and `pinch`"""
    import rrgal as G
    import rrtalk as T
    from unicorn.x86_const import UC_X86_REG_SI, UC_X86_REG_BX, UC_X86_REG_EFLAGS
    RUN, SYS = K["RRST_RUN"], K["RRST_SYS"]
    seen = CONTRA_SEEN
    cnt = 0
    fl0 = s.state(K["RRST_SCEN"] + K["RRSN_FLAGS"], 1)[0]
    s.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [fl0 | K["RRSNF_RUN"]])
    s.setb("st_scr", 1)
    while cnt < n:
        gs = rnd.randint(1, 3000)
        g, blk, _ = G.new_run(gs)
        node = rnd.randrange(len(g["nodes"]))
        sy = G.generate(G.node_context(g, node))
        sysb = G.system_bytes(sy)
        sts = [i for i, p in enumerate(sy["pois"]) if p["kind"] == RS.N_K_STATION][:3]
        if not sts:
            continue
        b = bytearray(blk)
        b[6] = node
        jumps = rnd.randint(0, 900)
        struct.pack_into("<H", b, 16, jumps)
        poi = rnd.choice(sts)
        trade = bytearray(64)
        for k in range(rnd.randint(0, 6)):
            trade[4 * k] = RS.TRF_LIVE | node
            trade[4 * k + 1] = poi << 4 | rnd.choice((9, 10, 11, 12, 0))
            trade[4 * k + 2] = rnd.randint(0, 12)
            trade[4 * k + 3] = (jumps - rnd.choice((0, 1, 3))) & 255
        b[G.run_at("run_trade"):G.run_at("run_trade") + 64] = trade
        stn = bytes(RS.STNREC_BYTES)
        if rnd.random() < 0.3:
            stn = RS.lie_low(stn, node, poi)
        b[G.run_at("run_stns"):G.run_at("run_stns") + RS.STNREC_BYTES] = stn
        cls = rnd.randrange(RS.CLASS_N)
        util = [rnd.choice((0, RS.U_PRIESTHOLE, 0)), rnd.choice((0, RS.U_PRIESTHOLE, RS.U_EMPTY))]
        hold = [(0, 0)] * RS.CELLS
        for c in range(RS.CELLS):
            x = rnd.random()
            if x < 0.2:
                hold[c] = (rnd.choice(RS.CONTRA_ITEMS), rnd.randint(1, 5))
            elif x < 0.3:
                hold[c] = (rnd.choice(RS.TRADE_GOODS[:9]), rnd.randint(1, 5))
        hc = RS.hidden_of(cls, util)
        if hc is not None and rnd.random() < 0.5:
            hold[hc] = (rnd.choice(RS.CONTRA_ITEMS), rnd.randint(1, 5))
        if rnd.random() < 0.6:          # (28.11.3) the node's back rooms known
            b[G.run_at("run_intel") + node] |= G.IN_BACK
        stands = [rnd.randrange(-7, 10) for _ in range(6)]
        b[K["RRRN_STAND"]:K["RRRN_STAND"] + 6] = bytes(x & 255 for x in stands)
        cr = rnd.choice((0, 50, 5000))
        struct.pack_into("<I", b, K["RRRN_CREDITS"], cr)
        s.poke(RUN, bytes(b))
        s.poke(RUN + K["RRRN_SHIP"] + K["RRSH_CLASS"], [cls])
        s.poke(RUN + K["RRRN_SHIP"] + K["RRSH_UTIL"], bytes(util))
        s.poke(RUN + K["RRRN_HOLD"], RS.hold_bytes(hold))
        s.poke(SYS, bytes(sysb).ljust(512, b"\0"))
        s.mu.mem_write((SCENE << 4) + K["RRSL"] + K["RRSL_STN"], bytes([poi + 1]))
        s.mu.mem_write((SCENE << 4) + K["RRSL"] + K["RRSL_SVC"], b"\0")
        s.near("st_srec")
        fac = s.b("st_sfac", 1)[0]
        # (28.11.3, the owner's ruling of 2026-12-12) THE BACK ROOM'S STATE at
        # the open - B's hint on the foot, SELL's words on a banned good
        s.near("st_kbh")
        run = s.state(RUN, K["RRRN_SIZE"])
        bh = RS.back_hint(dict(poi=poi, faction=fac, tanker=bool(s.b("st_tnk", 1)[0])), run, sysb)
        check(s.b("st_kbhv", 1)[0] == bh, "back_hint: st_kbhv %d, rrship %d (fac %d)"
                    % (s.b("st_kbhv", 1)[0], bh, fac))
        BHINT[bh] += 1
        s.near("st_geo")                # (the form's layout: the detail's width)
        s.setb("st_foc", 0)
        s.setb("st_sel", RS.M_SELL)
        s.setb("st_popu", 0)
        s.setb("st_dnote", 0)
        s.near("st_foot")
        check(s.foot() == RS.foot(station=True, broom=bh), "back_hint %d: the foot %r" % (bh, s.foot()))
        w = RS.VIEW_TEXT[s.form]['detail']
        s.mu.mem_write((MOD << 4) + s.at("st_db"), b" BANNED HERE\0")
        s.near("st_kbsay")
        got = bytes(s.b("st_db", 64)).split(b"\0")[0].decode("latin-1")
        check(got.ljust(w) == RS.banned_line(bh, w).ljust(w), "back_hint %d: SELL's line %r, rrship %r"
                     % (bh, got, RS.banned_line(bh, w)))
        s.setb("st_tspk", K["RRTS_BACK"])
        s.setb("st_tsid", poi)
        smug = bool((node + poi) & 1)   # (15.10.3) SMUGGLER: half the cases
        s.poke(RUN + K["RRRN_PERKS"], bytes([(1 << RS.PK_SMUG) if smug else 0]))
        run = s.state(RUN, K["RRRN_SIZE"])
        t = RS.here_trade(run, sysb)
        st_ = next(x for x in t["stations"] if x["poi"] == poi)
        tier = min(sysb[13], RS.TIER_MAX)
        ship = RS.ship_fresh(cls)
        ship["util"] = list(util)

        def ctx():
            return T.ctx_new(cls=cls, ship=dict(ship), hold=list(hold), spk=K["RRTS_BACK"], sfac=fac,
                             sid=poi, here=node, jumps=jumps, gseed=struct.unpack_from("<H", b, 4)[0],
                             law=t["law"], back=st_["back"], low=bool(RS.stnrec_get(stn, node, poi)[0]
                                                                     & RS.RRFS_LOW),
                             level=RS.STN_NUM["level"][tier], trade=bytes(trade), credits=cr,
                             smug=smug)
        tag = "%04X node %d POI %d %s law %d%s" % (gs, node, poi, RS.CLASS_NAMES[cls], t["law"],
                                                  " SMUGGLER" if smug else "")
        # THE CONDITIONS
        for nm, code, arg in (("ifcontra", 0x16, 0), ("iflaw", 0x17, rnd.randint(0, 3)), ("ifback", 0x18, 0),
                              ("iflot", 0x19, rnd.choice((1, 1, 3, 5)))):
            c = ctx()
            want = T.cond(c, nm, [arg])
            s.mu.reg_write(UC_X86_REG_BX, arg)
            s.setb("st_tmwhy", 0xEE)
            s.near("st_tcond", code)
            got = not (s.mu.reg_read(UC_X86_REG_EFLAGS) & 1)
            check(got == want, "%s: %s %d: %r, rrtalk %r%s" % (
                tag, nm, arg, got, want, "" if nm != "iflot" else " (rrtalk's lot %r cap %r; the guest's "
                "cell %d need %d hidden %d)" % (T.lot(c, arg), T.br_capleft(c, T._cells(c)[T.lot(c, arg)][0])
                                                if T.lot(c, arg) is not None else None,
                                                s.b("st_klc", 1)[0], s.b("st_kneed", 1)[0],
                                                s.b("st_tcon", 16)[14])))
            seen[(nm, want)] = seen.get((nm, want), 0) + 1
            if nm == "iflot" and not want:
                why = T.REASONS[s.b("st_tmwhy", 1)[0]] if s.b("st_tmwhy", 1)[0] < len(T.REASONS) else None
                check(why == T.lot_why(c, arg), "%s: iflot %d's grey %r, rrtalk %r"
                      % (tag, arg, why, T.lot_why(c, arg)))
                seen[("why", why)] = 1
        # THE ACTIONS: scan, or a sale (iflot passing, as its choice asks)
        c = ctx()
        if rnd.random() < 0.5:
            s.mu.mem_write(0x500, bytes([0x45, 0x37]))
            s.setb("st_tgoto", 0xFF)
            s.setb("st_tleft", 0)
            s.mu.reg_write(UC_X86_REG_SI, 0x500)
            s.near("st_tact")
            T.scan(c, 0x37)
            what = "scan"
        else:
            nn = rnd.choice((0, 1, 3))
            if T.lot_why(c, max(1, nn)) is not None:
                continue
            s.mu.mem_write(0x500, bytes([0x46, nn, 0x41, 0x42]))
            s.setb("st_tgoto", 0xFF)
            s.setb("st_tleft", 0)
            s.mu.reg_write(UC_X86_REG_SI, 0x500)
            s.near("st_tact")
            T.backroom(c, [nn, 0x41, 0x42])
            what = "backroom %d" % nn
        gh = RS.hold_of(s.state(RUN + K["RRRN_HOLD"], 2 * RS.CELLS))
        gv = struct.unpack("<HH", s.b("st_tv0", 2) + s.b("st_tv1", 2))
        gcr = struct.unpack("<I", s.state(RUN + K["RRRN_CREDITS"], 4))[0]
        gtr = s.state(RUN + K["RRRN_TRADE"], 64)
        gst = list(struct.unpack("<6b", s.state(RUN + K["RRRN_STAND"], 6)))
        glow = bool(RS.stnrec_get(s.state(RUN + K["RRRN_STNS"], RS.STNREC_BYTES), node, poi)[0]
                    & RS.RRFS_LOW)
        ggo = s.b("st_tgoto", 1)[0]
        gsaid = s.b("st_s_tlrn", 24).split(b"\0")[0].decode("latin-1") if s.b("st_tleft", 1)[0] & 4 else None
        wst = list(stands)
        if c.get("goto") is not None and (what == "scan" or c["goto"] == 0x41) and 1 <= fac <= 6:
            wst[fac - 1] = max(-16, min(15, RS.scan_rep(stands[fac - 1], t["law"])))
        want = (c["hold"] if what != "scan" or c["hold"] != hold else hold, list(c["v"]), c["credits"],
                bytes(c["trade"]), wst, bool(c.get("low")), 0xFF if c.get("goto") is None else c["goto"],
                c.get("said"))
        got = (gh, list(gv), gcr, gtr, gst, glow, ggo, gsaid)
        if what == "scan" and not c.get("goto"):
            want = (hold, [0, 0], cr, bytes(trade), list(stands), want[5], 0xFF, "HOLD CLEAN")
        names = ("hold", "v", "credits", "trade", "standing", "low", "next", "said")
        diff = [(nm, g_, w_) for nm, g_, w_ in zip(names, got, want) if g_ != w_]
        if nm_hold_diff(diff):
            diff = [(d[0], [(k, x, y) for k, (x, y) in enumerate(zip(d[1], d[2])) if x != y])
                    if d[0] == "hold" else d for d in diff]
        if check(not diff, "%s: %s: %r" % (tag, what, diff)):
            seen[(what.split()[0], c.get("goto"))] = seen.get((what.split()[0], c.get("goto")), 0) + 1
        # THE HIDDEN CELL'S SKIPS: ifcargo, takecargo, pinch never see it
        if hc is not None:
            s.poke(RUN + K["RRRN_HOLD"], RS.hold_bytes(hold))
            s.near("st_tcargo")
            gcg = bool(s.mu.reg_read(UC_X86_REG_EFLAGS) & 1)
            check(gcg == RS.hold_goods(hold, hc), "%s: ifcargo skips the hidden cell" % tag)
            s.mu.mem_write(0x500, bytes([0x22, 0, 0]))
            s.mu.reg_write(UC_X86_REG_SI, 0x500)
            s.near("st_tact")
            check(RS.hold_of(s.state(RUN + K["RRRN_HOLD"], 2 * RS.CELLS)) == RS.hold_surrender(hold, hc),
                  "%s: takecargo keeps the hidden cell" % tag)
            seen["skips"] = seen.get("skips", 0) + 1
        cnt += 1
    s.poke(K["RRST_SCEN"] + K["RRSN_FLAGS"], [fl0])
    return cnt


def requirement(s, lst, rnd):
    """A TALK'S REQUIREMENT (REGULUS-SPEC 20.13, 20.13.1): `has`, `take`,
    `give` and `room` on the guest (st_tconds, st_tact) equal rrtalk's has
    / room and rrship.hold_take / hold_give over random holds, ARMOURIES,
    credits, ships and breaches, for every kind of resource - a trade good,
    a THING (a part, a weapon with a rack or without, a utility; an
    instance counted as its bare item, freed when taken, a granted rack
    weapon an instance with its first rack), credits - met, unmet,
    consumed, granted, LEFT BEHIND (st_tleft); the grey's words (st_tneed)
    are rrtalk.need_text's. A take spends the BARE first, then the least
    upgraded instance (rrship.take_rank); a weapon's or a utility's give and
    room in INSTALL mode (`fit`, the amount's 8000h) over random mounts and
    utility slots, docked or in flight: the ship record rrship.give_fit's
    (a free slot, never a displacement; the hold after), RRSL_REFIT exactly
    when something was installed, room rrship.give_room's. Then the SHIP
    UPGRADES (20.13.2): canup and upgrade rrship.up_can / ship_upgrade's,
    at its max st_tleft 2, RRSL_REFIT docked alone. -> cases"""
    from unicorn.x86_const import UC_X86_REG_SI, UC_X86_REG_EFLAGS, UC_X86_REG_AX
    import rrtalk as TK
    hold = K["RRST_RUN"] + K["RRRN_HOLD"]
    armo = K["RRST_RUN"] + K["RRRN_ARMOURY"]
    cr = K["RRST_RUN"] + K["RRRN_CREDITS"]
    ship = K["RRST_RUN3"] + K["RRR3_SHIP"]
    dock = K["RRST_RUN"] + K["RRRN_DOCK"]
    refit_at = (SCENE << 4) + K["RRSL"] + K["RRSL_REFIT"]
    left_at = (MOD << 4) + s.E["st_tleft"]
    UPS = (0, 0x11, 0x12, 0x13, 0x21, 0x32, 0x93)   # (as read: a weapon's stats,
                                                    # a part's 1..2, so 93h too)
    items = [i for n, (i, g) in TK.RES.items() if g and i < TK.R_RUN]   # (the run's own, 24.11, not items)
    things = [i for i in items if TK.is_thing(i)]
    racked = [i for i in things if RS.first_rack(i)]
    goods = [i for i in items if not TK.is_thing(i)]
    check(len(things) == 38 and len(racked) == 8 and TK.RESNAME[TK.RES["SHIELD_MK2"][0]] == "SHIELD MK2",
          "the resources: 38 things (8 racked), names with '_' for a space")
    pool = items + [RS.I_ARMOURY + k for k in range(RS.ARMOURY_N)] + [RS.I_EFFECTS]
    why_room = TK.REASONS.index("SHIP FULL")
    fitting = [i for i in things if RS.ITEMS[i]["flags"] & TK.FIT_THINGS]
    weapons = [RS.ITEMS[i]["part"] for i in fitting if RS.ITEMS[i]["flags"] & RS.ITF_WEAPON]
    utils = [RS.ITEMS[i]["part"] for i in fitting if RS.ITEMS[i]["flags"] & RS.ITF_UTIL]
    n = met = nleft = nthing = ninst = nfit = 0

    def run(op, r, amt):
        s.mu.mem_write(0x500, bytes([TK.OPS[op][0], r]) + struct.pack("<H", amt) + bytes([0, 0]))
        s.mu.reg_write(UC_X86_REG_SI, 0x500)
        s.near("st_tconds" if TK.OPS[op][0] < 0x20 else "st_tact")
        return bool(s.mu.reg_read(UC_X86_REG_EFLAGS) & 1)

    def state():
        return (RS.hold_of(s.state(hold, 2 * RS.CELLS)),
                [tuple(e) for e in struct.iter_unpack("<BBBH", s.state(armo, RS.ARM_SIZE * RS.ARMOURY_N))],
                struct.unpack("<I", s.state(cr, 4))[0])

    def shipnow():
        sh = RS.ship_unpack(s.state(ship, RS.SHIP_SIZE))
        return (sh["parts"], sh["upg"], sh["util"], sh["ammo"], sh["rsv"])

    for k in range(600):                # (600 since 19.18.16: five goods more thin the
        #  bare-and-instance cases a run draws)
        cls = rnd.randrange(RS.CLASS_N)
        mask = RS.CLASSES[cls]["mask"]
        hdmg = rnd.choice((0, 0, rnd.getrandbits(32) & mask))
        kind = rnd.random()
        r = rnd.choice(goods if kind < 0.3 else racked if kind < 0.55 else things if kind < 0.85 else [TK.R_CR])
        arm = []
        for e in range(RS.ARMOURY_N):           # an armoury: empty, a weapon, a part
            x = rnd.random()
            arm.append(RS.ARM_EMPTY if x < 0.4 else
                       (RS.ITEMS[rnd.choice(things[4:21] if x < 0.8 else things[:1])]["part"]
                        | (0 if x < 0.8 else RS.ARM_PART), rnd.choice(UPS), rnd.choice(UPS),
                        rnd.randrange(0, 50)))
        mine = [r] * 3 if r != TK.R_CR else []
        if r != TK.R_CR and TK.is_thing(r) and rnd.random() < 0.6:   # (r's own
            for e in rnd.sample(range(RS.ARMOURY_N), rnd.randrange(1, 4)):    # instances)
                mine += [RS.I_ARMOURY + e] * 3
                arm[e] = (RS.ITEMS[r]["part"] | (RS.ARM_PART if RS.ITEMS[r]["flags"] & RS.ITF_PART else 0),
                          rnd.choice(UPS), rnd.choice(UPS), rnd.randrange(0, 50))
        h = RS.hold_empty()
        full = rnd.random() < 0.2               # (a hold with no room at all)
        for c in range(RS.CELLS):
            if mask >> c & 1 and (full or rnd.random() < 0.5):
                it = rnd.choice(pool + mine)
                h[c] = (it, rnd.randrange(1, (RS.ITEMS[it]["stack"] if it < RS.I_ARMOURY else 1) + 1))
        credits = rnd.choice((0, 5, 299, 300, 70000, 9999999))
        amt = (rnd.randrange(1, 12) if r in goods else rnd.randrange(1, 4) if r != TK.R_CR
               else rnd.choice((1, 300, 301, 65000)))
        nthing += TK.is_thing(r) if r != TK.R_CR else 0
        s.poke(hold, RS.hold_bytes(h))
        s.poke(armo, RS.armoury_bytes(arm))
        s.poke(cr, struct.pack("<I", credits))
        s.poke(ship + K["RRS3_CLASS"], bytes([cls]))
        s.poke(ship + K["RRS3_HDMG"], struct.pack("<I", hdmg))
        docked = rnd.random() < 0.7             # (20.13.1) the slots: empty, the
        s.poke(dock, bytes([rnd.randrange(1, 9) if docked else 0]))     # stock, a fit
        s.poke(ship + K["RRSH_PARTS"], bytes(rnd.choice((0, RS.W_EMPTY, RS.W_EMPTY, rnd.choice(weapons)))
                                             for _ in (0, 1)))
        s.poke(ship + K["RRSH_UTIL"], bytes(rnd.choice((0, RS.U_EMPTY, RS.U_EMPTY, rnd.choice(utils)))
                                            for _ in (0, 1)))
        s.poke(ship + K["RRSH_UPG"], bytes(rnd.choice(UPS) for _ in range(8)))
        s.poke(ship + K["RRSH_AMMO"], bytes(rnd.randrange(0, 4) for _ in (0, 1)))
        s.poke(ship + K["RRSH_RSV"], struct.pack("<HH", rnd.randrange(0, 9), rnd.randrange(0, 9)))
        sh0 = RS.ship_unpack(s.state(ship, RS.SHIP_SIZE))
        hmask = RS.hold_mask(cls, sh0["util"])    # (19.4.1: a PANNIER's cells)
        ctx = TK.ctx_new(credits=credits, hold=list(h), mask=hmask, hdmg=hdmg, arm=list(arm),
                         cls=cls, ship=sh0, docked=docked)
        fails = run("has", r, amt)
        want = not TK.cond(ctx, "has", [r, amt])
        what = "%s %d on %r, armoury %r, %d CR" % (TK.RESNAME[r], amt, h, arm, credits)
        eq(fails, want, "has %s: greyed %s" % (what, want))
        if fails:
            eq(s.mu.reg_read(UC_X86_REG_AX) & 0xFF, 0xFF, "a requirement's reason is MADE (0FFh)")
            s.mu.reg_write(UC_X86_REG_SI, 0x500)
            s.near("st_tneed")
            si = s.mu.reg_read(UC_X86_REG_SI)
            got = bytes(s.mu.mem_read((MOD << 4) + si, 24)).split(b"\0")[0].decode()
            eq(got, " (%s)" % TK.need_text(ctx, [r, amt]), "the grey's words")
        else:                                   # met: TAKE spends them
            met += 1
            run("take", r, amt)
            TK.act(ctx, "take", [r, amt])
            eq(state(), (TK._cells(ctx), ctx["arm"] or [RS.ARM_EMPTY] * RS.ARMOURY_N, ctx["credits"]),
               "take %s: rrship.hold_take (an instance's entry freed)" % what)
        h2, arm2, cr2 = state()                 # ROOM, then GIVE: as a purchase lands
        ninst += any(i >= RS.I_ARMOURY and RS.arm_base(arm[i - RS.I_ARMOURY]) == r for i, _ in h) \
            and any(i == r for i, _ in h)       # (a bare one and an instance: the rank)
        ctx = TK.ctx_new(credits=cr2, hold=h2, mask=hmask, hdmg=hdmg, arm=arm2,
                         cls=cls, ship=sh0, docked=docked)
        if r in fitting and rnd.random() < 0.5:
            amt |= TK.V_FIT                     # (20.13.1) INSTALL mode
        if r != TK.R_CR:
            fails = run("room", r, amt)
            eq(fails, not TK.cond(ctx, "room", [r, amt]),
               "room %s %d in %r, armoury %r: rrship.hold_room" % (TK.RESNAME[r], amt, h2, arm2))
            if fails:
                eq(s.mu.reg_read(UC_X86_REG_AX) & 0xFF, why_room, "room's reason: HOLD FULL")
        s.mu.mem_write(left_at, b"\0")          # (st_ttake clears it per choice)
        s.mu.mem_write(refit_at, b"\0")
        run("give", r, amt)
        TK.act(ctx, "give", [r, amt])
        eq(state(), (TK._cells(ctx), ctx["arm"] or [RS.ARM_EMPTY] * RS.ARMOURY_N, ctx["credits"]),
           "give %s %x into %r, armoury %r (class %d, breached %x): rrship.hold_give / give_fit"
           % (TK.RESNAME[r], amt, h2, arm2, cls, hdmg))
        sh = ctx["ship"]
        eq(shipnow(), (sh["parts"], sh["upg"], sh["util"], sh["ammo"], sh["rsv"]),
           "give %s %x, class %d, docked %d, mounts %r, utilities %r: the ship record rrship.give_fit's"
           % (TK.RESNAME[r], amt, cls, docked, sh0["parts"][:2], sh0["util"]))
        fitted = (sh["parts"][:2], sh["util"]) != (sh0["parts"][:2], sh0["util"])
        nfit += fitted
        eq(bytes(s.mu.mem_read(refit_at, 1))[0], int(fitted), "give %s %x: RRSL_REFIT %d (installed)"
           % (TK.RESNAME[r], amt, fitted))
        eq(bytes(s.mu.mem_read(left_at, 1))[0], int(ctx["left"] > 0),
           "give %s %d: LEFT BEHIND %d units (st_tleft)" % (TK.RESNAME[r], amt, ctx["left"]))
        nleft += ctx["left"] > 0
        n += 1
    check(min(met, n - met) >= 40, "the requirement met %d times of %d, unmet the rest" % (met, n))
    check(min(nleft, n - nleft) >= 40, "a give left units behind %d times of %d" % (nleft, n))
    check(nthing >= 150, "a thing the resource %d times of %d" % (nthing, n))
    check(ninst >= 10 and nfit >= 20, "a bare one beside an instance %d times, an install %d times"
          % (ninst, nfit))
    # (20.13.1, 24.7) THE SWEEP MARK: a room in a choice that ends the talk's
    # mission (V_SWEEP, the packer's) counts the talk's slot's crates free
    # cells - st_tconds as rrtalk.cond over holds of crates (the talk's
    # slot, another's, none: st_tmk 0FFh), goods and things, fit or not.
    # THE RED ARM: the same hold unmarked greys (the old rule, MG67LAUNCH)
    tmk_at = (MOD << 4) + lst.label("st_tmk")
    nsw = nred = 0

    class _M:
        talk_slot = None
    for k in range(300):
        cls = rnd.randrange(RS.CLASS_N)
        mask = RS.CLASSES[cls]["mask"]
        hdmg = rnd.choice((0, 0, 0, rnd.getrandbits(32) & mask))
        slot = rnd.choice((0, 2, 5, None))
        r = rnd.choice(goods + things)
        h = RS.hold_empty()
        for c in range(RS.CELLS):
            if mask >> c & 1:
                x = rnd.random()
                it = (RS.I_MSN0 + (slot if slot is not None and x < 0.6 else rnd.randrange(6))
                      if x < 0.8 else rnd.choice(goods + [r]))
                h[c] = (it, rnd.randrange(1, RS.ITEMS[it]["stack"] + 1) if it < RS.I_MSN0 else 1)
        amt = rnd.randrange(1, 12) if r in goods else rnd.randrange(1, 4)
        if r in fitting and rnd.random() < 0.4:
            amt |= TK.V_FIT
        s.poke(hold, RS.hold_bytes(h))
        s.poke(armo, RS.armoury_bytes([RS.ARM_EMPTY] * RS.ARMOURY_N))
        s.poke(ship + K["RRS3_CLASS"], bytes([cls]))
        s.poke(ship + K["RRS3_HDMG"], struct.pack("<I", hdmg))
        s.poke(ship + K["RRSH_UTIL"], bytes([0, 0]))
        s.poke(dock, bytes([1]))
        s.mu.mem_write(tmk_at, bytes([0xFF if slot is None else slot]))
        sh0 = RS.ship_unpack(s.state(ship, RS.SHIP_SIZE))
        m = _M()
        m.talk_slot = slot
        ctx = TK.ctx_new(hold=list(h), mask=RS.hold_mask(cls, sh0["util"]), hdmg=hdmg,
                         arm=[RS.ARM_EMPTY] * RS.ARMOURY_N, cls=cls, ship=sh0, docked=True, msn=m)
        what = "%s %x in %r, slot %r" % (TK.RESNAME[r], amt, h, slot)
        old = run("room", r, amt)
        eq(old, not TK.cond(ctx, "room", [r, amt]), "room unmarked %s" % what)
        new = run("room", r, amt | TK.V_SWEEP)
        eq(new, not TK.cond(ctx, "room", [r, amt | TK.V_SWEEP]), "room SWEPT %s" % what)
        if new:
            eq(s.mu.reg_read(UC_X86_REG_AX) & 0xFF, why_room, "a swept room's reason: SHIP FULL")
        check(not (old and not new) or slot is not None, "no mission: the mark frees nothing")
        nsw += not new
        nred += old and not new
        n += 1
    check(nred >= 30 and nsw >= 100, "the sweep made room %d times the unmarked greyed (red arm), "
          "passed %d of 300" % (nred, nsw))
    s.mu.mem_write(tmk_at, b"\xff")
    nmax = 0
    for k in range(120):                        # (20.13.2) THE SHIP UPGRADES
        upg = bytes(rnd.choice((0, 0x11, 0x13, 0x13, 0x22, 0x23, 0x23, 0x93)) for _ in range(8))
        docked = rnd.random() < 0.5
        s.poke(ship + K["RRSH_UPG"], upg)
        s.poke(dock, bytes([1 if docked else 0]))
        sh0 = RS.ship_unpack(s.state(ship, RS.SHIP_SIZE))
        u = rnd.choice(list(TK.UPGRADES.values()))
        ctx = TK.ctx_new(cls=sh0["cls"], ship=sh0, docked=docked)
        nm = TK.UPNAME[u]
        eq(run("canup", u, 0), not TK.cond(ctx, "canup", [u]), "canup %s on %s" % (nm, upg.hex()))
        s.mu.mem_write(left_at, b"\0")
        s.mu.mem_write(refit_at, b"\0")
        run("upgrade", u, 0)
        TK.act(ctx, "upgrade", [u])
        eq(shipnow()[1], ctx["ship"]["upg"], "upgrade %s on %s: rrship.ship_upgrade" % (nm, upg.hex()))
        eq(bytes(s.mu.mem_read(left_at, 1))[0], 2 * ctx["maxed"], "upgrade %s at its max: said" % nm)
        eq(bytes(s.mu.mem_read(refit_at, 1))[0], int(docked and not ctx["maxed"]),
           "upgrade %s, docked %d: RRSL_REFIT" % (nm, docked))
        nmax += ctx["maxed"]
        n += 1
    check(20 <= nmax <= 100, "an upgrade at its max %d times of 120" % nmax)
    return n


def mcargoroom(s, lst, rnd, n=300):
    """(24.11.1, the owner 2026-12-13: PRICE OF SALT's beacon with a FULL
    hold) `room MCARGO n` on the guest (st_tconds) is rrtalk.cond over
    random holds - crates of the talk's slot and others', goods, things,
    breached and PANNIER-less cells, full holds, the SWEEP mark or not: a
    free usable cell a crate, so a choice that gives the mission's crate greys
    SHIP FULL with none and neither its give nor its mstep runs -> cases"""
    from unicorn.x86_const import UC_X86_REG_SI, UC_X86_REG_EFLAGS, UC_X86_REG_AX
    import rrtalk as TK
    hold = K["RRST_RUN"] + K["RRRN_HOLD"]
    armo = K["RRST_RUN"] + K["RRRN_ARMOURY"]
    ship = K["RRST_RUN3"] + K["RRR3_SHIP"]
    tmk_at = (MOD << 4) + lst.label("st_tmk")
    why_room = TK.REASONS.index("SHIP FULL")
    goods = [i for nm, (i, g) in TK.RES.items() if g and i < TK.R_RUN and not TK.is_thing(i)]
    nfull = 0

    class _M:
        talk_slot = None
    for k in range(n):
        cls = rnd.randrange(RS.CLASS_N)
        mask = RS.CLASSES[cls]["mask"]
        hdmg = rnd.choice((0, 0, rnd.getrandbits(32) & mask))
        slot = rnd.choice((0, 3, 6, None))
        full = rnd.random() < 0.4
        h = RS.hold_empty()
        for c in range(RS.CELLS):
            if mask >> c & 1 and (full or rnd.random() < 0.6):
                x = rnd.random()
                it = RS.I_MSN0 + rnd.randrange(RS.MSN_SLOTS) if x < 0.3 else rnd.choice(goods)
                h[c] = (it, 1 if it >= RS.I_MSN0 else rnd.randrange(1, RS.ITEMS[it]["stack"] + 1))
        amt = rnd.choice((1, 1, 1, 2, 3))
        if rnd.random() < 0.2:
            amt |= TK.V_SWEEP
        s.poke(hold, RS.hold_bytes(h))
        s.poke(armo, RS.armoury_bytes([RS.ARM_EMPTY] * RS.ARMOURY_N))
        s.poke(ship + K["RRS3_CLASS"], bytes([cls]))
        s.poke(ship + K["RRS3_HDMG"], struct.pack("<I", hdmg))
        s.poke(ship + K["RRSH_UTIL"], bytes([0, 0]))
        s.mu.mem_write(tmk_at, bytes([0xFF if slot is None else slot]))
        sh0 = RS.ship_unpack(s.state(ship, RS.SHIP_SIZE))
        m = _M()
        m.talk_slot = slot
        ctx = TK.ctx_new(hold=list(h), mask=RS.hold_mask(cls, sh0["util"]), hdmg=hdmg,
                         arm=[RS.ARM_EMPTY] * RS.ARMOURY_N, cls=cls, ship=sh0, docked=True, msn=m)
        s.mu.mem_write(0x500, bytes([TK.OPS["room"][0], TK.R_MCARGO]) + struct.pack("<H", amt)
                       + bytes([0, 0]))
        s.mu.reg_write(UC_X86_REG_SI, 0x500)
        s.near("st_tconds")
        fails = bool(s.mu.reg_read(UC_X86_REG_EFLAGS) & 1)
        want = not TK.cond(ctx, "room", [TK.R_MCARGO, amt])
        eq(fails, want, "room MCARGO %x in %r (class %d, breached %x, slot %r): greyed %s"
           % (amt, h, cls, hdmg, slot, want))
        if fails:
            eq(s.mu.reg_read(UC_X86_REG_AX) & 0xFF, why_room, "room MCARGO's reason: SHIP FULL")
        nfull += want
        if not amt & TK.V_SWEEP:            # (2026-12-14) IFNOROOM: room's inverse
            s.mu.mem_write(0x500, bytes([TK.OPS["ifnoroom"][0], TK.R_MCARGO]) + struct.pack("<H", amt)
                           + bytes([0, 0]))
            s.mu.reg_write(UC_X86_REG_SI, 0x500)
            s.near("st_tconds")
            f2 = bool(s.mu.reg_read(UC_X86_REG_EFLAGS) & 1)
            eq(f2, not TK.cond(ctx, "ifnoroom", [TK.R_MCARGO, amt]),
               "ifnoroom MCARGO %x in %r: fails (hides) iff room passes" % (amt, h))
            eq(f2, not fails, "ifnoroom MCARGO %x is room's inverse" % amt)
    s.mu.mem_write(tmk_at, b"\xff")
    check(60 <= nfull <= n - 60, "room MCARGO greyed %d times of %d" % (nfull, n))
    return n


def _rhold(rnd, cls, full):
    """a random hold for the class: crates of any slot and goods, full or not"""
    goods = [i for nm, (i, g) in __import__("rrtalk").RES.items()
             if g and i < 0xFC and not __import__("rrtalk").is_thing(i)]
    mask = RS.CLASSES[cls]["mask"]
    h = RS.hold_empty()
    for c in range(RS.CELLS):
        if mask >> c & 1 and (full or rnd.random() < 0.6):
            it = RS.I_MSN0 + rnd.randrange(RS.MSN_SLOTS) if rnd.random() < 0.3 else rnd.choice(goods)
            h[c] = (it, 1 if it >= RS.I_MSN0 else rnd.randrange(1, RS.ITEMS[it]["stack"] + 1))
    return h


NOROOM_SEEN = {}


def noroomhide(img, lst, rnd, per=8, patch=None):
    """(24.11.1, the owner 2026-12-14: "can those only appear when you have
    no room?") st_tdraw over EVERY shipped node with a NO ROOM, LEAVE IT
    (`ifnoroom MCARGO n`, its LAST choice), each in a window of its own,
    over random holds (classes, breaches, crates, goods, full or not): the
    choices it keeps (st_tnch) are rrtalk.shown_choices' - LEAVE IT HIDDEN
    while the hold takes the crate, offered last when it does not - and the
    greying (st_tgrey) of the choices conditioned on `room`/`ifnoroom`
    alone is rrtalk.greyed's: in every hold one of the two is open. -> the
    mismatches (0 green)"""
    import rrtalk as TK
    import rrtext as TX
    import rrenc
    from unicorn.x86_const import UC_X86_REG_EFLAGS
    win = TX.TOPIC_WIN
    hold = K["RRST_RUN"] + K["RRRN_HOLD"]
    armo = K["RRST_RUN"] + K["RRRN_ARMOURY"]
    ship = K["RRST_RUN3"] + K["RRR3_SHIP"]
    tmk_at = (MOD << 4) + lst.label("st_tmk")
    nodes = []
    for sd in rrenc.SETS:
        ts = rrenc.set_talks(sd)
        ids = TK.number(ts)
        for t in ts:
            for nd in t["nodes"]:
                if any(n == "ifnoroom" for c in nd["choices"] for n, _ in c["ops"]):
                    b = TK.node_bytes(t, nd, ids)
                    nodes.append(("%s.%s" % (t["name"], nd["name"]), b, TK.read_node(b, 0)))
    s = Stn(img, lst, "lo", patch=patch)

    def svc(uc, n, ud):                     # (RRSV_TOPIC: the window holds it, CF=0)
        uc.reg_write(UC_X86_REG_AX, 0)
        uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)
    s.mu.hook_add(UC_HOOK_INTR, svc)
    bad, seen = 0, set()

    class _M:
        talk_slot = None
    for name, b, nd in nodes:
        head = TX.TOPIC_HEAD + 4
        w = (TX.TOPIC_MAGIC + struct.pack("<HBBBBH", head + len(b), 1, TX.TOPICS["HAILS"][0],
                                          TK.WIDTHS[0], TK.WIDTHS[1], 0)
             + struct.pack("<BBH", 1, 0, head) + b)
        for k in range(per):
            cls = rnd.randrange(RS.CLASS_N)
            hdmg = rnd.choice((0, 0, rnd.getrandbits(32) & RS.CLASSES[cls]["mask"]))
            h = _rhold(rnd, cls, rnd.random() < 0.5)
            slot = rnd.choice((0, 3, 6, None))
            s.poke(hold, RS.hold_bytes(h))
            s.poke(armo, RS.armoury_bytes([RS.ARM_EMPTY] * RS.ARMOURY_N))
            s.poke(ship + K["RRS3_CLASS"], bytes([cls]))
            s.poke(ship + K["RRS3_HDMG"], struct.pack("<I", hdmg))
            s.poke(ship + K["RRSH_UTIL"], bytes([0, 0]))
            s.mu.mem_write(tmk_at, bytes([0xFF if slot is None else slot]))
            sh0 = RS.ship_unpack(s.state(ship, RS.SHIP_SIZE))
            m = _M()
            m.talk_slot = slot
            ctx = TK.ctx_new(hold=list(h), mask=RS.hold_mask(cls, sh0["util"]), hdmg=hdmg,
                             arm=[RS.ARM_EMPTY] * RS.ARMOURY_N, cls=cls, ship=sh0, docked=True, msn=m)
            s.mu.mem_write(win, w)
            s.setb("st_tnode", 0)
            s.setb("st_tspk", K["RRTS_STN"])
            s.near("st_tdraw")
            n = s.b("st_tnch", 1)[0] & 7
            grey = s.b("st_tgrey", 1)[0]
            chs = TK.shown_choices(ctx, nd)
            ok = n == len(chs)
            for j, ch in enumerate(chs):
                cs = [o for o in ch[1] if TK.OPS[o[0]][0] < 0x20]
                if cs and all(o[0] in ("room", "ifnoroom") and o[1][0] == TK.R_MCARGO for o in cs):
                    ok &= bool(grey >> j & 1) == bool(TK.greyed(ctx, ch))
            leave = TK.expand(nd["choices"][-1][0], ctx)
            shown = TK.expand(chs[-1][0], ctx) == leave
            # (20.8.4, the owner 2026-12-16 on NO ROOM, LEAVE IT: "That is a
            # good default") the cursor: on LEAVE IT when it is shown (a full
            # hold), else from the first, past the greyed - never on a PAY
            sel = s.b("st_tsel", 1)[0]
            if shown:
                wsel = n - 1
            else:
                wsel = next((k for k in range(n) if not grey >> k & 1), 0)
            ok &= sel == wsel and nd["dflt"] == len(nd["choices"]) - 1 \
                and not any(o[0] == "takecr" for o in chs[min(sel, len(chs) - 1)][1])
            NOROOM_SEEN[("sel", shown)] = NOROOM_SEEN.get(("sel", shown), 0) + 1
            seen.add(shown)
            NOROOM_SEEN[shown] = NOROOM_SEEN.get(shown, 0) + 1
            if not ok:
                bad += 1
                if patch is None:
                    check(False, "%s: st_tdraw keeps %d (grey %02x), rrtalk %d (%s shown %s)"
                          % (name, n, grey, len(chs), leave, shown))
    s.mu.mem_write(tmk_at, b"\xff")
    if patch is None:
        check(len(nodes) >= 30 and seen == {True, False},
              "%d nodes with a NO ROOM, LEAVE IT, hidden and shown: %r" % (len(nodes), seen))
    return bad, len(nodes) * per


def defaultsel(img, lst, patch=None):
    """(20.8.2, the owner 2026-12-16: "make Refuse the default (selected)
    option") st_tdraw over EVERY shipped node - the store's topics and every
    encounter set's - each in a window of its own: the cursor it starts on
    (st_tsel) is rrtalk's default (read_node's dflt; the first where none is
    marked) and st_tnch keeps the count. (20.8.4, the owner 2026-12-16:
    "When 'Any news' doesn't have any news, can we move the default
    selection off it?") and NEVER A GREYED ONE: st_tgrey is set, at the
    skip's first instruction, to EVERY mask of the node's choices in turn,
    and the cursor is the next not greyed from the default, round (all
    greyed: the default) - rrtalk.start_sel's rule. -> (mismatches, draws,
    marked, nodes)"""
    import rrtalk as TK
    import rrtext as TX
    import rrenc
    from unicorn.x86_const import UC_X86_REG_EFLAGS
    win = TX.TOPIC_WIN
    nodes, seen = [], set()
    groups = [TK.load()]
    for sd in rrenc.SETS:
        if sd["file"] not in seen:
            seen.add(sd["file"])
            groups.append(rrenc.set_talks(sd))
    for ts in groups:
        ids = TK.number(ts)
        for t in ts:
            for nd in t["nodes"]:
                b = TK.node_bytes(t, nd, ids)
                nodes.append(("%s.%s" % (t["name"], nd["name"]), b, TK.read_node(b, 0)))
    s = Stn(img, lst, "lo", patch=patch)

    def svc(uc, n, ud):
        uc.reg_write(UC_X86_REG_AX, 0)
        uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)
    s.mu.hook_add(UC_HOOK_INTR, svc)
    at = (MOD << 4) + lst.line(r"NEVER ON A GREYED", "st_tdraw")[0]
    mask = [0]
    s.mu.hook_add(UC_HOOK_CODE, lambda uc, ad, sz, ud: uc.mem_write(
        (MOD << 4) + s.at("st_tgrey"), bytes([mask[0]])), begin=at, end=at)
    tf = K["RRST_RUN"] + K["RRRN_TFLAGS"]   # (21.15.7) TF_NEWS: ANY NEWS? shown

    def skip(d, g, n):
        if d >= n:                  # (a hidden default: from the first)
            d = 0
        for k in range(n):
            if not g >> ((d + k) % n) & 1:
                return (d + k) % n
        return d
    bad = marked = draws = 0
    for name, b, nd in nodes:
        head = TX.TOPIC_HEAD + 4
        w = (TX.TOPIC_MAGIC + struct.pack("<HBBBBH", head + len(b), 1, TX.TOPICS["HAILS"][0],
                                          TK.WIDTHS[0], TK.WIDTHS[1], 0)
             + struct.pack("<BBH", 1, 0, head) + b)
        s.mu.mem_write(win, w)
        s.poke(tf, struct.pack("<H", 1 << TK.TF_NEWS if name.endswith(".CLEARED") else 0))
        marked += nd["dflt"] != 0
        for g in range(1 << len(nd["choices"])):
            mask[0] = g
            s.setb("st_tnode", 0)
            s.setb("st_tspk", K["RRTS_STN"])
            s.setb("st_tsel", 3)        # (a stale cursor: st_tdraw sets it)
            s.near("st_tdraw")
            draws += 1
            sel, n = s.b("st_tsel", 1)[0], s.b("st_tnch", 1)[0] & 7
            want = skip(nd["dflt"], g & ((1 << n) - 1), n)
            if sel != want or n > len(nd["choices"]):
                bad += 1
                if patch is None:
                    check(False, "%s: greyed %02x: st_tdraw's cursor %d, %d choices (want %d, "
                          "the default %d)" % (name, g, sel, n, want, nd["dflt"]))
            if patch is None and name.startswith("STN") and name.endswith(".CLEARED") and g in (0, 1):
                p0 = struct.unpack("<H", s.b("st_tch0", 2))[0]  # (ANY NEWS? first: shown)
                lab = bytes(s.mu.mem_read(p0, 12)).split(b"\0")[0]
                SKIP_NEWS.setdefault(g, set()).add((lab, n, sel))
    return bad, draws, marked, len(nodes)


SKIP_NEWS = {}


def troll(s, rnd, n=600):
    """THE ROLL (REGULUS-SPEC 20.14): st_troll on the guest picks what
    rrtalk.roll picks, byte for byte - over random rolls (2..4 outcomes,
    bases 0..255, up to two mods each of FITTED, IFCLASS, IFTIER, IFKILLS
    and IFCR, PLACE or the board's, all-zero weights) and random states (the
    seed, HERE, its tier, the lanes crossed, kills, credits, the class and
    its utility slots, stock or fitted): ES:SI returned at the picked
    outcome's actions, and a fitted utility's help said as rrtalk says it
    (st_tleft 4, st_s_tlrn NAME HELPED). -> cases"""
    from unicorn.x86_const import UC_X86_REG_SI, UC_X86_REG_ES
    import rrtalk as TK
    run = K["RRST_RUN"]
    ship = run + K["RRRN_SHIP"]
    left_at = (MOD << 4) + s.E["st_tleft"]
    utils = sorted(TK.UTILS.values())
    picks, helped, zero = [0] * 4, 0, 0

    def mod():
        k = rnd.randrange(5)
        d = rnd.choice((1, 16, 48, 64, 100, 127, -1, -32, -127))
        if k == 0:
            return [abs(d) if rnd.random() < 0.7 else d, "fitted", [rnd.choice(utils)]]
        if k == 1:
            return [d, "ifclass", [rnd.randrange(RS.CLASS_N)]]
        if k == 2:
            return [d, "iftier", [rnd.randrange(8)]]
        if k == 3:
            return [d, "ifkills", [rnd.choice((0, 1, 5, 10, 300))]]
        return [d, "ifcr", [rnd.choice((0, 100, 5000))]]
    acts = ([], [["greet", []]], [["givecr", [300]]], [["set", [3]], ["leave", []]])
    for k in range(n):
        outs = []
        for i in range(rnd.randrange(2, 5)):
            w = rnd.choice((0, 0, 1, 48, 64, 102, 128, 192, 255, rnd.randrange(256)))
            outs.append([w, [mod() for _ in range(rnd.randrange(3))], list(rnd.choice(acts)),
                         rnd.randrange(1, 40)])
        place = rnd.random() < 0.3
        code = TK.op_bytes("roll", [place, outs]) + bytes([0, outs[0][3]])
        at, starts = 0x500 + 3, []              # each outcome's actions
        for w, mods, a, nx in outs:
            at += 2 + sum(1 + len(TK.op_bytes(cn, cv)) for _d, cn, cv in mods)
            starts.append(at)
            at += sum(len(TK.op_bytes(an, av)) for an, av in a) + 2
        cls = rnd.randrange(RS.CLASS_N)
        util = [rnd.choice((0, 0, RS.U_EMPTY, rnd.choice(utils))) for _ in (0, 1)]
        here = rnd.randrange(32)
        tier = rnd.randrange(8)
        g = dict(gseed=rnd.getrandbits(16), jumps=rnd.choice((0, 1, 7, rnd.getrandbits(16))),
                 kills=rnd.choice((0, 4, 10, 12, 299, 300)), credits=rnd.choice((0, 99, 100, 7000)))
        s.mu.mem_write(0x500, code)
        s.poke(run + K["RRRN_GSEED"], struct.pack("<H", g["gseed"]))
        s.poke(run + K["RRRN_NODE"], bytes([here]))
        s.poke(run + K["RRRN_JUMPS"], struct.pack("<H", g["jumps"]))
        s.poke(run + K["RRRN_KILLS"], struct.pack("<H", g["kills"]))
        s.poke(run + K["RRRN_CREDITS"], struct.pack("<I", g["credits"]))
        nb = run + K["RRRN_NODES"] + 8 * here + 2
        s.poke(nb, bytes([s.state(nb, 1)[0] & 0xF0 | tier]))
        s.poke(ship + K["RRSH_CLASS"], bytes([cls]))
        s.poke(ship + K["RRSH_UTIL"], bytes(util))
        sh = RS.ship_unpack(s.state(ship, RS.SHIP_SIZE))
        c = TK.ctx_new(here=here, tier=tier, cls=cls, ship=sh, **g)
        i, h = TK.roll(c, [place, outs])
        s.mu.mem_write(left_at, b"\0")
        s.mu.reg_write(UC_X86_REG_SI, 0x500)
        s.mu.reg_write(UC_X86_REG_ES, 0)
        s.near("st_troll")
        what = "roll %r place %d, class %d utils %r HERE %d tier %d %r" % (
            [(o[0], o[1]) for o in outs], place, cls, util, here, tier, g)
        eq(s.mu.reg_read(UC_X86_REG_SI), starts[i], "st_troll picks outcome %d: %s" % (i + 1, what))
        lf = bytes(s.mu.mem_read(left_at, 1))[0]
        eq(lf & 4, 4 if h else 0, "the help said exactly when a fitted mod raised it: " + what)
        if h:
            got = bytes(s.mu.mem_read((MOD << 4) + s.lst.label("st_s_tlrn"), 24)).split(b"\0")[0]
            eq(got.decode("latin-1"), TK.UTILNAME[h] + TK.HELPED, "the help's words: " + what)
            helped += 1
        picks[i] += 1
        zero += not sum(TK.roll_weights(c, outs)[0])
    check(min(picks[:2]) >= 60 and picks[2] >= 20 and helped >= 10 and zero >= 5,
          "the rolls: picks %r, helped %d, all-zero %d" % (picks, helped, zero))
    return n


def meeting(s):
    """(REGULUS-SPEC 23.18.1, 23.18.8) `unlock P` on the guest (st_tact's
    .a10) for every card 1..5 over every RRRN_PMEET: the card's bit ORed in
    (rrtalk's pmeet), the foot's word rrtalk.MEET_SAID in st_s_tlrn and
    st_tleft 4 | 8 - said, and HELD (st_ttake's .go puts it in AT_SEL and
    leaves st_twhy 0, so no key puts the keys back) - and THE LEDGER
    (st_tlcp, st_tlbld) a `+1 PILOT: NAME` entry exactly when the bit is new,
    equal to rrtalk.ledger, its row (st_tlent) rrtalk.ledger_words. -> cases"""
    from unicorn.x86_const import UC_X86_REG_SI, UC_X86_REG_ES, UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DI
    import rrtalk as TK
    at = K["RRST_RUN"] + K["RRRN_PMEET"]
    led_at = (MOD << 4) + s.E["ST_POVEND"]     # (20.17: the ledger's fields)
    tb_at = (MOD << 4) + s.E["st_tb"]
    n = 0
    for card in range(1, RS.PILOT_N):
        for pm in (0, 1 << card, 0x3E & ~(1 << card), 0xFF):
            s.poke(at, bytes([pm]))
            s.mu.mem_write(0x500, TK.op_bytes("unlock", [card]) + b"\0")
            s.setb("st_tgoto", 0xFF)
            s.setb("st_tleft", 0)
            s.mu.reg_write(UC_X86_REG_BX, 0)            # (20.17) THE LEDGER: before
            s.near("st_tlcp")
            s.mu.reg_write(UC_X86_REG_SI, 0x500)
            s.mu.reg_write(UC_X86_REG_ES, 0)
            s.near("st_tact")
            s.near("st_tlbld")                          # ...and after
            c = TK.ctx_new()
            c["pmeet"] = pm
            led0 = TK.ledger_state(c)
            TK.act(c, "unlock", [card])
            said = s.b("st_s_tlrn", 24).split(b"\0")[0].decode("latin-1")
            eq((s.state(at, 1)[0], s.b("st_tleft", 1)[0], said),
               (c["pmeet"], 4 | (8 if c.get("held") else 0), c["said"]),
               "unlock %d over PMEET %02Xh: the bit, st_tleft 4 | 8, the word" % (card, pm))
            led = [e for e in TK.ledger(led0, TK.ledger_state(c)) if e[0] == TK.TLK_PIL]
            ln = bytes(s.mu.mem_read(led_at + 3, 1))[0]
            got = bytes(s.mu.mem_read(led_at + 4, 4 * ln))
            eq(got, TK.ledger_bytes(led), "unlock %d over PMEET %02Xh: the ledger's entries" % (card, pm))
            if led:                                     # ...and its row's words
                s.mu.mem_write(tb_at, b" " * 42)
                s.mu.reg_write(UC_X86_REG_BX, 0)
                s.mu.reg_write(UC_X86_REG_CX, 42)
                s.mu.reg_write(UC_X86_REG_DI, 0)
                s.near("st_tlent")
                w = bytes(s.mu.mem_read(tb_at, 42)).decode("latin-1").rstrip()
                eq(w, TK.ledger_words(led[0]), "unlock %d: the ledger's row" % card)
                n += 1
            n += 1
    return n


def negatives(s, rnd, n=500):
    """THE NEGATIVE OUTCOMES (REGULUS-SPEC 20.15): `hurt`, `drain`, `lose` and
    `rep SPK` on the guest (st_tact: st_thurt, st_tlose, the speaker's
    faction) equal rrtalk's hurt / lose / spk_faction over random states -
    docked and in flight, hulls at 0, 1 and full, the link's RRSL_HURT part
    full, holds of goods, things, EFFECTS, CRATE and I_MSN crates, jump and
    sub tanks at and below their floors, every speaker - the hold, the
    armoury, the ship's hull, the tanks, the link, RRSL_REFIT, the
    standings and the foot's word (st_tleft 4, st_s_tlrn) alike. A MISSION
    GOOD is never lost, JUMP FUEL keeps a lane, SUB FUEL 2 units. -> cases"""
    from unicorn.x86_const import UC_X86_REG_SI, UC_X86_REG_BX
    import rrtalk as TK
    import rrmsn as MS
    run = K["RRST_RUN"]
    hold, armo = run + K["RRRN_HOLD"], run + K["RRRN_ARMOURY"]
    ship = run + K["RRRN_SHIP"]
    stand = run + K["RRRN_STAND"]
    o = S.nvb()
    jf, sf = K["RRST_NAV"] + o["JFUEL"], K["RRST_NAV"] + o["SFUEL"]
    hurt_at = (SCENE << 4) + K["RRSL"] + K["RRSL_HURT"]
    refit_at = (SCENE << 4) + K["RRSL"] + K["RRSL_REFIT"]
    left_at = (MOD << 4) + s.E["st_tleft"]
    word_at = (MOD << 4) + s.lst.label("st_s_tlrn")
    hmax_at = K["RRST_DSTAT"] + s.E.get("FSS_hull_max", 12)
    items = [i for nm, (i, g) in TK.RES.items() if i < TK.R_RUN]
    crates = [RS.I_MSN0 + k for k in range(7)] + [RS.I_EFFECTS, RS.I_CRATE]

    class Msn(object):
        def __init__(self, m):
            self.m = m

        def act(self, c, name, vals):
            MS.rep(self.m, vals[0], vals[1] - 256 if vals[1] & 0x80 else vals[1])
    seen = dict(hurt=0, drain=0, lose=0, rep=0, crate=0, floor=0, said=0, ledger=0)
    led_at = (MOD << 4) + s.E["ST_POVEND"]     # (20.17: the ledger's fields)
    for k in range(n):
        op = rnd.choice(("hurt", "hurt", "drain", "lose", "lose", "lose", "rep"))
        docked = rnd.random() < 0.5
        cls = rnd.randrange(RS.CLASS_N)
        sh = RS.ship_fresh(cls)
        sh["hull"] = rnd.choice((0, 1, 2, 3, sh["hull"], rnd.randrange(400)))
        cells = []
        for _ in range(rnd.randrange(0, 10)):
            it = rnd.choice(items + crates)
            cells.append((it, rnd.randrange(1, (RS.ITEMS[it]["stack"] if it < RS.I_MSN0 else 1) + 1)))
        cells = (cells + [(0, 0)] * RS.CELLS)[:RS.CELLS]
        rnd.shuffle(cells)
        jfuel, sfuel = rnd.randrange(0, 130), rnd.randrange(0, 40)
        hu = [rnd.choice((0, 0, 30, 99, 100)), rnd.choice((0, 0, 50, 100))]
        st6 = bytes(rnd.randrange(256) for _ in range(6))
        spk = rnd.choice((0, 1, 2, 0x80, 0x81, 0x82))
        sid, sfac = rnd.randrange(24), rnd.randrange(8)
        if op == "hurt" or op == "drain":
            vals = [rnd.choice((1, 10, 30, 100, 200, 255))]
        elif op == "lose":
            r = rnd.choice(items + crates * 3 + [TK.R_JFUEL, TK.R_SFUEL] * 6)
            vals = [r, rnd.choice((1, 2, 3, 5, 12, 999))]
        else:
            vals = [TK.F_SPK, rnd.choice((0xFF, 0xFE, 0xFC, 1, 2))]
        if op == "lose" and vals[0] < TK.R_RUN and rnd.random() < 0.7:     # (the
            r = vals[0]                                 # resource aboard, mostly)
            cells[rnd.randrange(RS.CELLS)] = (r, rnd.randrange(
                1, (RS.ITEMS[r]["stack"] if r < RS.I_MSN0 else 1) + 1))
        s.poke(hold, RS.hold_bytes(cells))
        s.poke(armo, RS.armoury_bytes([RS.ARM_EMPTY] * RS.ARMOURY_N))
        s.poke(ship, RS.ship_pack(sh))
        s.poke(K["RRST_RUN"] + K["RRRN_DOCK"], bytes([rnd.randrange(1, 9) if docked else 0]))
        s.poke(jf, bytes([jfuel, sfuel]) if sf == jf + 1 else bytes([jfuel]))
        s.poke(sf, bytes([sfuel]))
        s.poke(stand, st6)
        s.mu.mem_write(hurt_at, bytes(hu))
        s.mu.mem_write(refit_at, b"\0")
        s.mu.mem_write(left_at, b"\0")
        s.mu.mem_write(word_at, bytes(21))
        s.setb("st_tspk", spk)
        s.setb("st_tsid", sid)
        s.setb("st_sfac", sfac)
        s.mu.reg_write(UC_X86_REG_BX, 0)            # (20.17) THE LEDGER: before
        s.near("st_tlcp")
        s.mu.mem_write(0x500, TK.op_bytes(op, vals) + bytes(4))
        s.mu.reg_write(UC_X86_REG_SI, 0x500)
        s.near("st_tact")
        s.near("st_tlbld")                          # ...and after: the entries
        m = bytearray(MS.O_STAND + 6)
        m[MS.O_STAND:] = st6
        c = TK.ctx_new(hold=list(cells), arm=[RS.ARM_EMPTY] * RS.ARMOURY_N, cls=cls, ship=dict(sh),
                       docked=docked, jfuel=jfuel, sfuel=sfuel, hurt=list(hu), spk=spk, sid=sid,
                       sfac=sfac, msn=Msn(m), mask=RS.CLASSES[cls]["mask"])
        c["ship"]["hull"] = sh["hull"]
        if op == "hurt" and docked:
            c["hull_max"] = struct.unpack("<H", s.state(hmax_at, 2))[0]
        led0 = TK.ledger_state(c)
        TK.act(c, op, vals)
        what = "%s %r, docked %d, hull %d, hold %r, jfuel %d sfuel %d, link %r, spk %x/%d/%d" % (
            op, vals, docked, sh["hull"], [x for x in cells if x[1]], jfuel, sfuel, hu, spk, sid, sfac)
        got = (RS.hold_of(s.state(hold, 2 * RS.CELLS)),
               RS.ship_unpack(s.state(ship, RS.SHIP_SIZE))["hull"], s.state(jf, 1)[0], s.state(sf, 1)[0],
               list(bytes(s.mu.mem_read(hurt_at, 2))), bytes(s.mu.mem_read(refit_at, 1))[0],
               s.state(stand, 6))
        want = (TK._cells(c), c["ship"]["hull"], c["jfuel"], c["sfuel"], c["hurt"], int(c["refit"]),
                bytes(m[MS.O_STAND:]))
        eq(got, want, "st_tact " + what)
        lf = bytes(s.mu.mem_read(left_at, 1))[0]
        w = bytes(s.mu.mem_read(word_at, 21)).split(b"\0")[0].decode("latin-1")
        eq((lf & 4 and w) or None, c["said"], "the foot's word: " + what)
        ln = bytes(s.mu.mem_read(led_at + 3, 1))[0]     # (20.17) st_tln, st_tlog
        led = TK.ledger(led0, TK.ledger_state(c))
        eq(bytes(s.mu.mem_read(led_at + 4, 4 * ln)), TK.ledger_bytes(led), "the ledger: " + what)
        seen["ledger"] += bool(led)
        seen[op] += 1
        seen["crate"] += op == "lose" and vals[0] in crates and any(i == vals[0] for i, _ in cells)
        seen["floor"] += op == "lose" and vals[0] in (TK.R_JFUEL, TK.R_SFUEL) and \
            c["said"] == TK.NOLOSS and (jfuel or sfuel)
        seen["said"] += bool(c["said"])
    check(min(seen["hurt"], seen["lose"]) >= 100 and min(seen["drain"], seen["rep"]) >= 40
          and seen["crate"] >= 10 and seen["floor"] >= 10 and seen["said"] >= 150
          and seen["ledger"] >= 100,
          "the negatives' cases: %r" % seen)
    return n


def talktanks(s, rnd, n=300):
    """THE DOCKED COCKPIT'S TANKS AFTER A TALK (REGULUS-SPEC 27.13, the owner's
    report of 2026-12-12: a mission's `give JFUEL 1` showed only after LEAVE):
    `give`, `take`, `lose JFUEL n`, `givefuel` and `takefuel n` on the guest
    (st_tact: st_tjfuel, st_tsub, st_tlose) write the cockpit's RRSX tanks
    (st_htank: st_hud's tanks alone) as st_hud would for the record as it
    now stands - the units, the capacity, the subspace bar, RRFU_JLOW and
    RRFU_SLOW as it stood - docked (st_live) and only then; with st_live 0,
    NAV's tanks not counting (RRNVF_FUEL clear) or a `lose` at the floor
    (nothing lost) the cells are untouched,
    and the rest of the cockpit (RRSI, the racks, the lamps) never moves.
    -> cases"""
    from unicorn.x86_const import UC_X86_REG_SI
    import rrtalk as TK
    run = K["RRST_RUN"]
    ship = run + K["RRRN_SHIP"]
    o = S.nvb()
    nv = K["RRST_NAV"]
    sx_at = (SCENE << 4) + K["RRSX"]
    si_at = (SCENE << 4) + K["RRSI"]
    t0, t1 = K["RRSX_JFUEL"], K["RRSX_JFUEL"] + 4
    seen = dict(live=0, moved=0, still=0, jlow=0)
    for k in range(n):
        op = rnd.choice(("give", "give", "take", "lose", "givefuel", "takefuel"))
        live = rnd.random() < 0.75
        fuel = rnd.random() < 0.85
        cls = rnd.randrange(RS.CLASS_N)
        sh = RS.ship_fresh(cls)
        jcap, scap = rnd.choice((4, 5, 6, 7, 8)), rnd.choice((0, 40, 60, 80))
        jfuel, sfuel = rnd.randrange(0, jcap + 1), rnd.randrange(0, scap + 1)
        sh["jfuel"], sh["sfuel"] = jfuel, sfuel
        s.poke(ship, RS.ship_pack(sh))
        s.poke(run + K["RRRN_DOCK"], bytes([rnd.randrange(1, 9)]))
        navb = bytearray(s.state(nv, o["SIZE"]))
        navb[o["FLAGS"]] = (navb[o["FLAGS"]] & ~64) | (64 if fuel else 0)
        navb[o["JCAP"]], navb[o["JCAP"] + 1] = jcap, scap
        navb[o["JFUEL"]], navb[o["SFUEL"]] = jfuel, sfuel
        s.poke(nv, bytes(navb))
        sx0 = bytes(rnd.randrange(256) for _ in range(K["RRSX_SIZE"]))
        si0 = bytes(rnd.randrange(256) for _ in range(K["RRSI_SIZE"]))
        s.mu.mem_write(sx_at, sx0)
        s.mu.mem_write(si_at, si0)
        s.setb("st_live", int(live))
        amt = rnd.randrange(1, 4)
        vals = [amt] if op.endswith("fuel") else [TK.R_JFUEL, amt]
        s.mu.mem_write(0x500, TK.op_bytes(op, vals) + bytes(4))
        s.mu.reg_write(UC_X86_REG_SI, 0x500)
        s.near("st_tact")
        sx = bytes(s.mu.mem_read(sx_at, K["RRSX_SIZE"]))
        si = bytes(s.mu.mem_read(si_at, K["RRSI_SIZE"]))
        rsh = RS.ship_unpack(s.state(ship, RS.SHIP_SIZE))
        what = "%s %r, live %d, counting %d, tanks %d/%d %d/%d" % (op, vals, live, fuel, jfuel, jcap,
                                                                  sfuel, scap)
        eq((sx[:t0] + sx[t1:], si), (sx0[:t0] + sx0[t1:], si0), "the rest of the cockpit: " + what)
        lost = op != "lose" or rsh["jfuel"] != jfuel      # (20.15: NOTHING TO LOSE
        if live and fuel and lost:                          # at the floor - no write)
            nav = s.state(nv, o["SIZE"])
            jf = min(rsh["jfuel"], jcap)
            sf = min(rsh["sfuel"], scap)
            sl = 0 if rsh["sfuel"] > nav[o["SFUEL"]] else sx0[K["RRSX_FUELF"]] & K["RRFU_SLOW"]
            fl = sl | (K["RRFU_JLOW"] if jf < RS.FUEL["jlow"] else 0)
            want = (jf, jcap, sf * 255 // scap if scap else 0, fl)
            eq(tuple(sx[t0:t1]), want, "st_htank's tanks: " + what)
            seen["live"] += 1
            seen["moved"] += tuple(sx[t0:t1]) != tuple(sx0[t0:t1])
            seen["jlow"] += bool(fl & K["RRFU_JLOW"])
        else:
            eq(sx[t0:t1], sx0[t0:t1], "the tanks untouched (not docked live, or not counting): " + what)
            seen["still"] += 1
    s.setb("st_live", 0)
    check(seen["live"] >= n // 2 and seen["moved"] >= n // 3 and seen["still"] >= 30 and seen["jlow"] >= 30,
          "the talk's tanks' cases: %r" % seen)
    return n


def lasting(s, rnd, n=500):
    """THE LASTING COSTS (REGULUS-SPEC 20.16, RR_ABI 149): `track`, `jam`,
    `debt`, `pinch` and `unrack` on the guest (st_tact: st_ttrack, st_tjam,
    st_tdebt, st_tpinch, st_tunrack) equal rrtalk's over random states -
    docked and in flight, every class, utility slots of every kind (stock,
    EMPTY, jammable and not, past the table), slots already jammed, holds of
    goods, things, upgraded INSTANCES, CRATE and I_MSN crates, reserves of 0,
    1 and many, every speaker - RRRN_TALKX's four bytes, the hold, the
    armoury, the ship record, NAV's odds byte, FLT's putil, the recording's
    LOST, RRSL_REFIT and RRSL_PSTAT, THE DERIVED SHIP (RRST_DSTAT: a jammed
    slot flies nothing, rrship.ship_clean) and the foot's word alike. The
    reserve never reaches zero. -> cases"""
    from unicorn.x86_const import UC_X86_REG_SI
    import rrtalk as TK
    run = K["RRST_RUN"]
    hold, armo, ship = run + K["RRRN_HOLD"], run + K["RRRN_ARMOURY"], run + K["RRRN_SHIP"]
    tx = run + K["RRRN_TALKX"]
    odds = K["RRST_NAV"] + S.nvb()["ODDS"]
    putil, recf = FSQ["FS_putil"], K["RRST_REC"] + K["RRSR_FLAGS"]
    refit_at = (SCENE << 4) + K["RRSL"] + K["RRSL_REFIT"]
    pstat_at = (SCENE << 4) + K["RRSL"] + K["RRSL_PSTAT"]
    left_at = (MOD << 4) + s.E["st_tleft"]
    word_at = (MOD << 4) + s.lst.label("st_s_tlrn")
    items = [i for nm, (i, g) in TK.RES.items() if i < TK.R_RUN]
    crates = [RS.I_MSN0 + k for k in range(7)] + [RS.I_EFFECTS, RS.I_CRATE]
    wids = [w for w in range(1, RS.W_N) if RS.WEAPONS[w]["form"] != RS.WT_AUTO and RS.arm_base((w, 0, 0, 0))]
    uts = list(range(0, RS.U_N)) + [RS.U_EMPTY, 30]
    seen = dict(track=0, jam=0, jammed=0, debt=0, pinch=0, inst=0, unrack=0, kept=0)
    for k in range(n):
        op = rnd.choice(("track", "jam", "jam", "jam", "debt", "pinch", "pinch", "unrack", "unrack"))
        docked = rnd.random() < 0.5
        cls = rnd.randrange(RS.CLASS_N)
        sh = RS.ship_fresh(cls)
        sh["util"] = [rnd.choice(uts), rnd.choice(uts)]
        sh["rsv"] = [rnd.choice((0, 0, 1, 2, 3, 40, 999)), rnd.choice((0, 1, 7, 60))]
        arm = [RS.ARM_EMPTY] * RS.ARMOURY_N
        cells = []
        for _ in range(rnd.randrange(0, 10)):
            if rnd.random() < 0.25:
                e = rnd.randrange(RS.ARMOURY_N)
                arm[e] = (rnd.choice(wids), rnd.choice((0, 0x11, 0x12, 0x23)), rnd.choice((0, 0x31)),
                          rnd.randrange(40))
                cells.append((RS.I_ARMOURY + e, 1))
                continue
            it = rnd.choice(items + crates)
            cells.append((it, rnd.randrange(1, (RS.ITEMS[it]["stack"] if it < RS.I_MSN0 else 1) + 1)))
        cells = (cells + [(0, 0)] * RS.CELLS)[:RS.CELLS]
        rnd.shuffle(cells)
        tx0 = rnd.choice((0, 0, TK.TX_TRACK, TK.TX_JAM0, TK.TX_JAM0 << 1, 3 << TK.TX_CREDSH))
        debt0 = rnd.choice((0, 0, 50, 0xFFF0))
        od0, pu0 = rnd.choice((0, 9, 20, 25, 0x80)), rnd.randrange(256)
        spk, sid, sfac = rnd.choice((0, 1, 2, 0x81, 0x82)), rnd.randrange(24), rnd.randrange(8)
        if op == "jam":
            vals = [rnd.choice([TK.J_ANY] * 3 + sorted(TK.JAMMABLE))]
        elif op == "debt":
            vals = [rnd.choice((1, 40, 120, 9999))]
        elif op == "unrack":
            vals = [rnd.choice((1, 3, 12, 255))]
        else:
            vals = []
        s.poke(hold, RS.hold_bytes(cells))
        s.poke(armo, RS.armoury_bytes(arm))
        s.poke(ship, RS.ship_pack(sh))
        s.poke(tx, struct.pack("<BBH", tx0, 0, debt0))
        s.poke(run + K["RRRN_DOCK"], bytes([rnd.randrange(1, 9) if docked else 0]))
        s.poke(odds, bytes([od0]))
        s.poke(putil, bytes([pu0]))
        s.poke(recf, b"\0")
        for a in (refit_at, pstat_at, left_at):
            s.mu.mem_write(a, b"\0")
        s.mu.mem_write(word_at, bytes(21))
        s.setb("st_tspk", spk)
        s.setb("st_tsid", sid)
        s.setb("st_sfac", sfac)
        s.mu.mem_write(0x500, TK.op_bytes(op, vals) + bytes(4))
        s.mu.reg_write(UC_X86_REG_SI, 0x500)
        s.near("st_tact")
        c = TK.ctx_new(hold=list(cells), arm=list(arm), cls=cls, ship=RS.ship_unpack(RS.ship_pack(sh)),
                       docked=docked, spk=spk, sid=sid, sfac=sfac, tx=tx0, debt=debt0, odds=od0,
                       putil=pu0, mask=RS.CLASSES[cls]["mask"])
        rsv0 = list(c["ship"]["rsv"])
        TK.act(c, op, vals)
        what = "%s %r, docked %d, %s utils %r, tx %02X debt %d, hold %r, rsv %r, spk %x/%d/%d" % (
            op, vals, docked, RS.CLASS_NAMES[cls], sh["util"], tx0, debt0,
            [x for x in cells if x[1]], rsv0, spk, sid, sfac)
        rblk = s.state(run, RS.RUN_SAVED)
        got = (RS.hold_of(s.state(hold, 2 * RS.CELLS)), RS.armoury_of(rblk),
               RS.ship_unpack(s.state(ship, RS.SHIP_SIZE)), struct.unpack("<BBH", s.state(tx, 4)),
               s.state(odds, 1)[0], s.state(putil, 1)[0], s.state(recf, 1)[0] & K["RRSRF_LOST"] != 0,
               bytes(s.mu.mem_read(refit_at, 1))[0], bytes(s.mu.mem_read(pstat_at, 1))[0])
        want = (TK._cells(c), [tuple(e) for e in c["arm"]], c["ship"], (c["tx"], 0, c["debt"]),
                c["odds"], c["putil"], c["lost"], int(c["refit"]), int(c["pstat"]))
        eq(got, want, "st_tact " + what)
        if c["pstat"]:                      # THE DERIVED SHIP: a jammed slot's
            eq(s.state(K["RRST_DSTAT"], 48), RS.derive_ship(RS.run_ship(rblk), RS.run_cargo(rblk)),
               "st_pstat's derived ship after " + what)
        lf = bytes(s.mu.mem_read(left_at, 1))[0]
        w = bytes(s.mu.mem_read(word_at, 21)).split(b"\0")[0].decode("latin-1")
        eq((lf & 4 and w) or None, c["said"], "the foot's word: " + what)
        for m in (0, 1):                    # THE RESERVE NEVER REACHES ZERO
            check(not rsv0[m] or got[2]["rsv"][m] * 2 >= rsv0[m],
                  "unrack took more than half a reserve: " + what)
        seen[op] += 1
        seen["jammed"] += op == "jam" and c["said"] != TK.NOLOSS
        seen["inst"] += op == "pinch" and (c["said"] or "").endswith(TK.STOLEN) and any(
            i >= RS.I_ARMOURY and (i, k_) not in TK._cells(c) for i, k_ in cells if k_)
        seen["kept"] += op == "unrack" and c["said"] == TK.NOLOSS and any(rsv0)
    check(min(seen["jam"], seen["pinch"], seen["unrack"]) >= 70 and min(seen["track"], seen["debt"]) >= 30
          and seen["jammed"] >= 30 and seen["inst"] >= 3 and seen["kept"] >= 3,
          "the lasting costs' cases: %r" % seen)
    return n


def docks(s, rnd, n=300):
    """A FRESH DOCK (REGULUS-SPEC 20.16.2-3: st_dock's st_tdock) equals
    rrtalk.dock_settle over random runs: the jammed slots back (RRSL_REFIT,
    the derived ship anew), a debt whose creditor is the station's faction
    collected ONCE - all of it, or what there is and the rest forgiven at
    standing -1 - and the dock's NOTE (st_dnote, st_s_tlrn); then a second
    fresh dock collects nothing. -> cases"""
    import rrtalk as TK
    import rrmsn as MS
    run = K["RRST_RUN"]
    tx, cr, stand = run + K["RRRN_TALKX"], run + K["RRRN_CREDITS"], run + K["RRRN_STAND"]
    refit_at = (SCENE << 4) + K["RRSL"] + K["RRSL_REFIT"]
    pstat_at = (SCENE << 4) + K["RRSL"] + K["RRSL_PSTAT"]
    word_at = (MOD << 4) + s.lst.label("st_s_tlrn")

    class Msn(object):
        def __init__(self, m):
            self.m = m

        def act(self, c, name, vals):
            MS.rep(self.m, vals[0], vals[1] - 256 if vals[1] & 0x80 else vals[1])
    seen = dict(paid=0, short=0, other=0, jam=0)
    for k in range(n):
        s.poke(K["RRST_RUN"] + K["RRRN_SHIP"], RS.ship_pack(RS.ship_fresh(rnd.randrange(RS.CLASS_N))))
        f = rnd.randrange(8)
        tx0 = rnd.choice((0, TK.TX_JAM0, TK.TX_JAM, TK.TX_TRACK)) | f << TK.TX_CREDSH
        debt0 = rnd.choice((0, 1, 120, 999, 0xFFFF))
        cr0 = rnd.choice((0, 5, 120, 1000, 0x12345, 9999999))
        sfac = rnd.choice((f, f, rnd.randrange(8)))
        st6 = bytes(rnd.randrange(256) for _ in range(6))
        s.poke(tx, struct.pack("<BBH", tx0, 0, debt0))
        s.poke(cr, struct.pack("<I", cr0))
        s.poke(stand, st6)
        s.setb("st_sfac", sfac)
        s.setb("st_dnote", 0)
        m = bytearray(MS.O_STAND + 6)
        m[MS.O_STAND:] = st6
        c = TK.ctx_new(tx=tx0, debt=debt0, credits=cr0, sfac=sfac, msn=Msn(m))
        for rnd2 in (0, 1):                 # ONCE: the second dock finds nothing
            s.mu.mem_write(refit_at, b"\0")
            s.mu.mem_write(pstat_at, b"\0")
            s.mu.mem_write(word_at, bytes(21))
            s.near("st_tdock", es=STATE)
            TK.dock_settle(c)
            what = "dock %d: tx %02X debt %d credits %d, the station's faction %d" % (
                rnd2 + 1, tx0, debt0, cr0, sfac)
            got = (struct.unpack("<BBH", s.state(tx, 4)), struct.unpack("<I", s.state(cr, 4))[0],
                   s.state(stand, 6), bytes(s.mu.mem_read(refit_at, 1))[0],
                   bytes(s.mu.mem_read(pstat_at, 1))[0])
            want = ((c["tx"], 0, c["debt"]), c["credits"], bytes(m[MS.O_STAND:]), int(c["refit"]),
                    int(c["pstat"]))
            eq(got, want, "st_tdock " + what)
            w = bytes(s.mu.mem_read(word_at, 21)).split(b"\0")[0].decode("latin-1")
            eq((s.b("st_dnote", 1)[0] and w) or None, c["note"], "the dock's note: " + what)
            if not rnd2:
                seen["paid"] += (c["note"] or "").startswith("DEBT PAID")
                seen["short"] += c["note"] == TK.DEBT_LEFT
                seen["other"] += bool(f) and f != sfac
                seen["jam"] += bool(tx0 & TK.TX_JAM)
            c["refit"] = c["pstat"] = False
    check(min(seen.values()) >= 20, "the docks' cases: %r" % seen)
    return n


def kept(s, cs, rnd):
    """THE SELECTIONS KEPT (19.18.3.1, the owner 2026-12-13): back from the
    pages (st_pgback's return, as MISSIONS' board, the tutorial and the
    talk come back) the station's menu entry, BUY's row and OUTFIT's slot
    and the hold's tab and cell are where they were left - BUY's row held to
    the stock's rows; a mode's entry (and the arrival's own pages, opened
    before any screen was drawn) starts them at the defaults. -> cases."""
    n = 0
    for c in cs:
        k, h, hd, cr, hull, route, parts = c
        r3 = run3(k, list(h), 50000, hull, hd, route, parts)
        setup(s, r3)
        v = view(r3)
        for _ in range(8):
            sysb, sts = rnd.choice([x for x in SYSTEMS if x[1]])
            st = dock(s, sysb, rnd.choice(sts) + 1, 3, 3, 0)
            if (RS.stn_entry(v, st, RS.M_BUY)[0] and RS.stn_entry(v, st, RS.M_OUTFIT)[0]
                    and len(st['stock']) >= 2):
                break
        else:
            continue
        tag = "%s kept %r" % (RS.CLASS_NAMES[k], st['name'])
        b = lambda nm: s.b(nm, 1)[0]                    # noqa: E731
        s.open(K["RRMO_STATION"])
        ok = check((b("st_sel"), b("st_mcur"), b("st_pcur")) == (RS.M_SELL, 0, 0),
                   "%s: a fresh dock's selections %r" % (tag, (b("st_sel"), b("st_mcur"), b("st_pcur"))))
        m = rnd.randrange(1, len(st['stock']))
        s.sel(RS.M_BUY)
        s.key("enter")
        for _ in range(m):
            s.key("down")
        s.key("esc")
        s.sel(RS.M_OUTFIT)
        s.key("enter")
        s.key("down")
        s.key("esc")
        s.key("down")                                   # (MISSIONS)
        s.near("st_pgback", 3)                          # (RRPGB_STATION)
        ok &= check((b("st_sel"), b("st_foc"), b("st_pg")) == (RS.M_MISSIONS, 0, 0),
                    "%s: back from the pages, the menu on %d focus %d page %d, want MISSIONS"
                    % (tag, b("st_sel"), b("st_foc"), b("st_pg")))
        ok &= cmp_panel(s, RS.stn_panel(v, st, RS.M_MISSIONS, s.form),
                        "%s: back from the pages, the panel" % tag)
        for _ in range(RS.M_MISSIONS - RS.M_BUY):
            s.key("up")
        s.key("enter")
        ok &= check(b("st_mcur") == m, "%s: BUY reopened on row %d, want %d" % (tag, b("st_mcur"), m))
        s.key("esc")
        s.setb("st_mcur", 0xF0)                         # (the stock shorter)
        s.key("enter")
        ok &= check(b("st_mcur") == len(st['stock']) - 1, "%s: BUY's row held to the stock: %d, want %d"
                    % (tag, b("st_mcur"), len(st['stock']) - 1))
        s.key("esc")
        s.sel(RS.M_OUTFIT)
        s.key("enter")
        ok &= check(b("st_pcur") == 1, "%s: OUTFIT reopened on slot %d, want 1" % (tag, b("st_pcur")))
        s.key("esc")
        s.setb("st_okeep", 0)                           # (a mode's entry: the
        s.near("st_pgback", 3)                          # arrival's own pages)
        ok &= check((b("st_sel"), b("st_mcur"), b("st_pcur")) == (RS.M_SELL, 0, 0),
                    "%s: the arrival's pages back, the selections %r, want the defaults"
                    % (tag, (b("st_sel"), b("st_mcur"), b("st_pcur"))))
        s.open(K["RRMO_HOLD"])                          # THE HOLD: its cell, its tab
        c0 = b("st_cur")
        for kk in ("right", "down", "right"):
            s.key(kk)
        c1 = b("st_cur")
        s.key("tab")
        s.near("st_pgback", 2)
        ok &= check((b("st_tab"), b("st_pg"), b("st_cur")) == (1, 1, c1),
                    "%s: the hold back from the pages: tab %d page %d cell %d, want 1, 1, %d (opened on %d)"
                    % (tag, b("st_tab"), b("st_pg"), b("st_cur"), c1, c0))
        s.open(K["RRMO_HOLD"])
        ok &= check((b("st_tab"), b("st_cur")) == (0, c0), "%s: the hold afresh: tab %d cell %d"
                    % (tag, b("st_tab"), b("st_cur")))
        n += 1
        if not ok:
            break
    return n


def newshide(img, lst):
    """(REGULUS-SPEC 21.15.7) THE STATION'S NEWS on the guest: st_tdraw over
    the HAILS topic as built (rrtext.topic_bytes, in the window) for every
    faction's station nodes, the run's TF_NEWS clear and set - the choices it
    keeps (st_tnch) and the first one's label (st_tch0) are rrtalk's
    shown_choices: CLEARED's ANY NEWS? HIDDEN (not greyed) without news,
    first with it; nothing else moves. RED ARMS: the hide's jump made
    unconditional (ANY NEWS? on every station) and IFNEWS's flag doctored
    (14 -> 13: hidden at a station with news) must each differ. -> cases"""
    import rrtalk as TK
    import rrtext as TX
    import rrfac
    from unicorn.x86_const import UC_X86_REG_EFLAGS
    win = TX.TOPIC_WIN
    tb = TX.topic_bytes("HAILS")
    nodes = TK.topic_nodes("HAILS")
    names = rrfac.talk_tables()[0][1:]
    at = [TK.START(nm, k) for nm in names for k in ("HAIL1", "HAIL2", "HAIL3", "REHAIL", "CLEARED", "NEWS")]
    tf = K["RRST_RUN"] + K["RRRN_TFLAGS"]
    seq = img.index(bytes([0x3E]) + struct.pack("<H", equs(img, lst)["st_top"]) + bytes([TK.OPS["ifnews"][0], 0x75]),
                    lst.label("st_tdraw")) + 4              # (the hide's jne)
    flag = img.index(bytes([0xB3, TK.TF_NEWS]), lst.label("st_tcond"))    # (IFNEWS's mov bl)

    def run(patch):
        s = Stn(img, lst, "lo", patch=patch)

        def svc(uc, n, ud):                 # (RRSV_TOPIC: the window holds it, CF=0)
            uc.reg_write(UC_X86_REG_AX, 0)
            uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)
        s.mu.hook_add(UC_HOOK_INTR, svc)
        s.mu.mem_write(win, tb)
        out = []
        for flags in (0, 1 << TK.TF_NEWS, 0xFFFF & ~(1 << TK.TF_NEWS), 0xFFFF):
            s.poke(tf, struct.pack("<H", flags))
            for nd in at:                   # (the window again each node: the
                s.mu.mem_write(win, tb)     # harness's other zero segments share it)
                s.setb("st_tnode", nd)
                s.setb("st_tspk", K["RRTS_STN"])
                s.near("st_tdraw")
                n = s.b("st_tnch", 1)[0] & 7
                p0 = struct.unpack("<H", s.b("st_tch0", 2))[0]
                lab = bytes(s.mu.mem_read(p0, 32)).split(b"\0")[0]
                out.append((nd, flags, n, lab))
        return out

    got = run(None)
    want = []
    for nd, flags, _, _ in got:
        chs = TK.shown_choices(TK.ctx_new(flags=flags), nodes[nd])
        want.append((nd, flags, len(chs), bytes(chs[0][0])))
    eq(got, want, "st_tdraw keeps rrtalk.shown_choices: ANY NEWS? hidden without TF_NEWS, first with it")
    cl = [x for x in got if x[0] in [TK.START(nm, "CLEARED") for nm in names]]
    check(any(x[2] == 1 for x in cl) and any(x[2] == 2 and x[3] == b"ANY NEWS?" for x in cl),
          "CLEARED both ways: DOCK alone, and ANY NEWS? over it")
    check(run([(seq, bytes([0xEB]))]) != want, "red arm: the hide's jump unconditional - differs")
    check(run([(flag + 1, bytes([TK.TF_NEWS - 1]))]) != want, "red arm: IFNEWS's flag 13 - differs")
    return len(got)


def main():
    img = open(os88build.at("build/rrstn.bin"), "rb").read()
    lst = Lst()
    # THE TALKS' ENGINE is STN's own again (REGULUS-SPEC 19.13.4; TLK's in
    # slot M5 from RR_ABI 117 to 145): its cases and red arms run STN's image
    timg, tlst = img, lst
    for nm in ('REPAIR', 'REARM', 'REFUEL', 'JFUEL', 'OUTFIT', 'MARKET'):   # (rrabi's RRSS_*
        check(K['RRSS_' + nm] == getattr(RS, 'SVC_' + nm), "RRSS_%s is not rrship's" % nm)   # are rrship's)
    rnd = random.Random(0x5717)
    cs = cases(rnd)
    pcs = pannier_cases(random.Random(0x9A4))
    cs += pcs
    systems(rnd)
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
        if form == "lo":
            nrec = records(s, rnd)
            check(crossing(s, random.Random(0x5E11)) == 160, "the crossing's docks")
            ts = Stn(timg, tlst, form)
            cargo(ts, random.Random(0xCA60))
            nreq = requirement(ts, tlst, random.Random(0x20D3))
            check(newshide(timg, tlst) == 4 * 36, "the station's news: its cases")
            check(nreq == 1020, "the requirement's cases")    # (600 + 300 swept (20.13.1) + 120)
            check(mcargoroom(ts, tlst, random.Random(0x24B1)) == 300, "the mission crate's room cases")
            import rrtalk as TK0
            nb, nn = noroomhide(timg, tlst, random.Random(0x24B3))
            check(nb == 0 and nn >= 240 and NOROOM_SEEN.get(("sel", True)) and NOROOM_SEEN.get(("sel", False)),
                  "NO ROOM, LEAVE IT on the guest (its cursor with room and without): %d cases, %d wrong"
                  % (nn, nb))
            hide = img.index(bytes([0x3E]) + struct.pack("<H", equs(timg, tlst)["st_top"])
                             + bytes([TK0.OPS["ifnoroom"][0], 0x75]), tlst.label("st_tdraw")) + 4
            check(noroomhide(timg, tlst, random.Random(0x24B4), 4, [(hide, bytes([0xEB]))])[0] > 0,
                  "RED ARM: IFNOROOM's hide skipped (LEAVE IT always shown) - differs")
            off, b = tlst.line(r"cmc", "st_tcond")
            check(noroomhide(timg, tlst, random.Random(0x24B5), 4, [(off, b"\x90" * len(b))])[0] > 0,
                  "RED ARM: IFNOROOM not inverted (room itself: LEAVE IT shown with room) - differs")
            off, b = tlst.line(r"jb \.dk", "st_tdraw")
            check(noroomhide(timg, tlst, random.Random(0x24B6), 4, [(off, b"\xEB" + b[1:])])[0] > 0,
                  "RED ARM: a hidden default kept (the cursor past the choices with room) - differs")
            db_, dd, dm, dn = defaultsel(timg, tlst)
            check(db_ == 0 and dn > 800 and dm >= 15 and dd > 3 * dn, "THE DEFAULT on the guest: %d "
                  "nodes, %d draws over every grey mask, %d marked (the demands' refusals), %d wrong"
                  % (dn, dd, dm, db_))
            check(SKIP_NEWS.get(0) == {(b"ANY NEWS?", 2, 0)} and SKIP_NEWS.get(1) == {(b"ANY NEWS?", 2, 1)},
                  "ANY NEWS? greyed (NOTHING NEW): the cursor on the next choice, not greyed: on it %r"
                  % SKIP_NEWS)
            off, b = tlst.line(r"shr al, cl\s+; so a stray", "st_tdraw")
            check(defaultsel(timg, tlst, [(off, b"\x90" * len(b))])[0] >= 18,
                  "RED ARM: the default bits not shifted down (the cursor off the refusal) - differs")
            off, b = tlst.line(r"jz \.ds", "st_tdraw")
            check(defaultsel(timg, tlst, [(off, b"\xEB" + b[1:])])[0] >= 100,
                  "RED ARM: the grey skip off (the cursor left on a greyed choice) - differs")
            check(troll(ts, random.Random(0x3C14)) == 600, "the roll's cases")
            check(meeting(ts) == 30, "the meetings' cases (23.18.8): 20 unlocks, 10 ledger rows")
            check(negatives(ts, random.Random(0x3D3F)) == 500, "the negatives' cases")
            check(lasting(ts, random.Random(0x4E16)) == 500, "the lasting costs' cases")
            check(talktanks(ts, random.Random(0x7A17)) == 300, "the talk's tanks' cases")
            check(docks(ts, random.Random(0x4D0C)) == 300, "the fresh docks' cases")
            ncon = contraband(ts, random.Random(0xC0DA))
            sn = CONTRA_SEEN
            check(ncon == 400 and all(sn.get(k) for k in (("ifcontra", True), ("ifcontra", False),
                                                          ("ifback", True), ("ifback", False),
                                                          ("iflot", True), ("iflot", False), "skips"))
                  and any(k[0] == "backroom" and k[1] == 0x41 for k in sn if isinstance(k, tuple))
                  and any(k[0] == "backroom" and k[1] is None for k in sn if isinstance(k, tuple))
                  and any(k[0] == "scan" and k[1] == 0x37 for k in sn if isinstance(k, tuple)),
                  "(28.11.7) the contraband cases met every op's outcomes: %r" % sorted(map(str, sn)))
            check(min(BHINT) >= 5, "(28.11.3) the back room's states at the open met: %r" % BHINT)
            # RED ARMS (28.11): the back room's sting odds doctored (BR_STING
            # 200 at every law), the hidden cell's skip in ifcargo/takecargo
            # off (st_thcz answering never), the back room's cap ignored
            import harness
            for nm, pa in (("BR_STING 200", [(tlst.label("stn_brst"), bytes([200] * 4))]),
                           ("the hidden cell not skipped",
                            [(tlst.label("st_thcz"), bytes([0x0C, 0x01, 0xC3]))]),    # or al, 1; ret
                           ("the back room's cap ignored",
                            [(tlst.label("st_kcap"), bytes([0xB0, 0x63, 0xC3]))])):   # mov al, 99; ret
                n0 = len(harness._FAILED)
                contraband(Stn(timg, tlst, "lo", patch=pa), random.Random(0xC0DA), 120)
                caught = len(harness._FAILED) > n0
                del harness._FAILED[n0:]
                check(caught, "RED ARM %s: the doctored image still agrees with rrtalk" % nm)
        for c in cs:
            inventory(s, c, form)
            station(s, c, form, rnd=rnd)
        for c in cs[::5]:
            station(s, c, form, RS.SVC_REPAIR, rnd=rnd)
            station(s, c, form, RS.SVC_REARM | RS.SVC_REFUEL, rnd=rnd)
            n += 1
        for c in cs:
            tabs(s, c, form)
        orng = random.Random(0x0F17 + len(form))
        frng = random.Random(0x7E1 + len(form))
        for c in cs:
            for _ in range(3):
                refuel(s, c, form, frng)
        for i, c in enumerate(cs):
            outfit(s, c, form, orng)
            leave(s, form, orng)
            market(s, c, form, orng, nofit=i % 6 == 5)  # (a sixth seeks a WON'T FIT row)
        for c in never_cases():         # (12.7.5.6) a never-taken stat: no row
            v_ = view(run3(c[0], list(c[1]), c[3], c[4], c[2], c[5], c[6]))
            for sl in (RS.SL_GUN, RS.SL_ALT):
                f_ = RS.mount_now(v_, sl)
                ups_ = [x for kd, x in RS.outfit_rows(v_, None, sl) if kd == RS.O_UP]
                check(f_ is None or all(RS.up_fits(f_[0], x) for x in ups_),
                      "%s %s: OUTFIT lists a stat its weapon never takes: %r" % (form, RS.CLASS_NAMES[c[0]], ups_))
            outfit(s, c, form, orng)
        check(kept(s, cs[::3], random.Random(0x5E1 + len(form))) > 10,
              "%s: (19.18.3.1) too few stations kept their selections to say anything" % form)
    # (19.4.1) the PANNIER cases mean what they say, on the host's side:
    # the bay's refusal and the hull's met, the cells two more
    why = set()
    for k, h, hd, cr, hull, route, parts in pcs:
        v = view(run3(k, h, 99999, hull, hd, route, parts))
        for sl in (RS.SL_UT1, RS.SL_UT2):
            if RS.bay_full(v, sl):
                why.add('EMPTY THE BAY FIRST')
        if not RS.PANNIER_PMASK[k]:
            why.add(RS.fit_why(v, RS.SL_UT1, RS.util_item(RS.U_PANNIER)) if RS.CLASSES[k]['uslots'] else None)
        if RS.U_PANNIER in parts.util:
            check(bin(hmask(k, parts)).count("1") == bin(RS.CLASSES[k]['mask']).count("1") + 2,
                  "%s: a PANNIER's two cells" % RS.CLASS_NAMES[k])
    check({'EMPTY THE BAY FIRST', 'HULL HAS NO ROOM'} <= why,
          "the PANNIER cases met neither refusal: %r" % why)
    print("t_regulus_stn: %d cases x 2 forms, %d classes, %d ejects refused, %d station records"
          % (len(cs), len(RS.CLASSES), REFUSED[0], nrec))
    check(REFUSED[0] > 0, "no eject met a full pod: the refusal was never exercised")
    print("t_regulus_stn: %d OUTFIT rows taken, %d market buys, %d leaves, %d cockpits" % (OUTFITS[0], BOUGHT[0], LEAVES[0], COCKPITS[0]))
    check(TRADED[0] > 20 and TRADED[1] > 20, "28.5: %d buys and %d sales of a trade good, their "
          "records held to rrship.here_deal" % tuple(TRADED))
    check(OUTFITS[0] > 100, "OUTFIT took too few rows to say anything")
    print("t_regulus_stn: the market warned WILL NOT FIT THIS SHIP on %d rows (19.18.7)" % WARNED[0])
    check(WARNED[0] > 10, "the market's WON'T FIT warning too rarely met to say anything")
    print("t_regulus_stn: OUTFIT took %d SELL, %d REMOVE, %d FIT (%d bringing rounds), %d UPGRADE rows"
          % (KINDS.get(RS.O_SELL, 0), KINDS.get(RS.O_REMOVE, 0), KINDS.get(RS.O_FIT, 0),
             KINDS.get('rounds', 0), KINDS.get(RS.O_UP, 0)))
    check(KINDS.get(RS.O_SELL, 0) > 10 and KINDS.get(RS.O_REMOVE, 0) > 10 and KINDS.get('rounds', 0) > 5,
          "OUTFIT's SELL, REMOVE and a fit with rounds too rarely taken to say anything")
    print("t_regulus_stn: OUTFIT's DRIVE grades bought (12.7.5.2): %d" % KINDS.get('drive', 0))
    check(KINDS.get('drive', 0) > 5, "a DRIVE grade bought at OUTFIT too rarely to say anything")
    print("t_regulus_stn: OUTFIT's PART slots (19.18.5.1): %d FIT, %d REMOVE, %d SELL"
          % (PARTK.get(RS.O_FIT, 0), PARTK.get(RS.O_REMOVE, 0), PARTK.get(RS.O_SELL, 0)))
    check(PARTK.get(RS.O_FIT, 0) > 5 and PARTK.get(RS.O_REMOVE, 0) + PARTK.get(RS.O_SELL, 0) > 5,
          "a part fitted, removed or sold at OUTFIT too rarely to say anything")
    print("t_regulus_stn: REFUEL's page %d times, %d purchases, %d with jump fuel's stock taken"
          % tuple(REFUELS))
    print("t_regulus_stn: the inventory's popup %d times, %d closes put back every byte" % tuple(POPUPS))
    check(POPUPS[0] > 50, "the popup opened too rarely to say anything")
    print("t_regulus_stn: ENTER opened the popup %d times and closed it %d" % tuple(ENTERS))
    check(ENTERS[0] > 20 and ENTERS[1] > 20, "ENTER opened or closed the popup too rarely to say anything")
    check(REFUELS[1] > 20 and REFUELS[2] > 10, "REFUEL's page bought too little to say anything")
    print("t_regulus_stn: THE QUANTITY (19.18.15): %d sales of part of a stack, %d buys of more than "
          "one unit, %d REARMs of less than all" % tuple(QTYS))
    check(QTYS[0] > 20 and QTYS[1] > 20 and QTYS[2] > 10, "the quantity chosen too rarely to say anything")
    heavy = [c for c in cs if c[1][RS.inv_first(RS.CLASSES[c[0]]['mask'])][0]][:4]
    red(img, lst, "the selections kept (19.18.3.1)", r"cmp byte \[st_okeep\], 3", "st_odraw",
        lambda b: b[:-1] + bytes([0x7F]), lambda s: kept(s, cs[:6], random.Random(11)))
    red(img, lst, "LOAD_SH", r"mov cl, STN_LOADSH", "st_fit",
        lambda b: b[:-1] + bytes([1]), lambda s: [inventory(s, c, "lo") for c in heavy])
    red(img, lst, "a section's price", r"dw STN_NRCELL", "st_ubase",
        lambda b: b[:-2] + bytes([b[-2] + 1, b[-1]]),
        lambda s: [station(s, c, "lo", rnd=random.Random(7)) for c in cs if c[2]])
    red(img, lst, "the jump fuel's odds (the system's, 21.10)", r"mov ah, \[es:RRST_SYS \+ 15\]",
        "st_srec", lambda b: b[:-2] + bytes([(b[-2] - 1) & 0xFF, b[-1]]),
        lambda s: records(s, random.Random(9)))
    red(img, lst, "standing's price level (24.10: x (17 - s) / 16)", r"add ax, 16", "st_srec",
        lambda b: b[:-1] + bytes([17]), lambda s: records(s, random.Random(9)))
    # (19.18.16.2) the sale's % and the buy's floor, each doctored away
    red(img, lst, "equipment's sell % (19.18.16.2)", r"add al, STN_NSELLEQ", "st_srec",
        lambda b: b[:-1] + bytes([b[-1] + 12]), lambda s: crossing(s, random.Random(0x5E12), 12))
    red(img, lst, "the buy's floor (19.18.16.2)", r"cmp bl, STN_NIEQ1", "st_iprice",
        lambda b: b[:-1] + bytes([0]), lambda s: crossing(s, random.Random(0x5E13), 24))
    red(img, lst, "a station's price variation", r"mov ah, STN_NVARY \* 2 \+ 1", "st_iprice",
        lambda b: b[:-1] + bytes([b[-1] + 2]),
        lambda s: [market(s, c, "lo", random.Random(5)) for c in cs[::4]])
    red(img, lst, "the fit's fee", r"mov cx, STN_NSWPCT", "st_fentry",
        lambda b: b[:-2] + bytes([b[-2] + 1, b[-1]]),
        lambda s: [outfit(s, c, "lo", random.Random(3)) for c in cs[2::5]])
    # PANNIER (19.4.1): its cells, its bay, its room - each doctored away
    pv = lambda s: [inventory(s, c, "lo") for c in pcs]      # noqa: E731
    po = lambda s: [outfit(s, c, "lo", random.Random(3 + i)) for i, c in enumerate(pcs)]     # noqa: E731
    red(img, lst, "a PANNIER's two cells never added", r"or \[st_mask\], ax", "st_pnmask",
        lambda b: b"\x90" * len(b), pv)
    red(img, lst, "a PANNIER taken off a full bay", r"jne \.bx", "st_fentry",
        lambda b: b"\x90" * len(b), po)
    red(img, lst, "a PANNIER fitted to a hull with no room", r"jnz \.ok", "st_flegal",
        lambda b: b"\xEB" + b[1:], po)
    red(img, lst, "a pod's loot flags", r"or al, ST_PODF", "st_eject",
        lambda b: b[:-1] + bytes([3]), lambda s: [inventory(s, c, "lo") for c in heavy])

    def lv(s):                          # (an outfitted record, then the leave)
        r = random.Random(5)
        for c in cs[:16]:
            outfit(s, c, "lo", r)
            leave(s, "lo", r)
    red(img, lst, "the leave's hull", r"mov \[FS_phull\], ax", "st_leave",
        lambda b: b"\x90" * len(b), lv)
    red(img, lst, "the docked cockpit's flares", r"mov \[es:RRSX \+ RRSX_PFLARE\], al", "st_hud",
        lambda b: b"\x90" * len(b), lv)
    red(img, lst, "a stock's amount (27.5: STN_JLO + the draw's bit)", r"add al, STN_JLO", "st_srec",
        lambda b: b[:-1] + bytes([0]),
        lambda s: records(s, random.Random(9)))
    red(img, lst, "a purchase's stock (27.5: a unit a unit)", r"add al, STN_LANEF - 1", "st_kfuel",
        lambda b: b[:-1] + bytes([1]),
        lambda s: [refuel(s, c, "lo", random.Random(11 + i)) for i, c in enumerate(cs * 3)])
    red(img, lst, "a fit that mints rounds (the rack's kept in the reserve too)", r"sub dx, ax", "st_ftake",
        lambda b: b"\x90" * len(b),
        lambda s: [outfit(s, c, "lo", random.Random(3 + i)) for i, c in enumerate(cs)])
    # (19.18.5.1, 2026-12-11) a PART fitted at OUTFIT: the slot never
    # written, and every part offered to every part slot
    red(img, lst, "a part fitted that never reaches its slot", r"mov \[es:SHIP \+ RRSH_PARTS \+ bx\], cl",
        "st_fit1", lambda b: b"\x90" * len(b),
        lambda s: [outfit(s, c, "lo", random.Random(3 + i)) for i, c in enumerate(cs)])
    # (12.7.5.2) a DRIVE grade bought that never reaches RRSH_DRVUP
    red(img, lst, "a DRIVE grade bought, never written", r"mov \[es:SHIP \+ RRSH_DRVUP\], dl",
        "st_fup1", lambda b: b"\x90" * len(b),
        lambda s: [outfit(s, c, "lo", random.Random(3 + i)) for i, c in enumerate(cs)])
    red(img, lst, "a part offered to another slot's part", r"call st_ppok", "st_frows",
        lambda b: b"\x38\xC0\x90",       # cmp al, al: ZF, every part a candidate
        lambda s: [outfit(s, c, "lo", random.Random(3 + i)) for i, c in enumerate(cs)])
    red(img, lst, "a weapon bought without its first rack", r"mov \[es:RRST_RUN \+ RRRN_ARMOURY \+ si \+ RRARM_ROUNDS\], ax",
        "st_hput1", lambda b: b"\x90" * len(b),
        lambda s: [market(s, c, "lo", random.Random(5 + i)) for i, c in enumerate(cs)])
    # (REGULUS-SPEC 20.13.1) THINGS AS RESOURCES: each half doctored away
    rq = lambda s: requirement(s, tlst, random.Random(0x20D4))     # noqa: E731
    red(timg, tlst, "an instance counted as itself, not its bare item", r"mov al, \[st_ibase\]",
        "st_tbase", lambda b: b"\x90" * len(b), rq)
    red(timg, tlst, "a taken instance's armoury entry kept", r"call st_afrm",
        "st_tgood", lambda b: b"\x90" * len(b), rq)
    red(timg, tlst, "a give left behind unsaid", r"or byte \[st_tleft\], 1", "st_tgood",
        lambda b: b"\x90" * len(b), rq)
    red(timg, tlst, "a take blind to the rank (the bare not first)", r"ja \.cn", "st_tgood",
        lambda b: b"\x90" * len(b), rq)
    red(timg, tlst, "an install into an occupied slot", r"jnc \.n", "st_tslots",
        lambda b: b"\x90" * len(b), rq)
    red(timg, tlst, "room wrong for fit mode (the slots uncounted)", r"call st_tslots", "st_troom",
        lambda b: b"\x90" * len(b), rq)
    red(timg, tlst, "an upgrade past its max", r"cmc", "st_tcanup",
        lambda b: b"\x90" * len(b), rq)
    red(timg, tlst, "room blind to the armoury", r"xchg ax, dx", "st_troom",
        lambda b: b"\x90" * len(b), rq)
    # (24.11.1) the mission's crate counted as MCARGO's own byte, not a crate
    red(timg, tlst, "room MCARGO not a crate's room", r"mov bl, MS_IMSN0", "st_tcone",
        lambda b: b"\x90" * len(b), lambda s: mcargoroom(s, tlst, random.Random(0x24B2), 120))
    # (REGULUS-SPEC 20.14) THE ROLL: each part of the draw doctored away
    tr = lambda s: troll(s, random.Random(0x3C15), 200)    # noqa: E731
    for name, pat, after in (
            ("a board roll not mixed with the lanes crossed", r"xor ax, dx", "st_troll"),
            ("a mod's delta never added", r"add \[st_rwk\], ax", "st_troll"),
            ("T = 0 not outcome 1", r"xor bx, bx\s+; \(T = 0", "st_troll"),
            ("a help unsaid", r"or byte \[st_tleft\], 4", "st_troll"),
            ("a class's stock utility not fitted", r"mov al, \[rd_cutil \+ bx \+ si\]", "st_tcond"),
            ("the kills uncounted", r"cmp \[es:RRST_RUN \+ RRRN_KILLS\], ax", "st_tcond")):
        red(timg, tlst, name, pat, after, lambda b: b"\x90" * len(b), tr)
    # (REGULUS-SPEC 20.15) THE NEGATIVES: each floor and fence doctored away
    ng = lambda s: negatives(s, random.Random(0x3D40), 300)  # noqa: E731
    nop = lambda b: b"\x90" * len(b)                         # noqa: E731
    for name, pat, after, new in (
            ("a CRATE lost (the mission goods' skip gone)", r"jnz \.no", "st_tlose", nop),
            ("JUMP FUEL below its lane (the floor gone)", r"sub al, RRTK_JFFLOOR", "st_tlose", nop),
            ("SUB FUEL below 2 units (the floor gone)", r"sub al, RRTK_SFFLOOR", "st_tlose", nop),
            ("a hurt's last point taken (the floor gone)", r"dec dx", "st_thurt", nop),
            ("a hurt in flight written to the record", r"jne \.dk", "st_thurt",
             lambda b: b"\xEB" + b[1:]),
            # (20.17) THE LEDGER: its things summed one way, a loss unmarked
            ("the ledger's things not netted (before added)", r"neg cx", "st_tlbld", nop),
            ("the ledger's loss unmarked", r"or cl, TLK_LOSS", "st_tlbld", nop)):
        red(timg, tlst, name, pat, after, new, ng)
    # (23.18.8) THE MEETING: the held mark gone, the ledger's pilot not new
    for name, pat, after in (("a meeting's word not held", r"or byte \[st_tleft\], 8", "st_tact"),
                             ("the ledger's pilot not new (the before ignored)", r"not al", "st_tlbld")):
        red(timg, tlst, name, pat, after, nop, meeting)
    # (REGULUS-SPEC 27.13) a talk's fuel op that leaves the docked cockpit's
    # tanks as they were (st_htank never called): the grant shows only at LEAVE
    red(timg, tlst, "a talk's fuel unshown docked (st_htank not called)", r"call st_htank", "st_tjfuel",
        nop, lambda s: talktanks(s, random.Random(0x7A18), 120))
    # (REGULUS-SPEC 20.16) THE LASTING COSTS: each rule doctored away
    ls = lambda s: lasting(s, random.Random(0x4E17), 300)  # noqa: E731
    dk = lambda s: docks(s, random.Random(0x4D0D), 200)    # noqa: E731
    for name, pat, after, new, fn in (
            ("a jammed slot counted by the derivation", r"jnz \.z", "rd_uid", nop, ls),
            ("a jam not cleared at the dock", r"and byte \[es:RRST_RUN \+ RRRN_TALKX\], ~RRTX_JAM",
             "st_tdock", nop, dk),
            ("a debt collected twice (the creditor kept)",
             r"and byte \[es:RRST_RUN \+ RRRN_TALKX\], ~RRTX_CRED", "st_tdock", nop, dk),
            ("a short debt not forgiven at -1", r"call ms_rep", "st_tdock", nop, dk),
            ("unrack past half the reserve (the halving gone)", r"shr ax, 1", "st_tunrack", nop, ls),
            ("a CRATE stolen (the mission goods' skip gone)", r"jnz \.n", "st_tpinch", nop, ls),
            ("a tracker in flight leaving the odds", r"or byte \[es:RRST_NAV \+ FNV_ODDS\], 80h",
             "st_ttrack", nop, ls)):
        red(timg, tlst, name, pat, after, new, fn)
    def lv3(s):                         # (wider: the bar bites only on a counted,
        r = random.Random(5)            # non-empty subspace tank, and 16 leaves
        for c in (cs * 3)[:48]:         # can draw none - RR_SIMVER 42's STATE
            outfit(s, c, "lo", r)       # byte moved the stream and they did)
            leave(s, "lo", r)
    red(img, lst, "the docked cockpit's subspace bar", r"mov ah, 255", "st_hud",
        lambda b: b[:-1] + bytes([254]), lv3)
    # THE DETAIL PANEL (19.18.13): a weapon's rate, a good's price here and
    # the market's window each made wrong, and the rows must say so
    red(img, lst, "the panel's rate of fire", r"mov ax, 364", "st_wrate",
        lambda b: b[:-2] + bytes([b[-2] + 40, b[-1]]),
        lambda s: [market(s, c, "lo", random.Random(5 + i)) for i, c in enumerate(cs[:12])])
    red(img, lst, "the panel's comparison", r"mov al, \[st_wrec \+ FSW_dmg\]", "st_plast",
        lambda b: b[:-2] + bytes([(b[-2] + 1) & 0xFF, b[-1]]),
        lambda s: [outfit(s, c, "lo", random.Random(3 + i)) for i, c in enumerate(cs)])
    # (2026-12-12, the owner) a fitted weapon's numbers AS FLOWN: the
    # hull's damage bonus left off the panel (base stats) - the MASTIFF's
    red(img, lst, "the panel's weapon as flown", r"call st_wbon", "st_pwpn",
        lambda b: b"\x90" * len(b),
        lambda s: [outfit(s, c, "lo", random.Random(3 + i)) for i, c in enumerate(cs)
                   if RS.CLASSES[c[0]]['dmg_bonus']])
    # (REGULUS-SPEC 19.18.13.2, the arms audit of 2026-12-18) a weapon AS A
    # PRESS FLIES IT (rrship.wpanel): the raw record put back (a missile's
    # RATE 364 / cool, a bolt's unread range, a DRAW's one tick, a NOVA's
    # DAMAGE 0), a PAIR's DPS one missile, and a DRIVE part's +80 again
    red(img, lst, "the panel's weapon as a press flies it", r"call st_weff", "st_pwpn",
        lambda b: b"\x90" * len(b),
        lambda s: [outfit(s, c, "lo", random.Random(3 + i)) for i, c in enumerate(cs)])
    red(img, lst, "a PAIR's DPS one missile", r"shl ax, 1", ".l5x",
        lambda b: b"\x90" * len(b),
        lambda s: [outfit(s, c, "lo", random.Random(3 + i)) for i, c in enumerate(cs)])
    red(img, lst, "a DRIVE part's line as a number", r"call st_dseca", "st_ppart",
        lambda b: b"\x90" * len(b),
        lambda s: [outfit(s, c, "lo", random.Random(3 + i)) for i, c in enumerate(cs)])
    # (REGULUS-SPEC 12.7.5.5, RR_SIMVER 84) a DRIVE part keeps the QUICKER
    # spool: the panel's DRV taking the part's over a KITE's or LANTERN's
    red(img, lst, "a DRIVE part's spool over a quicker class's", r"cmp al, \[st_fdrv\]", "st_fit",
        lambda b: b"\xF9" + b"\x90" * (len(b) - 1),
        lambda s: [inventory(s, c, "lo") for c in cs])
    # (REGULUS-SPEC 12.7.5.6) a stat its weapon NEVER takes listed: STN's
    # st_slups without its .f (the byte read as the file has it)
    red(img, lst, "a never-taken stat listed on OUTFIT", r"call \.f", "st_slups",
        lambda b: b"\x90" * len(b),
        lambda s: [outfit(s, c, "lo", random.Random(9 + i)) for i, c in enumerate(never_cases())])
    red(img, lst, "the popup's put back", r"mov al, 1", "st_popclose",
        lambda b: b[:-1] + bytes([0]), lambda s: [inventory(s, c, "lo") for c in cs[:6]])
    red(img, lst, "the market's window", r"add al, \[st_mofs\]", "st_mline",
        lambda b: b"\x90" * len(b),
        lambda s: [market(s, c, "lo", random.Random(5 + i)) for i, c in enumerate(cs[:12])])
    # (19.18.15) THE QUANTITY: each trade made to ignore it
    red(img, lst, "a sale that leaves the stack as it was", r"sub \[es:RRST_RUN3 \+ RRR3_HOLD \+ bx \+ 1\], cl",
        "st_sell", lambda b: b"\x90" * len(b),
        lambda s: [station(s, c, "lo", rnd=random.Random(7 + i)) for i, c in enumerate(cs[:12])])
    red(img, lst, "a buy of one unit, not its quantity", r"loop \.b", "st_kmkt",
        lambda b: b"\x90" * len(b),
        lambda s: [market(s, c, "lo", random.Random(5 + i)) for i, c in enumerate(cs[:16])])
    red(img, lst, "a REARM of all, not its quantity", r"mov bx, \[st_qlft\]", "st_buy",
        lambda b: b"\x90" * len(b),
        lambda s: [station(s, c, "lo", rnd=random.Random(7 + i)) for i, c in enumerate(cs[:12])])
    # (19.18.5, 19.18.7; the owner 2026-12-13) THE MOUNT'S SIZE on OUTFIT's
    # and PARTS' slot rows, and the market's WON'T FIT warning: the letter
    # read one along (L shown as M) and the warning never made
    red(img, lst, "a mount's size letter wrong", r"mov al, \[st_s_sz \+ bx\]", "st_slrow",
        lambda b: b[:-2] + ((int.from_bytes(b[-2:], "little") + 1) & 0xFFFF).to_bytes(2, "little"),
        lambda s: [outfit(s, c, "lo", random.Random(3 + i)) for i, c in enumerate(cs[:8])])
    # (the arm met a WON'T FIT row only by the random stream's luck, and the
    # DRIVE grades' ninth upgrade byte moved the stream past every one: the
    # arm went toothless. Now each case seeks one - and the count is held)
    w0 = WARNED[0]
    red(img, lst, "the market's WON'T FIT warning unsaid", r"call st_mwarn", "st_mentry",
        lambda b: b"\x90" * len(b),
        lambda s: [market(s, c, "lo", random.Random(5 + i), nofit=True) for i, c in enumerate(cs)])
    check(WARNED[0] - w0 > 0, "the WON'T FIT red arm met no WILL NOT FIT row: it tests nothing")
    done("t_regulus_stn")


if __name__ == "__main__":
    main()
