#!/usr/bin/env python3
"""t_regulus_delta - Regulus Run's DELTAS, read off a private-tree
`make regulus` (docs/REGULUS-SPEC.md 7.5, RR_ABI 49).

Host only. Every R3D and VID build but its slot's BASE ships as
tools/rrdelta.py's delta against it, and SCR as one against NAV; the spine
rebuilds the module in its slot (rr_dbase, rr_dapply). This row is the
SECOND READER of what was stitched, with an applier of its own written the
way the guest's walks (a run's odd first byte alone, then words, each byte
mod 256):

  * every RRMC_DELTA row of the ASSEMBLED spine's directory names (its
    part's trailer) a base that is whole: an alternate's, its slot's other
    build, the delta coming before the scratch slot's (M1's) own occupant
    so no first door reads that twice; any other's, a PIN module with no
    alternate earlier in the directory, resident when the delta is read,
    and no run over that base's header and context block (the spine's);
  * every delta part, unpacked out of REGULUS.O88, applied to its base's
    part, unpacked, is the built module byte for byte (its trailer's L the
    module's length, its runs in order and inside both images) - the image
    the slot holds after the load IS today's image;
  * the slots the carve grants hold the read: the delta's slot its part and
    the loader's 1,536 bytes, the scratch slot every base and the same;
  * tools/rrdelta.py is DETERMINISTIC: run again over the tree's builds and
    listings it writes the parts that were stitched;
  * THE GROUPS IN THE GUEST (7.6.6, RR_ABI 91): rr_gread as assembled, on
    an 8086 emulated by unicorn (guest_groups), reads and expands the
    four groups as built and with the data and the shell half PADDED past
    64KB, at three carves: several READ_ATs of whole sectors in one run,
    none across a 64KB page where the page falls on a sector of its own,
    streams past the read's first 64KB, every member its bytes (a module
    the built one, SCR's delta applied) and every module resident (red: the
    stream's high 16 bits ignored fails the padded cases);
  * red arms: a delta byte flipped, a run moved out of order and a run past
    the base are each refused (here and by `rrdelta.py --check`), and
    tools/rrbudget.py refuses a doctored delta and a directory that puts a
    delta after M1's occupant.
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
import t_regulus_budget as TB                               # noqa: E402

K = TB.K
SLOTS = TB.SLOTS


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


# --- THE GROUPS IN THE GUEST (REGULUS-SPEC 7.6.6, RR_ABI 91) -----------------
GG_MOD, GG_STK, GG_KSEG = 0x1000, 0x0C00, 0x0060


def guest_groups(d, raw, spine, pad_to, carve, k):
    """rr_gread AS ASSEMBLED (the package's own image, its part table
    stamped), on an 8086 emulated by unicorn, the kernel's three cells
    answered here: OSAPI_SEG (SEG_SUB: the real-mode sum), OSAPI_DECOMP
    (os88lz, refusing an expansion that ends past its own stream's end when
    the two overlap - SPEC.md 20.13.7's in-place rule) and
    OSAPI_FILE_READ_AT (the file a bytearray; every call checked: whole
    sectors, a sector offset, at most 0FE00h, and - real mode - no buffer
    across a 64KB page where the page falls on a sector of the read). The
    data and the shell half rebuilt by tools/rrgroup.py PADDED to `pad_to`
    bytes (zeros between the table and the streams, `make RRGPAD`'s), the
    rows' 20-bit lengths written to match, the carve laid at paragraph
    `carve`; the door's order run: the data, the flight half, the shell half,
    the pages (7.6.7: SND and TLK, a block of 30KB no padding would fit).
    -> (failures, [(group, its bytes, its reads)])"""
    from unicorn import Uc, UcError, UC_ARCH_X86, UC_MODE_16
    from unicorn import UC_HOOK_INTR, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BX,
                                   UC_X86_REG_CS, UC_X86_REG_CX,
                                   UC_X86_REG_DI, UC_X86_REG_DS,
                                   UC_X86_REG_DX, UC_X86_REG_ES,
                                   UC_X86_REG_FLAGS, UC_X86_REG_IP,
                                   UC_X86_REG_SI, UC_X86_REG_SP,
                                   UC_X86_REG_SS)
    import os88lz
    import os88pkg
    import rrbudget
    import rrgroup
    import t_regulus_save as TS
    gen = os.path.join(d, "rrgen")
    S = TS.mapped("apps/regulus/regulus.asm",
                  ["apps", "apps/regulus", "drivers/sound", gen], spine)
    blob = os88pkg.image_unwrap(raw)
    img = bytearray(blob[:os88parts._u16(blob, 8)])
    fmt = os88parts.part_fmt(raw)
    fmts = "lz4" if fmt == os88lz.LZ4 else "lzb"
    tat = os88parts.table_at(bytes(img))
    E = os88parts.EQU
    prows = os88parts.rows(bytes(img))
    nslot, nseg = k["RR_NSLOT"], k["RR_NSEG"]
    grow0 = min(r for _m, _s, r, c in TB.mdir(os.path.join(d, "regulus.lst"),
                                              spine) if c & k["RRMC_GRP"]) - 1
    names = ("rrgd", "rrgf", "rrgs", "rrgp")
    members = {
        "rrgd": [os.path.join(gen, n) for n in (
            "rrtext.bin", "rrart.bin", "rrprops.bin")] + [
            os.path.join(gen, "rrtops%d.bin" % i) for i in range(1, 7)],   # (the
                                        # store's records: REGULUS-SPEC 19.11.5)
        "rrgf": [os.path.join(d, n) for n in ("rrflt.bin", "rrnav.bin",
                                               "rrscr.rrd")],
        "rrgs": [os.path.join(d, n) for n in ("rrshl.bin", "rrstn.bin")],
        "rrgp": [os.path.join(d, n) for n in ("rrtlk.bin", "rrstc.bin",
                                               "rrsnd.bin")]}   # (19.13.3)
    gbytes, fil = {}, bytearray(len(raw) + 0x40000)
    fil[:len(raw)] = raw
    kk = rrgroup.equs()
    for gi, n in enumerate(names):
        g = rrgroup.build(members[n], kk, fmts, gen)
        if pad_to and n in ("rrgd", "rrgs") and pad_to > len(g):
            g = rrgroup.build(members[n], kk, fmts, gen, pad_to - len(g))
        gbytes[gi] = g
        r = prows[grow0 + gi]
        at = r["off"] * r["gran"]
        if gi:                          # (a padded group moves the next)
            prev = prows[grow0 + gi - 1]
            pat = prev["off"] * prev["gran"]
            at = max(at, (pat + len(gbytes[gi - 1]) + 15) & ~15)
        fil[at:at + len(g)] = g
        ra = tat + E["OP_T_ROWS"] + E["OP_ROW"] * (grow0 + gi)
        struct.pack_into("<H", img, ra + E["OP_R_OFF"], at // r["gran"])
        struct.pack_into("<H", img, ra + E["OP_R_LEN"], len(g) & 0xFFFF)
        img[ra + E["OP_R_KIND"]] = (img[ra + E["OP_R_KIND"]] & 15) | \
            (len(g) >> 16) << 4
        prows[grow0 + gi] = dict(r, off=at // r["gran"])
    mu = Uc(UC_ARCH_X86, UC_MODE_16)
    mu.mem_map(0, 1 << 20)
    mu.mem_write(GG_MOD << 4, bytes(img))
    mu.mem_write((GG_MOD << 4) + S["rr_hush"], b"\xC3")
    kb = list(img[S["rr_slotkb"]:S["rr_slotkb"] + nslot])
    srow = list(img[S["rr_srow"]:S["rr_srow"] + nslot])
    segd = [0] * (nslot + nseg)
    p = carve
    for row in sorted(set(srow) - {0xFF}):  # (V, W2 and a release X1 are
        sl = srow.index(row)            # THE ADAPTER'S BLOCK's, REGULUS-SPEC 2.4:
                                        # no group lands there)
        for s2, r2 in enumerate(srow):
            if r2 == row:
                segd[s2] = p
        p += kb[sl] * 64
    for i in range(nseg):               # (the shared segments: TABLES' and
        segd[nslot + i] = p             # MODELS' 64KB, the rest unused here)
        p += 0x1000 if i in (k["RRSEG_TABLES"], k["RRSEG_MODELS"]) else 0x10
    tsseg = p
    p += 0x380                       # (the store: 14KB, 19.11.5)
    assert p < 0xA000
    for i, v in enumerate(segd):
        mu.mem_write((GG_MOD << 4) + S["rr_segd"] + 2 * i, struct.pack("<H", v))
    mu.mem_write((GG_MOD << 4) + S["rr_tsseg"], struct.pack("<H", tsseg))
    mu.mem_write((GG_MOD << 4) + S["rr_dpm"], b"\0")
    bad, reads = [], []
    stub = {GG_KSEG * 16 + 0x22C: "seg", GG_KSEG * 16 + 0x1D7: "decomp"}
    mu.mem_write(GG_KSEG * 16 + 0x1D7, b"\x90")
    mu.mem_write(GG_KSEG * 16 + 0x22C, b"\x90")
    R = lambda r: mu.reg_read(r)                                # noqa: E731

    def far_ret(cf):
        sp = R(UC_X86_REG_SP)
        ss = R(UC_X86_REG_SS)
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
            mu.reg_write(UC_X86_REG_DX, (R(UC_X86_REG_DX) + R(UC_X86_REG_AX))
                         & 0xFFFF)
            far_ret(0)
        elif what == "decomp":
            src = (R(UC_X86_REG_DS) << 4) + R(UC_X86_REG_SI)
            n, ln = R(UC_X86_REG_CX), R(UC_X86_REG_DX)
            dst = (R(UC_X86_REG_ES) << 4) + R(UC_X86_REG_DI)
            z = bytes(mu.mem_read(src, n))
            try:
                out = os88lz.decompress(z, os88lz.LZ4 if R(UC_X86_REG_AX) & 0xFF
                                        == 0 else os88lz.LZB, ln)
            except Exception as e:      # noqa: BLE001
                bad.append("OSAPI_DECOMP: %s" % e)
                far_ret(1)
                return
            if dst < src + n and src < dst + ln and dst + ln > src + n:
                bad.append("an expansion at %05X..%05X overtakes its stream "
                           "%05X..%05X" % (dst, dst + ln, src, src + n))
            mu.mem_write(dst, out)
            far_ret(0)

    def intr(mu_, intno, _u):
        ip, cs = R(UC_X86_REG_IP), R(UC_X86_REG_CS)
        idx = mu.mem_read((cs << 4) + ip, 1)[0]
        fl = R(UC_X86_REG_FLAGS) & ~1
        if intno != 0x81 or idx != 0x59:
            bad.append("a kernel call int %02X/%02X" % (intno, idx))
            fl |= 1
        else:
            es, bx, cx = R(UC_X86_REG_ES), R(UC_X86_REG_BX), R(UC_X86_REG_CX)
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

    mu.hook_add(UC_HOOK_CODE, code, begin=GG_KSEG * 16, end=GG_KSEG * 16 + 0x400)
    mu.hook_add(UC_HOOK_INTR, intr)
    RET = 0xFFF0
    out = []
    for gi in range(len(names)):
        n0 = len(reads)
        mu.mem_write((GG_MOD << 4) + RET, b"\x90")
        mu.reg_write(UC_X86_REG_SS, GG_STK)
        mu.reg_write(UC_X86_REG_SP, 0xFF00 - 2)
        mu.mem_write((GG_STK << 4) + 0xFF00 - 2, struct.pack("<H", RET))
        for r, v in ((UC_X86_REG_CS, GG_MOD), (UC_X86_REG_DS, GG_MOD),
                     (UC_X86_REG_ES, GG_KSEG), (UC_X86_REG_AX, gi)):
            mu.reg_write(r, v)
        try:
            mu.emu_start((GG_MOD << 4) + S["rr_gread"], (GG_MOD << 4) + RET,
                         count=50000000)
        except UcError as e:
            bad.append("group %d: a fault %s at %04X:%04X" % (
                gi, e, R(UC_X86_REG_CS), R(UC_X86_REG_IP)))
            continue
        if R(UC_X86_REG_FLAGS) & 1:
            bad.append("group %d: rr_gread refused it (AL %d)"
                       % (gi, R(UC_X86_REG_AX) & 0xFF))
        mine = reads[n0:]
        for (b1, c1, o1), (b2, _c2, o2) in zip(mine, mine[1:]):
            if o2 != o1 + c1 or b2 != b1 + c1:
                bad.append("group %d: its reads are not one run" % gi)
        out.append((gi, len(gbytes[gi]), len(mine)))
    # every member where it belongs, byte for byte
    sres = list(mu.mem_read((GG_MOD << 4) + S["rr_sres"], nslot))
    for gi in range(len(names)):
        for e, b in rrgroup.unpack(gbytes[gi], fmts):
            kind, dest, off = e[0], e[1], e[2]
            seg = tsseg if dest == 0xFF else segd[dest]
            got = bytes(mu.mem_read(((seg + off) << 4), len(b)))
            if kind == 0:               # a module (a delta's too): the
                                        # BUILT module, byte for byte
                b = open(os.path.join(d, [x for x in os.listdir(d) if
                         x.endswith(".bin") and open(os.path.join(d, x),
                         "rb").read()[:5] == b"RRM1" + bytes([e[6]])][0]),
                         "rb").read()
                got = bytes(mu.mem_read(seg << 4, len(b)))
            if got != b:
                bad.append("group %d: member %s %d is not its bytes in %04X"
                           % (gi, chr(kind) if kind else "module", e[6], seg))
            if kind == 0 and sres[dest] != e[6]:
                bad.append("group %d: module %d not resident in slot %d"
                           % (gi, e[6], dest))
    return bad, out


def main():
    t = os88build.tree(targets=("regulus.o88",))
    d = t.dir
    spine = open(os.path.join(d, "regulus.bin"), "rb").read()
    raw = open(os.path.join(d, "regulus.o88"), "rb").read()
    rows = os88parts.image_rows(raw)
    dirs = TB.mdir(os.path.join(d, "regulus.lst"), spine)
    D = K["RRMC_DELTA"]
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
    G = K["RRMC_GRP"]
    mid_of = {x[2]: x[0] for x in dirs}

    def base_of(row, mid=None):
        """the base's (index, id, row, class), named by the part's trailer"""
        pb = TB.mod_bytes(raw, rows, row, mid if mid is not None
                          else mid_of[row])
        bid = struct.unpack_from("<H", pb, len(pb) - 4)[0]
        if bid not in at:
            return (None, bid, None, 0)
        return (at[bid],) + tuple(dirs[at[bid]][i] for i in (0, 2, 3))
    dslot = K["RRS_M1"]
    occ = [i for i, x in enumerate(dirs) if x[1] == dslot]
    cbase = len(SLOTS) + len(TB.SEGS)
    sr = TB.srow(os.path.join(d, "regulus.lst"), spine)
    kb = [rows[sr[i]]["zkb"] if sr[i] != 0xFF else 0 for i in range(len(SLOTS))]
    bt = TB.btab(os.path.join(d, "regulus.lst"), spine, 4)   # (V and W2: THE
    vof = {K["RRM_R3DC"]: K["RRM_VIDC"], K["RRM_R3DP"]: K["RRM_VP"]}  # ADAPTER'S

    def bcap(mid, slot):                # BLOCK's pieces, a machine's cut: 2.4)
        if slot == K["RRS_W2"]:
            return min(r[6] for r in bt if r[0] == mid)
        return min(r[5] for r in bt if vof.get(r[0], K["RRM_VID"]) == mid)
    saved = 0
    for i, (mid, slot, row, cls) in enumerate(deltas and dirs):
        if not cls & D:
            continue
        name = bins.get(mid, ("0x%02X" % mid,))[0]
        bi, bid, brow, bcls = base_of(row, mid)
        if not check(bi is not None and not bcls & D and bid != mid,
                     "%s: its base (module %d) is a whole module of the "
                     "directory" % (name, bid)):
            continue
        bslot = dirs[bi][1]
        if bslot == slot:
            check(cls & bcls & K["RRMC_ALT"], "%s: a delta against its "
                  "slot's other build, both alternates" % name)
            check(occ and i < min(occ), "%s comes before slot M1's occupant "
                  "in the directory" % name, "the base is read into M1: a "
                  "delta after SHL would read SHL twice at every first door")
        else:
            check(not bcls & K["RRMC_ALT"] and bi < i and
                  (cls & G) == (bcls & G) and (not cls & G or brow == row),
                  "%s: its base %s is no alternate, earlier in the directory "
                  "and in its GROUP (expanded before it, 7.6)" % (
                      name, bins.get(bid, ("?",))[0]))
            got = runs_of(TB.mod_bytes(raw, rows, row, mid))
            cend = TB.u16(bins[bid][1], K["RRH_CTX"]) + K["RRC_SIZE"]
            check(got and all(b >= cend for _t, b, _n in got[1]),
                  "%s: no run over its resident base's header and context "
                  "block (below %d: the spine writes them)" % (name, cend))
        part = TB.mod_bytes(raw, rows, row, mid)
        base = TB.mod_bytes(raw, rows, brow, bid)
        if not check(mid in bins and bid in bins, "%s and its base are built "
                     "modules" % name):
            continue
        eq(base, bins[bid][1], "%s's base part is %s's binary"
           % (name, bins[bid][0]))
        y = guest_apply(part, base)
        check(y is not None, "%s: the delta's runs are in order, inside the "
              "build and the base" % name)
        eq(y, bins[mid][1], "%s: the delta part applied to its base, as the "
           "guest walks it, is the built module byte for byte" % name,
           "the slot would hold another image than the one that was built")
        cap = kb[slot] * 1024 if sr[slot] != 0xFF else bcap(mid, slot)
        room = 0 if cls & G else K["RR_LOAD_ROOM"]
        check(len(part) + room <= cap, "%s: slot %s (%d) holds the delta part "
              "%d and the loader's room %d" % (name, SLOTS[slot], cap,
                                               len(part), room))
        if bslot == slot:
            check(len(base) + K["RR_LOAD_ROOM"] <= kb[dslot] * 1024,
                  "%s's base: slot M1 (%d) holds it, %d, and the loader's room"
                  % (name, kb[dslot] * 1024, len(base)))
        zp = TB.mod_packed(raw, rows, row, mid)
        saved += zp
        print("t_regulus_delta: %-7s against %-6s: part %6d bytes, %5d packed"
              % (name, bins[bid][0], len(part), zp))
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
                eq(open(out, "rb").read(), TB.mod_bytes(raw, rows, row, mid),
                   "rrdelta.py is deterministic: %s's delta again is the part "
                   "that was stitched" % name)
        # --- red arms ------------------------------------------------------
        mid, slot, row, cls = deltas[0]
        name, good = bins[mid][0], TB.mod_bytes(raw, rows, row, mid)
        base = bins[base_of(row, mid)[1]][1]
        L, runs = runs_of(good)
        flip = bytearray(good)
        flip[runs[0][0]] ^= 1
        swap = bytearray(good)
        if len(runs) > 1:
            struct.pack_into("<HHH", swap, L, *runs[1])
            struct.pack_into("<HHH", swap, L + 6, *runs[0])
        past = bytearray(good)
        struct.pack_into("<HHH", past, L, runs[0][0], len(base), runs[0][2])
        for tag, bad in (("a byte flipped", flip), ("runs out of order", swap),
                         ("a run past the base", past)):
            y = guest_apply(bytes(bad), base)
            check(y != bins[mid][1], "this row refuses %s's delta with %s"
                  % (name, tag))
            p = os.path.join(tmp, "bad.rrd")
            open(p, "wb").write(bad)
            r = subprocess.run([sys.executable, tool, "--check", p,
                                os.path.join(d, bins[base_of(row, mid)[1]][0] + ".bin"),
                                os.path.join(d, name + ".bin")],
                               capture_output=True, text=True)
            check(r.returncode != 0, "rrdelta.py --check refuses %s's delta "
                  "with %s" % (name, tag), r.stdout + r.stderr)
        import rrbudget
        kk = rrbudget.equs()
        rrbudget.equs(rrbudget.SPINE_ASM, kk)
        paths = [os.path.join(d, n + ".bin") for n, _b in bins.values()]
        dparts = {bins[m][0]: TB.mod_bytes(raw, rows, r, m)
                  for m, _s, r, _c in deltas}
        _o, bad = rrbudget.delta_check(kk, dirs, paths, dparts)
        eq(bad, [], "rrbudget.delta_check passes the tree's deltas")
        dparts[name] = bytes(flip)
        _o, bad = rrbudget.delta_check(kk, dirs, paths, dparts)
        check(any("byte for byte" in b for b in bad), "rrbudget refuses a "
              "doctored delta (%s)" % bad)
        dparts[name] = good
        late = [x for x in dirs if x != deltas[0]] + [deltas[0]]
        assert dirs[base_of(deltas[0][2], deltas[0][0])[0]][1] == deltas[0][1]
        _o, bad = rrbudget.delta_check(kk, late, paths, dparts)
        check(any("twice" in b for b in bad), "rrbudget refuses a delta "
              "after M1's occupant (%s)" % bad)
    print("t_regulus_delta: %d deltas, %d packed bytes on the disk"
          % (len(deltas), saved))
    # THE GROUPS IN THE GUEST (7.6.6): as built, and padded past 64KB, at
    # two carves (a 64KB page under different reads)
    import rrbudget
    for pad, carve in ((0, 0x2000), (70000, 0x2000), (70000, 0x2345),
                       (140000 // 2, 0x2FE0)):
        bad, got = guest_groups(d, raw, spine, pad, carve, K)
        eq(bad, [], "rr_gread as assembled reads and expands the data, the "
           "flight half and the shell half%s, carve at %04Xh: %s" % (
               " PADDED to %d bytes" % pad if pad else "", carve,
               ", ".join("group %d %d bytes in %d read%s" % (
                   g, n, r, "s" if r > 1 else "") for g, n, r in got)))
        for g, n, r in got:
            # rrbudget's count is the WORST head slack's; a group within a
            # sector of the one-read line reads in one fewer at a kinder
            # slack (the flight half at 64,724 bytes, REGULUS-SPEC 18.26.7),
            # so the floor is the BEST slack's, and a DMA page crossed in
            # real mode only adds reads
            lo = (((n + 511) // 512) * 512 + rrbudget.GROUP_CHUNK - 1) // rrbudget.GROUP_CHUNK
            check(r >= lo, "group %d: %d bytes in %d reads, at least %d "
                  "(rrbudget's worst slack: %d)" % (g, n, r, lo, rrbudget.group_reads(n)))
            if n > 0x10000:
                check(r > 1, "group %d past 64KB (%d bytes) takes more than "
                      "one read (%d)" % (g, n, r))
    done("t_regulus_delta")


if __name__ == "__main__":
    main()
