#!/usr/bin/env python3
"""t_regulus_delta - Regulus Run's DELTAS and THE DOOR'S READS, read off a
private-tree `make regulus` (docs/REGULUS-SPEC.md 7.5, 7.6; RR_ABI 135).

Host only. Every R3D and VID build but its slot's BASE ships as
tools/rrdelta.py's delta against it, a member of THE KITS; the bases are
members of THE EVERYTHING PART's section A; the spine adds a delta to its
base in its slot (rr_dapply). This row is the SECOND READER of what was
stitched, with an applier of its own written the way the guest's walks (a
run's odd first byte alone, then words, each byte mod 256):

  * every RRMC_DELTA row of the ASSEMBLED spine's directory names (its
    member's trailer) a base that is whole, its OWN SLOT's other alternate,
    and no run over that base's header and context block;
  * every delta member, unpacked out of REGULUS.O88's kits, applied to its
    base, unpacked out of the everything part, is the built module byte for
    byte; the slot every machine that loads it cuts holds the delta, and
    the module block holds the base below section A's read (its scratch);
  * tools/rrdelta.py is DETERMINISTIC: run again over the tree's builds it
    writes the members that were stitched;
  * THE DOOR IN THE GUEST (7.6): rr_gread as assembled, on an 8086 emulated
    by unicorn (Door), at every machine in turn - the first door (the kit,
    section A, THE IMAGE), a door with nothing to read (no READ_AT), an
    EVICT's miss (THE IMAGE alone), a RE-CUT to each next machine (all
    three again) - and the composer read ALONE (rr_ckrd): whole sectors,
    none across a 64KB page where the page falls on a sector of its own,
    THE IMAGE's stream past the read's first 64KB and expanded in place,
    and every member its bytes - each module the built one (its near-call
    filter undone; a delta added to its base), each datum, the pilot store,
    the composer - every module resident; at two carves, and again with
    section A PADDED past 64KB (`make RRGPAD`'s case);
  * red arms: a delta byte flipped, a run moved out of order and a run past
    the base are each refused (here and by `rrdelta.py --check`);
    tools/rrbudget.py refuses a doctored delta and a delta whose base is
    another slot's; and the guest door refuses an everything part whose
    IMAGE stream length lost its high byte, and a padded one rebuilt a
    topic short of the spine's RREV_N.
"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import os88build                                            # noqa: E402
import os88parts                                            # noqa: E402
import rrbudget                                             # noqa: E402
import t_regulus_budget as TB                               # noqa: E402

K = TB.K
SLOTS = TB.SLOTS
BLOCK = ("W1", "M2", "M3", "M1", "M4", "S")
EV_MODS = ("rrflt", "rrnav", "rrscr", "rrshl", "rrstn",
           "rrsnd")                     # (the Makefile's RREV_MODS)
EV_BASES = ("rrvid", "rr3dh")           # (RREV_BASES)


def runs_of(part):
    """(L, [(target, base, length)]) by this row's own reading, or None."""
    if len(part) < 20:
        return None
    L = struct.unpack_from("<H", part, len(part) - 2)[0]
    n, rem = divmod(len(part) - 4 - L, 6)
    if L < 16 or rem or n < 0:
        return None
    return L, [struct.unpack_from("<HHH", part, L + 6 * i) for i in range(n)]


def guest_apply(part, base):
    """The guest's pass (regulus.asm rr_dapply), on the host: None when the
    layout would have it write outside the build or read past the base."""
    got = runs_of(part)
    if got is None:
        return None
    L, runs = got
    y = bytearray(part[:L])
    end = 0
    for t, b, n in runs:
        if n == 0 or t < end or t + n > L or b + n > len(base):
            return None
        end = t + n
        if n & 1:
            y[t] = (y[t] + base[b]) & 255
            t, b, n = t + 1, b + 1, n - 1
        for j in range(0, n, 2):
            y[t + j] = (y[t + j] + base[b + j]) & 255
            y[t + j + 1] = (y[t + j + 1] + base[b + j + 1]) & 255
    return bytes(y)


def mapped(spine, gen):
    """{label or equate: value} of the spine assembled again with a map (the
    tree's image byte for byte, release or debug)."""
    import os88sym
    inc = ["apps", "apps/regulus", "drivers/sound", gen]
    with tempfile.TemporaryDirectory() as t:
        w, mp, out = (os.path.join(t, n) for n in ("w.asm", "w.map", "w.bin"))
        with open(w, "w") as f:
            f.write("[map all %s]\n%%include \"%s\"\n" % (
                mp, os.path.join(ROOT, "apps/regulus/regulus.asm")))
        for knob in ([], ["-DRR_DEBUG"]):
            subprocess.run(["nasm", "-f", "bin", "-w+error"] + knob +
                           ["-I" + i + "/" for i in inc] + ["-o", out, w],
                           check=True, cwd=ROOT)
            if open(out, "rb").read() == spine:
                break
        else:
            raise SystemExit("t_regulus_delta: the spine assembled here "
                             "differs from the tree's")
        off, _s, equ = os88sym._parse_map(mp)
    m = dict(equ)
    m.update(off)
    return m


def btab_of(img, at):
    """rr_btab out of the image: [(r3d id, V, W2, COMPOSE, home paragraphs,
    V W2 home bytes)], a row a machine"""
    return [(img[at + 16 * j],) + struct.unpack_from("<7H", img,
                                                     at + 16 * j + 2)
            for j in range(len(rrbudget.MACHINES))]


# --- THE DOOR IN THE GUEST (REGULUS-SPEC 7.6, RR_ABI 135) --------------------
GG_MOD, GG_STK, GG_KSEG = 0x1000, 0x0800, 0x0060


class Door(object):
    """rr_gread AS ASSEMBLED (the package's own image, its part table
    stamped), on an 8086 emulated by unicorn, the kernel's three cells
    answered here: OSAPI_SEG (SEG_SUB: the real-mode sum), OSAPI_DECOMP
    (os88lz, the stream's length 24 bits under OSAPI_LZ_BIG, refusing an
    expansion that overtakes its own stream - SPEC.md 20.13.7) and
    OSAPI_FILE_READ_AT (the file a bytearray; every call checked: whole
    sectors, a sector offset, at most 0FE00h, and - real mode - no buffer
    across a 64KB page where the page falls on a sector of the read). The
    carve laid from paragraph `carve` (rr_srow, rr_slotkb), THE ADAPTER'S
    BLOCK above it cut per machine as rr_bcut cuts it (rr_btab)."""

    def __init__(self, d, raw, spine, S, carve, pad=0, drop=0):
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
        import os88lz
        import os88pkg
        self.d, self.S = d, S
        blob = os88pkg.image_unwrap(raw)
        img = bytearray(blob[:os88parts._u16(blob, 8)])
        self.fmt = S["RRKIT_FMT"]       # (the door's streams': make RRZ=)
        self.fmts = "lz4" if self.fmt == os88lz.LZ4 else "lzb"
        E = os88parts.EQU
        tat = os88parts.table_at(bytes(img))
        prows = os88parts.rows(bytes(img))
        ev = [i for i, r in enumerate(prows) if r["off"] and TB.is_every(
            raw[r["off"] * r["gran"]:r["off"] * r["gran"] + 3])]
        assert len(ev) == 1, "no everything part's row"
        self.rev = ev[0]
        r, kr = prows[self.rev], prows[self.rev + 1]
        self.evat = at = r["off"] * r["gran"]
        every = raw[at:at + r["len"]]
        kits = raw[kr["off"] * kr["gran"]:kr["off"] * kr["gran"] + kr["len"]]
        self.alen = S["RREV_ALEN"]
        self.fil = fil = bytearray(raw) + bytes(0x40000)
        if pad:
            every, ioff = self.rebuild(pad, drop)
            # section A's length, assembled in: the spine's two immediates
            # and rr_gbar's (7.6.10) - A's length and THE IMAGE's offset
            for lab, want in (("rr_glen2", 2), ("rr_goff", 1)):
                pat = b"\xC7\x06" + struct.pack("<HH", S[lab],
                                                self.alen & 0xFFFF) + \
                    b"\xC7\x06" + struct.pack("<HH", S[lab] + 2,
                                              self.alen >> 16)
                n = bytes(img).count(pat)
                assert n == want, "the RREV_ALEN stores into %s (%d)" % (
                    lab, n)
                for _k in range(n):
                    i = bytes(img).index(pat)
                    struct.pack_into("<H", img, i + 4, ioff & 0xFFFF)
                    struct.pack_into("<H", img, i + 10, ioff >> 16)
            self.alen = ioff
            fil[at:at + len(every)] = every
            kat = (at + len(every) + 15) & ~15
            fil[kat:kat + len(kits)] = kits
            for ri, a2, ln in ((self.rev, at, len(every)),
                               (self.rev + 1, kat, len(kits))):
                ra = tat + E["OP_T_ROWS"] + E["OP_ROW"] * ri
                struct.pack_into("<H", img, ra + E["OP_R_OFF"], a2 // 16)
                struct.pack_into("<H", img, ra + E["OP_R_LEN"], ln & 0xFFFF)
                img[ra + E["OP_R_KIND"]] = (img[ra + E["OP_R_KIND"]] & 15) | \
                    (ln >> 16) << 4
        self.every, self.kits = every, kits
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_16)
        mu.mem_map(0, 1 << 20)
        mu.mem_write(GG_MOD << 4, bytes(img))
        for n in ("rr_hush", "rr_unload_all"):  # (no module to EXIT here; the
            mu.mem_write((GG_MOD << 4) + S[n], b"\xC3")  # voices the host's)
        nslot, nseg = K["RR_NSLOT"], K["RR_NSEG"]
        self.nslot = nslot
        kb = list(img[S["rr_slotkb"]:S["rr_slotkb"] + nslot])
        srow = list(img[S["rr_srow"]:S["rr_srow"] + nslot + nseg])
        self.segd = segd = [0] * (nslot + nseg)
        p = carve
        for row in sorted(set(srow) - {0xFF}):
            first = srow.index(row)
            for s2, r2 in enumerate(srow):
                if r2 == row:
                    segd[s2] = p
            p += kb[first] * 64 if first < nslot else (
                0x1000 if first - nslot == K["RRSEG_MODELS"] else 0x200)
        self.ablk = p                   # THE ADAPTER'S BLOCK, as rrbudget
        p += S["RR_BLK_KB"] * 64        # sized it (rrlayout.inc's RR_BLK_KB)
        for i in range(nseg):
            if segd[nslot + i] == 0 and i not in (K["RRSEG_TABLES"],
                                                  K["RRSEG_COMPOSE"]):
                segd[nslot + i] = p
                p += 0x1000 if i == K["RRSEG_MODELS"] else 0x100
        self.tsseg = p
        p += 0x380                      # (the store: 14KB, 19.11.5)
        assert p < 0xA000, "the harness's carve is past 640KB (%04X)" % p
        self.w(S["rr_tsseg"], struct.pack("<H", self.tsseg))
        self.w(S["rr_dpm"], b"\0")
        self.bt = btab_of(bytes(img), S["rr_btab"])
        self.bad, self.reads, self.decomps, self.refused = [], [], [], []
        self.ops = []                   # OSAPI_FS_OP's DX:CX, in order
        self.feeds = []                 # OSAPI_FS_PROG's AX, in order
        mu.mem_write(GG_KSEG * 16 + 0x1D7, b"\x90")
        mu.mem_write(GG_KSEG * 16 + 0x22C, b"\x90")
        self.hooks()

    def rebuild(self, pad, drop=0):
        """THE EVERYTHING PART again, section A padded `pad` bytes (rrgroup.py
        every --pad-to, make RRGPAD) - its members the Makefile's RREV_DATA:
        every topic rrtext.py stores (its TOPICS, by id), never a count
        written here, which went stale when the SIDE topic made it seven.
        `drop` leaves that many topics off the end (the red arm)"""
        import rrgroup
        import rrtext
        d, gen = self.d, os.path.join(self.d, "rrgen")
        tids = sorted(t for t, _k in rrtext.TOPICS.values())
        datas = [os.path.join(gen, n) for n in (
            "rrtext.bin", "rrart.bin", "rrprops.bin")] + [
            os.path.join(gen, "rrtops%d.bin" % i)
            for i in tids[:len(tids) - drop]]
        return rrgroup.build_every(
            [os.path.join(d, b + ".bin") for b in EV_BASES], datas,
            [os.path.join(d, m + ".bin") for m in EV_MODS], rrgroup.equs(),
            self.fmts, gen, os.path.join(gen, "rrlayout.inc"), pad)

    def w(self, at, b):
        self.mu.mem_write((GG_MOD << 4) + at, b)

    def r(self, at, n):
        return bytes(self.mu.mem_read((GG_MOD << 4) + at, n))

    def hooks(self):
        from unicorn import UC_HOOK_INTR, UC_HOOK_CODE
        from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BX,
                                       UC_X86_REG_CS, UC_X86_REG_CX,
                                       UC_X86_REG_DI, UC_X86_REG_DS,
                                       UC_X86_REG_DX, UC_X86_REG_ES,
                                       UC_X86_REG_FLAGS, UC_X86_REG_IP,
                                       UC_X86_REG_SI, UC_X86_REG_SP,
                                       UC_X86_REG_SS)
        import os88lz
        mu, bad, reads, fil = self.mu, self.bad, self.reads, self.fil
        R = mu.reg_read
        stub = {GG_KSEG * 16 + 0x22C: "seg", GG_KSEG * 16 + 0x1D7: "decomp"}

        def far_ret(cf):
            sp, ss = R(UC_X86_REG_SP), R(UC_X86_REG_SS)
            ip, cs = struct.unpack("<HH", mu.mem_read((ss << 4) + sp, 4))
            mu.reg_write(UC_X86_REG_SP, sp + 4)
            mu.reg_write(UC_X86_REG_CS, cs)
            mu.reg_write(UC_X86_REG_IP, ip)
            fl = R(UC_X86_REG_FLAGS) & ~1
            mu.reg_write(UC_X86_REG_FLAGS, fl | (1 if cf else 0))

        def code(mu_, addr, _size, _u):
            what = stub.get(addr)
            if what == "seg":
                if R(UC_X86_REG_BX) & 0xFF != 3:
                    bad.append("OSAPI_SEG verb %d" % (R(UC_X86_REG_BX) & 0xFF))
                mu.reg_write(UC_X86_REG_DX, (R(UC_X86_REG_DX) +
                                             R(UC_X86_REG_AX)) & 0xFFFF)
                far_ret(0)
            elif what == "decomp":
                ax = R(UC_X86_REG_AX)
                src = (R(UC_X86_REG_DS) << 4) + R(UC_X86_REG_SI)
                n = R(UC_X86_REG_CX)
                if ax & 0x80:           # OSAPI_LZ_BIG: AH:CX
                    n |= (ax >> 8) << 16
                ln = R(UC_X86_REG_DX) | R(UC_X86_REG_BX) << 16
                dst = (R(UC_X86_REG_ES) << 4) + R(UC_X86_REG_DI)
                self.decomps.append((ln, n))
                z = bytes(mu.mem_read(src, n))
                try:
                    out = os88lz.decompress(z, ax & 0x7F, ln)
                except Exception as e:  # noqa: BLE001
                    self.refused.append("OSAPI_DECOMP: %s" % e)
                    far_ret(1)
                    return
                if dst < src + n and src < dst + ln and dst + ln > src + n:
                    bad.append("an expansion at %05X..%05X overtakes its "
                               "stream %05X..%05X" % (dst, dst + ln, src,
                                                      src + n))
                mu.mem_write(dst, out)
                far_ret(0)

        def intr(mu_, intno, _u):
            ip, cs = R(UC_X86_REG_IP), R(UC_X86_REG_CS)
            idx = mu.mem_read((cs << 4) + ip, 1)[0]
            fl = R(UC_X86_REG_FLAGS) & ~1
            if intno == 0x81 and idx == 0x2A:     # OSAPI_FS_OP: the bar
                self.ops.append(R(UC_X86_REG_CX) | R(UC_X86_REG_DX) << 16)
            elif intno == 0x81 and idx == 0x1B:   # OSAPI_FS_PROG: a feed
                self.feeds.append(R(UC_X86_REG_AX))
            elif intno != 0x81 or idx != 0x59:
                bad.append("a kernel call int %02X/%02X" % (intno, idx))
                fl |= 1
            else:
                es, bx, cx = (R(UC_X86_REG_ES), R(UC_X86_REG_BX),
                              R(UC_X86_REG_CX))
                off = R(UC_X86_REG_AX) | R(UC_X86_REG_DX) << 16
                buf = (es << 4) + bx
                if cx % 512 or off % 512 or not cx or cx > 0xFE00:
                    bad.append("READ_AT of %d bytes at %d" % (cx, off))
                if buf >> 16 != (buf + cx - 1) >> 16 and \
                        ((buf + cx) & ~0xFFFF) % 512 == buf % 512:
                    bad.append("READ_AT %05X..%05X across a 64KB page on a "
                               "sector of its own" % (buf, buf + cx))
                got = bytes(fil[off:off + cx])
                mu.mem_write(buf, got)
                mu.reg_write(UC_X86_REG_AX, len(got) & 0xFFFF)
                mu.reg_write(UC_X86_REG_DX, len(got) >> 16)
                reads.append((buf, cx, off))
            mu.reg_write(UC_X86_REG_IP, ip + 1)
            mu.reg_write(UC_X86_REG_FLAGS, fl)

        mu.hook_add(UC_HOOK_CODE, code, begin=GG_KSEG * 16,
                    end=GG_KSEG * 16 + 0x400)
        mu.hook_add(UC_HOOK_INTR, intr)
        self.regs = dict(AX=UC_X86_REG_AX, CS=UC_X86_REG_CS,
                         DS=UC_X86_REG_DS, ES=UC_X86_REG_ES, SS=UC_X86_REG_SS,
                         SP=UC_X86_REG_SP, DX=UC_X86_REG_DX,
                         FLAGS=UC_X86_REG_FLAGS, IP=UC_X86_REG_IP)

    def cut(self, label):
        """THE ADAPTER'S BLOCK cut for a machine, as rr_bcut cuts it - and its
        RE-CUT: V's and W2's modules, the kit, the composer forgotten"""
        vn, rn = dict(rrbudget.MACHINES)[label]
        row = [b for b in self.bt if b[0] == K[rn]][0]
        S, segd, ab, ns = self.S, self.segd, self.ablk, self.nslot
        segd[ns + K["RRSEG_TABLES"]] = ab
        segd[ns + K["RRSEG_COMPOSE"]] = ab + row[3]
        segd[K["RRS_V"]] = ab + row[1]
        segd[K["RRS_W2"]] = ab + row[2]
        for i, v in enumerate(segd):
            self.w(S["rr_segd"] + 2 * i, struct.pack("<H", v))
        self.ckds = ab + row[4]
        self.w(S["rr_ckds"], struct.pack("<H", self.ckds))
        self.w(S["rr_bcapv"], struct.pack("<3H", *row[5:8]))
        alt = bytearray(self.r(S["rr_alt"], self.nslot))
        alt[K["RRS_V"]], alt[K["RRS_W2"]] = K[vn], K[rn]
        self.w(S["rr_alt"], bytes(alt))
        sres = bytearray(self.r(S["rr_sres"], self.nslot))
        sres[K["RRS_V"]] = sres[K["RRS_W2"]] = 0
        self.w(S["rr_sres"], bytes(sres))
        self.w(S["rr_kok"], b"\0")
        self.mu.mem_write(self.ckds << 4, b"\0\0")
        self.vn, self.rn, self.label = vn, rn, label

    def call(self, label, **regs):
        from unicorn import UcError
        mu, rg = self.mu, self.regs
        RET = 0xFFF0
        mu.mem_write((GG_MOD << 4) + RET, b"\x90")
        mu.reg_write(rg["SS"], GG_STK)
        mu.reg_write(rg["SP"], 0x7F00 - 2)
        mu.mem_write((GG_STK << 4) + 0x7F00 - 2, struct.pack("<H", RET))
        for r, v in (("CS", GG_MOD), ("DS", GG_MOD), ("ES", GG_KSEG)):
            mu.reg_write(rg[r], v)
        for r, v in regs.items():
            mu.reg_write(rg[r], v)
        n0 = len(self.reads)
        self.decomps[:], self.refused[:], self.ops[:] = [], [], []
        self.feeds[:] = []
        try:
            mu.emu_start((GG_MOD << 4) + self.S[label], (GG_MOD << 4) + RET,
                         count=80000000)
        except UcError as e:
            self.bad.append("%s: a fault %s at %04X:%04X" % (
                label, e, mu.reg_read(rg["CS"]), mu.reg_read(rg["IP"])))
            return None, self.reads[n0:]
        return (mu.reg_read(rg["FLAGS"]) & 1, mu.reg_read(rg["AX"]) & 0xFF), \
            self.reads[n0:]

    def seg_bytes(self, seg, n):
        return bytes(self.mu.mem_read(seg << 4, n))

    def verify(self, bins, stores, cks):
        """every member of this machine's door where it belongs -> failures"""
        import rrgroup
        out = []
        S = self.S
        sres = self.r(S["rr_sres"], self.nslot)
        for e, b in rrgroup.unpack(self.every, self.fmts):
            kind, dest, x, _ln, _pk, _so, mid = e
            if kind in (ord("I"), ord("B")):
                continue
            if kind == 0:
                b = bins[mid]
                if self.seg_bytes(self.segd[dest], len(b)) != b:
                    out.append("module %d is not the built one in slot %s"
                               % (mid, SLOTS[dest]))
                if sres[dest] != mid:
                    out.append("module %d is not resident in slot %s"
                               % (mid, SLOTS[dest]))
                continue
            seg = self.tsseg if dest == 0xFF else self.segd[dest]
            if self.seg_bytes(seg + x, len(b)) != b:
                out.append("datum '%s' %d is not its bytes" % (chr(kind), mid))
        for slot, vn in (("RRS_V", self.vn), ("RRS_W2", self.rn)):
            b = bins[K[vn]]
            if self.seg_bytes(self.segd[K[slot]], len(b)) != b:
                out.append("%s is not the built module (a delta added to its "
                           "base)" % vn)
            if sres[K[slot]] != K[vn]:
                out.append("%s is not resident" % vn)
        _c, letter, st = rrbudget.MACHINE_BLK[self.label]
        b = stores[st]
        tab = self.segd[self.nslot + K["RRSEG_TABLES"]]
        if self.seg_bytes(tab + K["RRF_OFF"] // 16, len(b)) != b:
            out.append("the pilot store is not rrfst%d" % st)
        b = cks[letter]
        if self.seg_bytes(self.ckds, len(b)) != b:
            out.append("the composer's home is not '%s'" % letter)
        return out


def runs(reads):
    """the reads as RUNS: [(file offset, bytes, reads)] - a run's chunks are
    consecutive in the file and in memory"""
    out = []
    for buf, cx, off in reads:
        if out and out[-1][3] == (off, buf):
            o, n, c, _nx = out[-1]
            out[-1] = (o, n + cx, c + 1, (off + cx, buf + cx))
        else:
            out.append((off, cx, 1, (off + cx, buf + cx)))
    return [(o, n, c) for o, n, c, _nx in out]


def one_bar(g, rd):
    """7.6.10: a door that reads opens ONE OSAPI_FS_OP with OSAPI_FS_FEED
    (SPEC.md 12.8.12), sized off the build to the byte: every sector it then
    reads, every packed byte its OSAPI_DECOMPs expand (the kernel reports a
    decode by its stream) AND every byte it feeds itself (OSAPI_FS_PROG, a
    module's filter undone); a door that reads nothing opens none"""
    tot = sum(c for _b, c, _o in rd) + sum(n for _ln, n in g.decomps) + \
        sum(g.feeds)
    opened = [n for n in g.ops if n]
    if not rd:
        return [] if not opened else ["a door that read nothing opened a "
                                      "bar of %s" % opened]
    if [n >> 31 for n in opened] != [1]:
        return ["the door's bar was declared %s, not ONE with OSAPI_FS_FEED"
                % ["%08X" % n for n in opened]]
    if opened[0] & 0x7FFFFFFF != tot:
        return ["the door's bar was declared %d bytes, and it read %d, "
                "decoded %d and fed %d" % (opened[0] & 0x7FFFFFFF,
                                           sum(c for _b, c, _o in rd),
                                           sum(n for _ln, n in g.decomps),
                                           sum(g.feeds))]
    return []


def door_pass(d, raw, spine, S, bins, stores, cks, carve, pad=0):
    """-> (failures, [summary lines])"""
    g = Door(d, raw, spine, S, carve, pad)
    bad, lines = g.bad, []
    labels = [lb for lb, _v in rrbudget.MACHINES]
    tag = "carve %04Xh%s" % (carve, ", A padded %d" % pad if pad else "")
    for i, lb in enumerate(labels + labels[:1]):    # and back to the first
        g.cut(lb)
        res, rd = g.call("rr_gread")
        if res is None:
            continue
        if res[0]:
            bad.append("%s: %s: rr_gread refused the door (AL %d)%s"
                       % (tag, lb, res[1], " - " + "; ".join(g.refused)
                          if g.refused else ""))
            continue
        bad.extend("%s: %s: %s" % (tag, lb, x) for x in one_bar(g, rd))
        rn = runs(rd)
        if len(rn) != 3:
            bad.append("%s: %s: the door read %d runs, not the kit, section "
                       "A and THE IMAGE" % (tag, lb, len(rn)))
        bad.extend("%s: %s: %s" % (tag, lb, x)
                   for x in g.verify(bins, stores, cks))
        lines.append("%s %-17s: %d READ_ATs (kit, A, image: %s), %d bytes"
                     % (tag, lb, len(rd), "+".join(str(c) for _o, _n, c in rn),
                        sum(c for _b, c, _o in rd)))
        if i:
            continue
        res, rd = g.call("rr_gread")            # all resident: no read
        if res is None or res[0] or rd:
            bad.append("%s: %s: a door with everything resident read %d "
                       "times" % (tag, lb, len(rd)))
        bad.extend("%s: %s, all resident: %s" % (tag, lb, x)
                   for x in one_bar(g, rd))
        sres = bytearray(g.r(S["rr_sres"], g.nslot))   # an EVICT's miss
        sres[K["RRS_M1"]] = 0
        g.w(S["rr_sres"], bytes(sres))
        res, rd = g.call("rr_gread")
        if res is None or res[0]:
            bad.append("%s: %s: the EVICT's door refused" % (tag, lb))
            continue
        bad.extend("%s: %s after an EVICT: %s" % (tag, lb, x)
                   for x in one_bar(g, rd))
        rn = runs(rd)
        if len(rn) != 1 or rn[0][0] < g.evat + g.alen - 512:
            bad.append("%s: %s: an EVICT's door read %s, not THE IMAGE "
                       "alone" % (tag, lb, rn))
        bad.extend("%s: %s after an EVICT: %s" % (tag, lb, x)
                   for x in g.verify(bins, stores, cks))
        lines.append("%s %-17s: an EVICT's miss, %d READ_ATs, %d bytes"
                     % (tag, lb, len(rd), sum(c for _b, c, _o in rd)))
    # THE COMPOSER ALONE (rr_ckrd): the home lent and given back
    _c, letter, _st = rrbudget.MACHINE_BLK[g.label]
    g.mu.mem_write(g.ckds << 4, b"\0\0")
    cap = struct.unpack("<H", g.r(S["rr_bcapk"], 2))[0]
    res, rd = g.call("rr_ckrd", ES=g.ckds, AX=ord(letter) << 8, DX=cap)
    if res is not None:
        b = cks[letter]
        if g.seg_bytes(g.ckds, len(b)) != b:
            bad.append("%s: the composer '%s' read alone is not its bytes"
                       % (tag, letter))
        if len(rd) != 1:
            bad.append("%s: the composer read alone took %d READ_ATs"
                       % (tag, len(rd)))
        lines.append("%s the composer '%s' alone: %d READ_AT, %d bytes"
                     % (tag, letter, len(rd), sum(c for _b, c, _o in rd)))
    return bad, lines


def main():
    t = os88build.tree(targets=("regulus.o88",))
    d = t.dir
    gen = os.path.join(d, "rrgen")
    spine = open(os.path.join(d, "regulus.bin"), "rb").read()
    raw = open(os.path.join(d, "regulus.o88"), "rb").read()
    kits = open(os.path.join(d, "rrkit.rrg"), "rb").read()
    rows = os88parts.image_rows(raw)
    dirs = TB.mdir(os.path.join(d, "regulus.lst"), spine)
    D, ALT = K["RRMC_DELTA"], K["RRMC_ALT"]
    bins = {}
    for n in os.listdir(d):
        if n.startswith("rr") and n.endswith(".bin"):
            b = open(os.path.join(d, n), "rb").read()
            if b[:4] == b"RRM1":
                bins[b[4]] = (n[:-4], b)
    deltas = [x for x in dirs if x[3] & D]
    check(len(deltas) >= 5, "the directory has %d DELTA rows (R3DC, R3DP, "
          "R3DH, VIDC, VP at least)" % len(deltas),
          "no delta rows makes every check below vacuous")
    at = {x[0]: i for i, x in enumerate(dirs)}

    def part(row, mid):
        return TB.mod_bytes(raw, rows, row, mid, gen, kits)

    def base_of(row, mid):
        """the base's (index, id, row, class), named by the member's
        trailer"""
        pb = part(row, mid)
        bid = struct.unpack_from("<H", pb, len(pb) - 4)[0]
        if bid not in at:
            return (None, bid, None, 0)
        return (at[bid],) + tuple(dirs[at[bid]][i] for i in (0, 2, 3))
    bt = TB.btab(os.path.join(d, "regulus.lst"), spine, 4)
    vof = {K["RRM_R3DC"]: K["RRM_VIDC"], K["RRM_R3DP"]: K["RRM_VP"]}

    def bcap(mid, slot):                # (V and W2: THE ADAPTER'S BLOCK's
        if slot == K["RRS_W2"]:         # pieces, a machine's cut: 2.4)
            return min(r[6] for r in bt if r[0] == mid)
        return min(r[5] for r in bt if vof.get(r[0], K["RRM_VID"]) == mid)
    import rrgroup
    S = mapped(spine, gen)
    lay = rrgroup.slot_kb(os.path.join(gen, "rrlayout.inc"))
    blk = sum(lay[s] for s in BLOCK) * 1024
    top = blk - ((S["RREV_ALEN"] + 511 + 511) & ~511)
    for mid, slot, row, cls in deltas:
        name = bins.get(mid, ("0x%02X" % mid,))[0]
        bi, bid, brow, bcls = base_of(row, mid)
        if not check(bi is not None and not bcls & D and bid != mid,
                     "%s: its base (module %d) is a whole module of the "
                     "directory" % (name, bid)):
            continue
        check(dirs[bi][1] == slot and cls & bcls & ALT, "%s: its base %s is "
              "its own slot's other alternate (7.5)" % (
                  name, bins.get(bid, ("?",))[0]))
        pd, base = part(row, mid), part(brow, bid)
        if not check(mid in bins and bid in bins and pd and base,
                     "%s and its base are built modules and members" % name):
            continue
        got = runs_of(pd)
        cend = TB.u16(bins[bid][1], K["RRH_CTX"]) + K["RRC_SIZE"]
        check(got and all(b >= cend for _t, b, _n in got[1]),
              "%s: no run over its base's header and context block (below %d)"
              % (name, cend))
        eq(base, bins[bid][1], "%s's base, the everything part's, is %s's "
           "binary" % (name, bins[bid][0]))
        y = guest_apply(pd, base)
        check(y is not None, "%s: the delta's runs are in order, inside the "
              "build and the base" % name)
        eq(y, bins[mid][1], "%s: the delta member applied to its base, as the "
           "guest walks it, is the built module byte for byte" % name,
           "the slot would hold another image than the one that was built")
        cap = bcap(mid, slot)
        check(len(pd) <= cap and len(bins[mid][1]) <= cap, "%s: slot %s as "
              "every machine loading it cuts it (%d) holds the delta %d and "
              "the module %d" % (name, SLOTS[slot], cap, len(pd),
                                 len(bins[mid][1])))
        check(len(base) <= top, "%s's base (%d) fits the module block below "
              "section A's read (%d): its scratch" % (name, len(base), top))
        print("t_regulus_delta: %-7s against %-6s: member %6d bytes"
              % (name, bins[bid][0], len(pd)))
    # --- the tool, again: deterministic -----------------------------------
    with tempfile.TemporaryDirectory() as tmp:
        tool = os.path.join(ROOT, "tools", "rrdelta.py")
        for mid, slot, row, cls in deltas:
            name = bins[mid][0]
            bname = bins[base_of(row, mid)[1]][0]
            out = os.path.join(tmp, name + ".rrd")
            r = subprocess.run([sys.executable, tool,
                                os.path.join(d, bname + ".bin"),
                                os.path.join(d, name + ".bin"), "-o", out],
                               capture_output=True, text=True)
            eq(r.returncode, 0, "rrdelta.py rebuilds %s's delta" % name,
               r.stdout + r.stderr)
            if r.returncode == 0:
                eq(open(out, "rb").read(), part(row, mid),
                   "rrdelta.py is deterministic: %s's delta again is the "
                   "member that was stitched" % name)
        # --- red arms ------------------------------------------------------
        mid, slot, row, cls = deltas[0]
        name, good = bins[mid][0], part(row, mid)
        bname = bins[base_of(row, mid)[1]][0]
        base = bins[base_of(row, mid)[1]][1]
        L, rr = runs_of(good)
        flip = bytearray(good)
        flip[rr[0][0]] ^= 1
        swap = bytearray(good)
        if len(rr) > 1:
            struct.pack_into("<HHH", swap, L, *rr[1])
            struct.pack_into("<HHH", swap, L + 6, *rr[0])
        past = bytearray(good)
        struct.pack_into("<HHH", past, L, rr[0][0], len(base), rr[0][2])
        for tag, bad in (("a byte flipped", flip), ("runs out of order", swap),
                         ("a run past the base", past)):
            y = guest_apply(bytes(bad), base)
            check(y != bins[mid][1], "this row refuses %s's delta with %s"
                  % (name, tag))
            p = os.path.join(tmp, "bad.rrd")
            open(p, "wb").write(bad)
            r = subprocess.run([sys.executable, tool, "--check", p,
                                os.path.join(d, bname + ".bin"),
                                os.path.join(d, name + ".bin")],
                               capture_output=True, text=True)
            check(r.returncode != 0, "rrdelta.py --check refuses %s's delta "
                  "with %s" % (name, tag), r.stdout + r.stderr)
        kk = rrbudget.equs()
        rrbudget.equs(rrbudget.SPINE_ASM, kk)
        paths = [os.path.join(d, n + ".bin") for n, _b in bins.values()]
        dparts = {bins[m][0]: part(r, m) for m, _s, r, _c in deltas}
        _o, bad = rrbudget.delta_check(kk, dirs, paths, dparts)
        eq(bad, [], "rrbudget.delta_check passes the tree's deltas")
        dparts[name] = bytes(flip)
        _o, bad = rrbudget.delta_check(kk, dirs, paths, dparts)
        check(any("byte for byte" in b for b in bad), "rrbudget refuses a "
              "doctored delta (%s)" % bad)
        dparts[name] = good
        bi = base_of(row, mid)[0]
        moved = list(dirs)
        moved[bi] = (dirs[bi][0], K["RRS_M1"]) + tuple(dirs[bi][2:])
        _o, bad = rrbudget.delta_check(kk, moved, paths, dparts)
        check(any("own slot's base" in b for b in bad), "rrbudget refuses a "
              "delta whose base is another slot's (%s)" % bad)
    print("t_regulus_delta: %d deltas" % len(deltas))
    # --- THE DOOR IN THE GUEST (7.6) ----------------------------------------
    mb = {m: b for m, (_n, b) in bins.items()}
    stores = {i: open(os.path.join(gen, "rrfst%d.bin" % i), "rb").read()
              for i in range(3)}
    cks = {c: open(os.path.join(d, "rrck%s.bin" % c.lower()), "rb").read()
           for c in "HL"}
    for carve, pad in ((0x1600, 0), (0x17E0, 0), (0x1600, 70000),
                       (0x1FE0, 70000)):
        bad, lines = door_pass(d, raw, spine, S, mb, stores, cks, carve, pad)
        for ln in lines:
            print("t_regulus_delta: " + ln)
        eq(bad, [], "rr_gread as assembled, carve at %04Xh%s: every machine's "
           "first door, a door with nothing to read, an EVICT's miss, every "
           "re-cut and the composer alone read whole sectors and leave every "
           "member its bytes, resident" % (
               carve, ", section A PADDED by %d" % pad if pad else ""))
    # red: the padded part rebuilt one topic short - section A's table no
    # longer has the RREV_N members the spine was assembled for, and the
    # guest refuses it (what this row's own stale topic count did to it)
    g = Door(d, raw, spine, S, 0x1600, 70000, drop=1)
    g.cut(rrbudget.MACHINES[0][0])
    res, _rd = g.call("rr_gread")
    check(res is not None and res[0] and res[1] == K["RRE_STREAM"],
          "rr_gread refuses a padded everything part one topic short of "
          "the spine's RREV_N (%s)" % (res,))
    # red: THE IMAGE's stream length robbed of its bits 16-23 - the guest's
    # read and expansion use them, so the door is refused
    g = Door(d, raw, spine, S, 0x1600)
    ie = [8 + 12 * i for i in range(g.every[3])
          if g.every[8 + 12 * i] == ord("I")][0]
    check(g.every[ie + 3], "THE IMAGE's stream is past 64KB (its bits 16-23 "
          "set), which the red arm below needs")
    g.fil[g.evat + ie + 3] = 0
    g.cut(rrbudget.MACHINES[0][0])
    res, _rd = g.call("rr_gread")
    check(res is not None and res[0], "rr_gread refuses an everything part "
          "whose IMAGE stream lost its bits 16-23 (%s)" % (res,))
    done("t_regulus_delta")


if __name__ == "__main__":
    main()
