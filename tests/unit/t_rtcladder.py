#!/usr/bin/env python3
"""SPEC.md 37.90-37.90.2: run the BUILT clock ladder against modelled XT clock cards.

No emulator in this tree models the later AST SixPakPlus, whose clock sits
behind an index latch (register number OUT to 2C0h, data through 2C1h), and
86Box's `a6pak` is the original direct-mapped card. So this row lifts the
assembled code out of build/kernel-full.bin by build/kernel.map - `.boot3`'s
`clk_probe` and CTRL.DRV's `clk_rtc_write` - and executes it under Unicorn
with every IN and OUT answered by a Python model of the card:

  ns-direct      the original SixPakPlus: MM58167, register n at 2C0h + n
  ns-latch       the later board with its National MM58167 (ASTCLOCK type 1);
                 the register image is the field card's own RTCPROB2 dump
  ns-latch-flat  the same with a scrambled date: claimed on the fallback (FEh)
  rp-latch       the later board with a Ricoh RP5C15 (ASTCLOCK type 2), whose
                 MODE register reads 0 (AST TB-0143)
  latch-empty    the latch with no chip in the socket
  empty-float    nothing at 2C0h, the bus holding the last byte driven
  empty-high     nothing at 2C0h, the bus pulled up to FFh
  rp-direct      a Toshiba-style RP5C01 at 2C0h and no BIOS that reads it

and checks the tier claimed, the date committed, the probe's debug step, that
nothing was written where nothing may be, and - for the three chips - that a
Date/Time set through CTRL.DRV lands on the chip in ASTCLOCK's conventions.

If OS88_ASTCLOCK names a copy of AST's ASTCLOCK.COM v1.21 (it is not in the
tree), the row also RUNS it against each chip after our write and checks that
it hands DOS the date and time we set: the reference reading our bytes.
"""
import os
import pathlib
import re
import struct
import sys

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INSN, UC_HOOK_INTR, UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_INS_IN, UC_X86_INS_OUT, UC_X86_REG_AX,
    UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DX, UC_X86_REG_SI, UC_X86_REG_DI,
    UC_X86_REG_SP, UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS,
    UC_X86_REG_EFLAGS, UC_X86_REG_IP)

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import os88build                                  # noqa: E402


def built(name):
    """build/NAME in the run's tree (os88build.at); $OS88_BUILD points the
    row at another tree whole - main's, to watch it go red there."""
    if os.environ.get("OS88_BUILD"):
        return pathlib.Path(os.environ["OS88_BUILD"]) / name
    p = pathlib.Path(os88build.at("build/" + name))
    return p if p.is_absolute() else ROOT / p
KSEG, B3SEG, MODSEG, STKSEG = 0x0060, 0x3000, 0x4000, 0x7000
STOP = 0xFFF0                     # a near return lands here: the run is over
FAILS = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILS.append(what)


# --- the built kernel, by its own map ---------------------------------------
def load_map():
    secs, cur = {}, None
    for line in open(built("kernel.map")):
        m = re.match(r"---- Section (\S+)", line)
        if m:
            cur = m.group(1)
            continue
        m = re.match(r"\s+([0-9A-F]+)\s+([0-9A-F]+)\s+(\S+)$", line)
        if m and cur:
            secs.setdefault(cur, {})[m.group(3)] = (int(m.group(1), 16), int(m.group(2), 16))
    summ = {}
    for line in open(built("kernel.map")):
        m = re.match(r"\s*([0-9A-F]+)\s+([0-9A-F]+)\s+([0-9A-F]+)\s+([0-9A-F]+)\s+(progbits|nobits)\s+(\S+)", line)
        if m:
            summ[m.group(6)] = tuple(int(m.group(i), 16) for i in range(1, 5)) + (m.group(5),)
    return secs, summ


SECS, SUMM = load_map()
IMAGE = built("kernel-full.bin").read_bytes()


def sym(name):
    for sec, d in SECS.items():
        if name in d:
            return sec, d[name][1]
    raise SystemExit("t_rtcladder: %s is not in %s" % (name, built("kernel.map")))


def section(name):
    vstart, start, stop, length, kind = SUMM[name]
    return vstart, IMAGE[start:start + length] if kind == "progbits" else bytes(length)


# --- the bus ------------------------------------------------------------------
class Bus:
    """IN/OUT: a card answers its ports; anything else floats - to the last
    byte driven (an XT's data bus holds it) or to FFh (pulled up)."""

    def __init__(self, card=None, pullup=False):
        self.card, self.pullup, self.last = card, pullup, 0x00
        self.writes = []          # (port, value) for every OUT

    def inp(self, port):
        v = self.card.inp(port, self) if self.card else None
        if v is None:
            v = 0xFF if self.pullup else self.last
        self.last = v
        return v

    def out(self, port, value):
        self.writes.append((port, value))
        self.last = value
        if self.card:
            self.card.out(port, value, self)


class MM58167:
    """The National part: 32 registers, BCD counters, absent nibbles read 0."""

    def __init__(self, regs):
        self.r = list(regs) + [0] * (32 - len(regs))

    def read(self, n):
        n &= 0x1F
        if n in (0x00, 0x08):
            return self.r[n] & 0xF0
        if n == 0x0D:
            return self.r[n] & 0x0F
        if n == 0x05:
            return self.r[n] & 0x07
        if n in (0x10, 0x14):
            return 0x00
        if n > 0x0F:
            return 0xFF
        return self.r[n]

    def write(self, n, v):
        n &= 0x1F
        if n == 0x12 and v == 0xFF:
            for i in range(8):
                self.r[i] = 0
            self.r[5] = self.r[6] = self.r[7] = 1
        elif n == 0x13 and v == 0xFF:
            for i in range(8, 16):
                self.r[i] = 0
        elif n < 0x10:
            mask = {0x00: 0xF0, 0x05: 0x07, 0x08: 0xF0, 0x0D: 0x0F}.get(n, 0xFF)
            self.r[n] = v & mask


class NSDirect:
    def __init__(self, chip):
        self.chip = chip

    def inp(self, port, bus):
        return self.chip.read(port - 0x2C0) if 0x2C0 <= port <= 0x2DF else None

    def out(self, port, v, bus):
        if 0x2C0 <= port <= 0x2DF:
            self.chip.write(port - 0x2C0, v)


class Latch:
    """The later SixPakPlus: a write-only register latch at 2C0h, data through
    2C1h, the buffer driving FFh on the rest of 2C0h-2C7h (RTCPROBE's field
    reading). CHIP None is an empty socket: 2C1h floats."""

    def __init__(self, chip):
        self.chip, self.idx = chip, 0

    def inp(self, port, bus):
        if port == 0x2C1:
            return self.chip.read(self.idx) if self.chip else None
        return 0xFF if 0x2C0 <= port <= 0x2C7 else None

    def out(self, port, v, bus):
        if port == 0x2C0:
            self.idx = v
        elif port == 0x2C1 and self.chip:
            self.chip.write(self.idx, v)


class RP5C15:
    """The Ricoh part behind AST's latch: 4-bit registers, two pages, the high
    nibble undefined, and MODE (0Dh) reading 0 on this board (TB-0143)."""

    def __init__(self, p0, p1, mode=0x08):
        self.p = [list(p0) + [0] * (13 - len(p0)), list(p1) + [0] * (13 - len(p1))]
        self.mode, self.writes = mode, []

    def read(self, n):
        n &= 0x0F
        v = 0 if n >= 0x0D else self.p[self.mode & 1][n]
        return 0xA0 | v           # high nibble: noise the code must mask

    def write(self, n, v):
        n, v = n & 0x0F, v & 0x0F
        self.writes.append((n, v))
        if n == 0x0D:
            self.mode = v
        elif n < 0x0D:
            self.p[self.mode & 1][n] = v


class RPDirect:
    def __init__(self, chip):
        self.chip = chip

    def inp(self, port, bus):
        return (self.chip.read(port - 0x2C0) & 0x0F | 0xF0) if 0x2C0 <= port <= 0x2CF else None

    def out(self, port, v, bus):
        if 0x2C0 <= port <= 0x2CF:
            self.chip.write(port - 0x2C0, v)


# --- the machine ----------------------------------------------------------------
def machine(bus):
    mu = Uc(UC_ARCH_X86, UC_MODE_16)
    mu.mem_map(0, 0x100000)
    vs, data = section(".text")
    mu.mem_write(KSEG * 16 + vs, data)
    vs, data = section(".boot3")
    mu.mem_write(B3SEG * 16 + vs, data)
    for s in (".modc", ".modu"):
        vs, data = section(s)
        mu.mem_write(MODSEG * 16 + vs, data)

    def inp(uc, port, size, user):
        assert size == 1, "a word IN at %x" % port
        return bus.inp(port)

    def out(uc, port, size, value, user):
        assert size == 1, "a word OUT at %x" % port
        bus.out(port, value & 0xFF)

    def intr(uc, n, user):
        # An XT BIOS: int 1Ah knows AH=00h/01h and IRETs from anything else,
        # flags and registers as the caller left them.
        if n != 0x1A:
            raise SystemExit("t_rtcladder: unexpected int %02Xh" % n)

    mu.hook_add(UC_HOOK_INSN, inp, None, 1, 0, UC_X86_INS_IN)
    mu.hook_add(UC_HOOK_INSN, out, None, 1, 0, UC_X86_INS_OUT)
    mu.hook_add(UC_HOOK_INTR, intr)
    return mu


def bss(mu, name, n=1):
    sec, off = sym(name)
    return mu.mem_read(KSEG * 16 + off, n)


def poke(mu, name, data):
    sec, off = sym(name)
    mu.mem_write(KSEG * 16 + off, bytes(data))


def call(mu, seg, name):
    sec, off = sym(name)
    mu.reg_write(UC_X86_REG_SS, STKSEG)
    mu.reg_write(UC_X86_REG_SP, 0xFFFE - 2)
    mu.mem_write(STKSEG * 16 + 0xFFFC, struct.pack("<H", STOP))
    for r, v in ((UC_X86_REG_DS, KSEG), (UC_X86_REG_ES, KSEG), (UC_X86_REG_CS, seg)):
        mu.reg_write(r, v)
    mu.reg_write(UC_X86_REG_EFLAGS, 0x202)
    mu.emu_start(seg * 16 + off, seg * 16 + STOP, count=2_000_000)
    return mu.reg_read(UC_X86_REG_EFLAGS) & 1


def probe(bus):
    """clk_probe exactly as clk_init leaves the machine for it."""
    mu = machine(bus)
    poke(mu, "clk_year", struct.pack("<H", 2026))
    poke(mu, "clk_day", bytes([4, 7]))         # 4 July, clk_init's fallback
    cf = call(mu, B3SEG, "clk_probe")
    st = {k: bss(mu, k)[0] for k in ("clk_tier", "clk_dbg_step", "clk_dbg_sig",
                                     "clk_hour", "clk_min", "clk_sec", "clk_day", "clk_mon")}
    st["year"] = struct.unpack("<H", bss(mu, "clk_year", 2))[0]
    st["cf"] = cf
    return mu, st


def setclock(mu, y, mo, d, h, mi, s):
    poke(mu, "clk_year", struct.pack("<H", y))
    poke(mu, "clk_mon", [mo])
    poke(mu, "clk_day", [d])
    poke(mu, "clk_hour", [h])
    poke(mu, "clk_min", [mi])
    poke(mu, "clk_sec", [s])
    poke(mu, "clk_rtc", [1])
    call(mu, MODSEG, "clk_rtc_write")


def bcd(v):
    return (v // 10) << 4 | v % 10


def dt(st):
    return "%04d-%02d-%02d %02d:%02d:%02d" % (st["year"], st["clk_mon"], st["clk_day"],
                                              st["clk_hour"], st["clk_min"], st["clk_sec"])


# --- ASTCLOCK itself, when a copy is to hand ---------------------------------
def astclock(card):
    path = os.environ.get("OS88_ASTCLOCK")
    if not path:
        return None
    code = open(path, "rb").read()
    bus = Bus(card)
    mu = Uc(UC_ARCH_X86, UC_MODE_16)
    mu.mem_map(0, 0x100000)
    seg = 0x2000
    mu.mem_write(seg * 16 + 0x100, code)
    mu.mem_write(seg * 16, b"\xCD\x20")       # PSP:0 = int 20h
    mu.mem_write(seg * 16 + 0x80, b"\x00\x0D")
    got = {}

    def inp(uc, port, size, user):
        return bus.inp(port)

    def out(uc, port, size, value, user):
        bus.out(port, value & 0xFF)

    def intr(uc, n, user):
        ax = uc.reg_read(UC_X86_REG_AX)
        ah = ax >> 8
        if n == 0x21 and ah == 0x30:
            uc.reg_write(UC_X86_REG_AX, 0x1E03)          # DOS 3.30
        elif n == 0x21 and ah == 0x2D:
            cx, dx = uc.reg_read(UC_X86_REG_CX), uc.reg_read(UC_X86_REG_DX)
            got["time"] = (cx >> 8, cx & 0xFF, dx >> 8)
            uc.reg_write(UC_X86_REG_AX, ax & 0xFF00)
        elif n == 0x21 and ah == 0x2B:
            cx, dx = uc.reg_read(UC_X86_REG_CX), uc.reg_read(UC_X86_REG_DX)
            got["date"] = (cx, dx >> 8, dx & 0xFF)
            uc.reg_write(UC_X86_REG_AX, ax & 0xFF00)
        elif n == 0x21 and ah == 0x09:
            pass
        elif (n == 0x21 and ah == 0x4C) or n == 0x20:
            uc.emu_stop()
        else:
            raise SystemExit("t_rtcladder: ASTCLOCK asked int %02Xh AH=%02Xh" % (n, ah))

    mu.hook_add(UC_HOOK_INSN, inp, None, 1, 0, UC_X86_INS_IN)
    mu.hook_add(UC_HOOK_INSN, out, None, 1, 0, UC_X86_INS_OUT)
    mu.hook_add(UC_HOOK_INTR, intr)
    for r in (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS):
        mu.reg_write(r, seg)
    mu.reg_write(UC_X86_REG_SP, 0xFFFE)
    mu.mem_write(seg * 16 + 0xFFFE, b"\x00\x00")
    mu.emu_start(seg * 16 + 0x100, 0, count=3_000_000)
    return got


# --- the cases ----------------------------------------------------------------
FIELD = [0x50, 0x78, 0x36, 0x26, 0x00, 0x01, 0x01, 0x12,   # RTCPROB2, 1 Dec 2026
         0x00, 0x0B, 0x2E, 0xDE, 0x00, 0x0A, 0x00, 0x00]
DIRECT = [0x40, 0x23, 0x13, 0x58, 0x17, 0x02, 0x30, 0x11,  # 30 Nov 2026 17:58:13
          0x00, 0x0B, 0x2E, 0xDE, 0x00, 0x00, 0x2E, 0x00]


def rp_regs(y, mo, d, h, mi, s, dow):
    off = y - 1980
    return [s % 10, s // 10, mi % 10, mi // 10, h % 10, h // 10, dow,
            d % 10, d // 10, mo % 10, mo // 10, off % 10, off // 10]


def rp_page1(y):
    p = [0] * 13
    p[2], p[7], p[0x0A], p[0x0B] = 0x0D, 0x0E, 1, (y - 1980) & 3
    return p


def writes_in(bus, lo, hi):
    return [(p, v) for p, v in bus.writes if lo <= p <= hi]


def main():
    print("== t_rtcladder: %s" % built("kernel-full.bin"))
    new = (2027, 11, 3, 4, 5, 6)                         # the set we push back: a
                                                         # month whose BCD is not its binary

    # 1. the original card
    chip = MM58167(DIRECT)
    bus = Bus(NSDirect(chip))
    mu, st = probe(bus)
    print("ns-direct: tier %d step %02X %s" % (st["clk_tier"], st["clk_dbg_step"], dt(st)))
    check(st["clk_tier"] == 2 and st["clk_dbg_step"] == 0xFF, "direct MM58167 claimed as tier 2, every gate passed")
    check(dt(st) == "2026-11-30 17:58:13", "...and its date committed")
    check(chip.r[0x0D] == 0x00 and chip.r[0x08] == 0x00, "...its scratch bytes restored")
    setclock(mu, *new)
    check(chip.r[2:8] == [0x06, 0x05, 0x04, 0x04, 0x03, 0x11], "a set writes the counters BCD (DOW 4 = Wednesday)")
    check(chip.r[9] == 11 and chip.r[0x0A] == 47 and chip.r[0x0B] == 0xDE and chip.r[0x0E] == 47,
          "...the month shadow BINARY, the year both ways, the magic")
    ref = astclock(NSDirect(chip))
    if ref is not None:
        check(ref.get("date") == (2027, 11, 3) and ref.get("time") == (4, 5, 6),
              "ASTCLOCK reads our direct write back as 2027-11-03 04:05:06 (%s)" % ref)

    # 2. the field card: the later board, National behind the latch
    chip = MM58167(FIELD)
    bus = Bus(Latch(chip))
    mu, st = probe(bus)
    print("ns-latch: tier %d step %02X sig %02X %s" % (st["clk_tier"], st["clk_dbg_step"], st["clk_dbg_sig"], dt(st)))
    check(st["clk_tier"] == 5 and st["clk_dbg_step"] == 0xFF, "latched MM58167 claimed as tier 5, every gate passed")
    check(dt(st) == "2026-12-01 00:26:36", "...the field card's own register dump reads as 1 Dec 2026 00:26:36")
    check(chip.r[0x0D] == 0x0A and chip.r[0x08] == 0x00, "...0Dh and 08h as they were")
    check(not writes_in(bus, 0x2C2, 0x2DF), "...and nothing written past the data port")
    setclock(mu, *new)
    check(chip.r[2:8] == [0x06, 0x05, 0x04, 0x04, 0x03, 0x11] and chip.r[9] == 11 and chip.r[0x0A] == 47
          and chip.r[0x0B] == 0xDE, "a set goes through the latch in ASTCLOCK's conventions")
    ref = astclock(Latch(chip))
    if ref is not None:
        check(ref.get("date") == (2027, 11, 3) and ref.get("time") == (4, 5, 6),
              "ASTCLOCK (type 1) reads our latched write back (%s)" % ref)

    # 3. the latched card with nothing in its counters
    flat = list(FIELD)
    flat[5:8] = [0, 0, 0]
    chip = MM58167(flat)
    mu, st = probe(Bus(Latch(chip)))
    check(st["clk_tier"] == 5 and st["clk_dbg_step"] == 0xFE and dt(st)[:10] == "2026-07-04",
          "latched MM58167 holding no date: claimed on the fallback (tier %d step %02X %s)"
          % (st["clk_tier"], st["clk_dbg_step"], dt(st)))

    # 4. the later board's other chip: Ricoh RP5C15
    rp = RP5C15(rp_regs(2026, 12, 1, 0, 26, 36, 2), rp_page1(2026))
    bus = Bus(Latch(rp))
    mu, st = probe(bus)
    print("rp-latch: tier %d step %02X sig %02X %s" % (st["clk_tier"], st["clk_dbg_step"], st["clk_dbg_sig"], dt(st)))
    check(st["clk_tier"] == 6 and st["clk_dbg_step"] == 0xFF, "latched RP5C15 claimed as tier 6")
    check(dt(st) == "2026-12-01 00:26:36", "...its digits read in ASTCLOCK's year - 1980")
    check(rp.mode == 0x08, "...and its timer left RUNNING on page 0 (MODE %02Xh)" % rp.mode)
    check(not [w for w in rp.writes if w[0] != 0x0D], "...the probe wrote nothing but MODE")
    setclock(mu, *new)
    check(rp.p[0] == rp_regs(2027, 11, 3, 4, 5, 6, 3), "a set writes every page-0 digit (%s)" % rp.p[0])
    check(rp.p[1][0x0B] == 3 and rp.p[1][0x0A] == 1 and rp.p[1][2] == 0x0D and rp.p[1][7] == 0x0E,
          "...the leap counter, 24-hour kept, ASTCLOCK's D/E mark")
    check(rp.mode == 0x08, "...and the timer back on (MODE %02Xh)" % rp.mode)
    ref = astclock(Latch(rp))
    if ref is not None:
        check(ref.get("date") == (2027, 11, 3) and ref.get("time") == (4, 5, 6),
              "ASTCLOCK (type 2) reads our Ricoh write back (%s)" % ref)

    # 5. the latch, no chip
    bus = Bus(Latch(None))
    mu, st = probe(bus)
    check(st["clk_tier"] == 0, "latch with an empty socket: no clock (step %02X)" % st["clk_dbg_step"])
    check(not writes_in(bus, 0x2C2, 0x2DF), "...and nothing written past the data port")

    # 6./7. no card at all
    for name, pull in (("empty-float", False), ("empty-high", True)):
        bus = Bus(None, pullup=pull)
        mu, st = probe(bus)
        w = writes_in(bus, 0x2C0, 0x2DF)
        check(st["clk_tier"] == 0, "%s: no clock (step %02X)" % (name, st["clk_dbg_step"]))
        if pull:
            check(all(p in (0x2C0, 0x2C1) for p, v in w), "...writes only reach 2C0h/2C1h (%d)" % len(w))
        else:
            check(not w, "...and 2C0h-2DFh never written")

    # 8. a Toshiba-style RP5C01 at 2C0h, BIOS blind to it
    rpd = RP5C15(rp_regs(2026, 12, 1, 0, 26, 36, 2), [0] * 13)
    bus = Bus(RPDirect(rpd))
    mu, st = probe(bus)
    check(st["clk_tier"] == 0, "direct RP5C01 with no BIOS reference: not claimed (step %02X)" % st["clk_dbg_step"])
    check(not writes_in(bus, 0x2C0, 0x2CF), "...and never written")

    print("t_rtcladder: %s" % ("FAIL - %d" % len(FAILS) if FAILS else "ok"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
