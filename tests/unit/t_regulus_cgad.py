#!/usr/bin/env python3
"""t_regulus_cgad - THE CGA STORE DERIVED (REGULUS-SPEC 21.8.2, RR_ABI 137):
VIDC's INIT makes the CGA's pilot store out of mode 0Dh's, in place in
TABLES - an OPTION, make RRCGAD=1, off as shipped. The ASSEMBLED converter
(rrvidc.bin's vid_cgad, under unicorn's 8086: the run's build when it was
made with RRCGAD=1, else a private tree's, os88build.tree("RRCGAD=1"), so
the option stays proved while it is off) is run over TABLES as the door
leaves it on a CGA machine - the ART at 0, the kit's mode 0Dh store
(rrgen/rrfst2.bin) at RRF_OFF - and:

  * the store it leaves is the one the build would have shipped
    (build/rrgen/rrfst1.bin, tools/rrface.py's CGA form), byte for byte,
    and every one of the 18 pilots' 8 frames decodes out of it to the
    pilot's CGA art (rrface.rfa_check), pixel for pixel;
  * nothing of TABLES below RRF_OFF (the ART, the glyphs) is touched;
  * a second INIT on the store it left does nothing (RRF_ADP is 1 now);
  * rrface.cga_derive (the host model the build is refused without) gives
    the same bytes;
  * the guest's cost: instructions and bytes fetched, and a cycle estimate
    (the 8088's fetch floor, PERFORMANCE.md Part 2) - MartyPC measures it;
  * RED ARMS: a map byte of the side data flipped (the 16-colour role ->
    CGA ink map), and the flood's seed widened from the top row and side
    columns to EVERY ground-role pixel (the body pixels a face shares with
    its ground then take the pattern) - each must be seen.

    python3 tests/unit/t_regulus_cgad.py [--cost]
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import os88build                                            # noqa: E402
import rrface as RF                                         # noqa: E402

try:
    from unicorn import Uc, UcError, UC_ARCH_X86, UC_MODE_16, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES,
                                   UC_X86_REG_SS, UC_X86_REG_SP)
except ImportError:
    print("t_regulus_cgad: SKIP (no unicorn: python3 -m pip install unicorn)")
    sys.exit(0)

MOD, TAB, STK = 0x1000, 0x4000, 0x7000
RET = 0xFFF0                     # a HLT in MOD's segment the near RET lands on
RRF_OFF, RRC_TABLES, RRF_ADP = RF.RRF_OFF, 6, 6
LABELS = ("vid_cgad", "vid_cgdat", "cg_eq")
EMIT = re.compile(r"^\s*\d+\s+([0-9A-F]{8})\s+\S")
LAB = re.compile(r"^\s*\d+\s+(?:[0-9A-F]{8}\s+\S+\s+)?(?:<\d+>\s*)?([A-Za-z_][A-Za-z_0-9]*):")


def labels(lst):
    out, want = {}, []
    for raw in open(lst, encoding="latin-1"):
        m = LAB.match(raw)
        if m and m.group(1) in LABELS:
            want.append(m.group(1))
        e = EMIT.match(raw)
        if e and want:
            for k in want:
                out[k] = int(e.group(1), 16)
            want = []
    return out


def run(img, art, s2, cost=False):
    """vid_cgad called NEAR with DS = the module (its rr_ctx naming TABLES)
    -> (TABLES as it left it, instructions, bytes fetched)"""
    mu = Uc(UC_ARCH_X86, UC_MODE_16)
    mu.mem_map(0, 1 << 20)
    im = bytearray(img) + bytes(0x10000 - len(img))
    ctx = struct.unpack_from("<H", im, 14)[0]
    struct.pack_into("<H", im, ctx + RRC_TABLES, TAB)
    im[RET] = 0xF4
    mu.mem_write(MOD << 4, bytes(im))
    t = bytearray(0x10000)
    t[:len(art)] = art
    t[RRF_OFF:RRF_OFF + len(s2)] = s2
    mu.mem_write(TAB << 4, bytes(t))
    mu.reg_write(UC_X86_REG_SS, STK)
    mu.reg_write(UC_X86_REG_SP, 0xFF00)
    mu.mem_write((STK << 4) + 0xFF00, struct.pack("<H", RET))
    for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, MOD), (UC_X86_REG_ES, 0x5000)):
        mu.reg_write(r, v)
    st = [0, 0]
    if cost:
        def hook(_mu, _a, size, _u):
            st[0] += 1
            st[1] += size
        mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start((MOD << 4) + L["vid_cgad"], (MOD << 4) + RET, count=50000000)
    return bytearray(mu.mem_read(TAB << 4, 0x10000)), st[0], st[1], \
        bytes(mu.mem_read(MOD << 4, len(img)))


def pilots_ok(t):
    """[pid] whose frames do not decode to the CGA art"""
    bad = []
    for pid, p in RF.by_id().items():
        off = struct.unpack_from("<H", t, RRF_OFF + RF.RRF_HEAD + 2 * pid)[0]
        try:
            RF.rfa_check(t, off, p, "cga", "the guest's CGA store")
        except RF.FaceError:
            bad.append(pid)
    return bad


g = lambda n: os88build.at(os.path.join("build", n))        # noqa: E731
if not os.path.exists(g("rrvidc.lst")) or "vid_cgad:" not in open(
        g("rrvidc.lst"), encoding="latin-1").read():
    # the run's build is the shipped arm (RRCGAD off): VIDC there carries no
    # converter, so build the option's into a tree of this row's own
    _t = os88build.tree("RRCGAD=1", targets=("rrvidc.bin",))
    g = lambda n: os.path.join(_t.dir, n)                   # noqa: E731
need = [g("rrvidc.bin"), g("rrvidc.lst"), g("rrgen/rrart.bin"),
        g("rrgen/rrfst1.bin"), g("rrgen/rrfst2.bin")]
if not all(os.path.exists(p) for p in need):
    print("t_regulus_cgad: SKIP (no %s: make regulus)" % [p for p in need if not os.path.exists(p)])
    sys.exit(0)
img = open(need[0], "rb").read()
L = labels(need[1])
art, s1, s2 = (open(p, "rb").read() for p in need[2:])
if not check(all(k in L for k in LABELS), "the listing names %s" % ", ".join(LABELS), got=sorted(L)):
    done("t_regulus_cgad")
check(s2[RRF_ADP] == 2 and s1[RRF_ADP] == 1, "the kit's store is mode 0Dh's (2), "
      "the reference the CGA's (1)")
side = img[L["vid_cgdat"]:L["vid_cgdat"] + len(RF.cga_side()[0])]
# 1 the guest's store is the shipped form's, and decodes to the art
try:
    t, ni, nb, _m = run(img, art, s2, cost=True)
except UcError as e:
    check(False, "vid_cgad ran to its RET", got=str(e))
    done("t_regulus_cgad")
got = bytes(t[RRF_OFF:RRF_OFF + len(s1)])
check(got == s1, "the guest's CGA store is rrfst1.bin byte for byte",
      "REGULUS-SPEC 21.8.2: every consumer of a portrait reads the CGA form", got=got, want=s1)
bad = pilots_ok(t)
check(not bad, "every pilot's every frame decodes out of the guest's store to its "
      "CGA art", got=bad)
check(bytes(t[:RRF_OFF]) == bytes(art) + bytes(RRF_OFF - len(art)),
      "nothing below RRF_OFF (the ART) is touched")
check(RF.cga_derive(s2, art, side) == s1, "rrface.cga_derive (the host model) gives "
      "the same bytes out of the side data VIDC carries")
# 2 a second INIT on the store it left (RRF_ADP 1): nothing done
t2, _n, _b, _m = run(img, art, s1)
check(bytes(t2[RRF_OFF:RRF_OFF + len(s1)]) == s1 and bytes(t2[:RRF_OFF]) == bytes(t[:RRF_OFF]),
      "a second INIT (the CGA store already there) leaves TABLES as it was")
mu_t, _n, _b, _m = run(img, art, b"")  # (an empty store: no 'RRF' - nothing)
check(bytes(mu_t[RRF_OFF:RRF_OFF + 8]) == bytes(8), "no store: vid_cgad does nothing")
cyc = nb * 4
print("t_regulus_cgad: the derivation ran %d instructions, %d bytes fetched: "
      "the 8088's fetch floor %d cycles, %.2f s at 4.77 MHz (a floor - MartyPC "
      "measures it)" % (ni, nb, cyc, cyc / 4.77e6))
# 3 red arms
bad_img = bytearray(img)
k = len(side) - 72 - 16                  # the first map's first byte (roles 0-3)
bad_img[L["vid_cgdat"] + k + 3] ^= 0x01  # role 15 (white): its ink
t3, _n, _b, _m = run(bytes(bad_img), art, s2)
check(bytes(t3[RRF_OFF:RRF_OFF + len(s1)]) != s1 and pilots_ok(t3),
      "RED ARM: a map byte flipped is seen")
seq = bytes.fromhex("81E30008")          # and bx, 0800h: the seed's x 0
at = img.find(seq, L["cg_eq"], L["cg_eq"] + 240)
if check(at > 0, "cg_eq's seed (and bx, 0800h) is in the image", "no red arm"):
    bad_img = bytearray(img)
    bad_img[at + 2:at + 4] = b"\xFF\x0F"             # every ground-role pixel
    at2 = img.find(bytes.fromhex("81E21000"), at, at + 16)
    if at2 > 0:
        bad_img[at2 + 2:at2 + 4] = b"\xF0\xFF"
    t4, _n, _b, _m = run(bytes(bad_img), art, s2)
    check(bytes(t4[RRF_OFF:RRF_OFF + len(s1)]) != s1 and pilots_ok(t4),
          "RED ARM: the ground seeded from every ground-role pixel (not only the "
          "top row and the side columns) is seen", got=pilots_ok(t4))
done("t_regulus_cgad")
