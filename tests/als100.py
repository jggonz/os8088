#!/usr/bin/env python3
"""An Avance ALS100+: its OPL3 told from an OPL2, and its MPU-401 switched on
(SPEC.md 34.12, 34.13.4), on SOUND.DRV's own routines with scripted ports.

tests/essaux.py's harness and MPU-401 model, with two more models:

  * FM chips. A YMF262 masks the bank bit of every register but 105h until
    NEW is set, so a timer programmed through 38Ah runs on it out of NEW mode.
    An OPL2 at 388h alone, one whose decode aliases 38Ah, and an emulated one
    that also reads 0 in status bits 1-2 must all stay SND_OPL2. An OPL3's
    second bank must come out of the init zeroed and the chip in OPL2 mode.
  * the card's mixer: DFh names the chip, CAh/CCh/CDh/CEh are its MPU-401's
    enable, base and IRQ (Avance's A3INIT.EXE). The port answers only where
    those registers put it. Another card's ports are never taken, a mixer
    that is not this chip's is never written, and a pin is obeyed.

--break-fm NOPs the probe's NEW write and --break-mpu the MPU's enable; the
row runs both itself and requires each to fail. The models are the
documentation's: no physical ALS100+ has run this.
"""
import sys

import essaux
from essaux import ALL, SB, check
import os88build
import os88drvsym

BASE = essaux.BASE
OPL2, OPL3 = 2, 3


class FM:
    """388h-38Bh. Timer 1 overflows at the next status read once started."""

    def __init__(self, kind, alias=False, idle=None):
        self.kind, self.alias = kind, alias
        self.idle = idle if idle is not None else (0 if kind == OPL3 else 6)
        self.reg = [0x5A] * 512         # what a warm restart inherits
        self.reg[0x105] = 0
        self.addr, self.flags, self.bank1 = 0, 0, 0

    def read(self, port):
        if port != 0x388:
            return 0xFF
        return self.flags | self.idle

    def write(self, port, v):
        hi = port & 2
        if self.kind == OPL2 and hi and not self.alias:
            return
        if not port & 1:
            self.addr = v
            if self.kind == OPL3 and hi and (self.reg[0x105] & 1 or v == 5):
                self.addr |= 0x100
            return
        a = self.addr
        if a >= 0x100:
            self.bank1 += 1
        self.reg[a] = v
        if a == 4:
            if v & 0x80:
                self.flags = 0
            elif v & 1 and not v & 0x40:
                self.flags = 0xC0


class Card(essaux.Machine):
    def __init__(self, image, syms, fm=None, ident=0x21, en=0, base=0,
                 taken=(), pin=0, kind=3, stuck=(), have=True):
        self.fm, self.taken, self.stuck = fm, set(taken), set(stuck)
        mix = {0x30: 0, 0xDF: ident}
        if have:
            mix.update({0xCA: en, 0xCC: base >> 8, 0xCD: base & 255, 0xCE: 9})
        super().__init__(image, syms, version=(4, 2), mixer=mix, mpu=True)
        self.mixwr = []
        self.put("mix_kind", kind)
        self.put("mix_base", SB if kind else 0, 2)
        self.mu.mem_write(BASE + syms["os88_pin"], bytes((0xB0, pin, 0xC3)))

    def at(self):
        return (self.mix.get(0xCC, 0) << 8 | self.mix.get(0xCD, 0)
                if self.mix.get(0xCA, 0) & 1 else None)

    def inb(self, mu, port, size, _):
        if 0x388 <= port <= 0x38B and self.fm:
            return self.fm.read(port)
        if port in self.taken:
            return 0x10 + (port & 7)    # registers, no two alike
        if port >= 0x230 and port not in (self.at(), (self.at() or 0) + 1):
            self.io.append(("in", port))
            return 0xFF
        if self.at() and port in (self.at(), self.at() + 1):
            port = essaux.MPU + port - self.at()
        return super().inb(mu, port, size, _)

    def outb(self, mu, port, size, value, _):
        if 0x388 <= port <= 0x38B and self.fm:
            return self.fm.write(port, value)
        if port == SB + 5:
            self.mixwr.append((self.mixidx, value))
            if self.mixidx in self.stuck:
                return None
        if port >= 0x230:
            check(self.at() is not None and port in (self.at(), self.at() + 1),
                  "no port but the card's own is written (%03Xh)" % port)
            port = essaux.MPU + port - (self.at() or 0)
        return super().outb(mu, port, size, value, _)


def fm_cases(image, syms):
    for name, fm, want in (
            ("OPL3", FM(OPL3), OPL3),
            ("OPL3, one status bit set", FM(OPL3, idle=2), OPL3),
            ("OPL2", FM(OPL2), OPL2),
            ("OPL2, 38Ah aliased", FM(OPL2, alias=True), OPL2),
            ("emulated OPL2, status 0, aliased", FM(OPL2, True, 0), OPL2)):
        m = Card(image, syms, fm=fm)
        _, _, _, cf = m.run("opl_probe", keep=ALL)
        check(not cf and m.get("opl_kind") == want, name + ": told apart")
        check(m.get("opl_fast") == (want == OPL3), name + ": its delays")
        check(fm.reg[1] == 0x20 and fm.reg[0xBD] == 0, name + ": initialised")
        check(fm.reg[0x105] == 0, name + ": left in OPL2 mode")
        check(fm.flags == 0, name + ": the timer flags left clear")
        if want == OPL3:
            check(not any(fm.reg[0x120:0x1F6]) and not fm.reg[0x104],
                  name + ": the second bank zeroed")
        else:
            check(fm.bank1 == 0, name + ": no second bank")
    print("als100: OPL2 and OPL3 told apart, the second bank initialised")


def mpu_cases(image, syms):
    def go(want, what, **kw):
        m = Card(image, syms, **kw)
        was = dict(m.mix)
        _, _, _, cf = m.run("mpu_find")
        check(m.get("mpu_base", 2) == want and bool(cf) == (want == 0), what)
        if want:
            check(m.uart, what + ": in UART mode")
        return m, was

    m, _ = go(0x330, "off: switched on at 330h")
    check(m.mix[0xCE] == 0, "off: no IRQ routed")
    m, was = go(0x330, "on at 330h: found", en=1, base=0x330)
    check(not m.mixwr, "on at 330h: the mixer not written")
    m, was = go(0x310, "on at 310h: found there", en=1, base=0x310)
    check(not m.mixwr, "on at 310h: the mixer not written")
    go(0x300, "330h another card's: 300h", taken=range(0x330, 0x334))
    go(0x300, "332h another card's: 300h", taken=(0x336,))
    m, was = go(0, "both taken: none", taken=(0x330, 0x300))
    check(not m.mixwr, "both taken: the mixer not written")
    go(0x320, "pinned at 320h", pin=0x90)
    m, was = go(0, "pinned Off: none", pin=0xFF)
    check(not m.mixwr, "pinned Off: the mixer not written")
    for ident in (0x00, 0xFF, 0x11, 0x40):
        m, was = go(0, "DFh = %02Xh: not this chip" % ident, ident=ident)
        check(not m.mixwr, "DFh = %02Xh: the mixer not written" % ident)
    m, was = go(0, "an SB Pro's mixer: not asked", kind=2)
    check(not m.mixwr, "an SB Pro's mixer: not written")
    m, was = go(0, "no mixer: not asked", kind=0)
    for reg in (0xCC, 0xCD, 0xCA):
        m, was = go(0, "%02Xh does not take: none" % reg, stuck=(reg,))
        check(m.mix == was, "%02Xh does not take: all put back" % reg)
    print("als100: the MPU-401 switched on, found, refused and undone")


def nop(image, syms, lo, hi, needle, what):
    """The CALL that follows NEEDLE between two labels, taken out."""
    b = bytearray(image)
    at = bytes(b[syms[lo]:syms[hi]]).index(needle) + syms[lo] + len(needle)
    assert b[at] == 0xE8, what + " moved"
    b[at:at + 3] = b"\x90\x90\x90"
    return bytes(b)


def main():
    syms = os88drvsym.symbols("sound.bin")
    with open(os88build.at("build/sound.bin"), "rb") as f:
        image = f.read()
    nofm = nop(image, syms, "opl_kind_probe", "opl_init", b"\xB8\x01\x05",
               "the probe's NEW write")
    nompu = nop(image, syms, "mpu_find", "mpu_probe", b"\xB8\x01\xCA",
                "the MPU's enable")
    if "--break-fm" in sys.argv:
        image = nofm
    if "--break-mpu" in sys.argv:
        image = nompu
    fm_cases(image, syms)
    mpu_cases(image, syms)
    if not [a for a in sys.argv if a.startswith("--break")]:
        for bad, cases, what in ((nofm, fm_cases, "--break-fm"),
                                 (nompu, mpu_cases, "--break-mpu")):
            kept, essaux.QUIET = list(essaux.FAILS), True
            cases(bad, syms)
            n = len(essaux.FAILS) - len(kept)
            essaux.QUIET, essaux.FAILS[:] = False, kept
            check(n > 0, what + "'s driver fails")
            print("als100: %s failed %d assertions, as it must" % (what, n))
    print("als100: %d checks, %d failed (scripted ports; no physical card)"
          % (essaux.CHECKS, len(essaux.FAILS)))
    return bool(essaux.FAILS)


if __name__ == "__main__":
    sys.exit(main())
