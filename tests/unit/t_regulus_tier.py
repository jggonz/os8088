#!/usr/bin/env python3
"""t_regulus_tier - Regulus Run's TARGET'S TIER (REGULUS-SPEC 13.3,
2026-12-13): the cockpit's TARGET well shows "T0".."T7" - and "TS" for the
END tier, FS_etier 8 (26.18) - right of a SHIP's name, as ASSEMBLED in VID (a private tree's rrvid.bin, entered by label
under unicorn's 8086). The row `regulus-tier`.

Host only, no MartyPC:

  * the panel (tools/rrpanel.build) on every adapter: one TS_TIER field of
    two cells, on the name's row, right after RANGE (a contact's three in
    three looks), byte aligned, a cell clear of a 7-cell ship name and
    inside the TARGET well's right half;
  * VID's vid_ktext on a TS_TIER record: with a ship targeted (vid_tgt) and
    FLT's FS_etier = t in STATE (rr_ctx's RRC_STATE) the field's cells are
    "T" and the digit, for every t of 0-7, "TS" at 8, blank past it; nobody targeted - a place, a field, a
    pod - blank; the same tier again draws nothing (CF clear: the key
    holds), a new one draws;
  * RED ARMS: the FS_etier read moved a byte on (the tier VID shows is not
    FLT's), the vid_tgt test's `je` made a JMP (never a tier), and the END
    tier's 'S' made the digit '8' again - each must fail a case.

    python3 tests/unit/t_regulus_tier.py
"""
import os
import re
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import rrprobe                                              # noqa: E402
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16             # noqa: E402
from unicorn.x86_const import (UC_X86_REG_BX, UC_X86_REG_CS,  # noqa: E402
                               UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_FLAGS,
                               UC_X86_REG_SI, UC_X86_REG_SP, UC_X86_REG_SS)

K = rrprobe.K
MOD, STATE, STK = 0x1000, 0x3000, 0x7000
RET = 0xFFF0


def panel_checks():
    import rrpanel as P
    for a in P.ADAPTERS:
        c, inst, _ = P.build(a)
        t = [i for i in inst if i["type"] in (P.IT_TEXT, P.IT_STEXT) and i["src"] == P.TS_TIER]
        n = [k for k, i in enumerate(inst) if i["type"] in (P.IT_TEXT, P.IT_STEXT)
             and i["src"] == P.TS_NAME]
        ok = len(t) == 1 and len(n) == 1 and inst[n[0] + 2] is t[0]
        if ok:
            t, nm = t[0], inst[n[0]]
            lay = P.ADAPTERS[a]["layout"]
            ppb = 8 if P.ADAPTERS[a]["bpp"] in (1, 4) else 4
            fx, fy, fw, fh = c.formbox
            ok = (P.textlen(lay, P.TS_TIER) == 2 and t["y"] == nm["y"] and t["x"] % ppb == 0
                  and t["x"] >= nm["x"] + 64 and t["x"] + 16 <= fx + fw
                  and t["combo"] == nm["combo"] and P.in_block(t, c.formbox))
        check(ok, "%s: one 2-cell TS_TIER on the name's row after RANGE, right in the well "
              "(x %s)" % (a, t["x"] if isinstance(t, dict) else t),
              "REGULUS-SPEC 13.3: the TIER's place")


class Vid(object):
    def __init__(self, img, L):
        self.L = L
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_16)
        mu.mem_map(0, 1 << 20)
        bss = struct.unpack_from("<H", img, K["RRH_BSS"])[0]
        mu.mem_write(MOD << 4, img + bytes(bss + 64))
        mu.mem_write((MOD << 4) + RET, b"\x90")
        ctx = struct.unpack_from("<H", img, K["RRH_CTX"])[0]
        mu.mem_write((MOD << 4) + ctx + K["RRC_STATE"], struct.pack("<H", STATE))
        self.rec = (len(img) + bss + 0x100) & ~15
        self.cache = self.rec + 0x40
        r = bytearray(L["RPI_SIZE"])
        r[L["RPI_TYPE"]], r[L["RPI_SRC"]] = L["IT_TEXT"], L["TS_TIER"]
        struct.pack_into("<HHH", r, L["RPI_X"], 64, 8, 2)
        mu.mem_write((MOD << 4) + self.rec, bytes(r))
        c = bytearray(0x30)
        struct.pack_into("<H", c, L["RPC_KA"], 0x1234)
        c[L["RPC_TEXT"]:L["RPC_TEXT"] + 2] = b"\xFF\xFF"
        mu.mem_write((MOD << 4) + self.cache, bytes(c))

    def look(self, tgt, tier):
        """vid_ktext on the record: -> (the field's two cells, CF drew)"""
        mu = self.mu
        mu.mem_write((MOD << 4) + self.L["vid_tgt"], bytes([tgt]))
        mu.mem_write((STATE << 4) + self.L["FS_etier"], bytes([tier]))
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, 0xFF00 - 2)
        mu.mem_write((STK << 4) + 0xFF00 - 2, struct.pack("<H", RET))
        for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, MOD), (UC_X86_REG_ES, MOD),
                     (UC_X86_REG_SI, self.rec), (UC_X86_REG_BX, self.cache)):
            mu.reg_write(r, v)
        mu.emu_start((MOD << 4) + self.L["vid_ktext"], (MOD << 4) + RET, count=200000)
        t = bytes(mu.mem_read((MOD << 4) + self.cache + self.L["RPC_TEXT"], 2))
        return t, mu.reg_read(UC_X86_REG_FLAGS) & 1


def run(img, L):
    """The cases -> a list of what went wrong"""
    bad = []
    v = Vid(img, L)
    for t in list(range(9)) + [7, 8, 3]:
        got = v.look(1, t)
        want = b"TS" if t == 8 else b"T%d" % t          # (8: the END tier S, 26.18)
        if got[0] != want:
            bad.append("tier %d targeted: %r, want %r" % (t, got[0], want))
    for t in (9, 0xFE):
        v.look(1, 2)
        got = v.look(1, t)
        if got[0] != b"  ":
            bad.append("tier %d (past S) targeted: %r, want blank" % (t, got[0]))
    for t in (5, 0):
        got = v.look(0, t)
        if got[0] != b"  ":
            bad.append("nobody targeted (tier %d in STATE): %r, want blank" % (t, got[0]))
    v.look(1, 4)
    if v.look(1, 4)[1]:
        bad.append("the same tier again drew (the key did not hold)")
    if not v.look(1, 6)[1]:
        bad.append("a new tier drew nothing")
    return bad


def main():
    import os88build
    import t_regulus_save as TS
    t0 = time.time()
    panel_checks()
    t = os88build.tree(targets=("regulus.o88",))
    img = open(os.path.join(t.dir, "rrvid.bin"), "rb").read()
    L = TS.mapped("apps/regulus/rrvid.asm", ["apps", "apps/regulus",
                                             os.path.join(t.dir, "rrgen")], img, equs=True)
    bad = run(img, L)
    check(not bad, "VID's vid_ktext: 'T0'..'T7' and 'TS' (the END tier, 8) from FLT's FS_etier "
          "with a ship targeted, blank past S and with none, drawn only when it changes",
          "REGULUS-SPEC 13.3: %s" % bad)
    k = [m.end() - 2 for m in re.finditer(     # (cmp al, 8; ja - short, or NASM's
        b"\x3C\x08(?:\x77.|\x76\x03\xE9..)\x72\x02\xB0\x23", img, re.S)]  # jbe+jmp; jb)
    if check(len(k) == 1, "the TIER's cmp al, 8 / mov al, 'S' - '0' found once",
             "no red arm (%d)" % len(k)):
        red = bytearray(img)            # RED ARM: the END tier's 'S' lost
        red[k[0] + 1] = 8               # ('8' again, the old digit)
        check(any("tier 8" in q for q in run(bytes(red), L)), "RED ARM: VID showing 'T8' for "
              "the END tier fails a case", "if not, the S is checked by nothing")
    a, z = L["vid_ktext"], L["vid_format"]
    pat = b"\x26\xA0" + struct.pack("<H", L["FS_etier"])
    at = [i for i in range(a, z) if img.startswith(pat, i)]
    if check(len(at) == 1, "vid_ktext's mov al, [es:FS_etier] found once",
             "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 2:at[0] + 4] = struct.pack("<H", L["FS_etier"] + 1)
        check(run(bytes(red), L), "RED ARM: VID reading the byte after FS_etier fails a case",
              "if not, the tier's source is checked by nothing")
    pat = b"\x80\x3E" + struct.pack("<H", L["vid_tgt"]) + b"\x00\x74"
    at = [i for i in range(a, z) if img.startswith(pat, i)]
    at = [i for i in at if img[i + 7:i + 9] == b"\x06\x8E"]    # (push es; mov es, ...)
    if check(len(at) == 1, "the TIER arm's vid_tgt test found once", "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 5] = 0xEB
        check(run(bytes(red), L), "RED ARM: the TIER blank whoever is targeted fails a case",
              "if not, the targeted case is checked by nothing")
    print("t_regulus_tier: %.0f s" % (time.time() - t0))
    done("t_regulus_tier")


if __name__ == "__main__":
    main()
