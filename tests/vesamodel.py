#!/usr/bin/env python3
"""VESA.DRV's own code against a MODEL of a VBE card no emulator here has.

    python3 tests/vesamodel.py [offer|...]

QEMU's and Bochs's VBE report one window, readable and writable, 64KB, at
A000h, and that is the only card this project can boot. Every refusal in
VESA.DRV's mode filter (SPEC.md 120.2.2, 120.11) is therefore invisible to
every other row. This one assembles drivers/vesa/vesa.asm AS IT SHIPS and
runs routines of it under an x86 core (unicorn) over a model of the card's
mode information block and of 4F05h's bank register, the way tests/picomem.py
does for the PicoMEM.

  offer  vx_offer against a mode information block built field by field:
         the window attributes (SPEC.md 120.11.1: exists, READABLE, writable
         must all be set - a split-window card's write-only window A is not
         offered), the window size, segment and granularity, the depth and
         model, and the geometry. One good block is offered; each field then
         broken alone is refused.

Broken on purpose (each measured): taking the readable bit out of vx_offer's
mask (`and al, 0x05 / cmp al, 0x05`, the old test) makes the "window A not
readable" cases FAIL - the mode is offered.

Needs nasm and the `unicorn` Python module (pip install unicorn).
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INSN, \
        UC_HOOK_INTR
    from unicorn.x86_const import UC_X86_REG_SP, UC_X86_REG_CS, \
        UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS, UC_X86_REG_AX, \
        UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DX, UC_X86_REG_SI, \
        UC_X86_REG_DI, UC_X86_REG_BP
except ImportError:
    print("SKIP: the unicorn module is not installed (pip install unicorn)")
    sys.exit(0)

SEG = 0x1000                    # the image's CS=DS=ES=SS: org 0 at SEG:0
BASE = SEG << 4
FAILS = []


def check(cond, what):
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond:
        FAILS.append(what)


def assemble(tmp):
    mapf = os.path.join(tmp, "vesa.map")
    out = os.path.join(tmp, "vesa.bin")
    wrap = os.path.join(tmp, "vesa_w.asm")
    with open(wrap, "w") as f:
        f.write("[map symbols %s]\n%%include \"%s\"\n"
                % (mapf, os.path.join(ROOT, "drivers", "vesa", "vesa.asm")))
    subprocess.run(["nasm", "-f", "bin", "-w+error",
                    "-I", os.path.join(ROOT, "drivers") + "/",
                    "-I", os.path.join(ROOT, "apps") + "/",
                    "-I", os.path.join(ROOT, "kernel") + "/",
                    "-o", out, wrap], check=True)
    syms = {}
    for line in open(mapf):
        m = re.match(r"\s*([0-9A-F]+)\s+([0-9A-F]+)\s+(\S+)\s*$", line)
        if m:
            syms[m.group(3)] = int(m.group(2), 16)
    return open(out, "rb").read(), syms


class Card:
    """The driver image in memory with CS=DS=ES=SS=SEG, and a way to call a
    near routine of it and read its state back."""

    def __init__(self, image, syms):
        self.syms = syms
        self.mu = Uc(UC_ARCH_X86, UC_MODE_16)
        self.mu.mem_map(0, 0x200000)
        self.mu.mem_write(BASE, image)
        self.mu.hook_add(UC_HOOK_INTR, lambda uc, n, ud: None)

    def call(self, name, **regs):
        mu = self.mu
        for r in (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS):
            mu.reg_write(r, SEG)
        sp = 0xFF00
        stop = 0xFFF0               # a `hlt` the routine's `ret` lands on
        mu.mem_write(BASE + stop, b"\xf4")
        mu.mem_write(BASE + sp, stop.to_bytes(2, "little"))
        mu.reg_write(UC_X86_REG_SP, sp)
        for k, v in regs.items():
            mu.reg_write({"ax": UC_X86_REG_AX, "bx": UC_X86_REG_BX,
                          "cx": UC_X86_REG_CX, "dx": UC_X86_REG_DX,
                          "si": UC_X86_REG_SI, "di": UC_X86_REG_DI,
                          "bp": UC_X86_REG_BP}[k], v)
        mu.emu_start(BASE + self.syms[name], BASE + stop, count=2_000_000)

    def b(self, name, off=0):
        return self.mu.mem_read(BASE + self.syms[name] + off, 1)[0]

    def w(self, name, off=0):
        return int.from_bytes(
            self.mu.mem_read(BASE + self.syms[name] + off, 2), "little")

    def put(self, name, data, off=0):
        self.mu.mem_write(BASE + self.syms[name] + off, bytes(data))


# --- the mode information block ------------------------------------------------
def minfo(**kw):
    """A good 1024x768x8 block, with any field overridden."""
    f = dict(attr=0x009B, wina=0x07, gran=64, wsize=64, sega=0xA000,
             bpsl=1024, x=1024, y=768, bpp=8, model=4)
    f.update(kw)
    blk = bytearray(256)

    def w(o, v):
        blk[o:o + 2] = int(v).to_bytes(2, "little")
    w(0, f["attr"])
    blk[2] = f["wina"]
    w(4, f["gran"])
    w(6, f["wsize"])
    w(8, f["sega"])
    w(16, f["bpsl"])
    w(18, f["x"])
    w(20, f["y"])
    blk[25] = f["bpp"]
    blk[27] = f["model"]
    return bytes(blk)


def offered(card, mode=0x105, **kw):
    card.put("vx_minfo", minfo(**kw))
    card.put("vx_nmodes", b"\x00")
    card.call("vx_offer", cx=mode)
    return card.b("vx_nmodes")


def leg_offer(card):
    check(offered(card) == 1, "a good 1024x768x8 block is offered")
    check(offered(card, wina=0x07, bpp=16, model=6, bpsl=2048) == 1,
          "a good 1024x768x16 block is offered")
    # SPEC.md 120.11.1: window A exists + readable + writable, all three
    for wina, what in ((0x05, "not readable (write-only: a split-window card)"),
                       (0x03, "not writable"),
                       (0x01, "exists only"),
                       (0x06, "does not exist"),
                       (0x00, "absent")):
        check(offered(card, wina=wina) == 0,
              "window A attributes %02Xh (%s) is refused" % (wina, what))
    check(offered(card, wina=0x0F) == 1,
          "window A attributes 0Fh (extra bits: relocatable) is offered")
    # the rest of the filter, each field broken alone
    check(offered(card, wsize=32) == 0, "a 32KB window is refused")
    check(offered(card, gran=48) == 0, "a granularity that is not a power of "
          "two is refused")
    check(offered(card, gran=32) == 1, "a 32KB granularity is offered")
    check(offered(card, attr=0x0083) == 0, "a text mode (no graphics bit) "
          "is refused")
    check(offered(card, x=1028) == 0, "a width off the 8px grid is refused")
    check(offered(card, bpsl=512) == 0, "a stride shorter than a row is "
          "refused")


def main():
    which = sys.argv[1:] or ["offer"]
    with tempfile.TemporaryDirectory() as tmp:
        image, syms = assemble(tmp)
    card = Card(image, syms)
    if "offer" in which:
        print("leg offer")
        leg_offer(card)
    if FAILS:
        print("FAIL: %d check(s)" % len(FAILS))
        sys.exit(1)
    print("vesamodel: ok")


if __name__ == "__main__":
    main()
