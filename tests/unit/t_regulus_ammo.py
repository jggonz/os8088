#!/usr/bin/env python3
"""t_regulus_ammo - Regulus Run's cockpit AMMO field (REGULUS-SPEC 13.3,
2026-12-16, the owner: "I am not showing round ammo ... else I have no idea
when I am about to run out"): the GUN mount's rounds when it is fed, beside
the ALT's missiles and the flares, as ASSEMBLED in VID (a private tree's
rrvid.bin, entered by label under unicorn's 8086). The row `regulus-ammo`.

Host only, no MartyPC:

  * the panel (tools/rrpanel.build) on every adapter: one TS_AMMO field,
    7 cells on the 320-pixel screens and 10 on Hercules, a text's x a
    multiple of 8, clear of LOCK (a cell's gap at least) and inside the
    block;
  * VID's vid_ktext on a TS_AMMO record of 7 and of 10 cells, RRSX's
    PAMMO (gun, alt) and PFLARE over a grid of counts - energy (0FFh), 0,
    9, 10, 99, 100, 255 for the gun; energy, 0..3, 12 for the alt; 0, 5,
    12 flares - the cells equal rrpanel.ammo_text, byte for byte; the same
    counts again draw nothing (CF clear), the GUN's count alone moving draws
    (its key is RPC_KB's: the field's other key word cannot hold three
    bytes and the no-producer 0FFFFh apart);
  * RED ARMS: the GUN's read moved a byte on (the ALT's rounds shown as the
    gun's), and the KB compare's `je` made a JMP (a new gun count never
    drawn) - each must fail a case.

    python3 tests/unit/t_regulus_ammo.py
"""
import os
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
MOD, STK = 0x1000, 0x7000
RET = 0xFFF0
GUNS = (0xFF, 0, 9, 10, 99, 100, 240, 255)
ALTS = (0xFF, 0, 1, 3, 12)
FLARES = (0, 5, 12)


def panel_checks():
    import rrpanel as P
    for a in P.ADAPTERS:
        c, inst, _ = P.build(a)
        lay = P.ADAPTERS[a]["layout"]
        txt = [i for i in inst if i["type"] in (P.IT_TEXT, P.IT_STEXT)]
        am = [i for i in txt if i["src"] == P.TS_AMMO]
        lk = [i for i in txt if i["src"] == P.TS_LOCK]
        ok = len(am) == 1 and len(lk) == 1
        if ok:
            am, lk = am[0], lk[0]
            cw = 4 if am["type"] == P.IT_STEXT else 8
            n = P.textlen(lay, P.TS_AMMO)
            ok = (n == (10 if lay == "herc" else 7) and am["x"] % 8 == 0
                  and am["y"] == lk["y"] and am["x"] + (n + 1) * cw <= lk["x"]
                  and P.in_block(am, c.formbox))
        check(ok, "%s: one TS_AMMO, %s cells, byte aligned, a cell clear of LOCK, in the "
              "block" % (a, P.textlen(lay, P.TS_AMMO)), "REGULUS-SPEC 13.3: the AMMO field")


class Vid(object):
    def __init__(self, img, L, n):
        self.L = L
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_16)
        mu.mem_map(0, 1 << 20)
        bss = struct.unpack_from("<H", img, K["RRH_BSS"])[0]
        mu.mem_write(MOD << 4, img + bytes(bss + 64))
        mu.mem_write((MOD << 4) + RET, b"\x90")
        self.n = n
        self.rec = (len(img) + bss + 0x100) & ~15
        self.cache = self.rec + 0x40
        r = bytearray(L["RPI_SIZE"])
        r[L["RPI_TYPE"]], r[L["RPI_SRC"]] = L["IT_TEXT"], L["TS_AMMO"]
        struct.pack_into("<HHH", r, L["RPI_X"], 64, 8, n)
        mu.mem_write((MOD << 4) + self.rec, bytes(r))
        c = bytearray(0x30)
        struct.pack_into("<HH", c, L["RPC_KA"], 0x1234, 0x5678)
        c[L["RPC_TEXT"]:L["RPC_TEXT"] + n] = b"\xFF" * n
        mu.mem_write((MOD << 4) + self.cache, bytes(c))
        self.x = L["vid_iv"] + L["VIV_X"]
        mu.mem_write((MOD << 4) + self.x + L["RRSX_FLAGS"], bytes([L["RRSIF_LIVE"]]))

    def look(self, gun, alt, fl):
        """vid_ktext on the record: -> (the field's cells, CF drew)"""
        mu, L = self.mu, self.L
        mu.mem_write((MOD << 4) + self.x + L["RRSX_PAMMO"], bytes([gun, alt]))
        mu.mem_write((MOD << 4) + self.x + L["RRSX_PFLARE"], bytes([fl]))
        mu.reg_write(UC_X86_REG_SS, STK)
        mu.reg_write(UC_X86_REG_SP, 0xFF00 - 2)
        mu.mem_write((STK << 4) + 0xFF00 - 2, struct.pack("<H", RET))
        for r, v in ((UC_X86_REG_CS, MOD), (UC_X86_REG_DS, MOD), (UC_X86_REG_ES, MOD),
                     (UC_X86_REG_SI, self.rec), (UC_X86_REG_BX, self.cache)):
            mu.reg_write(r, v)
        mu.emu_start((MOD << 4) + L["vid_ktext"], (MOD << 4) + RET, count=200000)
        t = bytes(mu.mem_read((MOD << 4) + self.cache + L["RPC_TEXT"], self.n))
        return t, mu.reg_read(UC_X86_REG_FLAGS) & 1


def run(img, L):
    """The cases -> a list of what went wrong"""
    import rrpanel as P
    bad = []
    for n in (7, 10):
        v = Vid(img, L, n)
        for g in GUNS:
            for a in ALTS:
                for f in FLARES:
                    want = P.ammo_text(g, a, f, n).encode()
                    got = v.look(g, a, f)[0]
                    if got != want:
                        bad.append("n %d gun %d alt %d flares %d: %r, want %r"
                                   % (n, g, a, f, got, want))
        v.look(120, 2, 4)
        if v.look(120, 2, 4)[1]:
            bad.append("n %d: the same counts again drew (the keys did not hold)" % n)
        if not v.look(119, 2, 4)[1]:
            bad.append("n %d: the GUN's count alone moving drew nothing" % n)
        if not v.look(119, 1, 4)[1]:
            bad.append("n %d: the ALT's count moving drew nothing" % n)
    return bad[:6]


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
    check(not bad, "VID's vid_ktext: the AMMO field equals rrpanel.ammo_text over %d counts "
          "at 7 and 10 cells, drawn only when a count changes"
          % (len(GUNS) * len(ALTS) * len(FLARES)), "REGULUS-SPEC 13.3: %s" % bad)
    a, z = L["vid_ktext"], L["vid_format"]
    gun = L["vid_iv"] + L["VIV_X"] + L["RRSX_PAMMO"]
    pat = b"\x8A\x16" + struct.pack("<H", gun)              # mov dl, [gun]
    at = [i for i in range(a, z) if img.startswith(pat, i)]
    if check(len(at) == 1, "vid_ktext's mov dl, [the GUN's rounds] found once",
             "no red arm (%d)" % len(at)):
        red = bytearray(img)
        red[at[0] + 2:at[0] + 4] = struct.pack("<H", gun + 1)
        r = run(bytes(red), L)
        check(r, "RED ARM: the key reading the ALT's byte for the GUN's fails a case",
              "if not, the gun's key is checked by nothing")
        k = at[0] + 4                                       # cmp dl, [bx+KB]; je
        ok = img[k:k + 3] == b"\x3A\x57" + bytes([L["RPC_KB"]]) and img[k + 3] == 0x74
        if check(ok, "the KB compare's je found after it", "no red arm"):
            red = bytearray(img)
            red[k + 3] = 0xEB
            r = run(bytes(red), L)
            check(any("count alone" in x for x in r),
                  "RED ARM: the gun's key never moving fails a case",
                  "if not, the gun's redraw is checked by nothing")
    print("t_regulus_ammo: %.0f s" % (time.time() - t0))
    done("t_regulus_ammo")


if __name__ == "__main__":
    main()
