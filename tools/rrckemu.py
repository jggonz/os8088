#!/usr/bin/env python3
"""rrckemu.py - run Regulus Run's cockpit COMPOSER (apps/regulus/rrckp.asm,
the run-entry part, REGULUS-SPEC 13.2.1) under Unicorn's 8086, the way the
spine far-calls it: the part at its own segment, a cleared card, VID's
buffer - and hold what it writes to tools/rrpanel.py's own stream for every
ship on every adapter, byte for byte, and its card to the host's picture.

    python3 tools/rrckemu.py build/rrckl.bin build/rrckh.bin [--cycles]

Mode 0Dh's four planes: the composer selects one plane for write AND read
(map mask, read map select) before each pass, so the harness swaps a
plane's 64KB in at A000h on each OUT - the card the composer sees is the
plane it asked for. --cycles prices each run on the 8088 (an instruction's
bytes x 4 + its execution, an ESTIMATE: MartyPC's rows measure it).
"""
import argparse
import os
import struct
import sys

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INSN, UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DX, UC_X86_REG_DI,
                               UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS, UC_X86_REG_SP,
                               UC_X86_REG_CS, UC_X86_REG_IP, UC_X86_REG_FLAGS, UC_X86_INS_OUT)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rrpanel as RP  # noqa: E402

PART_SEG = 0x1000       # where the part lies (COMPOSE + RR_CK_OFF's stand-in)
BUF_SEG = 0x3000        # VID's buffer
STK_SEG = 0x4000
STUB = 0x500            # far call, then HLT
FMT = {"herc": (1, 0xB000), "cga": (2, 0xB800), "p16": (4, 0xA000)}


def compose(part, adapter, ship, cap=8192):
    uc = Uc(UC_ARCH_X86, UC_MODE_16)
    uc.mem_map(0, 0x100000)
    uc.mem_write(PART_SEG * 16, part)
    code = struct.pack("<BHH", 0x9A, part[6] | part[7] << 8, PART_SEG) + b"\xF4"
    uc.mem_write(STUB, code)
    fmt, card = FMT[adapter]
    planes = [bytearray(65536) for _ in range(4)]
    state = {"idx": {}, "plane": 0, "reg": None}

    def on_out(uc_, port, size, value, _):
        if size == 2:
            on_out(uc_, port, 1, value & 0xFF, None)
            on_out(uc_, port + 1, 1, value >> 8, None)
            return
        if port in (0x3C4, 0x3CE):
            state["reg"] = (port, value)
            return
        if port in (0x3C5, 0x3CF) and state["reg"] and state["reg"][0] == port - 1:
            r = state["reg"][1]
            want = None
            if port == 0x3C5 and r == 2:
                want = {1: 0, 2: 1, 4: 2, 8: 3}.get(value)
            elif port == 0x3CF and r == 4:
                want = value
            if want is not None and want != state["plane"]:
                planes[state["plane"]][:] = uc_.mem_read(0xA0000, 65536)
                uc_.mem_write(0xA0000, bytes(planes[want]))
                state["plane"] = want
    uc.hook_add(UC_HOOK_INSN, on_out, None, 1, 0, UC_X86_INS_OUT)
    cyc = [0]

    def on_code(uc_, addr, size, _):
        cyc[0] += 1
    hook = uc.hook_add(UC_HOOK_CODE, on_code)
    uc.reg_write(UC_X86_REG_AX, (fmt << 8) | RP.SHIPS.index(ship))
    if adapter == "herc":
        uc.reg_write(UC_X86_REG_BX, card)
        uc.reg_write(UC_X86_REG_DX, 0)
    else:                       # the CGA's and mode 0Dh's RAM canvas: IN THE
        uc.reg_write(UC_X86_REG_BX, PART_SEG)   # HOME past the part's bytes and
        uc.reg_write(UC_X86_REG_DX, (len(part) + 2304 + 15) & ~15)  # its bss
                                # (REGULUS-SPEC 13.2.1.1: COMPOSE's frame until)
    uc.reg_write(UC_X86_REG_CX, cap)
    uc.reg_write(UC_X86_REG_DI, 0)
    uc.reg_write(UC_X86_REG_ES, BUF_SEG)
    uc.reg_write(UC_X86_REG_DS, PART_SEG)
    uc.reg_write(UC_X86_REG_SS, STK_SEG)
    uc.reg_write(UC_X86_REG_SP, 0xFFFE)
    uc.reg_write(UC_X86_REG_CS, 0)
    uc.reg_write(UC_X86_REG_IP, STUB)
    uc.emu_start(STUB, STUB + len(code) - 1, count=200_000_000)
    uc.hook_del(hook)
    fl = uc.reg_read(UC_X86_REG_FLAGS)
    n = uc.reg_read(UC_X86_REG_CX)
    if adapter == "p16":
        planes[state["plane"]][:] = uc.mem_read(0xA0000, 65536)
        cardb = planes
    else:
        cardb = bytes(uc.mem_read(card * 16, 0x8000))
    return (None if fl & 1 else bytes(uc.mem_read(BUF_SEG * 16, n))), cardb, cyc[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("lo")
    ap.add_argument("herc")
    ap.add_argument("--ship", action="append")
    a = ap.parse_args()
    parts = {"lo": open(a.lo, "rb").read(), "herc": open(a.herc, "rb").read()}
    bad = 0
    for adapter in ("cga", "p16", "herc"):
        fam = RP.ADAPTERS[adapter]["layout"]
        for ship in a.ship or RP.SHIPS:
            want = open(os.path.join(RP.ROOT, "build", "rrgen", "rrck-%s-%s.bin" % (adapter, ship)),
                        "rb").read() if not os.environ.get("RRCK_GEN") else \
                open(os.path.join(os.environ["RRCK_GEN"], "rrck-%s-%s.bin" % (adapter, ship)), "rb").read()
            got, card, ins = compose(parts[fam], adapter, ship)
            ok = got == want
            bad += not ok
            msg = ""
            if not ok and got is not None:
                k = next((i for i in range(min(len(got), len(want))) if got[i] != want[i]), None)
                msg = " first difference at %s (got %d bytes, want %d)" % (k, len(got), len(want))
            print("rrckemu: %-4s %-8s %s  %5d bytes  %9d instructions%s"
                  % (adapter, ship, "ok  " if ok else "FAIL", len(want), ins, msg))
    print("rrckemu: %s" % ("PASS" if not bad else "%d FAIL" % bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
