#!/usr/bin/env python3
"""t_regulus_save - Regulus Run's SAVE SLOTS as ASSEMBLED equal the references,
`tools/rrship.py`'s slot file and `tools/rrgal.py`'s RUN block, byte for byte,
on an 8086 emulated by unicorn (REGULUS-SPEC 18.22 and 19.7 in docs/, the row
`regulus-save-exact`; Wave H1 widened it to the nine slots).

Host only, no MartyPC. Three modules of a private tree, each assembled again
here with a `[map]` (the image must equal the tree's, byte for byte) so its
routines can be entered NEAR:

  * THE SPINE (regulus.bin): the slot FENCE `rr_sfence` (`rr_scheck`,
    `rr_ssum`) on slot files (19.7.4: one file a slot, ONE record held)
    against `rrship.load_file` - good records of every state (LIVE of every
    class, locked ones in debug mode, FRESH, KILLED, WON, ABANDONED; holds,
    parts, breached cells and credits), EVERY single-bit flip of three of
    them (the fence must refuse each one load_file refuses and pass each one
    it passes; a refused record zeroed, its RRSW_BAD in the directory, a
    kept one CUR), an all-zero file BAD, a copied file (another slot's byte)
    kept, and the meaning fence's refusals with the sum made good (a locked
    class, a cell outside the mask, a count past the stack, routing 3, a part
    in the wrong slot, credits, the background, version 3 - an OLD record -
    and the GALVER/GENVER of another generator); `rr_rload`'s ONE directory
    pass and the selected slot's read alone (no folder, names that are not a
    slot's, a short file, an unreadable one; REGULUS.CFG's slot or the
    listing's first); `rr_sv_run` SEL, SAVE, END, NEW, ABANDON, LOAD, CONT
    and DEL run as a REAL-MODE BRACKET on kern_mega runs them (rr_dpm and
    RRDF_BRACKET: the write and the deletes kept, a LOAD and a SEL away
    from a kept write taking the return door) and kern_big's way (in place:
    a slot file's first write whole, later ones WRITE_AT, DEL a delete),
    `rr_rflush` at the door; `rr_rwrite` -> od_write_at's per-file stamps;
    and `rr_sv_runram`, THE RUN'S RAM (13.2.2): refused outside a run,
    while a recording plays, before the run's cockpit is composed and with
    another adapter's; lent fresh then kept, and `rr_ckpose` then READING
    the composer inside the bracket (kern_mega's real-mode bracket: asking
    the return door) rather than calling into the lent home;
    and `rr_oload` in a RELEASE spine (19.12): a REGULUS.CFG with
    RRO_DEBUG set loads debug mode OFF, the other options kept, and
    `rr_osave` writes the byte 0;
  * SHL (rrshl.bin): `nr_buy` (the Crown Exchange) against `cat_buy` on
    every entry, and `sh_award` against `meta_award` (visited, lanes, kills,
    REGULUS, and the saturation; 19.7.1's EFFECTS bonus - REGULUS with the
    EFFECTS in a cell, x 120/100 once, a count of 7 and EFFECTS without
    REGULUS paying none, past a word and just under it), `sh_rlines` -
    RESULT's two summary lines, CROWNS +n and its ' +20%' - against
    `result_lines`, the clock's cap included, and (23.18.8) its third,
    sh_rl3 - the pilots met this run - against `result_pilots`; `sh_ship` -
    the SHIP RECORD every save writes - against `ship_record` on random FLT
    blocks; `sh_tbox` - the front screen's SLOT box - against
    `rrship.box_lines` for every slot state; `sh_pay` against `run_end`'s
    META; `sh_sel` - SETUP's ship preset - read out of FLT's image laid
    beside SHL through RRC_LFLT (REGULUS-SPEC 3.2: SHL holds no preset),
    on every YOU class and ENEMY;
  * FLT (rrflt.bin): `fl_shipin` - a CONTINUE's ship applied in fl_setup -
    against `ship_apply` on every class's fresh block and records good and
    hostile (another class, not SET, hull 0, values over the class's), with
    and without the CONTINUE's scenario flags; the derivation STN's
    `rd_derive`, far-called through RRC_LSTN (REGULUS-SPEC 12.7.13.1) with
    STN laid beside FLT as THE MODULE BLOCK holds it before the first hold -
    resident, never loaded, its bss not zeroed - and every write into STN's
    segment and every read of its bss refused (the call is image-only);
  * NAV (rrnav.bin): SELFTEST with DH 3, CONTINUE (`rg_cont`) on the block
    CONT leaves, against `rrgal.continue_run` - the block [0, run_lane) and
    the node's RRST_SYS - over galaxy seeds and nodes, a node past the
    galaxy's count (held to home), and a SECOND call with the cache made,
    which must not regenerate the galaxy (instructions a fraction); THE
    GUARANTEED MEETING (RRRN_PGUAR, RRRN_PGSEL: 23.18.7) pending and used through a
    SAVE (the spine's record rrgal.save_slot's) and a CONTINUE (kept);
  * RED ARMS: `rr_rsum` with ROL made ROR must refuse a good record,
    `sh_award` with RRMT_SYS + 1 must differ from meta_award, the
    catalogue's JUMP TANK III one CROWN dearer or `nr_buy` made a `ret`
    must differ from cat_buy, `sh_efx`
    looking for a CRATE or never owing the bonus must differ, `sh_ship`
    writing SET 2 must differ from ship_record, and `fl_shipin` made a `ret`
    must differ from ship_apply, STN's `rd_wup` and `rd_ld` made a `ret`
    must differ from ship_derive, the derivation writing STN's first bss
    byte, RRC_LSTN naming FLT's segment for STN's data and SHL's RRC_LFLT
    48 bytes off FLT's image must each fail,
    `rr_sv_runram` without its cockpit
    check must lend too early, rr_rload listing a 512-byte file as a slot's,
    rr_rwrite with one stamp for nine files, the record's slot byte
    another's and rr_oload reading all eight option bytes (debug mode
    loaded in a release package) must each fail - the row can fail.

    python3 tests/unit/t_regulus_save.py [--seeds N]
"""
import os
import random
import re
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import os88sym                                              # noqa: E402
import rrgal as G                                           # noqa: E402
import rrship as R                                          # noqa: E402
import rrsim as RS                                          # noqa: E402
import rrtitle as TT                                        # noqa: E402
import t_regulus_genmod as T                                # noqa: E402
from unicorn import Uc, UcError, UC_ARCH_X86, UC_MODE_16    # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BP,  # noqa: E402
                               UC_X86_REG_BX, UC_X86_REG_CS, UC_X86_REG_CX,
                               UC_X86_REG_DI, UC_X86_REG_DS, UC_X86_REG_DX,
                               UC_X86_REG_ES, UC_X86_REG_FLAGS, UC_X86_REG_IP,
                               UC_X86_REG_SI, UC_X86_REG_SP, UC_X86_REG_SS)

K = T.K
MOD, STATE, STK, CALLER = 0x1000, 0x3000, 0x7000, 0x8000
RUN, SYS = K["RRST_RUN"], K["RRST_SYS"]
SDIR = K["RR_RUN_OFF"]
KEPT = G.run_at(G.RUN_KEPT)
SAVED = G.run_at(G.RUN_SAVED)
RET = 0xFFF0
SEEDS = 12


def mapped(src, inc, want, equs=False):
    """Assemble `src` again with a [map]: -> {label: offset}; the image must
    be `want`'s bytes (the tree's), or the offsets describe another module.
    `equs`: the equates too (a module's bss is an equ chain)"""
    with tempfile.TemporaryDirectory() as d:
        w = os.path.join(d, "w.asm")
        mp = os.path.join(d, "w.map")
        out = os.path.join(d, "w.bin")
        with open(w, "w") as f:
            f.write("[map symbols %s]\n%%include \"%s\"\n" % (mp, os.path.abspath(src)))
        for knob in ([], ["-DRR_DEBUG"]):  # (the spine of a debug package,
            cmd = (["nasm", "-f", "bin", "-w+error"] + knob   # make RRDEBUG=1)
                   + ["-I" + i + "/" for i in inc] + ["-o", out, w])
            subprocess.run(cmd, check=True, cwd=ROOT)
            got = open(out, "rb").read()
            if got == want:
                break
        off, _sect, _equ = os88sym._parse_map(mp)
    if got != want:
        raise SystemExit("t_regulus_save: %s assembled here differs from the tree's" % src)
    if equs:
        off = dict(_equ, **off)
    return off


class Near(object):
    """A flat module at MOD, entered NEAR: DS = MOD, ES = STATE."""
    def __init__(self, img):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_16)
        mu.mem_map(0, 1 << 20)
        mu.mem_write(MOD << 4, img)
        mu.mem_write((MOD << 4) + RET, b"\x90")
        self.n = 0

    def call(self, at, **r):
        mu = self.mu
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, 0xFF00 - 2)
        mu.mem_write((STK << 4) + 0xFF00 - 2, struct.pack("<H", RET))
        regs = dict(cs=MOD, ds=MOD, es=STATE, ip=at)
        regs.update(r)
        for k, v in regs.items():
            mu.reg_write(REG[k], v)
        try:
            mu.emu_start((MOD << 4) + at, (MOD << 4) + RET, count=5000000)
        except UcError:
            raise SystemExit("fault at %04X:%04X" % (mu.reg_read(UC_X86_REG_CS), mu.reg_read(UC_X86_REG_IP)))
        return mu.reg_read(UC_X86_REG_AX), mu.reg_read(UC_X86_REG_FLAGS) & 1

    def rd(self, seg, off, n):
        return bytes(self.mu.mem_read((seg << 4) + off, n))

    def wr(self, seg, off, b):
        self.mu.mem_write((seg << 4) + off, bytes(b))


REG = dict(ax=UC_X86_REG_AX, bx=UC_X86_REG_BX, cx=UC_X86_REG_CX, dx=UC_X86_REG_DX,
           si=UC_X86_REG_SI, di=UC_X86_REG_DI, bp=UC_X86_REG_BP, cs=UC_X86_REG_CS,
           ds=UC_X86_REG_DS, es=UC_X86_REG_ES, ip=UC_X86_REG_IP, flags=UC_X86_REG_FLAGS)


def blocks(seeds):
    """Run blocks (RUN_KEPT bytes, the cache made) as a run leaves them: a NEW
    RUN, then a node, the clock, kills, lanes and visits from a seeded rng."""
    out = []
    for s in seeds:
        g, b, _ = G.new_run(s)
        b = bytearray(b)
        r = random.Random(s)
        n = len(g["nodes"])
        node = r.randrange(n)
        vis = (1 << g["home"]) | (1 << node) | r.getrandbits(n)
        vis &= (1 << n) - 1
        struct.pack_into("<BBHIHHI", b, G.run_at("run_node"), node,
                         r.choice([0xFF, g["home"]]), G.RUNF_ALIVE,
                         r.getrandbits(r.choice([8, 16, 24, 31])), r.randrange(40),
                         r.randrange(60), vis)
        out.append((g, bytes(b)))
    return out


# --- THE SPINE ---------------------------------------------------------------
def slot_recs():
    """Good slot records, one or more a state, in their slot n: -> [(n, rec)]"""
    out = []
    meta = dict(R.meta_new(), pts=1234, runs=7, deaths=5, wins=1, best_sys=9,
                best_jumps=12, last=40)
    for k in range(R.CLASS_N):
        n = k % R.SLOTS + 1
        rec, blk = R.new_slot(n, k, 0, 0x2A17 + 97 * k, meta, debug=k != 0)
        out.append((n, rec))
    n, rec = out[0]
    w, r = R.load_slot(rec, n)
    for how in (R.SS_KILLED, R.SS_WON, R.SS_ABANDONED):
        out.append((n, R.run_end(r, how)))
    out.append((4, R.slot_bytes(4, R.SS_FRESH, meta)))
    # a LIVE ATLAS (debug) with a hold, parts, breaches and credits
    rec, blk = R.new_slot(9, R.CLASS_NAMES.index('ATLAS'), 0, 0xC0DE, meta, debug=True)
    b = bytearray(rec)
    sh = R.SL_RUN + R.run3_at('run_ship')
    b[sh + 11] = 2                                  # routing WEAPONS
    b[sh + 12:sh + 18] = bytes([R.W_FLINT, R.W_SAKER, 1, 2, 3, 4])  # two weapons, every part
    b[sh + 24:sh + 26] = bytes([R.U_THISTLE, R.U_MANTLE])   # (RR_ABI 53) its utilities
    b[sh + 26:sh + 38] = bytes([0x11, 0x82, 0x91, 0, 0x12, 0x21, 0x13, 0x22, 0x10, 0x02, 0, 0])
    b[sh + 18] = 2                                  # two breaches...
    struct.pack_into('<I', b, sh + 20, 0x00000400)  # ...cell 10
    struct.pack_into('<I', b, R.SL_RUN + R.run3_at('run_credits'), R.CR_MAX)
    h = R.SL_RUN + R.run3_at('run_hold')
    for c, (it, cnt) in ((3, (2, 10)), (11, (5, 5)), (30, (9, 1))):
        b[h + 2 * c:h + 2 * c + 2] = bytes([it, cnt])
    struct.pack_into('<H', b, R.SL_SUM, R.rol_sum(b, R.SL_SUM))
    out.append((9, bytes(b)))
    return out


def img_of(sp):
    return struct.unpack("<H", sp.rd(MOD, SDIR + K["RRSAV_IMG"], 2))[0]


def cur_of(sp):
    return sp.rd(MOD, SDIR + K["RRSAV_CUR"], 1)[0]


def spine_fence(sp, S, n, rec):
    """`rec` as slot n's file read into the ONE record, rr_sfence on it ->
    (the guest's RRSW_*, the record as the fence left it); a kept record is
    CUR (19.7.4)"""
    img = img_of(sp)
    sp.wr(MOD, SDIR + K["RRSAV_CUR"], b"\x00")
    sp.wr(MOD, img, rec)
    sp.call(S["rr_sfence"], cx=n)
    got = sp.rd(MOD, SDIR + K["RRSAV_SW"] + n - 1, 1)[0]
    if (got == K["RRSW_OK"]) != (cur_of(sp) == n):
        got = 0xEE                      # (CUR not this slot's: a defect)
    return got, sp.rd(MOD, img, R.SL_SIZE)


def spine(img, S):
    sp = Near(img)
    bad = []
    good = slot_recs()
    for n, rec in good:
        want = R.load_slot(rec, n)[0]
        got, after = spine_fence(sp, S, n, rec)
        if want != R.SW_OK or got != K["RRSW_OK"] or after != rec:
            bad.append("a good record (slot %d, state %d) refused (rrship %d, guest %d)"
                       % (n, rec[6], want, got))
    if not bad:                         # (an all-zero FILE: BAD - an empty
        got, _ = spine_fence(sp, S, 3, bytes(R.SL_SIZE))    # slot has none, 19.7.4)
        if got != K["RRSW_BAD"] or R.load_file(bytes(R.SL_SIZE), 3)[0] != R.SW_BAD:
            bad.append("an all-zero file is not BAD (%d)" % got)
    flips = 0
    for n, rec in (good[0], good[-1], good[-3]):
        for bit in range(R.SL_SIZE * 8):
            m = bytearray(rec)
            m[bit // 8] ^= 1 << (bit & 7)
            want = R.load_file(bytes(m), n)[0]
            got, after = spine_fence(sp, S, n, bytes(m))
            flips += 1
            if got != want or (got == K["RRSW_BAD"] and any(after)):
                bad.append("slot %d byte %d bit %d: guest %d rrship %d" % (n, bit // 8, bit & 7,
                                                                          got, want))
    # the meaning fence, the sum made good: each refused (and rrship refuses)
    n, rec = 2, R.new_slot(2, 1, 0, 0x1234, debug=False)[0]   # a locked KITE...
    SR = R.SL_RUN

    def unlock(b):
        struct.pack_into("<H", b, R.SL_META + R.META_UNLOCKED, 3)
    sh, hd = SR + R.run3_at("run_ship"), SR + R.run3_at("run_hold")
    fields = (
        ("a locked class, no debug", lambda b: None),
        ("version 3 (an old record)", lambda b: (unlock(b), b.__setitem__(4, 3))),
        ("state 6", lambda b: (unlock(b), b.__setitem__(6, 6))),
        ("size", lambda b: (unlock(b), struct.pack_into("<H", b, 8, 511))),
        ("routing 3", lambda b: (unlock(b), b.__setitem__(sh + 11, 3))),
        ("brk 3", lambda b: (unlock(b), b.__setitem__(sh + 18, 3))),
        ("class 6..", lambda b: (unlock(b), b.__setitem__(sh + 1, R.CLASS_N))),
        ("a class past the table, in debug mode", lambda b: (
            b.__setitem__(SR + 8, b[SR + 8] | R.RUNF_DEBUG), b.__setitem__(sh + 1, R.CLASS_N))),
        ("ship not SET", lambda b: (unlock(b), b.__setitem__(sh, 0))),
        ("a part in the wrong slot", lambda b: (unlock(b), b.__setitem__(sh + 12, 3))),
        ("an unknown part", lambda b: (unlock(b), b.__setitem__(sh + 14, R.PART_N))),
        # (RR_ABI 53) the fitted record: weapons on mounts, utilities in slots
        ("a missile on the GUN mount", lambda b: (unlock(b), b.__setitem__(sh + 12, R.W_LURCHER))),
        ("an M weapon on the KITE's L mount", lambda b: (unlock(b), b.__setitem__(sh + 12, R.W_SAKER))),
        ("a weapon past the table", lambda b: (unlock(b), b.__setitem__(sh + 13, R.W_N))),
        ("THISTLE (an AUTO) on a mount", lambda b: (unlock(b), b.__setitem__(sh + 12, R.W_THISTLE))),
        ("THISTLE on a KITE", lambda b: (unlock(b), b.__setitem__(sh + 24, R.U_THISTLE))),
        ("a KITE's second utility slot", lambda b: (unlock(b), b.__setitem__(sh + 25, R.U_MANTLE))),
        ("a utility past the table", lambda b: (unlock(b), b.__setitem__(sh + 24, R.U_N))),
        # (RR_ABI 127, 19.4.1: the fence's mask has the PANNIER's cells too -
        # the KITE's are 2 and 9, so cell 3 is outside every hold it can have)
        ("a breach outside the mask", lambda b: (unlock(b), struct.pack_into("<I", b, sh + 20, 8))),
        ("an item outside the mask", lambda b: (unlock(b), b.__setitem__(hd + 6, 2),
                                                b.__setitem__(hd + 7, 1))),
        ("a count past the stack", lambda b: (unlock(b), b.__setitem__(hd + 1, 11))),
        ("item 0 with a count", lambda b: (unlock(b), b.__setitem__(hd + 17, 2))),
        ("an unknown item", lambda b: (unlock(b), b.__setitem__(hd + 16, R.ITEM_N),
                                       b.__setitem__(hd + 17, 1))),
        ("credits past CR_MAX", lambda b: (unlock(b), struct.pack_into("<I", b, SR + R.run3_at(
            "run_credits"), R.CR_MAX + 1))),
        ("background BG_N", lambda b: (unlock(b), b.__setitem__(SR + R.run3_at("run_bg"), R.BG_N))),
        ("intro 3", lambda b: (unlock(b), b.__setitem__(SR + R.run3_at("run_intro"), 3))),
        ("ALIVE but KILLED", lambda b: (unlock(b), b.__setitem__(6, R.SS_KILLED))),
        ("GENVER 1 (another generator)", lambda b: (unlock(b), b.__setitem__(SR + 3, 1))),
        ("node 32", lambda b: (unlock(b), b.__setitem__(SR + R.run3_at("run_node"), 32))),
        ("WREN not unlocked", lambda b: struct.pack_into("<H", b, R.SL_META + R.META_UNLOCKED, 2)),
        ("last class 16", lambda b: (unlock(b), b.__setitem__(R.SL_META + 17, 16))),
        ("FRESH with a run", lambda b: (unlock(b), b.__setitem__(6, R.SS_FRESH))))
    for name, fn in fields:
        m = bytearray(rec)
        fn(m)
        struct.pack_into("<H", m, R.SL_SUM, R.rol_sum(m, R.SL_SUM))
        got, _ = spine_fence(sp, S, n, bytes(m))
        want = R.load_slot(bytes(m), n)[0]
        if got != K["RRSW_BAD"] or want != R.SW_BAD:
            bad.append("%s: not refused (guest %d, rrship %d)" % (name, got, want))
    m = bytearray(rec)                  # ...and passes once unlocked (the arms'
    unlock(m)                           # control)
    struct.pack_into("<H", m, R.SL_SUM, R.rol_sum(m, R.SL_SUM))
    if spine_fence(sp, S, n, bytes(m))[0] != K["RRSW_OK"]:
        bad.append("an unlocked KITE refused")
    c = bytearray(m)                    # (19.7.4: the slot byte is the FILE's,
    c[5] = 3                            # so a file copied to another slot's
    struct.pack_into("<H", c, R.SL_SUM, R.rol_sum(c, R.SL_SUM))  # name loads)
    if spine_fence(sp, S, n, bytes(c))[0] != K["RRSW_OK"] or R.load_file(bytes(c), n)[0] != R.SW_OK:
        bad.append("a record with another slot's byte (a copied file) refused")
    m[sh + 12:sh + 14] = bytes([R.W_FLINT, R.W_EMPTY])  # (RR_ABI 53: an
    m[sh + 24:sh + 26] = bytes([R.U_MANTLE, R.U_EMPTY])  # explicit fit passes too)
    struct.pack_into("<H", m, R.SL_SUM, R.rol_sum(m, R.SL_SUM))
    if spine_fence(sp, S, n, bytes(m))[0] != K["RRSW_OK"] or R.load_slot(bytes(m), n)[0] != R.SW_OK:
        bad.append("a KITE with FLINT, an empty alt, a MANTLE and an empty slot refused")
    return bad, flips, len(good) + len(fields)


OWNER_SAV = os.path.join(ROOT, "tests", "regulus", "owner-crate-s1.sav")


def spine_crates(img, S):
    """(REGULUS-SPEC 19.7.2, 2026-12-13) MISSION CRATES in the hold: a live
    record whose hold carries I_MSN0 + k (one a cell, CRATE's stack) in a
    usable cell is KEPT by rr_scheck and by rrship.load_slot alike - the
    owner's own save (slot 1, galaxy 784E: MEDICINE, EFFECTS, crate 232) among
    them - and a crate counted 2, the item between the crates and the
    armoury, and a crate outside the mask are refused by both"""
    sp = Near(img)
    bad = []
    n, rec = 2, R.new_slot(2, 1, 0, 0x1234, debug=False)[0]     # a KITE: cells
    SR = R.SL_RUN                                              # 0-2, 8, 9 usable
    hd = SR + R.run3_at("run_hold")

    def mk(cells):
        m = bytearray(rec)
        struct.pack_into("<H", m, R.SL_META + R.META_UNLOCKED, 3)
        for c, (it, k) in cells.items():
            m[hd + 2 * c:hd + 2 * c + 2] = bytes([it, k])
        struct.pack_into("<H", m, R.SL_SUM, R.rol_sum(m, R.SL_SUM))
        return bytes(m)
    M0, ML = R.I_MSN0, R.I_MSN0 + R.MSN_SLOTS - 1
    cases = [("crate 232 in cell 2", {2: (M0, 1)}, True),
             ("crates 232 and 238 in cells 2 and 8", {2: (M0, 1), 8: (ML, 1)}, True),
             ("a crate counted 2", {2: (M0, 2)}, False),
             ("a crate counted 0", {2: (M0, 0)}, False),
             ("item 239 (between the crates and the armoury)", {2: (ML + 1, 1)}, False),
             ("item 231 (below the crates)", {2: (M0 - 1, 1)}, False),
             ("a crate outside the mask", {3: (M0, 1)}, False)]
    for name, cells, keep in cases:
        m = mk(cells)
        want = R.load_slot(m, n)[0]
        got, after = spine_fence(sp, S, n, m)
        if keep and (want != R.SW_OK or got != K["RRSW_OK"] or after != m):
            bad.append("%s: not kept (rrship %d, guest %d)" % (name, want, got))
        if not keep and (want != R.SW_BAD or got != K["RRSW_BAD"]):
            bad.append("%s: not refused (rrship %d, guest %d)" % (name, want, got))
    own = open(OWNER_SAV, "rb").read()
    # (12.7.5.3, REGULUS.SAV v22) the owner's file is a v21 one: refused as
    # it stands by both (a grade byte re-meant); its version byte stepped
    # and its sum re-made - no layout moved - it loads, crates and all
    if R.load_file(own, 1)[0] != R.SW_BAD or spine_fence(sp, S, 1, own)[0] != K["RRSW_BAD"]:
        bad.append("the owner's v21 save is not refused (REGULUS.SAV v22)")
    own = bytearray(own)
    own[4] = R.SL_VER
    struct.pack_into("<H", own, R.SL_SUM, R.rol_sum(bytes(own), R.SL_SUM))
    own = bytes(own)
    want = R.load_file(own, 1)[0]
    got, after = spine_fence(sp, S, 1, own)
    if want != R.SW_OK or got != K["RRSW_OK"] or after != own:
        bad.append("the owner's save (tests/regulus/owner-crate-s1.sav) refused "
                   "(rrship %d, guest %d)" % (want, got))
    return bad


def vmark(k):
    """(17.12.1.4) a run_vmap to save: every node's word a different one"""
    return bytes((k * 37 + i * 11 + 1) & 0xFF for i in range(64))


def txmark(k):
    """(RR_ABI 149, REGULUS-SPEC 20.16) a run_talkx to save: a tracker, a
    jammed slot, a creditor and a debt, each slot's its own"""
    return struct.pack("<BBH", 0x01 | 4 << (k & 1) | (1 + k % 6) << 4, 0, 500 + 7 * k)


def spine_svc(img, S):
    """rr_sv_run on selected slots, deferred as in a real-mode bracket on
    kern_mega (19.7.4): ONE record (rr_srec, CUR's) after each request
    against rrship's file for that slot, the directory, the kept write
    (rr_rdue), the kept deletes (rr_ddue), LOAD and a SEL away from a kept
    write taking the return door"""
    sp = Near(img)
    sp.wr(MOD, S["rr_segd"] + 2 * (K["RR_NSLOT"] + K["RRSEG_STATE"]), struct.pack("<H", STATE))
    sp.wr(MOD, S["rr_dpm"], b"\x01")
    sp.wr(MOD, S["rr_dbg"] + K["RRDB_FLAGS"], bytes([K["RRDF_BRACKET"]]))
    img_at = img_of(sp)
    bad = []
    files = {}
    sp.wr(MOD, SDIR + K["RRSAV_SW"], bytes([K["RRSW_EMPTY"]] * 9))
    bp = 0xE000
    FILE = K["RRSW_FILE"]

    def req(op, slot=0, meta=None, keep=False):
        if meta is not None:
            sp.wr(CALLER, 0x100, R.meta_pack(meta))
        sp.wr(STK, bp - 6, struct.pack("<H", 0x100))        # the caller's DI
        sp.wr(STK, bp - 4, struct.pack("<H", CALLER))       # ...and ES
        sp.wr(STK, bp - 10, struct.pack("<H", slot))        # ...and DX
        if not keep:
            sp.wr(MOD, S["rr_rdue"], b"\x00")
        sp.wr(MOD, S["rr_redo"], b"\x00")
        sp.wr(MOD, S["rr_quit"], b"\x00")
        return sp.call(S["rr_sv_run"], ax=K[op], bp=bp)

    def rec():
        return sp.rd(MOD, img_at, R.SL_SIZE)

    def sw():
        return list(sp.rd(MOD, SDIR + K["RRSAV_SW"], 9))

    def door():
        return sp.rd(MOD, S["rr_redo"], 1)[0], sp.rd(MOD, S["rr_quit"], 1)[0]

    def ddue():
        return struct.unpack("<H", sp.rd(MOD, S["rr_ddue"], 2))[0]

    def read_at_door(n):
        """the return door's read (rr_sdload -> rr_sload: rr_scur, the file
        into the record, rr_sfence) - its od_read is spine_load's to test"""
        sp.wr(MOD, S["rr_sldue"], b"\x00")
        sp.call(S["rr_scur"])
        sp.wr(MOD, img_at, files.get(n, bytes(R.SL_SIZE)))
        sp.call(S["rr_sfence"], cx=n)

    for k, (n, cls) in enumerate(((3, 0), (5, 0), (9, 0), (1, 0))):
        ax, cf = req("RRRQ_SEL", n)
        if cf or sp.rd(MOD, K["RR_OPT_OFF"] + K["RRO_SLOT"], 1)[0] != n - 1 or door() != (0, 0):
            bad.append("SEL %d: not selected (or a door with nothing kept)" % n)
            continue
        meta = R.meta_new()
        meta.update(mflags=R.MF_TUTOR, last_class=cls, last_bg=0)
        _, blk, _ = R.new_run(cls, 0, 0x2A17 + k)
        sp.wr(STATE, RUN, blk)
        ax, cf = req("RRRQ_NEW", meta=meta)
        want = R.slot_bytes(n, R.SS_LIVE, meta, blk, R.node_name(blk))
        if cf or ax != 0xFFFF or rec() != want or sp.rd(MOD, S["rr_rdue"], 1) != b"\x01" \
                or cur_of(sp) != n:
            j = next((i for i in range(R.SL_SIZE) if rec()[i] != want[i]), -1)
            bad.append("NEW in slot %d: CF %d AX %04X CUR %d, the record differs at %d"
                       % (n, cf, ax, cur_of(sp), j))
            continue
        files = R.put_slot(files, n, want)
        # SAVE: the block moved on (a node, a lane, the clock); META kept
        b2 = bytearray(blk)
        struct.pack_into("<IHH", b2, G.run_at("run_clock"), 999 + k, 3, 2)
        vm = G.run_at("run_vmap")       # (RR_ABI 130, 17.12.1.4) the BEEN-AT
        b2[vm:vm + 64] = vmark(k)       # words: in the saved part
        tx = G.run_at("run_talkx")      # (RR_ABI 149, 20.16) the talks'
        b2[tx:tx + 4] = txmark(k)       # lasting costs: in it too
        b2[G.run_at("run_pguar")] = (G.PG_USED | G.PG_BOARD | (3 + k)) if k & 1 else 2 + k
        b2[G.run_at("run_pgsel")] = (4 + (k & 1)) | (2 + k) << 3     # (196: its choice)
        #                               # (RR_ABI 195, 23.18.7: THE GUARANTEED
        #                               # MEETING, bound and pending - saved)
        sp.wr(STATE, RUN, bytes(b2))
        ax, cf = req("RRRQ_SAVE")
        want = G.save_slot(files, n, bytes(b2), meta)
        if cf or rec() != want[n]:
            bad.append("SAVE in slot %d: the record is not rrgal.save_slot's" % n)
        files = want
    if sw() != [0, 1, FILE, 1, FILE, 1, 1, 1, FILE]:
        bad.append("the directory after four NEW (CUR slot 1): %r" % sw())
    # A KEPT WRITE and a SEL away from it: the return door (its flush); SEL
    # of CUR itself none
    sp.wr(MOD, S["rr_rdue"], b"\x01")
    req("RRRQ_SEL", 1, keep=True)
    if door() != (0, 0):
        bad.append("SEL of CUR with a write kept took the door")
    req("RRRQ_SEL", 5, keep=True)
    if door() != (1, 1):
        bad.append("SEL of another slot with CUR's write kept did not take the return door")
    # LOAD on slot 5 (a FILE): the return door, the read kept for it
    ax, cf = req("RRRQ_LOAD")
    if cf or ax != 0xFFFF or door() != (1, 1) or sp.rd(MOD, S["rr_sldue"], 1) != b"\x01":
        bad.append("LOAD of a FILE in a real-mode bracket: CF %d AX %04X door %r - not kept for "
                   "the return door" % (cf, ax, door()))
    read_at_door(5)
    if cur_of(sp) != 5 or sw()[4] != 0 or sw()[0] != FILE:
        bad.append("the door's read of slot 5: CUR %d, %r" % (cur_of(sp), sw()))
    ax, cf = req("RRRQ_LOAD")
    if cf or ax != 0 or door() != (0, 0):
        bad.append("LOAD of CUR again: CF %d AX %04X door %r (want nothing)" % (cf, ax, door()))
    # CONT on slot 5: its run into STATE, run_gal zero
    sp.wr(STATE, RUN, bytes(G.run_at("run_nodes")))
    ax, cf = req("RRRQ_CONT")
    w, r = R.load_slot(files.get(5, bytes(R.SL_SIZE)), 5)
    if r is None:
        return bad + ["slot 5 is not a LIVE record after NEW and SAVE"]
    if cf or w != R.SW_OK or sp.rd(STATE, RUN, G.run_at("run_nodes")) != G.continue_block(r) \
            or ax != struct.unpack_from("<H", r["run"], 4)[0]:
        bad.append("CONT on slot 5: the block is not continue_block's")
    vm = G.run_at("run_vmap")
    if sp.rd(STATE, RUN + vm, 64) != vmark(1):
        bad.append("CONT on slot 5: WHERE YOU HAVE BEEN (run_vmap) not as it was SAVED")
    if sp.rd(STATE, RUN + G.run_at("run_talkx"), 4) != txmark(1):
        bad.append("CONT on slot 5: THE TALKS' LASTING COSTS (run_talkx) not as they were SAVED")
    # END (a death) on slot 5: the META SHL works out (run_end's)
    want_rec = R.run_end(r, R.SS_KILLED)
    wr = R.load_slot(want_rec, 5)[1]
    sp.wr(STATE, RUN, wr["run"])
    sp.wr(STATE, RUN + G.run_at("run_names") + 8 * wr["run"][G.run_at("run_node")],
          wr["name"])                   # (the node's name in the cache, as NAV makes it)
    ax, cf = req("RRRQ_END", meta=wr["meta"])
    if cf or rec() != want_rec:
        bad.append("END on slot 5: the record is not rrship.run_end's (KILLED)")
    files = R.put_slot(files, 5, rec())
    # ABANDON on slot 3: read (the door), CONT, ALIVE cleared, run_end's META
    req("RRRQ_SEL", 3)
    ax, cf = req("RRRQ_CONT")
    if not cf:
        bad.append("CONT on a slot not read (a FILE) was not refused")
    req("RRRQ_LOAD")
    read_at_door(3)
    ax, cf = req("RRRQ_CONT")
    w, r = R.load_slot(files.get(3, bytes(R.SL_SIZE)), 3)
    if r is None or cf:
        return bad + ["slot 3 is not a LIVE record after NEW and SAVE"]
    want_rec = R.run_end(r, R.SS_ABANDONED)
    wr = R.load_slot(want_rec, 3)[1]
    sp.wr(STATE, RUN, wr["run"])
    sp.wr(STATE, RUN + G.run_at("run_gal"), bytes(4))  # (as CONT leaves it: NAV remakes)
    ax, cf = req("RRRQ_ABANDON", meta=wr["meta"])
    if cf or rec() != want_rec or sw()[4] != FILE:
        bad.append("ABANDON on slot 3: not rrship.run_end's ABANDONED, or slot 5 not a FILE")
    files = R.put_slot(files, 3, rec())
    # DEL on slot 9 (not CUR): kept, a bit; CUR's record untouched
    req("RRRQ_SEL", 9)
    keep = rec()
    ax, cf = req("RRRQ_DEL")
    if cf or ax != 0xFFFF or ddue() != 1 << 9 or sw()[8] != 1 or rec() != keep or cur_of(sp) != 3:
        bad.append("DEL on slot 9: AX %04X, rr_ddue %04X, %r, CUR %d" % (ax, ddue(), sw(), cur_of(sp)))
    ax, cf = req("RRRQ_CONT")
    if not cf:
        bad.append("CONT on an empty slot was not refused")
    # NEW in slot 9 again in the same bracket: the kept delete is moot
    meta = R.meta_new()
    _, blk, _ = R.new_run(0, 0, 0x77)
    sp.wr(STATE, RUN, blk)
    ax, cf = req("RRRQ_NEW", meta=meta)
    if cf or ddue() != 0 or cur_of(sp) != 9 or sw()[2] != FILE:
        bad.append("NEW in slot 9 after its DEL: rr_ddue %04X CUR %d %r" % (ddue(), cur_of(sp), sw()))
    # DEL on CUR (slot 9, its write kept): the record zeroed, CUR none, the write moot
    sp.wr(MOD, S["rr_rdue"], b"\x01")
    ax, cf = req("RRRQ_DEL", keep=True)
    if cf or cur_of(sp) != 0 or any(rec()) or sp.rd(MOD, S["rr_rdue"], 1) != b"\x00" \
            or ddue() != 1 << 9:
        bad.append("DEL on CUR: CUR %d, the record %s, rr_rdue %r, rr_ddue %04X"
                   % (cur_of(sp), "kept" if any(rec()) else "zero", sp.rd(MOD, S["rr_rdue"], 1), ddue()))
    ax, cf = req("RRRQ_SEL", 10)
    if not cf:
        bad.append("SEL 10 was not refused")
    ax, cf = req("RRRQ_SEL", 0)
    if not cf:
        bad.append("SEL 0 was not refused")
    req("RRRQ_SEL", 1)
    sp.wr(STATE, RUN, b"XX")
    ax, cf = req("RRRQ_SAVE")
    if not cf:
        bad.append("SAVE of a block that is not a run's was not refused")
    return bad



def spine_runram(img, S, cap):
    """rr_sv_runram, THE RUN'S RAM (REGULUS-SPEC 13.2.2): refused outside a
    run and before the run's cockpit is composed, the home untouched; lent in
    one (ES:DI the home past RRCK_LHEAD, CX the rest, AL 0 fresh then 1 kept,
    the composer's 'RR' gone), and rr_ckpose then READS the composer (in the
    bracket; kern_mega's real-mode bracket asks the return door) rather than
    calling the lender's bytes"""
    sp = Near(img)
    MODELS, HOME = 0x4000, 0x5000
    seg = lambda r: S["rr_segd"] + 2 * (K["RR_NSLOT"] + r)
    sp.wr(MOD, seg(K["RRSEG_STATE"]), struct.pack("<H", STATE))
    sp.wr(MOD, seg(K["RRSEG_MODELS"]), struct.pack("<H", MODELS))
    sp.wr(MOD, S["rr_ckds"], struct.pack("<H", HOME))
    sp.wr(MOD, S["rr_bcapk"], struct.pack("<H", cap))       # (the home's bytes
                                                            # as rr_bcut cut it, 2.4)
    sp.wr(MOD, S["rr_mseg"], struct.pack("<H", 0x7654))    # (23.20: THE MISSION SEGMENT)
    sp.wr(MOD, S["rr_vid"], bytes([K["RRM_VID"]]))          # Hercules: format 0
    scen = K["RRST_SCEN"]
    sp.wr(HOME, 0, b"RRH\x01")                              # the composer, home
    bad = []
    bp = 0xE000

    def ask():
        for o in (2, 4, 6, 10, 12):
            sp.wr(STK, bp - o, b"\xEE\xEE")
        ax, cf = sp.call(S["rr_sv_runram"], bp=bp)
        es, di, cx, dx = (struct.unpack("<H", sp.rd(STK, bp - o, 2))[0] for o in (4, 6, 12, 10))
        if not cf and dx != 0x7654:
            bad.append("the lend's DX %04X, not THE MISSION SEGMENT (23.20)" % dx)
        return ax & 0xFF, cf, es, di, cx

    def flags(f, player, key):
        sp.wr(STATE, scen + K["RRSN_FLAGS"], bytes([f]))
        sp.wr(STATE, scen + K["RRSN_PLAYER"], bytes([player]))
        sp.wr(MODELS, K["RR_ARTB_OFF"], bytes([key]))

    on, run = K["RR_ARTK_ON"], K["RRSNF_SET"] | K["RRSNF_SYS"] | K["RRSNF_RUN"]
    flags(K["RRSNF_SET"] | K["RRSNF_NEW"], 3, on | 3)     # a SETUP flight
    if not ask()[1] or sp.rd(HOME, 0, 2) != b"RR":
        bad.append("lent outside a run")
    flags(run, 3, on | 5)                                   # the run's cockpit
    if not ask()[1] or sp.rd(HOME, 0, 2) != b"RR":          # not composed yet
        bad.append("lent before the run's cockpit is composed")
    flags(run, 3, on | (1 << 3) | 3)                        # another format's
    if not ask()[1]:
        bad.append("lent with another adapter's cockpit in the buffer")
    flags(run | K["RRSNF_LOAD"], 3, on | 3)                 # a recording plays
    if not ask()[1] or sp.rd(HOME, 0, 2) != b"RR":
        bad.append("lent while a recording plays")
    flags(run, 3, on | 3)
    al, cf, es, di, cx = ask()
    want = (0, 0, HOME, K["RRCK_LHEAD"], K["RRE_ESEG"] - K["RRCK_LHEAD"])  # (23.20: the home's)
    if (al, cf, es, di, cx) != want:
        bad.append("the first lend: %r, not %r" % ((al, cf, es, di, cx), want))
    if sp.rd(HOME, 0, 2) != struct.pack("<H", K["RRCK_LENT"]):
        bad.append("the composer's 'RR' still in a lent home")
    if ask()[:2] != (1, 0):
        bad.append("the second lend not 'kept'")
    # THE RECLAIM (13.2.2): the next start's other ship finds no composer in
    # the home. rr_ckrd stubbed to mark that it was asked (and read nothing:
    # a failed read, so no art). kern_big - and any bracket but kern_mega's
    # real-mode one - READS it inside the bracket, no door; kern_mega's
    # real-mode bracket (rr_dpm, RRDF_BRACKET, no RRDF_PM) takes the door
    MARK = 0xFFE0
    sp.wr(MOD, S["rr_ckrd"], b"\xC6\x06" + struct.pack("<H", MARK) + b"\x01\xC3")
    fl = S["rr_dbg"] + K["RRDB_FLAGS"]
    for arm, dpm, f in (("kern_big", 0, 0), ("a real-mode bracket", 1, K["RRDF_BRACKET"])):
        for v in (S["rr_ckreq"], S["rr_redo"], MARK):
            sp.wr(MOD, v, b"\x00")
        sp.wr(MOD, S["rr_dpm"], bytes([dpm]))
        sp.wr(MOD, fl, bytes([f]))
        flags(run & ~K["RRSNF_RUN"] | K["RRSNF_NEW"], 5, on | 3)  # the next start
        sp.call(S["rr_ckpose"])
        door = (sp.rd(MOD, S["rr_ckreq"], 1), sp.rd(MOD, S["rr_redo"], 1)) == (b"\x01", b"\x01")
        read = sp.rd(MOD, MARK, 1) == b"\x01"
        art = sp.rd(MODELS, K["RR_ARTB_OFF"], 1)[0]
        if dpm and (not door or read or art != on | 3):
            bad.append("rr_ckpose over a lent home in %s: door %s, read %s, art %02X (want "
                       "the return door, no read, the art untouched)" % (arm, door, read, art))
        if not dpm and (door or not read or art != 0):
            bad.append("rr_ckpose over a lent home on %s: door %s, read %s, art %02X (want "
                       "the composer read in the bracket, no door, a failed read no art)"
                       % (arm, door, read, art))
    return bad



def spine_encrd(img, S, gseeds, raw, least, cap_test=None):
    """rr_encrd AS ASSEMBLED (REGULUS-SPEC 23.19.13, RR_ABI 182): THE RUN'S
    RAM's head and read list as NAV writes them (rrenc.ram_load's, the roll's
    order), every OSAPI_FILE_READ_AT answered out of a REGULUS.O88 whose pack
    part starts at a paragraph that is no sector's - and after the read the
    sets and the base unpacked equal ram_load's image byte for byte (an odd
    set's pad byte masked: no set's, 23.19.13; the home filled stale), the
    marks off, the state RRES_READ; the reads ascend through the file (the
    next starting no earlier than the last one's final sector, which two
    sets may share), each whole sectors inside the free room behind the
    sets, and come to fewer than the sets. -> (bad, [(sets, reads)])"""
    import rrenc as E
    HOME, PARA, ROW, MSEG = 0x5000, 0x0123, 0xFE00, 0xC000
    pk, d = E.pack_dir(raw)
    blob = bytes(PARA * 16) + E.disk_form(raw) + bytes(1024)  # the package's file
                                                        # (23.20.9: the PART's form)
    bad, counts = [], []
    for gs in gseeds:
        ld = E.ram_load(gs, G.galaxy(gs), raw, least)
        im = ld["image"]
        n = im[3]
        pt = struct.unpack_from("<H", im, 10)[0]
        sp = Near(img)                                  # the lent home as play leaves
        sp.wr(HOME, 0, bytes((k * 37 + 0xA5) & 0xFF     # it: the composer's bytes, not
                             for k in range(0x10000 - 16)))  # zeros (23.19.13, pads)
        sp.wr(MSEG, 0, bytes((k * 53 + 0x3C) & 0xFF    # (23.20: THE MISSION SEGMENT,
                             for k in range(E.MSEG)))   # stale too)
        sp.wr(HOME, E.RAM_BASE, im[:16 + 8 * n])        # the head and the list
        sp.wr(HOME, E.RAM_BASE + K["RRE_HSTATE"], bytes([K["RRES_ASKED"]]))
        sp.wr(MOD, S["rr_ckds"], struct.pack("<H", HOME))
        sp.wr(MOD, S["rr_ehead"], struct.pack("<H", E.RAM_BASE))
        sp.wr(MOD, S["rr_en"], bytes([n]))
        sp.wr(MOD, S["rr_mseg"], struct.pack("<H", MSEG))
        sp.wr(MOD, S["rr_hush"], b"\xC3")
        sp.wr(MOD, ROW, struct.pack("<HH", 0, PARA))    # (OP_R_OFF 2: paragraphs)
        sp.wr(MOD, S["op_row"], b"\xBE" + struct.pack("<H", ROW) + b"\xC3")
        reads = []

        def intr(mu, intno, _u, reads=reads):
            ip, cs = mu.reg_read(UC_X86_REG_IP), mu.reg_read(UC_X86_REG_CS)
            code = mu.mem_read((cs << 4) + ip, 1)[0]
            fl = mu.reg_read(UC_X86_REG_FLAGS) & ~1
            if intno == 0x81 and code == 0x59:          # FILE_READ_AT
                off = mu.reg_read(UC_X86_REG_AX) | mu.reg_read(UC_X86_REG_DX) << 16
                cx, bx = mu.reg_read(UC_X86_REG_CX), mu.reg_read(UC_X86_REG_BX)
                es = mu.reg_read(UC_X86_REG_ES)
                reads.append((off, cx, bx, es))
                b = blob[off:off + cx]
                mu.mem_write((es << 4) + bx, b)
                mu.reg_write(UC_X86_REG_AX, len(b))
                mu.reg_write(UC_X86_REG_DX, 0)
            mu.reg_write(UC_X86_REG_IP, ip + 1)
            mu.reg_write(UC_X86_REG_FLAGS, fl)
        from unicorn import UC_HOOK_INTR
        sp.mu.hook_add(UC_HOOK_INTR, intr)
        try:
            sp.call(S["rr_encrd"])
        except (Exception, SystemExit) as e:
            bad.append("%04X: rr_encrd ran off: %s" % (gs, e))
            continue
        got = bytearray(sp.rd(HOME, E.RAM_BASE, pt - E.RAM_BASE))
        want = bytearray(im[:pt - E.RAM_BASE])
        want[K["RRE_HSTATE"]] = K["RRES_READ"]
        for a, ln, _o in (struct.unpack_from("<HHI", im, 16 + 8 * k) for k in range(n)):
            if a & 1:                                   # (23.20: a mission set's - THE
                if sp.rd(MSEG, a - 1, ln) != ld["mimage"][a - 1:a - 1 + ln]:    # MISSION
                    bad.append("%04X: THE MISSION SEGMENT's set at %d is not ram_load's"
                               % (gs, a - 1))          # SEGMENT's, in place)
                continue
            if ln & 1:                                  # an odd set's PAD byte: no
                got[a + ln - E.RAM_BASE] = 0            # set's, nothing reads it - the
                want[a + ln - E.RAM_BASE] = 0           # guest leaves what was there
        if got != bytes(want):
            k = next(i for i in range(len(want)) if got[i] != want[i])
            bad.append("%04X: THE RUN'S RAM at %d is %s (ram_load %s)"
                       % (gs, k + E.RAM_BASE, got[k:k + 8].hex(), want[k:k + 8].hex()))
        rows = [struct.unpack_from("<HHI", im, 16 + 8 * k) for k in range(n)]
        room = (E.MSEG - 1) & ~511                      # (23.20: the free room THE
        last = reads[-1:] or [(0, 0, 0, 0)]             # MISSION SEGMENT, still empty;
                                                        # its own read last, in place)
        mo = PARA * 16 + E.msn_dir(d)[0]["off"] if E.msn_dir(d) else 0
        if any(off & 511 or cx & 511 or bx != 0 or cx > room or es != MSEG
               for off, cx, bx, es in reads[:-1]) or \
                last[0][0] != mo - (mo & 511) or last[0][2] != E.mz_place(raw) - (mo & 511) \
                or last[0][3] != MSEG or last[0][1] & 511:
            bad.append("%04X: a read not whole sectors into THE MISSION SEGMENT's room, or the "
                       "mission region's not its one read in place: %r" % (gs, reads[-3:]))
        reads = [x[:3] for x in reads]
        if [o for o, _c, _b in reads] != sorted(o for o, _c, _b in reads) or \
                any(reads[k][0] + reads[k][1] > reads[k + 1][0] + 512 for k in range(len(reads) - 1)):
            bad.append("%04X: the reads do not cross the file once, outward: %r" % (gs, reads))
        if not reads or len(reads) >= n:
            bad.append("%04X: %d reads for %d sets (coalesced: fewer)" % (gs, len(reads), n))
        counts.append((n, len(reads)))
    return bad, counts

class Disk(object):
    """The kernel's file cells the save reaches, answered here on a FOLDER
    {name: bytes} (SYSTEM\\APPDATA): od_read's FILE_READ (int 81h 57h),
    FILE_WRITE (56h), FILE_WRITE_AT (5Eh), FILE_DELETE (58h), VOL_STAT (24h),
    TOAST (18h), and OSAPI_FILE_FIND_SEQ (a far cell: KERNEL_SEG:0233h, a stub
    there). od_enter / od_back stubbed: standing in the folder, or (folder
    None) not. `order` the listing's order of names ("/NAME" a folder)"""
    FERR_NOENT, FERR_IO, FERR_BIG = 4, 2, 10

    def __init__(self, sp, S, folder, order=None, err=(), cluster=1024):
        from unicorn import UC_HOOK_INTR
        self.sp, self.folder, self.err, self.calls = sp, folder, set(err), []
        self.order = order
        self.cluster = cluster
        sp.mu.hook_add(UC_HOOK_INTR, self.intr)
        sp.wr(MOD, S["od_enter"], b"\xF8\xC3" if folder is not None else b"\xF9\xC3")
        sp.wr(MOD, S["od_back"], b"\xC3")
        sp.wr(MOD, S["od_gen"], b"\x05")
        sp.wr(MOD, S["od_fresh"], b"\x01")             # (walked: a NOENT is true)
        sp.wr(0x0060, 0x0233, b"\xCD\x81\xF0\xCB")  # FIND_SEQ: int 81h, F0h, retf

    def name(self, mu):
        ds, si = mu.reg_read(UC_X86_REG_DS), mu.reg_read(UC_X86_REG_SI)
        return bytes(mu.mem_read((ds << 4) + si, 13)).split(b"\0")[0].decode("latin-1")

    def intr(self, mu, intno, _u):
        ip, cs = mu.reg_read(UC_X86_REG_IP), mu.reg_read(UC_X86_REG_CS)
        code = mu.mem_read((cs << 4) + ip, 1)[0]
        fl = mu.reg_read(UC_X86_REG_FLAGS) & ~1
        r = dict((k, mu.reg_read(REG[k])) for k in ("ax", "bx", "cx", "dx", "es", "di"))
        cf, nm = 0, None
        f = self.folder if self.folder is not None else {}
        if code in (0x57, 0x56, 0x5E, 0x58):
            nm = self.name(mu)
        if code == 0x57:                                    # FILE_READ
            cap = r["cx"] | r["dx"] << 16
            if nm in self.err:
                cf, ax = 1, self.FERR_IO
            elif nm not in f:
                cf, ax = 1, self.FERR_NOENT
            elif len(f[nm]) > cap:
                cf, ax = 1, self.FERR_BIG
            else:
                mu.mem_write((r["es"] << 4) + r["bx"], f[nm])
                ax = len(f[nm])
                mu.reg_write(UC_X86_REG_DX, 0)
            mu.reg_write(UC_X86_REG_AX, ax)
        elif code == 0x56:                                  # FILE_WRITE (whole)
            f[nm] = bytes(mu.mem_read((r["es"] << 4) + r["bx"], r["cx"]))
            mu.reg_write(UC_X86_REG_AX, 0)
        elif code == 0x5E:                                  # FILE_WRITE_AT
            if nm not in f:
                cf = 1
                mu.reg_write(UC_X86_REG_AX, self.FERR_NOENT)
            else:
                b = bytearray(f[nm])
                b[r["ax"]:r["ax"] + r["cx"]] = mu.mem_read((r["es"] << 4) + r["bx"], r["cx"])
                f[nm] = bytes(b)
                mu.reg_write(UC_X86_REG_AX, 0)
        elif code == 0x58:                                  # FILE_DELETE
            if nm in f:
                del f[nm]
                mu.reg_write(UC_X86_REG_AX, 0)
            else:
                cf = 1
                mu.reg_write(UC_X86_REG_AX, self.FERR_NOENT)
        elif code == 0x24:                                  # VOL_STAT
            mu.reg_write(UC_X86_REG_AX, self.cluster // 512)
        elif code == 0xF0:                                  # FILE_FIND_SEQ
            order = self.order if self.order is not None else sorted(f)
            names = [n for n in order if n in f or n.startswith("/")]
            k = r["cx"]
            if k >= len(names):
                cf = 1
                mu.reg_write(UC_X86_REG_AX, self.FERR_NOENT)
            else:
                n = names[k]
                d = n.startswith("/")                       # ("/NAME": a folder)
                ent = bytearray(24)
                ent[:len(n.lstrip("/"))] = n.lstrip("/").encode()
                struct.pack_into("<HHI", ent, 14, 2 if d else 0, 7, 0 if d else len(f[n]))
                mu.mem_write((r["es"] << 4) + r["di"], bytes(ent))
                mu.reg_write(UC_X86_REG_CX, k + 1)
        self.calls.append((code, nm, r["ax"], r["cx"]))
        mu.reg_write(UC_X86_REG_IP, ip + 1)
        mu.reg_write(UC_X86_REG_FLAGS, fl | cf)

    def codes(self):
        return [c for c, _n, _a, _c in self.calls]


def spine_load(img, S):
    """rr_rload AS ASSEMBLED (19.7.4): ONE directory pass, then the SELECTED
    slot's file read whole and fenced - REGULUS.CFG's slot when it has a
    file, else the listing's first slot file; nothing read for a slot with no
    file - against rrship.load_file; then, kern_big's way (in place, no
    bracket deferral), RRRQ_LOAD of another slot, a SAVE writing its FILE
    (a full write first, in place after), DEL deleting it, and rr_rflush
    making a real-mode bracket's kept deletes and write at the door"""
    good = dict((n, rec) for n, rec in slot_recs())
    fn = R.slot_file
    doct = bytearray(good[9])
    doct[300] ^= 4
    bad = []
    cases = (
        # (what, folder, order, the CFG's slot, unreadable names)
        ("no SYSTEM\\APPDATA", None, None, 1, ()),
        ("an empty folder", {}, None, 1, ()),
        ("the CFG's slot 5 has a file", {fn(3): good[3], fn(5): good[5], fn(9): bytes(doct),
                                         fn(8): good[8][:512], "REGULUS.CFG": b"RRO\3"},
         [fn(3), "REGULUS.CFG", fn(9), "/" + fn(2), fn(5), fn(8)], 5, ()),
        ("the CFG's slot 2 has none: the listing's first (a doctored 9)",
         {fn(3): good[3], fn(9): bytes(doct), "REGULUS0.SAV": good[4], "REGULUSX.SAV": good[4]},
         ["REGULUS0.SAV", "REGULUSX.SAV", fn(9), fn(3)], 2, ()),
        ("the selected file unreadable", {fn(4): good[4]}, None, 4, (fn(4),)),
        ("an all-zero file", {fn(6): bytes(R.SL_SIZE)}, None, 6, ()),
        ("a copied file (the slot byte another's)", {fn(7): good[3]}, None, 1, ()),
    )
    for what, folder, order, cfg, err in cases:
        sp = Near(img)
        dk = Disk(sp, S, None if folder is None else dict(folder), order, err)
        sp.wr(MOD, K["RR_OPT_OFF"] + K["RRO_SLOT"], bytes([cfg - 1]))
        im = img_of(sp)
        sp.wr(MOD, im, bytes([0x55]) * R.SL_SIZE)       # (stale bytes)
        try:
            sp.call(S["rr_rload"])
        except (Exception, SystemExit) as e:
            bad.append("%s: the load ran off: %s" % (what, e))
            continue
        fwhy = sp.rd(MOD, SDIR + K["RRSAV_WHY"], 1)[0]
        sw = list(sp.rd(MOD, SDIR + K["RRSAV_SW"], 9))
        sel = sp.rd(MOD, K["RR_OPT_OFF"] + K["RRO_SLOT"], 1)[0] + 1
        # the reference: the listing (a name REGULUSn.SAV, a file), the selection, its read
        names = [n for n in (order if order is not None else sorted(folder or {}))
                 if not n.startswith("/")]
        want_sw = [R.SW_EMPTY] * 9
        first = 0
        for nm in names:
            m = re.match(r"^REGULUS([1-9])\.SAV$", nm)
            if m:
                k = int(m.group(1))
                want_sw[k - 1] = K["RRSW_FILE"] if len(folder[nm]) == R.SL_SIZE else R.SW_BAD
                if want_sw[k - 1] == K["RRSW_FILE"] and not first:
                    first = k
        want_sel = cfg if want_sw[cfg - 1] == K["RRSW_FILE"] or not first else first
        reads = 0
        want_cur, want_rec, want_f = 0, None, 0 if folder is not None else 1
        if want_sw[want_sel - 1] == K["RRSW_FILE"]:
            reads = 1
            if fn(want_sel) in err:              # (RR_ABI 197: the file kept)
                want_sw[want_sel - 1] = K["RRSW_ERR"]
            else:
                w, r = R.load_file(folder[fn(want_sel)], want_sel)
                want_sw[want_sel - 1] = w
                if w == R.SW_OK:
                    want_cur, want_rec = want_sel, folder[fn(want_sel)]
        got_rec = sp.rd(MOD, im, R.SL_SIZE)
        wrec = want_rec or (bytes(R.SL_SIZE) if reads else bytes([0x55]) * R.SL_SIZE)
        got = (fwhy, sw, sel, cur_of(sp), dk.codes().count(0x57))
        if got != (want_f, want_sw, want_sel, want_cur, reads) or got_rec != wrec:
            bad.append("%s: why %d slots %r sel %d CUR %d reads %d (want %d %r %d %d %d)%s" % (
                (what,) + got + (want_f, want_sw, want_sel, want_cur, reads)
                + ("" if got_rec == wrec else ", the record",)))
    # kern_big's way: LOAD, a SAVE's write, DEL - in place, nothing kept
    sp = Near(img)
    folder = {fn(3): good[3], fn(5): good[5]}
    dk = Disk(sp, S, folder)
    sp.wr(MOD, K["RR_OPT_OFF"] + K["RRO_SLOT"], bytes([4]))
    sp.call(S["rr_rload"])
    sp.wr(MOD, S["rr_segd"] + 2 * (K["RR_NSLOT"] + K["RRSEG_STATE"]), struct.pack("<H", STATE))
    bp = 0xE000

    def req(op, slot=0, meta=None):
        if meta is not None:
            sp.wr(CALLER, 0x100, R.meta_pack(meta))
        sp.wr(STK, bp - 6, struct.pack("<H", 0x100))
        sp.wr(STK, bp - 4, struct.pack("<H", CALLER))
        sp.wr(STK, bp - 10, struct.pack("<H", slot))
        del dk.calls[:]
        return sp.call(S["rr_sv_run"], ax=K[op], bp=bp)
    req("RRRQ_SEL", 3)
    if dk.calls:
        bad.append("SEL read or wrote: %r" % dk.calls)
    ax, cf = req("RRRQ_LOAD")
    if cf or ax != 1 or dk.codes() != [0x57] or cur_of(sp) != 3 \
            or list(sp.rd(MOD, SDIR + K["RRSAV_SW"], 5)) != [1, 1, 0, 1, K["RRSW_FILE"]]:
        bad.append("LOAD of slot 3: CF %d AX %d calls %r CUR %d" % (cf, ax, dk.calls, cur_of(sp)))
    ax, cf = req("RRRQ_LOAD")
    if cf or ax != 0 or dk.calls:
        bad.append("LOAD of CUR again read: %r" % dk.calls)
    w, r = R.load_slot(good[3], 3)
    meta = r["meta"]
    _, blk, _ = R.new_run(0, 0, 0x99)
    sp.wr(STATE, RUN, blk)
    req("RRRQ_SEL", 6)
    ax, cf = req("RRRQ_NEW", meta=meta)                  # slot 6: no file - a full write
    want = R.slot_bytes(6, R.SS_LIVE, meta, blk, R.node_name(blk))
    if cf or ax != 0 or [c for c in dk.codes() if c != 0x24] != [0x56] or folder.get(fn(6)) != want:
        bad.append("NEW in slot 6: CF %d AX %04X calls %r, the file %s" % (
            cf, ax, dk.calls, "right" if folder.get(fn(6)) == want else "wrong"))
    ax, cf = req("RRRQ_SAVE")                            # then in place
    if cf or dk.codes() != [0x5E] or folder.get(fn(6)) != want:
        bad.append("SAVE in slot 6 after its first write: calls %r (want one WRITE_AT)" % dk.calls)
    req("RRRQ_SEL", 5)
    ax, cf = req("RRRQ_DEL")
    if cf or dk.codes() != [0x58] or fn(5) in folder:
        bad.append("DEL of slot 5: CF %d calls %r" % (cf, dk.calls))
    ax, cf = req("RRRQ_DEL")                             # (already gone: no error)
    if cf:
        bad.append("DEL of a slot with no file refused")
    # rr_rflush: a real-mode bracket's kept deletes (3, and 9 - no file) and
    # CUR's (6) write, in place
    sp.wr(MOD, S["rr_ddue"], struct.pack("<H", 1 << 3 | 1 << 9))
    sp.wr(MOD, S["rr_rdue"], b"\x01")
    del dk.calls[:]
    sp.call(S["rr_rflush"])
    if [(c, n) for c, n, _a, _c in dk.calls if c in (0x58, 0x56, 0x5E)] \
            != [(0x58, fn(9)), (0x58, fn(3)), (0x5E, fn(6))] \
            or fn(3) in folder or folder.get(fn(6)) != want or dk.codes()[-1] != 0x18 \
            or sp.rd(MOD, S["rr_ddue"], 3) != b"\0\0\0":
        bad.append("rr_rflush: calls %r" % dk.calls)
    return bad


def spine_opts(img, S):
    """rr_oload AS ASSEMBLED in a RELEASE package (REGULUS-SPEC 5.3, 19.12):
    a REGULUS.CFG a debug package wrote with RRO_DEBUG set loads with the
    other seven options and debug mode OFF, and rr_osave then writes it 0"""
    bad = []
    if "rr_oload.nodbg" not in S:
        return ["the spine is a DEBUG package's (no rr_oload.nodbg): build the release one"]
    nopt = K["RRO_NOPT"]
    opts = bytes([1, 1, 0, 0, 1, 1, 4, 1])[:nopt]
    sp = Near(img)
    folder = {"REGULUS.CFG": b"RRO\3" + opts}
    Disk(sp, S, folder)
    sp.call(S["rr_oload"])
    got = sp.rd(MOD, K["RR_OPT_OFF"], K["RRO_SIZE"])
    if got[K["RRO_DEBUG"]] != 0:
        bad.append("RRO_DEBUG %d after loading a CFG with it set" % got[K["RRO_DEBUG"]])
    want = bytearray(opts)
    want[K["RRO_DEBUG"]] = 0
    if bytes(got[:nopt]) != bytes(want) or got[K["RRO_DEFS"]] != 0:
        bad.append("the options %r (want %r, DEFS 0)" % (bytes(got[:nopt]), bytes(want)))
    sp.wr(MOD, K["RR_OPT_OFF"] + K["RRO_DIRTY"], b"\x01")
    sp.call(S["rr_osave"])
    f = folder.get("REGULUS.CFG", b"")
    if len(f) != 4 + nopt or f[4 + K["RRO_DEBUG"]] != 0:
        bad.append("rr_osave wrote %r" % f)
    return bad


def window_guest(img, S):
    """rr_rwrite -> od_write_at (apps/os88data.inc) AS ASSEMBLED on a slot's
    FILE (19.7.4): each file's first write of the session is the WHOLE record
    (OSAPI_FILE_WRITE, then the cluster asked) under ITS OWN stamp, every later
    one ONE OSAPI_FILE_WRITE_AT of the whole 1,024 bytes at 0, on 512- to
    4,096-byte clusters; a stale stamp, or a WRITE_AT refused, writes it whole"""
    bad = []
    for cl in (512, 1024, 2048, 4096):
        sp = Near(img)
        folder = {}
        dk = Disk(sp, S, folder, cluster=cl)
        im = img_of(sp)
        seen = set()
        for n in (4, 7, 4, 7):
            sp.wr(MOD, im, R.slot_bytes(n, R.SS_FRESH, R.meta_new()))
            sp.wr(MOD, S["rr_sslot"], bytes([n]))
            del dk.calls[:]
            sp.call(S["rr_rwrite"])
            c = list(dk.calls)
            if folder.get(R.slot_file(n)) != sp.rd(MOD, im, R.SL_SIZE):
                bad.append("cluster %d slot %d: the file is not the record" % (cl, n))
            want = [0x5E] if n in seen else [0x56, 0x24]
            if [x[0] for x in c] != want or c[0][3] != R.SL_SIZE or (n in seen and c[0][2] != 0):
                bad.append("cluster %d slot %d: calls %r (want %r)" % (cl, n, c, want))
            seen.add(n)
        sp.wr(MOD, S["rr_rip"] + 3, b"\x04")                 # slot 4: a stale stamp
        sp.wr(MOD, S["rr_sslot"], b"\x04")
        del dk.calls[:]
        sp.call(S["rr_rwrite"])
        if dk.codes()[:1] != [0x56]:
            bad.append("cluster %d: a stale stamp did not write the file whole" % cl)
        folder.pop(R.slot_file(7), None)                     # gone by hand: WRITE_AT
        sp.wr(MOD, S["rr_sslot"], b"\x07")                   # refused, written whole
        del dk.calls[:]
        sp.call(S["rr_rwrite"])
        if dk.codes()[:2] != [0x5E, 0x56] or R.slot_file(7) not in folder:
            bad.append("cluster %d: a refused WRITE_AT did not write the file whole: %r"
                       % (cl, dk.calls))
    return bad



# --- SHL ---------------------------------------------------------------------
def shl(img, S, blks):
    sh = Near(img)
    ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]   # (RRC_STATE: SHL
    sh.wr(MOD, ctx + K["RRC_STATE"], struct.pack("<H", STATE))  # finds STATE)
    bad = []
    cases = []
    h = G.run_at("run_hold")
    for k, (g, b) in enumerate(blks):
        cases.append(b)
        e = bytearray(b)                                   # (ended at REGULUS)
        e[G.run_at("run_flags")] = (e[G.run_at("run_flags")] & ~G.RUNF_ALIVE) | G.RUNF_REGULUS
        cases.append(bytes(e))
        c = k * 5 % 32                                     # (19.7.1) ...with the
        x = bytearray(e)                                   # EFFECTS held: +20%
        x[h + 2 * c:h + 2 * c + 2] = bytes([R.I_EFFECTS, 1])
        cases.append(bytes(x))
        x = bytearray(e)                                   # ...a count of 7 (the
        x[h + 2 * c:h + 2 * c + 2] = bytes([R.I_FOOD, R.I_EFFECTS])  # item's id) is
        cases.append(bytes(x))                             # not EFFECTS
        x = bytearray(b)                                   # ...EFFECTS, no REGULUS
        x[h + 2 * c:h + 2 * c + 2] = bytes([R.I_EFFECTS, 1])
        cases.append(bytes(x))
    big = bytearray(cases[0])                              # saturation
    struct.pack_into("<HHI", big, G.run_at("run_kills"), 0xFFFF, 0xFFFF, 0xFFFFFFFF)
    cases.append(bytes(big))
    big = bytearray(cases[2])                              # saturation, with the
    struct.pack_into("<HHI", big, G.run_at("run_kills"), 18300, 0, 0)  # EFFECTS: the
    cases.append(bytes(big))                               # bonus past a word (55,000)
    big = bytearray(big)                                   # ...and just under it
    struct.pack_into("<HHI", big, G.run_at("run_kills"), 18170, 0, 0)  # (54,610)
    cases.append(bytes(big))
    clk = bytearray(cases[0])                              # the clock's cap
    struct.pack_into("<I", clk, G.run_at("run_clock"), 0xFFFFFFFF)
    cases.append(bytes(clk))
    o = G.run_at("run_perks")                              # (15.10.3-15.10.4) KEEPSAKE
    for b in list(cases[:10]) + cases[-4:]:                # and MEMORIAL FUND I / II
        for pf, uf in ((1 << R.PK_KEEP, 0), (0, R.UPF_MEM1), (0, R.UPF_MEM1 | R.UPF_MEM2),
                       (1 << R.PK_KEEP, R.UPF_MEM2), (1 << R.PK_JINK, 0)):
            nb = bytearray(b)
            nb[o], nb[o + 1], nb[o + 2] = pf & 255, pf >> 8, uf
            cases.append(bytes(nb))
    for pm, pk in ((0x04, 0x00), (0x04, 0x04), (0x3E, 0x00), (0x3F, 0xC1), (0x28, 0x08),
                   (0x12, 0x83), (0x3E, 0x3E), (0xFF, 0x00)):   # (23.18.8) THE PILOTS MET
        nb = bytearray(cases[0])
        nb[G.run_at("run_pmeet")], nb[G.run_at("run_pknown")] = pm, pk
        cases.append(bytes(nb))
    nefx = 0
    for b in cases:
        if G.efx_bonus(b) and not any(b[o:o + 3]):        # (19.7.1) ONCE: x 120/100
            nefx += 1                                      # of the award without it
            nb = bytearray(b)
            for c in range(32):
                if nb[h + 2 * c] == R.I_EFFECTS:
                    nb[h + 2 * c:h + 2 * c + 2] = bytes(2)
            if G.meta_award(b) != min(0xFFFF, (G.meta_award(bytes(nb))) * 120 // 100) \
                    and G.meta_award(bytes(nb)) < 0xFFFF:
                bad.append("meta_award with the EFFECTS %d, without %d: not x 1.2 once"
                           % (G.meta_award(b), G.meta_award(bytes(nb))))
        sh.wr(STATE, RUN, b)
        ax, _ = sh.call(S["sh_award"])
        cx = sh.mu.reg_read(UC_X86_REG_CX)
        vis, = struct.unpack_from("<I", b, G.run_at("run_visited"))
        if ax != G.meta_award(b) or cx != bin(vis).count("1"):
            bad.append("sh_award %d (%d systems), meta_award %d" % (ax, cx, G.meta_award(b)))
            continue
        sh.wr(MOD, S["sh_rsys"], struct.pack("<H", cx))
        sh.wr(MOD, S["sh_meta"] + K["RRMS_LAST"], struct.pack("<H", ax))
        sh.call(S["sh_rlines"], es=0)       # (ES whatever RESULT left it)
        l1 = sh.rd(MOD, S["sh_rl1"], 48).split(b"\0")[0].decode("latin-1")
        l2 = sh.rd(MOD, S["sh_rl2"], 48).split(b"\0")[0].decode("latin-1")
        w1, w2 = G.result_lines(b, ax)
        if (l1, l2) != (w1, w2):
            bad.append("sh_rlines %r / %r, result_lines %r / %r" % (l1, l2, w1, w2))
        l3 = sh.rd(MOD, S["sh_rl3"], 40).split(b"\0")[0].decode("latin-1")
        if l3 != G.result_pilots(b):            # (23.18.8) the pilots met
            bad.append("sh_rl3 %r, result_pilots %r" % (l3, G.result_pilots(b)))
    if nefx < len(blks):
        bad.append("only %d cases owe the EFFECTS bonus" % nefx)
    return bad, len(cases)


def shl_nperk(img, S):
    """(REGULUS-SPEC 15.10.6) SHL's sh_nperk - NEW RUN's start - against
    rrship.run_start_terms over every class and pilot, the picks (every one
    alone, every pair, triples) and the upgrade flags: the run's credits,
    the utilities fitted (the KIT first, HARDPOINT's slot), their hull and
    flares, run_perks (the PERK FLAGS, the upgrade flags, the tank level),
    the jump fuel and PORT FRIENDS' standing. Then nr_nofit0 against
    rrnewrun.nofit on the same states"""
    import itertools
    import rrnewrun as N
    sh = Near(img)
    rnd = random.Random(15)
    g, b0, _ = G.new_run(0x2A17)
    hfac = g["nodes"][g["home"]]["faction"]
    picksets = [[p] for p in range(1, R.PERK_N + 1)] + \
        [list(c) for c in itertools.combinations(range(1, R.PERK_N + 1), 2)] + \
        [rnd.sample(range(1, R.PERK_N + 1), 3) for _ in range(30)]
    sh_off, st_off, cr_off = G.run_at("run_ship"), G.run_at("run_msn") + 70, G.run_at("run_credits")
    po = G.run_at("run_perks")
    bad, n = [], 0
    for cls in range(R.CLASS_N):
        for bg in range(R.PILOT_N):
            for picks in picksets:
                for upf in (0, R.UPF_CAN2 | R.UPF_PURSE, R.UPF_MEM1 | R.UPF_ATLAS):
                    jt = (cls + bg) % (R.JTANK_LEVELS + 1)
                    meta = dict(R.meta_new(), store=bytes([jt, upf]) + bytes(14))
                    t = R.run_start_terms(cls, bg, meta, picks, home_fac=hfac)
                    blk = bytearray(b0)
                    blk[sh_off:sh_off + R.SHIP_SIZE] = bytes(R.SHIP_SIZE)
                    blk[sh_off + K["RRSH_CLASS"]] = cls
                    struct.pack_into("<I", blk, cr_off, R.BACKGROUNDS[bg]["credits"])
                    blk[st_off:st_off + 6] = bytes(6)
                    sh.wr(STATE, RUN, blk)
                    q = picks + [0] * (3 - len(picks))
                    sh.wr(STATE, K["RRST_NPICK"], struct.pack("<H", q[0] | q[1] << 4 | q[2] << 8))
                    sh.wr(STATE, K["RRST_NPIL"], bytes([bg]))
                    sh.wr(STATE, K["RRST_SCEN"] + K["RRSN_PLAYER"], bytes([cls]))
                    sh.wr(MOD, S["sh_meta"] + K["RRMS_STORE"], bytes([jt, upf]))
                    sh.call(S["sh_nperk"])
                    a = sh.rd(STATE, RUN, len(blk))
                    shp = a[sh_off:sh_off + R.SHIP_SIZE]
                    got = dict(credits=struct.unpack_from("<I", a, cr_off)[0],
                               utils=list(shp[K["RRSH_UTIL"]:K["RRSH_UTIL"] + 2]),
                               hull=struct.unpack_from("<H", shp, K["RRSH_HULL"])[0],
                               flares=shp[K["RRSH_FLARES"]], jfuel=shp[K["RRSH_JFUEL"]],
                               perks=bytes(a[po:po + 4]), stand=bytes(a[st_off:st_off + 6]))
                    sw = bytearray(6)
                    if t["stand"]:
                        sw[t["stand"][0] - 1] = t["stand"][1]
                    want = dict(t, stand=bytes(sw))
                    for k in got:
                        if got[k] != want[k]:
                            bad.append("%s %s picks %r upf %02X: %s %r, run_start_terms %r"
                                       % (R.CLASSES[cls]["name"], R.PILOTS[bg]["name"], picks, upf, k,
                                          got[k], want[k]))
                            break
                    n += 1
                    if upf:
                        continue
                    for i in R.PERK_IDS:                   # (15.10.6) nofit
                        sh.wr(MOD, S["sh_ncls"], bytes([cls]))
                        sh.wr(MOD, S["sh_npil"], bytes([bg]))
                        sh.wr(MOD, S["sh_ndbg"], b"\1")
                        sh.wr(MOD, S["sh_npk"], bytes(q + [0]))
                        _ax, cf = sh.call(S["nr_nofit0"], ax=i)
                        w = N.nofit(dict(cls=cls, pil=bg, picks=picks), i) is not None
                        if bool(cf) != w:
                            bad.append("nr_nofit0 %s on %s %s picks %r: %d, nofit %d"
                                       % (R.CATALOGUE[i]["name"], R.CLASSES[cls]["name"],
                                          R.PILOTS[bg]["name"], picks, cf, w))
    return bad, n


def shl_ship(img, S, n=64):
    """sh_ship: random FLT blocks and classes -> run_ship, against ship_record"""
    sh = Near(img)
    r = random.Random(31)
    bad = []
    for k in range(n):
        sim = bytes(r.getrandbits(8) for _ in range(RS.STATE_SIZE))
        cls = r.randrange(4)
        sh.wr(STATE, 0, sim)
        sh.wr(STATE, K["RRST_SCEN"] + K["RRSN_PLAYER"], bytes([cls]))
        blk = bytearray(SAVED)          # (RR_ABI 72: a SET record's utilities -
        us = [r.choice([0, R.U_REPRIEVE, R.U_EMPTY, r.randrange(1, R.U_N)]) for _ in range(2)]
        if k % 2:                       # REPRIEVE spent where putil's nibble is 0)
            blk[G.run_at("run_ship")] = 1
            blk[G.run_at("run_ship") + R.SH_UTIL:G.run_at("run_ship") + R.SH_UTIL + 2] = bytes(us)
        sh.wr(STATE, RUN, bytes(blk))
        sh.call(S["sh_ship"])
        got = sh.rd(STATE, RUN + G.run_at("run_ship"), 16)
        if got != G.ship_record(sim, cls):
            bad.append("sh_ship %s, ship_record %s" % (got.hex(), G.ship_record(sim, cls).hex()))
        rec = R.ship_unpack(sh.rd(STATE, RUN + G.run_at("run_ship"), R.SHIP_SIZE))
        want = R.reprieve_spent(dict(rec, util=us if k % 2 else [0, 0]), sim[RS.offs_of("putil")])
        if rec["util"] != want:
            bad.append("sh_ship: the utilities %r after putil %02X, reprieve_spent %r"
                       % (rec["util"], sim[RS.offs_of("putil")], want))
    return bad, n


def shl_box(img, S):
    """sh_tbox: the SLOT box out of the spine's directory and its ONE record
    (19.7.4), for each state - a FILE not read yet SAVED - against
    rrtitle.licence_lines (and sh_tlive against run_choices)"""
    sh = Near(img)
    ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
    SDS = 0x5000
    sh.wr(MOD, ctx + K["RRC_SDS"], struct.pack("<H", SDS))
    IMG = 0x4000
    sh.wr(SDS, K["RR_RUN_OFF"] + K["RRSAV_IMG"], struct.pack("<H", IMG))
    bad = []
    cases = [(n, R.load_slot(rec, n)[0], rec) for n, rec in slot_recs()]
    cases += [(6, R.SW_EMPTY, bytes(R.SL_SIZE)), (7, R.SW_BAD, bytes(R.SL_SIZE)),
              (8, K["RRSW_FILE"], slot_recs()[0][1]),   # (a FILE: the record not its)
              (9, K["RRSW_ERR"], bytes(R.SL_SIZE))]     # (its read failed)
    for n, why, rec in cases:
        for fwhy in ((0, 3) if why == R.SW_BAD else (0,)):
            sh.wr(SDS, K["RR_OPT_OFF"] + K["RRO_SLOT"], bytes([n - 1]))
            sh.wr(SDS, K["RR_RUN_OFF"] + K["RRSAV_WHY"], bytes([fwhy]))
            sh.wr(SDS, K["RR_RUN_OFF"] + K["RRSAV_SW"] + n - 1, bytes([why]))
            sh.wr(SDS, IMG, rec)
            sh.call(S["sh_tbox"])
            raw = sh.rd(MOD, S["sh_box"], 128)     # (15.9: the LICENCE CARD -
            w, r = R.load_slot(rec, n) if why == R.SW_OK else (why, None)
            lines, pilot, cls, wl, _nd = TT.licence_lines(n, w, r, fwhy)    # rrtitle's)
            got = [[(raw[k * 16 + j], raw[64 + k * 16 + j]) for j in range(TT.LIC_W)]
                   for k in range(4)]
            want = [[(c if isinstance(c, int) else ord(c), a) for c, a in ln] for ln in lines]
            live = sh.rd(MOD, S["sh_tlive"], 1)[0]
            pil, gcls = sh.rd(MOD, S["sh_tpil"], 2)
            wlive = R.run_choices(w, r)[0] == "CONTINUE"
            if got != want or bool(live) != wlive or wl != wlive or bool(pil) != pilot or gcls != cls:
                bad.append("slot %d: %r / %r (live %d, pilot %d, class %d)"
                           % (n, got, want, live, pil, gcls))
    return bad, len(cases)


def shl_pay(img, S):
    """sh_pay (and sh_award) against rrship.run_end's META on runs that end
    every way"""
    sh = Near(img)
    bad = []
    n = 0
    for k, (sl, rec) in enumerate(slot_recs()):
        w, r = R.load_slot(rec, sl)
        if r["state"] != R.SS_LIVE:
            continue
        for how, ctr in ((R.SS_KILLED, "RRMS_DEATHS"), (R.SS_WON, "RRMS_WINS"),
                         (R.SS_ABANDONED, "RRMS_ABANDONS")):
            b = bytearray(r["run"])
            struct.pack_into("<HHI", b, G.run_at("run_kills"), 3 + k, 2 * k, 0x13 | k << 6)
            r2 = dict(r, run=bytes(b))
            want = R.load_slot(R.run_end(r2, how), sl)[1]
            sh.wr(STATE, RUN, want["run"])
            sh.wr(MOD, S["sh_meta"], R.meta_pack(r["meta"]))
            ax, _ = sh.call(S["sh_award"])
            cx = sh.mu.reg_read(UC_X86_REG_CX)
            sh.call(S["sh_pay"], ax=ax, cx=cx, bx=K[ctr])
            got = R.meta_unpack(sh.rd(MOD, S["sh_meta"], 64))
            n += 1
            if got != want["meta"]:
                bad.append("%s: %r against %r" % (ctr, got, want["meta"]))
    return bad, n


RSMSG = ((0, 0, "RUN SAVED"), (0, 0xFFFE, None), (1, 4, "NO SYSTEM\\APPDATA"),
         (1, 5, "RUN SAVE FAILED E05"), (1, 3, "RUN SAVE FAILED E03"))


def shl_rsmsg(img, S):
    """sh_rsmsg: RRSV_RUN's answer -> the note; a volume with no
    SYSTEM\\APPDATA (FERR_NOENT) said plainly (SPEC.md 19.9: never made)"""
    sh = Near(img)
    bad = []
    for cf, ax, want in RSMSG:
        if want is None:
            continue
        sh.call(S["sh_rsmsg"], ax=ax, flags=0x0002 | cf)
        got = sh.rd(MOD, S["sh_nbuf"], 24).split(b"\0")[0].decode("latin-1")
        if got != want:
            bad.append("CF %d AX %d: %r (want %r)" % (cf, ax, got, want))
    return bad, len(RSMSG)


SCENE_ = 0x5000
SMSG = ((0xFF05, "SAVE FAILED E05", 1), (0xFF03, "SAVE FAILED E03", 1), (0xFFFD, None, 0),
        (0x0003, "FLIGHT SAVED 03", 0))


def shl_alarm(img, S):
    """(REGULUS-SPEC 15.5.1) THE ALARM NOTE: sh_rsmsg's and sh_smsg's text
    noted (sh_note) gets an ALARM serial (RRSI_NALARM: bit 6, not bit 7) for
    a failure (RUN SAVE FAILED Enn, NO SYSTEM\\APPDATA, SAVE FAILED Enn) and a
    plain one (1..3Fh) for any other, the text intact; the next note, not one
    of theirs, is plain (the flag taken)"""
    sh = Near(img)
    ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
    sh.wr(MOD, ctx + K["RRC_SCENE"], struct.pack("<H", SCENE_))
    note = K["RRSI"] + K["RRSI_NOTET"]
    bad, n = [], 0
    cases = [("sh_rsmsg", ax, 0x0002 | cf, w, cf) for cf, ax, w in RSMSG if w is not None]
    cases += [("sh_smsg", ax, 0x0002, w, a) for ax, w, a in SMSG]
    for fn, ax, fl, want, alarm in cases:
        sh.wr(SCENE_, note, b"\xAA" * K["RRSI_NOTEN"])
        sh.call(S[fn], ax=ax, flags=fl)
        sh.call(S["sh_note"], si=S["sh_nbuf"])
        t = sh.rd(SCENE_, note, K["RRSI_NOTEN"])
        got = t.split(b"\0")[0].decode("latin-1")
        ser = sh.rd(SCENE_, K["RRSI"] + K["RRSI_NOTE"], 1)[0]
        n += 1
        if (want is not None and got != want) or not ser or ser & 0x80 \
                or bool(ser & K["RRSI_NALARM"]) != bool(alarm):
            bad.append("%s AX %04X: the note %r, its serial %02X (want %r, alarm %d)"
                       % (fn, ax, got, ser, want, alarm))
        sh.call(S["sh_note"], si=S["sh_nbuf"])          # (again: not theirs)
        ser2 = sh.rd(SCENE_, K["RRSI"] + K["RRSI_NOTE"], 1)[0]
        if not ser2 or ser2 & 0xC0 or ser2 == ser:
            bad.append("%s AX %04X: the next note's serial %02X (want plain, new)" % (fn, ax, ser2))
    return bad, n


CHEAT_KEYS = {"X": 0x2D58, "x": 0x2D78, "Y": 0x1559, "y": 0x1579, "Z": 0x2C5A,
              "z": 0x2C7A, "q": 0x1071, "up": 0x4800}


def shl_cheat(img, S):
    """(REGULUS-SPEC 15.10.1, the owner 2026-12-13) THE HUB'S TEST CHEAT:
    nr_khub fed key sequences, against rrnewrun.press's model - XYZZY in
    order, any case, adds rrnewrun.CHEAT_GIFT CROWNS to sh_meta (saturating
    at FFFFh), puts `+5000 CROWNS` on the message row and writes the slot's
    META at once (one RRSV_RUN, AL RRRQ_META, DL 1, ES:DI sh_meta); any
    other key starts the match again; no other sequence gives anything"""
    import rrnewrun as N
    sh = Near(img)
    ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
    stub = bytes.fromhex("2EA30001" "2E89160201" "2E893E0401" "2E8C060601"
                         "2EFF060801" "CA0200")    # AX DX DI ES, a count; retf 2
    sh.wr(CALLER, 0, stub)
    sh.wr(MOD, ctx + K["RRC_SVC"], struct.pack("<HH", 0, CALLER))
    sh.wr(MOD, ctx + K["RRC_SDS"], struct.pack("<H", CALLER))
    pts_at = S["sh_meta"] + K["RRMS_PTS"]
    cases = [(1234, "xyzzy"), (1234, "XYZZY"), (0xF000, "XyZzY"), (60535, "xyzzy"),
             (7, "xyzzxyzzy"), (7, "xyzzyxyzzy"), (7, "xyz|up|zy"), (7, "xyzz|q|y"),
             (7, "yzzy"), (7, "xyzy"), (7, "xxyzzy"), (0, "xyzzyy")]
    bad = []
    for pts, seq in cases:
        keys = []
        for part in seq.split("|"):
            keys += [part] if part in CHEAT_KEYS and len(part) > 1 else list(part)
        st = N.state(meta=dict(R.meta_new(), pts=pts), page=N.P_HUB, hcur=0)
        sh.wr(MOD, pts_at, struct.pack("<H", pts))
        sh.wr(MOD, S["sh_ncht"], b"\0\0")
        sh.wr(MOD, S["sh_nhc"], b"\0")
        sh.wr(MOD, S["sh_ndbg"], b"\0")
        sh.wr(CALLER, 0x100, bytes(10))
        gifts = 0
        for k in keys:
            sh.wr(MOD, S["sh_nmsg"], b"\0\0")
            st2, _leave = N.press(st, k if len(k) == 1 else "up")
            want_msg = st2["msg"]
            gifts += want_msg is not None
            _ax, cf = sh.call(S["nr_khub"], ax=CHEAT_KEYS[k])
            msg = struct.unpack("<H", sh.rd(MOD, S["sh_nmsg"], 2))[0]
            got_msg = sh.rd(MOD, msg, 16).split(b"\0")[0].decode() if msg else None
            if got_msg != want_msg or cf:
                bad.append("%r at %r: the message %r CF %d (want %r)" % (seq, k, got_msg, cf, want_msg))
            st = st2
        got = struct.unpack("<H", sh.rd(MOD, pts_at, 2))[0]
        ax, dx, di, es, n = struct.unpack("<5H", sh.rd(CALLER, 0x100, 10))
        if got != st["meta"]["pts"]:
            bad.append("%r from %d: CROWNS %d (want %d)" % (seq, pts, got, st["meta"]["pts"]))
        if n != gifts or (n and (ax != K["RRSV_RUN"] << 8 | K["RRRQ_META"] or dx & 0xFF != 1
                                  or di != S["sh_meta"] or es != MOD)):
            bad.append("%r: %d META writes, AX %04X DL %02X ES:DI %04X:%04X (want %d)"
                       % (seq, n, ax, dx & 0xFF, es, di, gifts))
    if N.press(N.state(page=N.P_HUB, meta=dict(R.meta_new(), pts=0xFFFF), hcur=0, ), "x")[0]["meta"]["pts"] != 0xFFFF:
        bad.append("the model")
    return bad, len(cases)


def shl_seed(img, S):
    """(REGULUS-SPEC 18.17 step 1, 2026-12-13: the owner's "make sure we rng
    our rng seed") NEW RUN'S GALAXY SEED outside debug mode: sh_newrun's
    open, right after its debug test (mov [sh_ndbg], al / or al, al / jnz),
    asks the spine's STIRRED RRSV_RAND and ADDS the word, made ODD, to the
    last seed - mov ah, RRSV_RAND, call sh_svc (SHL's one RR_SVC since the
    release size pass, 2026-12-18: push word [rr_ctx + RRC_SDS], call far
    [rr_ctx + RRC_SVC], ret - read here too), or al, 1, add [sh_rseed], ax -
    so no NEW RUN repeats the galaxy before it; until then it was one LCG
    step of sh_now, the bracket's ticks. -> the faults"""
    bad = []
    ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
    svc = (b"\xFF\x36" + struct.pack("<H", ctx + K["RRC_SDS"])
           + b"\xFF\x1E" + struct.pack("<H", ctx + K["RRC_SVC"]) + b"\xC3")
    if bytes(img[S["sh_svc"]:S["sh_svc"] + len(svc)]) != svc:
        bad.append("sh_svc is not RR_SVC's push and far call, then ret")
    head = b"\xA2" + struct.pack("<H", S["sh_ndbg"]) + b"\x08\xC0\x75"
    tail = b"\x0C\x01" + b"\x01\x06" + struct.pack("<H", S["sh_rseed"])
    roll = 2 + 3 + len(tail)            # mov ah / call sh_svc / the tail
    lo = S["sh_newrun"]
    at, ok = lo, False
    while True:                         # (the jnz's displacement any: it skips
        j = img.find(head, at, lo + 0x200)      # exactly the roll's 11 bytes)
        if j < 0:
            break
        c = j + len(head) + 1           # past the jnz's displacement
        if (img[c - 1] == roll and bytes(img[c:c + 2]) == b"\xB4" + bytes([K["RRSV_RAND"]])
                and img[c + 2] == 0xE8
                and (c + 5 + struct.unpack_from("<h", img, c + 3)[0]) & 0xFFFF == S["sh_svc"]
                and bytes(img[c + 5:c + 5 + len(tail)]) == tail):
            ok = True
            break
        at = j + 1
    if not ok:
        bad.append("sh_newrun's open is not the debug test then RRSV_RAND made odd and added "
                   "to sh_rseed")
    return bad, 1


def shl_buy(img, S, n=48):
    """(REGULUS-SPEC 15.10, the CROWNS balance pass 1) THE CROWN EXCHANGE'S
    PURCHASE: SHL's nr_buy on every catalogue entry - its price, kind and
    prerequisite read out of the assembled rrshp_cat - against rrship.cat_buy
    over random slots' META (CROWNS around every price, classes, perks and
    upgrades owned or not): the META after equal byte for byte, and ONE
    RRSV_RUN (AL RRRQ_META) exactly when cat_buy sells"""
    sh = Near(img)
    ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
    stub = bytes.fromhex("2EA30001" "2E89160201" "2E893E0401" "2E8C060601"
                         "2EFF060801" "CA0200")    # AX DX DI ES, a count; retf 2
    sh.wr(CALLER, 0, stub)
    sh.wr(MOD, ctx + K["RRC_SVC"], struct.pack("<HH", 0, CALLER))
    sh.wr(MOD, ctx + K["RRC_SDS"], struct.pack("<H", CALLER))
    rnd = random.Random(1510)
    prices = sorted({e["price"] for e in R.CATALOGUE})
    bad, cases = [], 0
    for k in range(n):
        m = R.meta_new()
        m["unlocked"] = 1 | rnd.getrandbits(R.CLASS_N) & ~1 if k else 1
        m["perks_owned"] = rnd.getrandbits(R.PERK_N) if k % 3 else 0
        m["perk_slots"] = rnd.choice((1, 1, 2, 3))
        m["store"] = bytes([rnd.randint(0, R.JTANK_LEVELS),
                            rnd.getrandbits(5) if k % 2 else 0]) + bytes(14)
        for i in range(R.CAT_N):
            p = R.CATALOGUE[i]["price"]
            pts = rnd.choice((p, p - 1, p + 1, 0, 0xFFFF, rnd.choice(prices), rnd.randint(0, 20000)))
            mi = dict(m, pts=max(0, min(0xFFFF, pts)))
            want, why = R.cat_buy(mi, i)
            sh.wr(MOD, S["sh_meta"], R.meta_pack(mi))
            sh.wr(MOD, S["sh_ndirty"], b"\0")
            sh.wr(CALLER, 0x100, bytes(10))
            sh.call(S["nr_buy"], ax=i)
            got = sh.rd(MOD, S["sh_meta"], R.META_SIZE)
            ax, _dx, _di, _es, calls = struct.unpack("<5H", sh.rd(CALLER, 0x100, 10))
            cases += 1
            if got != R.meta_pack(want):
                bad.append("%s from %d CROWNS: META %s, cat_buy %s (why %d)"
                           % (R.CATALOGUE[i]["name"], mi["pts"], got.hex(), R.meta_pack(want).hex(), why))
            elif calls != (why == 0) or (calls and ax != K["RRSV_RUN"] << 8 | K["RRRQ_META"]):
                bad.append("%s from %d CROWNS: %d META writes (cat_buy why %d)"
                           % (R.CATALOGUE[i]["name"], mi["pts"], calls, why))
    return bad, cases


def vid_alarm(d):
    """(15.5.1) VID's three builds draw an ALARM note in rrpanel.FAIL_COMBO's
    combination - RED on CGA (its colour 2) and in mode 0Dh (red2), REVERSE
    on Hercules - their `mov al, RP_CFAIL` that index (the listings)"""
    import rrpanel as P
    bad = []
    for lst, ad in (("rrvid.lst", "herc"), ("rrvidc.lst", "cga"), ("rrvp.lst", "p16")):
        want = [nm for nm, _ in P.COMBOS[ad]].index(P.FAIL_COMBO[ad])
        v = dict(P.COMBOS[ad])[P.FAIL_COMBO[ad]]
        if v not in (0xFF, (2, 0), ("red2", "black")):
            bad.append("%s: the alarm combo %r is neither red nor reverse" % (ad, v))
        got = [ln for ln in open(os.path.join(d, lst), encoding="latin-1")
               if re.search(r"mov al, RP_CFAIL\b", ln)]
        m_ = re.search(r"\bB0([0-9A-F]{2})\b", got[0]) if len(got) == 1 else None
        if not m_ or int(m_.group(1), 16) != want:
            bad.append("%s: VID's alarm combo %r (want %d)" % (lst, got, want))
    return bad


# --- FLT ---------------------------------------------------------------------
STN_SEG = 0x4000                  # (STN laid beside FLT: F1, 12.7.13.1)


def stn_beside(fl, stn, lnk=None):
    """STN's image at STN_SEG as THE MODULE BLOCK holds it before the first
    hold: RESIDENT, never loaded - its bss NOT zeroed (0A5h) - and FLT's
    RRC_LSTN made as rr_blink makes it (verb 6's word, the segment twice:
    real mode). Every write into STN's segment and every read of its bss is
    recorded in the returned list: the derivation is IMAGE-ONLY (rule 2)"""
    from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
    bss = struct.unpack_from("<H", stn, 10)[0]
    base = STN_SEG << 4
    fl.wr(STN_SEG, 0, stn + bytes([0xA5]) * bss)
    if lnk is None:
        lnk = (struct.unpack_from("<H", stn, 16 + 2 * K["RRV_STN_XJT"])[0], STN_SEG, STN_SEG)
    ctx = struct.unpack_from("<H", fl.rd(MOD, 0, 16), 14)[0]
    fl.wr(MOD, ctx + K["RRC_LSTN"], struct.pack("<HHH", *lnk))
    hits = []
    fl.mu.hook_add(UC_HOOK_MEM_WRITE, lambda mu, a, at, n, v, u: hits.append(
        "a write at STN:%04X" % (at - base)), None, base, base + len(stn) + bss - 1)
    fl.mu.hook_add(UC_HOOK_MEM_READ, lambda mu, a, at, n, v, u: hits.append(
        "a read of STN's bss at %04X" % (at - base)), None, base + len(stn), base + len(stn) + bss - 1)
    return hits


def flt_ship(img, S, stn, lnk=None):
    """fl_shipin on each class's fresh SYSTEM block, a record good or hostile,
    the scenario a CONTINUE's or not -> against ship_apply; the derivation
    STN's, far-called through RRC_LSTN with STN never loaded (F1)"""
    fl = Near(img)
    hits = stn_beside(fl, stn, lnk)
    r = random.Random(7)
    full = K["RRSNF_SET"] | K["RRSNF_SYS"] | K["RRSNF_RUN"] | K["RRSNF_CONT"]
    skirm = K["RRSNF_SET"] | K["RRSNF_SYS"] | K["RRSNF_SKIRM"]   # (18.26.5.1)
    bad, n = [], 0
    for cls in range(len(RS.HOST_SHIPS)):
        fresh = RS.pack(RS.new_system(RS.HOST_SHIPS[cls]))
        for k in range(40):
            rec = bytearray(16)
            rec[0] = 1 if k % 7 else r.choice([0, 2])
            rec[1] = cls if k % 5 else r.randrange(4)
            struct.pack_into("<HHH", rec, 2, *[r.choice([0, 1, r.randrange(600), 65535])
                                               for _ in range(3)])
            rec[8], rec[9], rec[10] = r.randrange(6), r.randrange(6), r.randrange(8)
            rec[11] = r.randrange(4)             # the routing (H1), 3 not one
            rec += bytes(R.SHIP_SIZE - 16)
            hold, arm = bytes(2 * R.CELLS), bytes(R.ARM_SIZE * R.ARMOURY_N)
            if k % 3:                            # THE DERIVED SHIP (RR_ABI 72): a
                for mt in (0, 1):                # fit, upgrades good and hostile,
                    ok = [w for w in range(1, R.W_N) if R.mount_ok(cls, mt, w)]
                    rec[12 + mt] = r.choice([0, R.W_EMPTY, r.randrange(256)] + ok * 3)
                    for j in (0, 1):
                        rec[R.SH_UPG + 2 * mt + j] = r.choice(
                            [0, r.randrange(256), R.up(r.randrange(1, 13), r.randrange(1, 4)),
                             R.up(R.UP_RANGE, r.randrange(1, 4))])     # (12.7.5.5: a bolt's life)
                for slot in range(2, 6):         # parts, the SHIELD's and PLANT's
                    rec[12 + slot] = r.choice([0, 0, r.randrange(8)])  # upgrades,
                for j in (0, 1):                 # (and the utilities: RR_ABI 72)
                    rec[R.SH_UTIL + j] = r.choice([0, 0, R.U_EMPTY, r.randrange(1, R.U_N), r.randrange(256)])
                for j in range(4, 8):            # the hold's cargo and instances
                    rec[R.SH_UPG + j] = r.choice([0, r.randrange(256), R.up(r.randrange(1, 3), r.randrange(1, 4))])
                rec[R.SH_DRVUP] = r.choice([0, r.randrange(256), r.randrange(1, 4) | r.randrange(4) << 4])
                hold = bytes(b for _ in range(R.CELLS) for b in r.choice(
                    [(0, 0), (0, 0), (r.randrange(1, R.ITEM_N), r.randrange(1, 11)),
                     (R.I_ARMOURY + r.randrange(R.ARMOURY_N), 1), (r.randrange(256), r.randrange(256))]))
                arm = bytes(r.choice([0, r.randrange(1, R.W_N), 0x80 + r.randrange(R.PART_N), r.randrange(256)])
                            if j % R.ARM_SIZE == 0 else r.randrange(256) for j in range(R.ARM_SIZE * R.ARMOURY_N))
            for flags in (full, full & ~K["RRSNF_CONT"], full & ~K["RRSNF_SYS"], skirm):
                blk = bytearray(SAVED)
                blk[G.run_at("run_ship"):G.run_at("run_ship") + R.SHIP_SIZE] = rec
                blk[R.run3_at("run_hold"):R.run3_at("run_hold") + 2 * R.CELLS] = hold
                blk[R.run3_at("run_armoury"):R.run3_at("run_armoury") + R.ARM_SIZE * R.ARMOURY_N] = arm
                blk[R.run3_at("run_perks") + 1] = r.choice([0, 0, R.RRPM_JINK_HI])  # (15.10.3) JINK
                fl.wr(STATE, 0, fresh)
                fl.wr(STATE, RUN, blk)
                fl.wr(STATE, K["RRST_SCEN"] + K["RRSN_FLAGS"], bytes([flags]))
                fl.wr(MOD, S["fl_sp"], bytes([cls, 0]))
                fl.call(S["fl_shipin"])
                got = fl.rd(STATE, 0, len(fresh))
                want = (G.ship_apply(G.ship_derive(fresh, blk, cls), blk, cls)
                        if flags in (full, skirm) else fresh)
                n += 1
                if got != want:
                    j = next(i for i in range(len(fresh)) if got[i] != want[i])
                    bad.append("class %d record %s flags %02X: byte %d" % (cls, rec.hex(), flags, j))
                if hits:
                    bad.append("class %d record %s: STN not image-only - %s" % (cls, rec.hex(), hits[0]))
                    del hits[:]
    return bad, n


def shl_ptier(shimg, SH, flimg, stimg):
    """(REGULUS-SPEC 18.26.5.1) QUICK SKIRMISH's PLAYER TIER: SETUP's Enter
    (sh_setup.fly, run to sh_mode_go) on every class and tier 0..5 - and
    (18.26.5.1's GUN, 2026-12-16) every GUN the class's G offers at tiers 0,
    2 and 5 - the RUN
    block full of junk before it -> the block SHL leaves is
    rrship.skirm_run's (zeroed; at a tier the record and JINK at 3), the
    scenario's flags a skirmish's - and FLT's fl_shipin on that block (STN's
    rd_derive beside it) flies rrsim.new_system(cls, ptier=g)'s ship: the
    turn, speed and shield the tier promises"""
    rsz = SH["RRRN_SIZE"]
    bad, n = [], 0
    for cls in range(R.CLASS_N):
        fresh = RS.pack(RS.new_system(cls, kind=0))
        for g, gun in [(g, 0) for g in range(R.SKIRM_TIER_MAX + 1)] + \
                [(g, w) for w in R.skirm_gunsel(cls) for g in (0, 2, R.SKIRM_TIER_MAX)]:
            sh = Near(shimg)
            ctx = struct.unpack_from("<H", shimg, K["RRH_CTX"])[0]
            sh.wr(MOD, ctx + K["RRC_STATE"], struct.pack("<H", STATE))
            sh.wr(STATE, RUN, bytes([0xA5]) * rsz)
            assert SH["sh_pgun"] == SH["sh_pl"] + 6
            sh.wr(MOD, SH["sh_pl"], bytes([cls, 1, 0, g, 0, 0, gun]))  # pl, en, ar, ptier, tier, liv, pgun
            mu = sh.mu
            mu.reg_write(UC_X86_REG_SS, STK)
            mu.reg_write(UC_X86_REG_SP, 0xFF00)
            for k_, v in dict(cs=MOD, ds=MOD, es=MOD).items():
                mu.reg_write(REG[k_], v)
            mu.emu_start((MOD << 4) + SH["sh_setup.fly"], (MOD << 4) + SH["sh_mode_go"],
                         count=100000)
            got = sh.rd(STATE, RUN, rsz)
            want = R.skirm_run(cls, g, rsz, gun)
            flags = sh.rd(STATE, K["RRST_SCEN"] + K["RRSN_FLAGS"], 1)[0]
            n += 1
            if got != want:
                j = next(i for i in range(rsz) if got[i] != want[i])
                bad.append("class %d tier %d gun %d: the RUN block's byte %d is %02X, skirm_run's "
                           "%02X" % (cls, g, gun, j, got[j], want[j]))
                continue
            if flags & ~K["RRSNF_GEN"] != (K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_SYS"]
                                           | K["RRSNF_SKIRM"]):
                bad.append("class %d tier %d: the scenario's flags %02X" % (cls, g, flags))
            fl = Near(flimg)                    # ...and FLT flies it
            stn_beside(fl, stimg)
            fl.wr(STATE, 0, fresh)
            fl.wr(STATE, RUN, got)
            fl.wr(STATE, K["RRST_SCEN"] + K["RRSN_FLAGS"], bytes([flags]))
            fl.wr(MOD, SF_["fl_sp"], bytes([cls, 0]))
            fl.call(SF_["fl_shipin"])
            st = RS.unpack_into(RS.Rec(RS.STATE), RS.STATE, fl.rd(STATE, 0, RS.STATE_SIZE))
            ref = RS.new_system(cls, kind=0, ptier=g, pgun=gun)
            if RS.pack(st) != RS.pack(ref):
                bad.append("class %d tier %d: FLT's ship (turn %d speed %d shield %d) is not "
                           "new_system(ptier)'s (%d %d %d)" % (
                               cls, g, st.pstat.turn_rate, st.pstat.speed_max,
                               st.pstat.shield_max, ref.pstat.turn_rate, ref.pstat.speed_max,
                               ref.pstat.shield_max))
    return bad, n


SF_ = {}                          # (shl_ptier: FLT's labels, main sets them)


def flt_crate(img, S, stn):
    """(2026-12-13, REGULUS-SPEC 19.3) MISSION CRATES WEIGH: fl_shipin's
    derived ship (STN's rd_derive) on every class with a hold of ORE alone
    and the same ORE with the seven mission crates (I_MSN0 + slot, CRATE's
    mass) -> bad: each against ship_derive + ship_apply, and the crate hold
    a DIFFERENT (heavier: run_cargo larger) block than the bare one - the
    LOAD weighing a crate 0 makes the two the same"""
    fl = Near(img)
    stn_beside(fl, stn, None)
    full = K["RRSNF_SET"] | K["RRSNF_SYS"] | K["RRSNF_RUN"] | K["RRSNF_CONT"]
    bad = []
    for cls in range(len(RS.HOST_SHIPS)):
        fresh = RS.pack(RS.new_system(RS.HOST_SHIPS[cls]))
        rec = bytearray(R.SHIP_SIZE)
        rec[0], rec[1] = 1, cls
        struct.pack_into("<HHH", rec, 2, 65535, 65535, 65535)
        got, cargo = [], []
        for crates in (False, True):
            hold = bytearray(2 * R.CELLS)
            hold[0:2] = bytes([R.I_ORE, 10])
            if crates:
                for k in range(R.MSN_SLOTS):
                    hold[2 + 2 * k:4 + 2 * k] = bytes([R.I_MSN0 + k, 1])
            blk = bytearray(SAVED)
            blk[G.run_at("run_ship"):G.run_at("run_ship") + R.SHIP_SIZE] = rec
            blk[R.run3_at("run_hold"):R.run3_at("run_hold") + 2 * R.CELLS] = hold
            fl.wr(STATE, 0, fresh)
            fl.wr(STATE, RUN, blk)
            fl.wr(STATE, K["RRST_SCEN"] + K["RRSN_FLAGS"], bytes([full]))
            fl.wr(MOD, S["fl_sp"], bytes([cls, 0]))
            fl.call(S["fl_shipin"])
            g = fl.rd(STATE, 0, len(fresh))
            want = G.ship_apply(G.ship_derive(fresh, blk, cls), blk, cls)
            if g != want:
                bad.append("class %d %s: the guest's block differs from ship_derive at byte %d"
                           % (cls, "with crates" if crates else "bare",
                              next(i for i in range(len(g)) if g[i] != want[i])))
            got.append(g)
            cargo.append(R.run_cargo(blk))
        if cargo[1] <= cargo[0]:
            bad.append("class %d: run_cargo weighs the crates nothing (%d, %d)" % (cls, cargo[0], cargo[1]))
        if got[0] == got[1]:
            bad.append("class %d: the guest derives the same block with and without the crates" % cls)
    return bad


FLT_SEG = 0x5000                  # (FLT laid beside SHL: H2, REGULUS-SPEC 3.2)


def shl_sel(shimg, SH, flimg, SF, lseg=FLT_SEG):
    """sh_sel - SETUP's selected ship's preset - on every YOU class and every
    ENEMY, FLT's image laid at FLT_SEG and SHL's RRC_LFLT naming `lseg`
    (FLT_SEG but in a red arm): the 48 bytes
    at SI (sh_pre, SHL's) must be FLT's fs_pship<n> / fs_eship<n>, read out
    of FLT's image (SHL holds none since RR_ABI 147), DS and ES kept"""
    sh = Near(shimg)
    sh.wr(FLT_SEG, 0, flimg)
    ctx = struct.unpack_from("<H", shimg, K["RRH_CTX"])[0]
    sh.wr(MOD, ctx + K["RRC_LFLT"], struct.pack("<H", lseg))
    bad, n, sz = [], 0, SH["FSS_SIZE"]
    for row, base, cnt in ((0, "fs_pship0", SH["FS_NPSHIP"]), (1, "fs_eship0", SH["FS_NSHIP"]),
                           (2, "fs_eship0", SH["FS_NSHIP"])):
        for c in range(cnt):
            sh.wr(MOD, SH["sh_row"], bytes([row]))
            sh.wr(MOD, SH["sh_pl"] + min(row, 1), bytes([c]))
            sh.call(SH["sh_sel"])
            si = sh.mu.reg_read(UC_X86_REG_SI)
            regs = (sh.mu.reg_read(UC_X86_REG_DS), sh.mu.reg_read(UC_X86_REG_ES))
            got = sh.rd(MOD, si, sz)
            want = flimg[SF[base] + c * sz:SF[base] + (c + 1) * sz]
            n += 1
            if got != want or regs != (MOD, STATE):
                bad.append("row %d ship %d: %s" % (row, c, "DS/ES not kept" if got == want
                                                   else "not FLT's %s + %d" % (base, c)))
    return bad, n


# --- NAV ---------------------------------------------------------------------
def nav_cont(img, seeds):
    nav = T.Nav(img)
    nav.call(K["RRV_INIT"])
    bad, ins = [], []
    for s in seeds:
        g, b, _ = G.new_run(s)
        nodes = [g["home"], g["regulus"], len(g["nodes"]) - 1, 31]
        for node in nodes:
            blk = bytearray(b)
            blk[G.run_at("run_node")] = node
            blk[G.run_at("run_flags")] |= G.RUNF_ALIVE
            blk[G.run_at("run_ship")] = 1           # (a ship record, WREN's)
            pgv = G.PG_USED | (node & G.PG_NODE) if node & 1 else blk[G.run_at("run_pguar")]
            blk[G.run_at("run_pguar")] = pgv        # (23.18.7: kept, used or pending,
            blk[G.run_at("run_pgsel")] = (node & 7) | (node & 15) << 3   # its choice)
            rec = R.load_slot(R.slot_bytes(1, R.SS_LIVE, R.meta_new(), bytes(blk), b"X"), 1)[1]
            if rec is None:
                bad.append("seed %04X node %d: the reference refused its own record" % (s, node))
                continue
            nav.poke(RUN, bytes(KEPT))
            nav.poke(RUN, G.continue_block(rec))
            nav.poke(SYS, bytes(512))
            n1 = nav.call(K["RRV_SELFTEST"], 0, 3 << 8)
            got = bytes(nav.mu.mem_read((T.STATE << 4) + RUN, KEPT))
            sy = bytes(nav.mu.mem_read((T.STATE << 4) + SYS, 512))
            _, wb, wr = G.continue_run(rec)
            if wb[G.run_at("run_pguar")] != pgv or wb[G.run_at("run_pgsel")] != (node & 7) | (node & 15) << 3:
                bad.append("seed %04X node %d: THE GUARANTEED MEETING %02X lost by the save "
                           "(%02X back)" % (s, node, pgv, wb[G.run_at("run_pguar")]))
                continue
            if got != wb or sy[:len(wr)] != wr or any(sy[len(wr):]):
                k = next((i for i in range(KEPT) if got[i] != wb[i]), -1)
                bad.append("seed %04X node %d: block byte %d / the system" % (s, node, k))
                continue
            n2 = nav.call(K["RRV_SELFTEST"], 0, 3 << 8)
            got2 = bytes(nav.mu.mem_read((T.STATE << 4) + RUN, KEPT))
            if got2 != wb or n2 * 4 > n1:
                bad.append("seed %04X node %d: the second call moved the block or ran "
                           "%d instructions of %d" % (s, node, n2, n1))
            ins.append(n1)
    return bad, ins


def nav_place(img, seeds):
    """CONTINUE WHERE IT WAS SAVED (RR_ABI 104, REGULUS-SPEC 18.22.1): NAV's
    INIT on a CONTINUE's scenario (nv_reinit after rg_cont) against
    rrnav.nav_resume - the saved HERE a station, a gate, another local POI, a
    body (pinned), open space at a P, and a hostile HERE past the record's
    POIs (open space): NAV's HERE, P, P0, Ps and the area's items. And the
    first TICK's local object (nv_lfirst, rrnav.first_local): HERE's kind,
    or none. -> [problems], cases"""
    import rrnav as N
    bad, n = [], 0
    sc = K["RRST_SCEN"]
    fl = K["RRSNF_SET"] | K["RRSNF_NEW"] | K["RRSNF_SYS"] | K["RRSNF_RUN"] | K["RRSNF_CONT"]
    lay = dict((nm, (at, sz)) for nm, at, sz in N.nav_block_layout()[0])
    for s in seeds:
        g, b, _ = G.new_run(s)
        for node in (g["home"], g["regulus"]):
            sy = G.generate(G.node_context(g, node))
            pois = sy["pois"]
            loc = [i for i, q in enumerate(pois) if not N.is_body(q)]
            bod = [i for i, q in enumerate(pois) if N.is_body(q)]
            gate = [i for i in loc if pois[i]["kind"] == N.K_GATE]
            places = [(loc[0], [0, 0, 0]), (loc[-1], [0, 0, 0]), (bod[-1], [0, 0, 0]),
                      (0xFF, [1234, -2345, 96]), (200, [-500, 700, -32])]
            if gate:
                places.append((gate[0], [9, 9, 9]))
            for here, P in places:
                blk = bytearray(b)
                blk[G.run_at("run_node")] = node
                blk[G.run_at("run_ship")] = 1           # (a ship record, WREN's)
                blk = bytearray(G.put_place(bytes(blk), here, P))
                rec = R.load_slot(R.slot_bytes(1, R.SS_LIVE, R.meta_new(), bytes(blk), b"X"), 1)[1]
                nav = T.Nav(img)
                nav.poke(RUN, bytes(KEPT))
                nav.poke(RUN, G.continue_block(rec))
                nav.poke(SYS, bytes(512))
                nav.poke(sc + K["RRSN_FLAGS"], [fl])
                nav.call(K["RRV_INIT"])
                nvb = bytes(nav.mu.mem_read((T.STATE << 4) + K["RRST_NAV"], N.nav_block_layout()[1]))
                h, PP = G.continue_place(bytes(blk), sy)
                want = N.nav_resume(sy, h, PP)
                n += 1
                for f in ("here", "P", "P0", "Ps", "nitem", "item"):
                    at, sz = lay[f]
                    if nvb[at:at + sz] != bytes(want[at:at + sz]):
                        bad.append("seed %04X node %d place %r: NAV's %s %s, nav_resume %s"
                                   % (s, node, (here, P), f, nvb[at:at + sz].hex(),
                                      bytes(want[at:at + sz]).hex()))
                        break
                else:
                    nav.poke(sc + K["RRSN_FLAGS"], [fl & ~K["RRSNF_NEW"]])  # FLT's setup's
                    st = RS.new_system(nav=bytes(nvb))                     # station ahead
                    sim = bytearray(RS.pack(st))
                    nav.poke(0, bytes(sim[:RS.STATE_SIZE]))
                    nav.call(K["RRV_M_TICK"], 0)
                    after = RS.unpack_into(RS.Rec(RS.STATE), RS.STATE, bytes(
                        nav.mu.mem_read(T.STATE << 4, RS.STATE_SIZE)))
                    ref = RS.unpack_into(RS.Rec(RS.STATE), RS.STATE, bytes(sim[:RS.STATE_SIZE]))
                    N.first_local(ref, sy, h)
                    if (after.lkind, after.lmodel, after.lbump, after.lfc, after.lfs) != \
                            (ref.lkind, ref.lmodel, ref.lbump, ref.lfc, ref.lfs):
                        bad.append("seed %04X node %d place %r: the first tick's local object "
                                   "%r, first_local %r" % (s, node, (here, P),
                                                           (after.lkind, after.lmodel, after.lbump),
                                                           (ref.lkind, ref.lmodel, ref.lbump)))
    return bad, n


def main():
    nseeds = SEEDS
    if "--seeds" in sys.argv:
        nseeds = int(sys.argv[sys.argv.index("--seeds") + 1])
    import os88build
    t = os88build.tree(targets=("regulus.o88",))
    t0 = time.time()
    spimg = open(os.path.join(t.dir, "regulus.bin"), "rb").read()
    shimg = open(os.path.join(t.dir, "rrshl.bin"), "rb").read()
    nvimg = open(os.path.join(t.dir, "rrnav.bin"), "rb").read()
    flimg = open(os.path.join(t.dir, "rrflt.bin"), "rb").read()
    stimg = open(os.path.join(t.dir, "rrstn.bin"), "rb").read()
    gen = os.path.join(t.dir, "rrgen")
    SS = mapped("apps/regulus/regulus.asm", ["apps", "apps/regulus", "drivers/sound", gen], spimg)
    SH = mapped("apps/regulus/rrshl.asm", ["apps", "apps/regulus", gen], shimg, equs=True)
    SF = mapped("apps/regulus/rrflt.asm", ["apps", "apps/regulus", gen], flimg)
    ST = mapped("apps/regulus/rrstn.asm", ["apps", "apps/regulus", gen], stimg)
    seeds = [0x2A17, 0xC0DE, 0, 0xFFFF] + [(k * 2654435761 >> 9) & 0xFFFF
                                           for k in range(max(0, nseeds - 4))]
    blks = blocks(seeds)
    bad, flips, ngood = spine(spimg, SS)
    check(not bad, "the spine's slot fence (rr_sfence, rr_scheck, rr_ssum) equals "
          "rrship.load_file on %d records and refusals and %d single-bit flips, a refused "
          "file zeroed, a kept one CUR, a copied file kept" % (ngood, flips),
          "REGULUS-SPEC 19.7: " + "; ".join(bad[:4]))
    bad = spine_crates(spimg, SS)
    check(not bad, "MISSION CRATES in the hold (I_MSN0 + k, one a usable cell) are kept by "
          "rr_scheck and rrship.load_slot alike - the owner's save of 2026-12-13 "
          "(tests/regulus/owner-crate-s1.sav) loads - and a crate counted 0 or 2, items 231 "
          "and 239 and a crate outside the mask are refused by both",
          "REGULUS-SPEC 19.7.2: " + "; ".join(bad[:4]))
    keep = R.is_msn_item                # RED ARM: rrship's old rule (any item
    R.is_msn_item = lambda i: False     # past the table an armoury instance)
    try:
        rb = spine_crates(spimg, SS)
    finally:
        R.is_msn_item = keep
    check(any("not kept" in q and "rrship 2" in q for q in rb), "RED ARM: rrship's fence "
          "without the crate rule refuses the crate records and the owner's save",
          "if not, run_ok's crate rule is checked by nothing")
    i = spimg.index(bytes([0x80, 0xFC, 0x01, 0x75]), SS["rr_scheck"])   # cmp ah, 1; jne
    i = spimg.index(bytes([0x3C, R.I_MSN0, 0x72]), i)                   # cmp al, IMSN; jb
    red = bytearray(spimg)              # RED ARM: the guest's old rule - every
    red[i + 1] = R.I_ARMOURY            # item below the armoury refused
    rb = spine_crates(bytes(red), SS)
    check(any("not kept" in q and "guest %d" % K["RRSW_BAD"] in q for q in rb),
          "RED ARM: rr_scheck refusing every item below the armoury (the rule before "
          "2026-12-13) refuses the crate records and the owner's save",
          "if not, rr_scheck's crate rule is checked by nothing")
    bad = spine_svc(spimg, SS)
    check(not bad, "rr_sv_run SEL, NEW, SAVE, LOAD, CONT, END, ABANDON and DEL on selected "
          "slots as kern_mega's real-mode bracket runs them: the ONE record equals rrship's file, "
          "the write and the deletes kept, a LOAD and a SEL away from a kept write take the "
          "return door; WHERE YOU HAVE BEEN (run_vmap, RR_ABI 130) and the talks' lasting "
          "costs (run_talkx, RR_ABI 149) saved and CONTINUEd",
          "REGULUS-SPEC 19.7.4, 17.12.1.4: " + "; ".join(bad[:4]))
    keep = R.RUN_SAVED                  # RED ARM: rrship's saved part as it was
    R.RUN_SAVED = G.run_at("run_vmap")  # (586): the marks not in its record
    try:
        rb = spine_svc(spimg, SS)
    finally:
        R.RUN_SAVED = keep
    check(any("SAVE" in q or "CONT" in q for q in rb), "RED ARM: a saved part ending before "
          "run_vmap parts the spine's SAVE from rrship's record", "if not, the marks' save is "
          "checked by nothing")
    R.RUN_SAVED = G.run_at("run_talkx")  # RED ARM (RR_ABI 149): the talks' lasting
    try:                                # costs outside the saved part (730)
        rb = spine_svc(spimg, SS)
    finally:
        R.RUN_SAVED = keep
    check(any("SAVE" in q or "CONT" in q for q in rb), "RED ARM: a saved part ending before "
          "run_talkx parts the spine's SAVE from rrship's record",
          "if not, RRRN_TALKX's save (REGULUS-SPEC 20.16) is checked by nothing")
    ckkb = int(re.search(r"^    dw (?:\d+, ){6}(\d+)", open(os.path.join(
        gen, "rrlayout.inc")).read(), re.M).group(1))    # (a machine's home, 2.4)
    bad = spine_runram(spimg, SS, ckkb)
    check(not bad, "rr_sv_runram (THE RUN'S RAM): refused outside a run, while a "
          "recording plays and before its cockpit is composed, lent past RRCK_LHEAD in one (fresh, then kept), and the "
          "next composition reads the composer in the bracket (the door on kern_mega's "
          "real-mode one)", "REGULUS-SPEC 13.2.2: " + "; ".join(bad[:4]))
    enc = open(os.path.join(gen, "regulus.enc"), "rb").read()
    lst = int(re.search(r"^RR_RUNRAM_LEAST equ (\d+)", open(os.path.join(
        gen, "rrlayout.inc")).read(), re.M).group(1))
    gss = [0x2A17, 0xC0DE, 0x0001, 0xBEEF, 0x1234, 0x7777]
    bad, cn = spine_encrd(spimg, SS, gss, enc, lst)
    check(not bad, "rr_encrd as assembled (23.19.13): THE RUN'S RAM after the read equals "
          "rrenc.ram_load's sets and base on %d galaxies, the reads whole sectors in the room "
          "behind the sets, ascending, %s" % (len(gss), ", ".join(
              "%d sets in %d reads" % c for c in cn)), "REGULUS-SPEC 23.19.13: " + "; ".join(bad[:4]))
    import rrenc as E
    # RED ARM (23.20): the mission region's read with no head slack taken
    # off its place (`neg bx` a no-op: BX = ENC_MZPLACE + the slack, 23.20.9)
    # parts THE MISSION SEGMENT from ram_load's
    k = spimg.index(b"\xF7\xDB\x81\xC3" + struct.pack("<H", E.mz_place(enc)), SS["rr_encrd"])
    rb, _c = spine_encrd(spimg[:k] + b"\x90\x90" + spimg[k + 2:], SS, gss[:2], enc, lst)
    check(any("MISSION SEGMENT" in q for q in rb), "RED ARM: rr_encrd's mission region read "
          "without its head slack taken off parts THE MISSION SEGMENT from ram_load's",
          "if not, the mission region's read is checked by nothing")
    # RED ARM (23.20.9): the mission region unpacked with a set's head one
    # word short (a `movsw` of the four a `nop`) parts THE MISSION SEGMENT
    k = spimg.index(b"\xA5\xA5\xA5\xA5\xE8", SS["rr_encrd"])
    rb, _c = spine_encrd(spimg[:k] + b"\x90" + spimg[k + 1:], SS, gss[:1], enc, lst)
    check(any("MISSION SEGMENT" in q or "ran off" in q for q in rb), "RED ARM: rr_encrd "
          "unpacking the mission region with a set's head a word short parts THE MISSION "
          "SEGMENT from ram_load's", "if not, the mission region's unpack (23.20.9) is "
          "checked by nothing")
    keep = spimg                        # RED ARM: the move's source a byte off
    mv = SS["rr_encrd"]                 # (`add si, [rr_eslk]` dropped: the
    k = spimg.index(b"\x03\x36" + struct.pack("<H", SS["rr_eslk"]), mv)  # head slack
    rb, _c = spine_encrd(spimg[:k] + b"\x90" * 4 + spimg[k + 4:], SS, gss[:1], enc, lst)
    check(any("THE RUN'S RAM at" in q for q in rb), "RED ARM: rr_encrd moving each set from the span without its head slack "
          "parts THE RUN'S RAM from ram_load's", "if not, the coalesced read is checked by nothing")
    k = spimg.index(b"\x1E\x8E\x1E" + struct.pack("<H", SS["rr_mseg"]) + b"\xFC\xF3\xA4",
                    mv) + 5                     # RED ARM: each set moved
    rb, _c = spine_encrd(spimg[:k] + b"\x49" + spimg[k + 1:], SS, gss, enc, lst)  # a byte
    check(any("THE RUN'S RAM at" in q for q in rb), "RED ARM: rr_encrd moving each set one "
          "byte short (`cld` -> `dec cx`) parts THE RUN'S RAM from ram_load's - the pads "
          "masked (23.19.13), a set's own last byte is not", "if not, the pads' mask hides a "
          "set's byte")
    bad = spine_load(spimg, SS)
    check(not bad, "rr_rload as assembled: ONE directory pass (no folder, an empty one, "
          "names that are not a slot's, a folder, a short file), the selection (REGULUS.CFG's "
          "slot with a file, else the listing's first) and ONLY its file read - good, doctored, "
          "all zero, unreadable, copied; kern_big's LOAD, a slot's first write whole and later "
          "in place, DEL, and rr_rflush's kept deletes and write",
          "REGULUS-SPEC 19.7.4: " + "; ".join(bad[:4]))
    bad = spine_opts(spimg, SS)
    check(not bad, "rr_oload in a RELEASE package: a REGULUS.CFG with RRO_DEBUG set "
          "(a debug package's) loads with debug mode OFF and the other options kept, and "
          "rr_osave writes the byte 0", "REGULUS-SPEC 19.12: " + "; ".join(bad[:4]))
    k = SS["rr_oload.nodbg"]            # RED ARM: the release spine reading all
    red = bytearray(spimg)              # eight bytes (`mov cx, RRO_NOPT - 1` ->
    if red[k] == 0xB9:                  # RRO_NOPT) loads debug mode
        red[k + 1] += 1
    rb = spine_opts(bytes(red), SS)
    check(any("RRO_DEBUG 1" in q for q in rb), "RED ARM: rr_oload reading the debug byte "
          "loads debug mode in a release package", "if not, the release clear is "
          "checked by nothing")
    bad = window_guest(spimg, SS)
    check(not bad, "rr_rwrite -> od_write_at as assembled: each slot file's first write of "
          "the session whole under its own stamp, then ONE OSAPI_FILE_WRITE_AT of 1,024 bytes "
          "at 0, on 512- to 4,096-byte clusters; a stale stamp or a refusal writes it whole",
          "REGULUS-SPEC 19.7.4: " + "; ".join(bad[:4]))
    bad, n = shl(shimg, SH, blks)
    check(not bad, "SHL's sh_award and sh_rlines equal meta_award and result_lines on %d "
          "blocks (the award's saturation and the clock's cap among them)" % n,
          "REGULUS-SPEC 18.22: " + "; ".join(bad[:4]))
    bad, n = shl_ship(shimg, SH)
    check(not bad, "SHL's sh_ship (the SHIP RECORD a save writes) equals ship_record on %d "
          "random FLT blocks and classes" % n, "REGULUS-SPEC 18.22: " + "; ".join(bad[:4]))
    bad, n = shl_box(shimg, SH)
    check(not bad, "SHL's sh_tbox (the front screen's LICENCE CARD) equals rrtitle.licence_lines "
          "- every cell and its colour slot, the pilot and the class - on %d slots of every "
          "state, and its live run equals run_choices" % n,
          "REGULUS-SPEC 19.7: " + "; ".join(bad[:4]))
    bad, n = shl_pay(shimg, SH)
    check(not bad, "SHL's sh_award and sh_pay equal rrship.run_end's META on %d runs ended "
          "KILLED, WON and ABANDONED" % n, "REGULUS-SPEC 19.7: " + "; ".join(bad[:4]))
    bad, n = shl_rsmsg(shimg, SH)
    check(not bad, "SHL's sh_rsmsg: RUN SAVED, RUN SAVE FAILED Enn, and NO SYSTEM\\APPDATA "
          "for FERR_NOENT (the folder is built, never made: SPEC.md 19.9)",
          "REGULUS-SPEC 18.22: " + "; ".join(bad[:4]))
    bad, n = shl_alarm(shimg, SH)
    check(not bad and n >= 8, "SHL's ALARM NOTE (15.5.1): %d save answers noted - an RRSI_NALARM serial for "
          "SAVE FAILED, RUN SAVE FAILED and NO SYSTEM\\APPDATA, 0 for the rest, the next note "
          "plain" % n, "REGULUS-SPEC 15.5.1: " + "; ".join(bad[:4]))
    bad, n = shl_nperk(shimg, SH)
    check(not bad, "SHL's NEW RUN start (15.10.6): sh_nperk equals rrship.run_start_terms on %d "
          "starts - every class and pilot, the picks alone, in pairs and threes, the upgrade "
          "flags: credits, the KIT fitted first, HARDPOINT's slot, hull, flares, run_perks, the "
          "jump fuel, PORT FRIENDS' standing - and nr_nofit0 equals rrnewrun.nofit" % n,
          "REGULUS-SPEC 15.10.6: " + "; ".join(bad[:4]))
    bad, n = shl_cheat(shimg, SH)
    check(not bad, "SHL's HUB TEST CHEAT (15.10.1): XYZZY typed on the hub, any case, adds "
          "5000 CROWNS saturating at FFFFh, says +5000 CROWNS and writes the slot's META at once; "
          "a broken or restarted sequence gives nothing - %d sequences against rrnewrun.press" % n,
          "REGULUS-SPEC 15.10.1: " + "; ".join(bad[:4]))
    bad, _n = shl_seed(shimg, SH)
    check(not bad, "SHL's NEW RUN GALAXY SEED (18.17 step 1, 2026-12-13): outside debug mode "
          "the last seed plus an ODD word of the spine's stirred RRSV_RAND, as the pages open",
          "REGULUS-SPEC 18.17: " + "; ".join(bad[:4]))
    red = bytearray(shimg)                                  # (18.17) the step not made
    j = red.index(b"\x0C\x01\x01\x06" + struct.pack("<H", SH["sh_rseed"]), SH["sh_newrun"])
    red[j + 1] = 0                                          # odd: or al, 0
    rb, _ = shl_seed(bytes(red), SH)
    check(bool(rb), "RED ARM: sh_newrun's roll with its word not made odd (it could repeat the "
          "last galaxy) is refused", "NEW RUN's fresh galaxy is not tested - the row cannot fail")
    bad, n = shl_buy(shimg, SH)
    check(not bad, "SHL's CROWN EXCHANGE (15.10): nr_buy equals rrship.cat_buy on %d purchases - "
          "every catalogue entry, its price out of the assembled rrshp_cat, CROWNS at and around "
          "it, owned, locked and too dear; ONE META write exactly when it sells" % n,
          "REGULUS-SPEC 15.10: " + "; ".join(bad[:4]))
    bad = vid_alarm(t.dir)
    check(not bad, "VID draws an ALARM note RED (CGA's colour 2, mode 0Dh's red2) and REVERSE "
          "on Hercules - rrpanel.FAIL_COMBO", "REGULUS-SPEC 15.5.1: " + "; ".join(bad[:4]))
    bad, n = shl_sel(shimg, SH, flimg, SF)
    check(not bad, "SHL's sh_sel (SETUP's ship preset) reads FLT's fs_pship/fs_eship out of "
          "FLT's image through RRC_LFLT on %d rows and ships, DS and ES kept" % n,
          "REGULUS-SPEC 3.2: " + "; ".join(bad[:4]))
    SF_.update(SF)
    bad, n = shl_ptier(shimg, SH, flimg, stimg)
    check(not bad, "(18.26.5.1) QUICK SKIRMISH's PLAYER TIER: SETUP's Enter leaves the RUN "
          "block rrship.skirm_run's (the record, JINK at 3) and FLT's fl_shipin flies "
          "rrsim.new_system(ptier)'s ship on %d classes x tiers" % n,
          "REGULUS-SPEC 18.26.5.1: " + "; ".join(bad[:4]))
    red = bytearray(shimg)                                  # RED ARM: the row
    at = shimg.find(b"\x8A\x16" + struct.pack("<H", SH["sh_ptier"]), SH["sh_setup.fly"])
    assert SH["sh_setup.fly"] < at < SH["sh_setup.stk"], at  # ignored - the
    red[at:at + 4] = b"\x30\xD2\x90\x90"                  # tier read as 0
    rb, _ = shl_ptier(bytes(red), SH, flimg, stimg)
    nguns = sum(len(R.skirm_gunsel(k)) for k in range(R.CLASS_N))
    check(len(rb) == R.CLASS_N * R.SKIRM_TIER_MAX + 2 * nguns, "RED ARM: SETUP's Enter ignoring the "
          "PLAYER TIER row (sh_ptier read as 0) differs on every class at tiers 1-3 (%d)"
          % len(rb), "the row is not tested - it cannot fail")
    red = bytearray(flimg)                                  # RED ARM: fl_shipin
    assert red[SF["fl_shipin"] + 4] == 0xA8                 # without its SKIRM
    red[SF["fl_shipin"] + 5] = 0                            # door (test al, 0)
    rb, _ = shl_ptier(shimg, SH, bytes(red), stimg)
    check(len(rb) == R.CLASS_N * R.SKIRM_TIER_MAX + 3 * nguns, "RED ARM: fl_shipin without its "
          "RRSNF_SKIRM door flies the stock ship at tiers 1-3 (%d differ)" % len(rb),
          "FLT's door is not tested - the row cannot fail")
    red = bytearray(shimg)          # RED ARM (18.26.5.1's GUN): the mount's
    at = shimg.find(b"\x8A\x0E" + struct.pack("<H", SH["sh_pgun"]), SH["sh_setup.fly"])
    assert SH["sh_setup.fly"] < at < SH["sh_setup.stk"], at  # gun read as 0
    red[at:at + 4] = b"\x30\xC9\x90\x90"
    rb, _ = shl_ptier(bytes(red), SH, flimg, stimg)
    check(len(rb) == 3 * nguns, "RED ARM: SETUP's Enter ignoring the YOU row's GUN (sh_pgun "
          "read as 0 at the mount) differs on every GUN case (%d of %d)" % (len(rb), 3 * nguns),
          "the GUN is not tested - it cannot fail")
    bad, n = flt_ship(flimg, SF, stimg)
    check(not bad, "FLT's fl_shipin (CONTINUE's ship: the DERIVED SHIP - STN's rd_derive, "
          "far-called through RRC_LSTN with STN never loaded, writing nothing of STN's and "
          "reading none of its bss - then the record) equals ship_derive + ship_apply on %d "
          "cases: every class, fits, upgrades, parts and holds good and hostile, the scenario "
          "a CONTINUE's or not" % n, "REGULUS-SPEC 18.22, 12.7.13.1: " + "; ".join(bad[:4]))
    bad = flt_crate(flimg, SF, stimg)
    check(not bad, "MISSION CRATES WEIGH (2026-12-13): STN's rd_derive weighs the seven crates "
          "I_MSN0.. at CRATE's mass on every class - a heavier block than the same hold without "
          "them, equal to ship_derive (rrship.run_cargo) both ways",
          "REGULUS-SPEC 19.3: " + "; ".join(bad[:4]))
    bad, ins = nav_cont(nvimg, seeds)
    check(not bad, "NAV's CONTINUE (rg_cont) equals rrgal.continue_run on %d seeds x 4 nodes "
          "(node 31 held to home), and a second call keeps the cache" % len(seeds),
          "REGULUS-SPEC 18.22: " + "; ".join(bad[:4]))
    if ins:
        print("  CONTINUE: %d instructions mean, %d worst (the galaxy and the node's system)"
              % (sum(ins) // len(ins), max(ins)))
    bad, n = nav_place(nvimg, seeds[:4])
    check(not bad, "NAV's CONTINUE resumes WHERE IT WAS SAVED (nv_reinit, rrnav.nav_resume) "
          "on %d places - a station, a local POI, a gate, a body, open space, a hostile "
          "HERE - and the first tick's local object is rrnav.first_local's" % n,
          "REGULUS-SPEC 18.22.1: " + "; ".join(bad[:3]))
    # RED ARMS
    i = spimg.index(b"\x26\x38\x06" + struct.pack("<H", K["RR_ARTB_OFF"]),
                    SS["rr_sv_runram"])                     # cmp [es:art key], al
    red = bytearray(spimg)
    red[i + 5:i + 7] = b"\x90\x90"                        # ...and its jne gone
    rb = spine_runram(bytes(red), SS, ckkb)
    check(bool(rb), "RED ARM: rr_sv_runram not checking the run's cockpit lends a home "
          "the composer is still wanted from", "the lend's guard is not tested - the row "
          "cannot fail")
    i = spimg.index(b"\xD1\xC2", SS["rr_ssum"])             # rol dx, 1
    red = bytearray(spimg)
    red[i + 1] = 0xCA                                       # ror dx, 1
    rb, _, _ = spine(bytes(red), SS)
    check(bool(rb), "RED ARM: rr_ssum with ROR for ROL refuses the reference's records",
          "the fence did not notice its sum change - the row cannot fail")
    i = spimg.index(bytes([0x80, 0xF9, R.CLASS_N]), SS["rr_scheck"])  # cmp cl, CLASSES
    red = bytearray(spimg)
    red[i + 2] += 1
    rb, _, _ = spine(bytes(red), SS)
    check(bool(rb), "RED ARM: rr_scheck's class limit one more passes a class past the table",
          "the fence's class limit is not tested - the row cannot fail")
    i = spimg.index(b"\x8A\x26" + struct.pack("<H", SS["rr_sslot"]), SS["rr_sv_run"])
    red = bytearray(spimg)                                  # mov ah, [rr_sslot]...
    red[i + 2:i + 4] = struct.pack("<H", SS["rr_sdir"])     # ...another byte
    rb = spine_svc(bytes(red), SS)
    check(bool(rb), "RED ARM: rr_sv_run writing another slot's number into the record differs",
          "the record's slot is not tested - the row cannot fail")
    i = spimg.index(b"\x81\x3E" + struct.pack("<H", SS["od_find"] + 18) + b"\x00\x04",
                    SS["rr_rload"])                         # cmp [size], 1024
    red = bytearray(spimg)
    red[i + 5] = 0x02                                      # ...512
    try:
        rb = spine_load(bytes(red), SS)
    except (UcError, SystemExit) as e:
        rb = ["the emulated load faulted: %s" % e]
    check(bool(rb), "RED ARM: rr_rload listing a file of 512 bytes as a slot's differs",
          "the listing's size fence is not tested - the row cannot fail")
    i = spimg.index(b"\x81\xE7\xFF\x00", SS["rr_rwrite"])  # and di, 0FFh: the slot's stamp
    red = bytearray(spimg)
    red[i + 2] = 0x00                                      # one stamp for all nine
    rb = window_guest(bytes(red), SS)
    check(bool(rb), "RED ARM: rr_rwrite with one stamp for every slot file writes in place "
          "a file it never wrote", "the per-file stamp is not tested - the row cannot fail")
    j = shimg.index(b"\xB0" + bytes([K["RRMT_SYS"]]), SH["sh_award"])  # mov al, RRMT_SYS
    red = bytearray(shimg)
    red[j + 1] += 1
    rb, _ = shl(bytes(red), SH, blks[:1])
    check(bool(rb), "RED ARM: sh_award with RRMT_SYS + 1 differs from meta_award",
          "the award did not notice its rule change - the row cannot fail")
    j = shimg.index(b"\x26\x80\x3D" + bytes([R.I_EFFECTS]), SH["sh_efx"])
    red = bytearray(shimg)                                 # (19.7.1) cmp [es:di], EFFECTS
    red[j + 3] = R.I_CRATE                                 # ...looking for a CRATE
    rb, _ = shl(bytes(red), SH, blks[:2])
    check(bool(rb), "RED ARM: sh_efx looking for a CRATE, not the EFFECTS, differs from "
          "meta_award and result_lines", "the EFFECTS bonus is not tested - the row cannot fail")
    red = bytearray(shimg)
    red[SH["sh_efx"]:SH["sh_efx"] + 2] = b"\xF8\xC3"        # clc, ret: the EFFECTS lost
    rb, _ = shl(bytes(red), SH, blks[:2])
    check(bool(rb), "RED ARM: sh_efx never owing the bonus (the EFFECTS lost) differs",
          "the EFFECTS bonus is not tested - the row cannot fail")
    j = shimg.index(b"\xB0\x01", SH["sh_ship"])                # mov al, 1 (SET)
    red = bytearray(shimg)
    red[j + 1] = 2
    rb, _ = shl_ship(bytes(red), SH, 4)
    check(bool(rb), "RED ARM: sh_ship writing SET 2 differs from ship_record",
          "the ship record did not notice - the row cannot fail")
    j = shimg.index(b"\x83\xF8\x04", SH["sh_rsmsg"]) + 1  # cmp ax, FERR_NOENT
    red = bytearray(shimg)
    red[j + 1] = 7
    rb, _ = shl_rsmsg(bytes(red), SH)
    check(bool(rb), "RED ARM: sh_rsmsg testing FERR 7 for FERR_NOENT differs",
          "the no-APPDATA note did not notice - the row cannot fail")
    j = shimg.index(b"\x0A\x06" + struct.pack("<H", SH["sh_nfail"]), SH["sh_note"])
    red = bytearray(shimg)
    red[j:j + 4] = b"\x90" * 4                             # (or al, [sh_nfail] gone)
    rb, _ = shl_alarm(bytes(red), SH)
    check(bool(rb), "RED ARM: sh_note not taking the ALARM - a SAVE FAILED note plain",
          "the alarm note is not tested - the row cannot fail")
    j = shimg.index(b"\x80\xCA\x02", SH["sh_nslot"])       # or dl, 2
    red = bytearray(shimg)
    red[j:j + 3] = b"\x90" * 3
    rb, _ = shl_nperk(bytes(red), SH)
    check(bool(rb), "RED ARM: sh_nslot without HARDPOINT's second slot differs from run_start_terms",
          "the HARDPOINT start is not tested - the row cannot fail")
    red = bytearray(shimg)                                 # (25.2.2) ODA's KIT gone
    red[SH["rrshp_pkit"] + 2] = 0
    rb, _ = shl_nperk(bytes(red), SH)
    check(bool(rb) and R.pilot_kit(2)[0] == R.U_GLEANER, "RED ARM: ODA's KIT (rrshp_pkit, card 2: "
          "the GLEANER) taken away differs from run_start_terms", "ODA's GLEANER is not tested")
    for lab, why in (("sh_nperk", "no start at all"), ("sh_nfit", "no utility fitted")):
        red = bytearray(shimg)
        red[SH[lab]] = 0xC3
        rb, _ = shl_nperk(bytes(red), SH)
        check(bool(rb), "RED ARM: %s made a `ret` (%s) differs from run_start_terms" % (lab, why),
              "NEW RUN's start is not tested - the row cannot fail")
    kh = SH["nr_khub"]
    for pat, rep, why in ((b"\x31\xDB", b"\x90\x90", "a wrong key not starting the match again"),
                          (b"\x09\x06", b"\x90\x90\x90\x90", "the CROWNS not saturating"),
                          (b"\xEB", b"\xF8\xC3", "the META not written")):
        j = shimg.index(pat, shimg.index(b"\x09\x06", kh) + 4 if pat == b"\xEB" else kh)
        red = bytearray(shimg)
        red[j:j + len(rep)] = rep
        rb, _ = shl_cheat(bytes(red), SH)
        check(bool(rb), "RED ARM: nr_khub's cheat with %s differs from rrnewrun.press" % why,
              "the hub's test cheat is not tested - the row cannot fail")
    j = SH["rrshp_cat"] + R._CAT_AT["JUMP TANK III"] * SH["RRCE_SIZE"] + SH["RRCE_PRICE"]
    red = bytearray(shimg)                                  # (15.10) a price in the
    red[j:j + 2] = struct.pack("<H", R.CATALOGUE[R._CAT_AT["JUMP TANK III"]]["price"] + 1)
    rb, _ = shl_buy(bytes(red), SH, 8)                      # guest's table one dearer
    check(bool(rb), "RED ARM: the guest's catalogue with JUMP TANK III one CROWN dearer differs "
          "from cat_buy", "the store's prices are not tested - the row cannot fail")
    red = bytearray(shimg)
    red[SH["nr_buy"]] = 0xC3                                # ret: nothing sold
    rb, _ = shl_buy(bytes(red), SH, 4)
    check(bool(rb), "RED ARM: nr_buy made a `ret` (nothing sold) differs from cat_buy",
          "the purchase is not tested - the row cannot fail")
    red = bytearray(flimg)
    red[SF["fl_shipin"]] = 0xC3                             # ret
    rb, _ = flt_ship(bytes(red), SF, stimg)
    check(bool(rb), "RED ARM: fl_shipin made a `ret` differs from ship_apply",
          "CONTINUE's ship did not notice - the row cannot fail")
    for lab, why in (("rd_wup", "a mount's upgrades"), ("rd_ld", "the load"),
                     ("rd_dnib", "the DRIVE's grades, 12.7.5.2")):
        red = bytearray(stimg)                              # THE DERIVED SHIP's
        red[ST[lab]] = 0xC3                                 # rules (RR_ABI 72),
        rb, _ = flt_ship(flimg, SF, bytes(red))             # STN's since 147
        check(bool(rb), "RED ARM: STN's %s made a `ret` (%s ignored) differs from ship_derive"
              % (lab, why), "the derivation did not notice - the row cannot fail")
    # (REGULUS-SPEC 12.7.5.5, RR_SIMVER 84, the owner's decisions on the arms
    # audit) RANGE on a BOLT lengthens its life, and a DRIVE part keeps the
    # QUICKER spool: each rule taken out of STN's rd_derive must differ
    eqs = dict(re.findall(r"^(FSW_life|FSS_drive) equ (\d+)", open(os.path.join(ROOT, "build", "rrgen",
                                                                          "rrsimeq.inc")).read(), re.M))
    j = stimg.index(bytes([0xBB, int(eqs["FSW_life"]), 0x00]), ST["rd_wup"])     # mov bx, FSW_life
    red = bytearray(stimg)
    red[j:j + 3] = b"\xC3\x90\x90"                       # ret: life left
    rb, _ = flt_ship(flimg, SF, bytes(red))
    check(bool(rb), "RED ARM: STN's rd_wup without RANGE's bolt life (12.7.5.5) differs from "
          "ship_derive", "RANGE on a bolt is not tested - the row cannot fail")
    j = stimg.index(bytes([0x26, 0x3A, 0x45, int(eqs["FSS_drive"])]), ST["rd_derive"])  # cmp al, [es:di + FSS_drive]
    red = bytearray(stimg)
    red[j:j + 4] = b"\xF9\x90\x90\x90"                  # stc: the part's always
    rb, _ = flt_ship(flimg, SF, bytes(red))
    check(bool(rb), "RED ARM: STN's rd_derive taking a DRIVE part's spool over a quicker class's "
          "(12.7.5.5) differs from ship_derive", "the QUICKER rule is not tested - the row cannot fail")
    red = bytearray(shimg)                                  # (12.7.5.5) the ALT's
    at = shimg.find(bytes([0x0C, R.SKIRM_AUPS[0] << 4]), SH["sh_setup.fly"])   # pair the
    assert SH["sh_setup.fly"] < at < SH["sh_setup.stk"], at   # GUN's RATE again
    red[at + 1] = R.SKIRM_WUPS[0] << 4
    rb, _ = shl_ptier(bytes(red), SH, flimg, stimg)
    check(len(rb) > 0, "RED ARM: SETUP's Enter giving the ALT's missile RATE (refused, 12.7.5.5) "
          "in place of POWER differs (%d)" % len(rb), "the ALT's pair is not tested - it cannot fail")
    j = stimg.index(bytes([0xB0, R.I_CRATE, 0xEB]), ST["rd_derive"])  # mov al, RD_ICRATE
    red = bytearray(stimg)                                  # (2026-12-13) a
    red[j + 1] = 0                                          # crate read as
    check(bool(flt_crate(flimg, SF, bytes(red))),           # item 0: mass 0
          "RED ARM: STN's rd_derive weighing a MISSION CRATE 0 differs from run_cargo",
          "the crates' weight is not tested - the row cannot fail")
    stx = struct.unpack_from("<H", stimg, 16 + 2 * K["RRV_STN_XJT"])[0]
    red = bytearray(stimg)                                  # F1's image-only
    at = ST["st_info"]                                      # proof: the row
    red[at:at + 6] = (b"\xA3" + struct.pack("<H", len(stimg))   # writing STN's
                      + b"\xE9" + struct.pack("<H", (ST["rd_derive"] - at - 6) & 0xFFFF))
    assert red[stx + 5] == 0xE8                             # first bss byte,
    red[stx + 6:stx + 8] = struct.pack("<H", (at - stx - 8) & 0xFFFF)  # then derive
    rb, _ = flt_ship(flimg, SF, bytes(red))
    check(any("not image-only" in x for x in rb), "RED ARM: the derivation writing a byte of "
          "STN's bss is refused (the call is image-only: STN is not loaded at a CONTINUE)",
          "the image-only check did not notice - the row cannot fail")
    try:
        rb, _ = flt_ship(flimg, SF, stimg, (stx, STN_SEG, MOD))
    except (UcError, SystemExit) as e:
        rb = ["the emulated derivation faulted: %s" % e]
    check(bool(rb), "RED ARM: RRC_LSTN naming FLT's segment for STN's data differs (the row "
          "sets DS from the caller's link)", "the link's data word is not tested - the row "
          "cannot fail")
    rb, _ = shl_sel(shimg, SH, flimg, SF, lseg=FLT_SEG + 3)  # (RED ARM:
    check(bool(rb), "RED ARM: SHL's RRC_LFLT 48 bytes off FLT's image reads "  # the link
          "no preset of FLT's", "sh_sel's read is not tested - the row cannot fail")
    print("  %.1f s" % (time.time() - t0))
    done("t_regulus_save")


if __name__ == "__main__":
    main()
