#!/usr/bin/env python3
"""t_regulus_save - Regulus Run's RUN SAVE as ASSEMBLED equals the reference,
`tools/rrgal.py`'s save half, byte for byte, on an 8086 emulated by unicorn
(REGULUS-SPEC 18.22 in docs/, the row `regulus-save-exact`).

Host only, no MartyPC. Three modules of a private tree, each assembled again
here with a `[map]` (the image must equal the tree's, byte for byte) so its
routines can be entered NEAR:

  * THE SPINE (regulus.bin): `rr_rfence` and `rr_rsum` on the file's bytes
    against `rrgal.load_save` and `run_sum` - a good record of each state,
    then EVERY single-byte flip of it (all 172 x 8 bits: the fence must refuse
    each one load_save refuses, and pass each one it passes), and the
    refusals by field (magic, version, size, state, sum, the block's head,
    node, from, ALIVE against the state); `rr_sv_run` with RRRQ_SAVE, END
    and CONT, run as a REAL-MODE BRACKET on kern_mega runs it (rr_dpm and
    RRDF_BRACKET: the write deferred, so no file call) - the record against
    `save_bytes`/`run_end`, CONT's block against `continue_block`;
  * SHL (rrshl.bin): `sh_award` against `meta_award` (visited, lanes, kills,
    REGULUS, and the saturation), `sh_rlines` - RESULT's two summary lines -
    against `result_lines`, the clock's cap included; `sh_ship` - the SHIP
    RECORD every save writes - against `ship_record` on random FLT blocks;
  * FLT (rrflt.bin): `fl_shipin` - a CONTINUE's ship applied in fl_setup -
    against `ship_apply` on every class's fresh block and records good and
    hostile (another class, not SET, hull 0, values over the class's), with
    and without the CONTINUE's scenario flags;
  * NAV (rrnav.bin): SELFTEST with DH 3, CONTINUE (`rg_cont`) on the block
    CONT leaves, against `rrgal.continue_run` - the block [0, run_lane) and
    the node's RRST_SYS - over galaxy seeds and nodes, a node past the
    galaxy's count (held to home), and a SECOND call with the cache made,
    which must not regenerate the galaxy (instructions a fraction);
  * RED ARMS: `rr_rsum` with ROL made ROR must refuse a good record,
    `sh_award` with RRMT_SYS 11 must differ from meta_award, `sh_ship`
    writing SET 2 must differ from ship_record, and `fl_shipin` made a `ret`
    must differ from ship_apply - the row can fail.

    python3 tests/unit/t_regulus_save.py [--seeds N]
"""
import os
import random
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
import rrsim as RS                                          # noqa: E402
import t_regulus_genmod as T                                # noqa: E402
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16             # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BP,  # noqa: E402
                               UC_X86_REG_BX, UC_X86_REG_CS, UC_X86_REG_CX,
                               UC_X86_REG_DI, UC_X86_REG_DS, UC_X86_REG_DX,
                               UC_X86_REG_ES, UC_X86_REG_FLAGS, UC_X86_REG_IP,
                               UC_X86_REG_SI, UC_X86_REG_SP, UC_X86_REG_SS)

K = T.K
MOD, STATE, STK, CALLER = 0x1000, 0x3000, 0x7000, 0x8000
RUN, SYS = K["RRST_RUN"], K["RRST_SYS"]
RRR = K["RR_RUN_OFF"] + K["RRRS_REC"]
KEPT = G.run_at(G.RUN_KEPT)
SAVED = G.run_at(G.RUN_SAVED)
RET = 0xFFF0
SEEDS = 12


def mapped(src, inc, want):
    """Assemble `src` again with a [map]: -> {label: offset}; the image must
    be `want`'s bytes (the tree's), or the offsets describe another module."""
    with tempfile.TemporaryDirectory() as d:
        w = os.path.join(d, "w.asm")
        mp = os.path.join(d, "w.map")
        out = os.path.join(d, "w.bin")
        with open(w, "w") as f:
            f.write("[map symbols %s]\n%%include \"%s\"\n" % (mp, os.path.abspath(src)))
        cmd = ["nasm", "-f", "bin", "-w+error"] + ["-I" + i + "/" for i in inc] + ["-o", out, w]
        subprocess.run(cmd, check=True, cwd=ROOT)
        got = open(out, "rb").read()
        off, _sect, _equ = os88sym._parse_map(mp)
    if got != want:
        raise SystemExit("t_regulus_save: %s assembled here differs from the tree's" % src)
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
        mu.emu_start((MOD << 4) + at, (MOD << 4) + RET, count=5000000)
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
def spine_fence(sp, S, data):
    """-> (CF=0, the guest's rr_rsum) for `data` as the record's bytes"""
    sp.wr(MOD, RRR, data)
    _, cf_sum = sp.call(S["rr_rsum"])
    s = sp.mu.reg_read(UC_X86_REG_AX)
    _, cf = sp.call(S["rr_rfence"])
    return not cf, s


def spine(img, S, blks):
    sp = Near(img)
    bad = []
    meta = dict(G.meta_zero(), merit=1234, runs=7, deaths=5, wins=1, best_sys=9,
                best_jumps=12, last=40)
    good = []
    for g, b in blks:
        for won in (None, False, True):
            blk, m = (b, meta) if won is None else G.run_end(b, meta, won)
            good.append(G.save_bytes(blk, m))
    for f in good:
        ok, s = spine_fence(sp, S, f)
        if not ok or s != G.run_sum(f):
            bad.append("a good record (state %d) refused, or rr_rsum %04X rrgal %04X"
                       % (f[5], s, G.run_sum(f)))
    # every single-bit flip of the first two records
    flips = 0
    for f in good[:3]:
        for k in range(len(f)):
            for bit in range(8):
                m = bytearray(f)
                m[k] ^= 1 << bit
                want = G.load_save(bytes(m))[0] == G.RW_OK
                got, _ = spine_fence(sp, S, m)
                flips += 1
                if got != want:
                    bad.append("byte %d bit %d: guest %s rrgal %s" % (k, bit, got, want))
    # refusals by field, each with the sum made good again (so the FIELD is
    # what refuses, not the sum)
    f = good[0]
    fields = (("magic", 0, b"RRUM"), ("version 1", 4, b"\x01"), ("state 0", 5, b"\x00"),
              ("state 4", 5, b"\x04"), ("size", 6, b"\xAC\x01"),
              ("block magic", 32, b"RM"), ("GALVER", 34, b"\x02"), ("GENVER", 35, b"\x09"),
              ("GENVER 1 (a save from before 18.7's props)", 35, b"\x01"),
              ("node 32", 32 + G.run_at("run_node"), b"\x20"),
              ("from 40", 32 + G.run_at("run_from"), b"\x28"),
              ("LIVE not ALIVE", 32 + G.run_at("run_flags"), b"\x00"),
              ("KILLED and ALIVE", 5, b"\x02"))
    for name, at, v in fields:
        m = bytearray(f)
        m[at:at + len(v)] = v
        struct.pack_into("<H", m, G.RS_SUM, G.run_sum(m))
        got, _ = spine_fence(sp, S, m)
        if got or G.load_save(bytes(m))[0] != G.RW_BAD:
            bad.append("%s: not refused (guest %s, rrgal %s)" % (name, got,
                                                                  G.load_save(bytes(m))[0]))
    return bad, flips, len(good)


def spine_svc(img, S, blks):
    """rr_sv_run SAVE / END / CONT, deferred as in a real-mode bracket"""
    sp = Near(img)
    sp.wr(MOD, S["rr_segd"] + 2 * (K["RR_NSLOT"] + K["RRSEG_STATE"]), struct.pack("<H", STATE))
    sp.wr(MOD, S["rr_dpm"], b"\x01")
    sp.wr(MOD, S["rr_dbg"] + K["RRDB_FLAGS"], bytes([K["RRDF_BRACKET"]]))
    bad = []
    meta = dict(G.meta_zero(), merit=50, runs=2, deaths=2, best_sys=3, best_jumps=4, last=25)
    for g, b in blks:
        sp.wr(STATE, RUN, b)
        sp.wr(MOD, RRR + G.RS_META, struct.pack("<8H", *[meta[k] for k in G.META_FIELDS]))
        sp.wr(MOD, S["rr_rdue"], b"\x00")
        ax, cf = sp.call(S["rr_sv_run"], ax=K["RRRQ_SAVE"])
        rec = sp.rd(MOD, RRR, G.RS_SIZE)
        want = G.save_bytes(b, meta)
        if cf or ax != 0xFFFF or rec != want or sp.rd(MOD, S["rr_rdue"], 1) != b"\x01":
            k = next((i for i in range(G.RS_SIZE) if rec[i] != want[i]), -1)
            bad.append("SAVE seed %04X: CF %d AX %04X byte %d" % (
                struct.unpack_from("<H", b, 4)[0], cf, ax, k))
            continue
        # END: the caller's ES:DI -> META as SHL works it out (run_end's)
        blk2, m2 = G.run_end(b, meta, len(g["nodes"]) & 1)
        sp.wr(STATE, RUN, blk2)
        sp.wr(CALLER, 0x100, struct.pack("<8H", *[m2[k] for k in G.META_FIELDS]))
        bp = 0xE000
        sp.wr(STK, bp - 6, struct.pack("<H", 0x100))           # the caller's DI
        sp.wr(STK, bp - 4, struct.pack("<H", CALLER))          # ...and ES
        ax, cf = sp.call(S["rr_sv_run"], ax=K["RRRQ_END"], bp=bp)
        rec = sp.rd(MOD, RRR, G.RS_SIZE)
        want = G.save_bytes(blk2, m2)
        if cf or rec != want:
            bad.append("END: the record is not save_bytes(run_end(...))")
        # CONT refuses an ended run; a LIVE one goes into STATE, run_gal 0
        ax, cf = sp.call(S["rr_sv_run"], ax=K["RRRQ_CONT"])
        if not cf:
            bad.append("CONT on an ended run was not refused")
        live = G.save_bytes(b, meta)
        sp.wr(MOD, RRR, live)
        sp.wr(MOD, S["rr_rrec"], bytes([G.RW_OK]))
        sp.wr(STATE, RUN, bytes(SAVED))
        ax, cf = sp.call(S["rr_sv_run"], ax=K["RRRQ_CONT"])
        why, r = G.load_save(live)
        if cf or ax != struct.unpack_from("<H", b, 4)[0] or \
                sp.rd(STATE, RUN, SAVED) != G.continue_block(r):
            bad.append("CONT: the block is not continue_block's")
        sp.wr(MOD, S["rr_rrec"], bytes([G.RW_BAD]))
        ax, cf = sp.call(S["rr_sv_run"], ax=K["RRRQ_CONT"])
        if not cf:
            bad.append("CONT with no record (why BAD) was not refused")
    return bad


# --- SHL ---------------------------------------------------------------------
def shl(img, S, blks):
    sh = Near(img)
    ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]   # (RRC_STATE: SHL
    sh.wr(MOD, ctx + K["RRC_STATE"], struct.pack("<H", STATE))  # finds STATE)
    bad = []
    cases = []
    for g, b in blks:
        cases.append(b)
        cases.append(G.run_end(b, G.meta_zero(), True)[0])
    big = bytearray(cases[0])                              # saturation
    struct.pack_into("<HHI", big, G.run_at("run_kills"), 0xFFFF, 0xFFFF, 0xFFFFFFFF)
    cases.append(bytes(big))
    clk = bytearray(cases[0])                              # the clock's cap
    struct.pack_into("<I", clk, G.run_at("run_clock"), 0xFFFFFFFF)
    cases.append(bytes(clk))
    for b in cases:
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
    return bad, len(cases)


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
        sh.wr(STATE, RUN, bytes(SAVED))
        sh.call(S["sh_ship"])
        got = sh.rd(STATE, RUN + G.run_at("run_ship"), 16)
        if got != G.ship_record(sim, cls):
            bad.append("sh_ship %s, ship_record %s" % (got.hex(), G.ship_record(sim, cls).hex()))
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


# --- FLT ---------------------------------------------------------------------
def flt_ship(img, S):
    """fl_shipin on each class's fresh SYSTEM block, a record good or hostile,
    the scenario a CONTINUE's or not -> against ship_apply"""
    fl = Near(img)
    r = random.Random(7)
    full = K["RRSNF_SET"] | K["RRSNF_SYS"] | K["RRSNF_RUN"] | K["RRSNF_CONT"]
    bad, n = [], 0
    for cls in range(len(RS.SHIP_NAMES)):
        fresh = RS.pack(RS.new_system(RS.SHIP_NAMES[cls]))
        for k in range(40):
            rec = bytearray(16)
            rec[0] = 1 if k % 7 else r.choice([0, 2])
            rec[1] = cls if k % 5 else r.randrange(4)
            struct.pack_into("<HHH", rec, 2, *[r.choice([0, 1, r.randrange(600), 65535])
                                               for _ in range(3)])
            rec[8], rec[9], rec[10] = r.randrange(6), r.randrange(6), r.randrange(8)
            for flags in (full, full & ~K["RRSNF_CONT"], full & ~K["RRSNF_SYS"]):
                blk = bytearray(SAVED)
                blk[G.run_at("run_ship"):G.run_at("run_ship") + 16] = rec
                fl.wr(STATE, 0, fresh)
                fl.wr(STATE, RUN, blk)
                fl.wr(STATE, K["RRST_SCEN"] + K["RRSN_FLAGS"], bytes([flags]))
                fl.wr(MOD, S["fl_sp"], bytes([cls, 0]))
                fl.call(S["fl_shipin"])
                got = fl.rd(STATE, 0, len(fresh))
                want = G.ship_apply(fresh, blk, cls) if flags == full else fresh
                n += 1
                if got != want:
                    j = next(i for i in range(len(fresh)) if got[i] != want[i])
                    bad.append("class %d record %s flags %02X: byte %d" % (cls, rec.hex(), flags, j))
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
            rec = G.load_save(G.save_bytes(bytes(blk), G.meta_zero(), name=b"X"))[1]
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
    gen = os.path.join(t.dir, "rrgen")
    SS = mapped("apps/regulus/regulus.asm", ["apps", "apps/regulus", "drivers/sound", gen], spimg)
    SH = mapped("apps/regulus/rrshl.asm", ["apps", "apps/regulus", gen], shimg)
    SF = mapped("apps/regulus/rrflt.asm", ["apps", "apps/regulus", gen], flimg)
    seeds = [0x2A17, 0xC0DE, 0, 0xFFFF] + [(k * 2654435761 >> 9) & 0xFFFF
                                           for k in range(max(0, nseeds - 4))]
    blks = blocks(seeds)
    bad, flips, ngood = spine(spimg, SS, blks)
    check(not bad, "the spine's fence (rr_rfence, rr_rsum) equals rrgal.load_save on %d good "
          "records, %d single-bit flips and 12 field refusals" % (ngood, flips),
          "REGULUS-SPEC 18.22: " + "; ".join(bad[:4]))
    bad = spine_svc(spimg, SS, blks)
    check(not bad, "rr_sv_run SAVE, END and CONT (deferred, a real-mode bracket's) equal "
          "save_bytes, save_bytes(run_end) and continue_block on %d runs" % len(blks),
          "REGULUS-SPEC 18.22: " + "; ".join(bad[:4]))
    bad, n = shl(shimg, SH, blks)
    check(not bad, "SHL's sh_award and sh_rlines equal meta_award and result_lines on %d "
          "blocks (the award's saturation and the clock's cap among them)" % n,
          "REGULUS-SPEC 18.22: " + "; ".join(bad[:4]))
    bad, n = shl_ship(shimg, SH)
    check(not bad, "SHL's sh_ship (the SHIP RECORD a save writes) equals ship_record on %d "
          "random FLT blocks and classes" % n, "REGULUS-SPEC 18.22: " + "; ".join(bad[:4]))
    bad, n = shl_rsmsg(shimg, SH)
    check(not bad, "SHL's sh_rsmsg: RUN SAVED, RUN SAVE FAILED Enn, and NO SYSTEM\\APPDATA "
          "for FERR_NOENT (the folder is built, never made: SPEC.md 19.9)",
          "REGULUS-SPEC 18.22: " + "; ".join(bad[:4]))
    bad, n = flt_ship(flimg, SF)
    check(not bad, "FLT's fl_shipin (CONTINUE's ship) equals ship_apply on %d cases: every "
          "class, records good and hostile, the scenario a CONTINUE's or not" % n,
          "REGULUS-SPEC 18.22: " + "; ".join(bad[:4]))
    bad, ins = nav_cont(nvimg, seeds)
    check(not bad, "NAV's CONTINUE (rg_cont) equals rrgal.continue_run on %d seeds x 4 nodes "
          "(node 31 held to home), and a second call keeps the cache" % len(seeds),
          "REGULUS-SPEC 18.22: " + "; ".join(bad[:4]))
    if ins:
        print("  CONTINUE: %d instructions mean, %d worst (the galaxy and the node's system)"
              % (sum(ins) // len(ins), max(ins)))
    # RED ARMS
    i = spimg.index(b"\xD1\xC2", SS["rr_rsum"])             # rol dx, 1
    red = bytearray(spimg)
    red[i + 1] = 0xCA                                       # ror dx, 1
    rb, _, _ = spine(bytes(red), SS, blks[:1])
    check(bool(rb), "RED ARM: rr_rsum with ROR for ROL refuses the reference's records",
          "the fence did not notice its sum change - the row cannot fail")
    j = shimg.index(b"\xB8" + struct.pack("<H", K["RRMT_SYS"]), SH["sh_award"])
    red = bytearray(shimg)
    red[j + 1] += 1
    rb, _ = shl(bytes(red), SH, blks[:1])
    check(bool(rb), "RED ARM: sh_award with RRMT_SYS + 1 differs from meta_award",
          "the award did not notice its rule change - the row cannot fail")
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
    red = bytearray(flimg)
    red[SF["fl_shipin"]] = 0xC3                             # ret
    rb, _ = flt_ship(bytes(red), SF)
    check(bool(rb), "RED ARM: fl_shipin made a `ret` differs from ship_apply",
          "CONTINUE's ship did not notice - the row cannot fail")
    print("  %.1f s" % (time.time() - t0))
    done("t_regulus_save")


if __name__ == "__main__":
    main()
