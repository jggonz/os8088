#!/usr/bin/env python3
"""walljit: WALL.DRV's COMPILED ROW, run on a host x86 and held to a model
(SPEC.md 136.6, 136.11).

`wl_jit` writes machine code into `wl_code` for each piece of the ground it is
asked to lay (136.6: the Map Mask on each plane, the masked edges that exist,
the interior as straight-line `movsw`s or `stosw`s, then gfx_nextrow's step);
`wl_pass` runs it. A wrong byte in that generator is a wallpaper with the
right tile in the wrong place, and only on the pieces whose edges and spans
the picture of the day does not exercise. So this row assembles the routines
EXACTLY as kernel/wallmod.inc carries them (cut out between `wl_pass`'s
banner and `wl_t_xchg`), loads them under unicorn at 16-bit real mode, and
for every (k0 = the bit phase, span, left mask, right mask) on a planar
display (four planes, the OUTs the code emits hooked and the VGA's Map Mask
and Read Map modelled: a read with the wrong Read Map is an assertion), on a
CGA and on a Hercules (the bank step and wrap), compares every byte of the
destination with a reference model that paints the tile at the phase.

    python3 tests/walljit.py            # 6,048 runs, about 5 minutes
    WALLJIT_QUICK=1 python3 tests/walljit.py     # 3 spans, ~10 s

RED ARM (VERIFIED TO FAIL): WALLJIT_RED=1 makes the MODEL take the tile one
pixel-byte phase off (`(k0 + b + 1) & 7`), which the generated code does not
do - every run goes red.
"""
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from unicorn import *
from unicorn.x86_const import *
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "kernel", "wallmod.inc")
QUICK = bool(os.environ.get("WALLJIT_QUICK"))
RED = bool(os.environ.get("WALLJIT_RED"))
TMP = tempfile.mkdtemp(prefix="walljit")
L = open(SRC).read().split("\n")
s = [i for i, l in enumerate(L) if l.startswith("; wl_pass - a piece")][0] - 1
e = [i for i, l in enumerate(L) if l.startswith("wl_t_xchg:")][0] + 1
body = "\n".join(L[s:e])
asm = f"""cpu 8086
bits 16
org 0
WL_RS equ 9
WL_PS equ 64*9
WL_FMAX equ 2580
VGA_GC equ 0x3CE
    call wl_jit
    hlt
    call wl_pass
    hlt
{body}
align 2
wl_tb: dw 0
wl_th: dw 0
wl_r0: dw 0
wl_k0: dw 0
wl_rows: dw 0
wl_span: dw 0
wl_roff: dw 0
wl_lm: db 0
wl_rm: db 0
wl_radd: dw 0
wl_wbit: dw 0
wl_wfix: dw 0
wl_jx: db 0,0,0
wl_np: db 0
wl_jlr: db 0,0
wl_jn: dw 0
wl_pd: dw 0
wl_jrow: dw 0
wl_jh: db 0
align 16
wl_code: times WL_FMAX db 0xCC
align 16
tile: times 4*WL_PS db 0
"""
open(TMP + "/jit2.asm", "w").write(asm)
subprocess.run(["nasm", "-f", "bin", "-w+error", "-o", TMP + "/jit2.bin", "-l", TMP + "/jit2.lst", TMP + "/jit2.asm"], check=True)
bin_ = open(TMP + "/jit2.bin", "rb").read()
sym = {}
for l in open(TMP + "/jit2.lst"):
    m = re.match(r"\s*\d+\s+([0-9A-F]{8})\s+(?:\S+(?: \S+)?\s+)?(\w+):", l)
    if m: sym[m.group(2)] = int(m.group(1), 16)
CSEG, FSEG = 0x1000, 0x3000
FB = FSEG * 16
def w16(mu, a, v): mu.mem_write(a, bytes([v & 255, (v >> 8) & 255]))
mu = Uc(UC_ARCH_X86, UC_MODE_16)
mu.mem_map(0, 0x100000)
mu.mem_write(CSEG * 16, bin_)
st = {}
WIN = 0x8000
def on_out(uc, port, size, value, ud):
    assert size == 2, size
    idx, val = value & 255, value >> 8
    if port == 0x3C4 and idx == 2:
        assert val in (1, 2, 4, 8), val
        p = val.bit_length() - 1
        if st["cur"] is not None:
            st["pl"][st["cur"]] = bytearray(uc.mem_read(FB, WIN))
        uc.mem_write(FB, bytes(st["pl"][p])); st["cur"] = p; st["outs"] += 1
    elif port == 0x3CE and idx == 4:
        st["rm"] = val
    else:
        raise AssertionError("out %x %x" % (port, value))
def on_read(uc, acc, addr, size, value, ud):
    if FB <= addr < FB + WIN and st["np"] == 4:
        assert st["rm"] == st["cur"], ("read map", st["rm"], "plane", st["cur"])
mu.hook_add(UC_HOOK_INSN, on_out, None, 1, 0, UC_X86_INS_OUT)
mu.hook_add(UC_HOOK_MEM_READ, on_read, None, FB, FB + WIN)
def run(ip, stop):
    mu.reg_write(UC_X86_REG_CS, CSEG); mu.reg_write(UC_X86_REG_SS, 0x5000); mu.reg_write(UC_X86_REG_SP, 0xFFF0)
    mu.emu_start(CSEG * 16 + ip, CSEG * 16 + stop, count=5000000)
def nextrow(di, radd, wbit, wfix):
    di = (di + radd) & 0xFFFF
    if di & wbit: di = (di + wfix) & 0xFFFF
    return di
rng = random.Random(2)
configs = [("planar", 4, 80, 0, 0, 80), ("cga", 1, 0x2000, 0x4000, (80 - 0x4000) & 0xFFFF, 80),
           ("herc", 1, 0x2000, 0x8000, (90 - 0x8000) & 0xFFFF, 90)]
lmtab = [0xFF, 0x7F, 0x3F, 0x1F, 0x0F, 0x07, 0x03, 0x01]
rmtab = [0x80, 0xC0, 0xE0, 0xF0, 0xF8, 0xFC, 0xFE, 0xFF]
fails = runs = maxcode = 0
for name, np_, radd, wbit, wfix, stride in configs:
    spans = list(range(0, 22)) + [30, 41, 47, 63, 79, stride - 1]
    if QUICK:
        spans = [0, 5, 18, 47]
    for k0 in (range(8) if not QUICK else (0, 5)):
        for span in spans:
            for lmi in (0, 1, 7):
                for rmi in (0, 3, 7):
                    x1b = rng.randrange(0, stride - span)
                    th = rng.choice([1, 2, 5, 8, 33, 64]); r0 = rng.randrange(th)
                    rows = rng.choice([1, 2, 3, 7, 70]); y1 = rng.randrange(0, 4)
                    lm = lmtab[lmi]; rm = rmtab[rmi]
                    if span == 0: lm &= rm
                    t = [[[rng.randrange(256) for _ in range(8)] for _ in range(64)] for _ in range(np_)]
                    tb = bytearray()
                    for pl in t:
                        for r in pl: tb += bytes(r + [r[0]])
                    mu.mem_write(CSEG * 16 + sym["tile"], bytes(tb))
                    pl0 = [bytearray(rng.randrange(256) for _ in range(WIN)) for _ in range(4)]
                    st.update(pl=[bytearray(x) for x in pl0], cur=None if np_ == 4 else 0, rm=None, np=np_, outs=0)
                    mu.mem_write(FB, bytes(pl0[0]) + bytes(0x10000 - WIN))
                    if name == "planar": roff = y1 * 80 + x1b
                    elif name == "cga": roff = (y1 & 1) * 0x2000 + (y1 >> 1) * 80 + x1b
                    else: roff = (y1 & 3) * 0x2000 + (y1 >> 2) * 90 + x1b
                    if name != "planar":
                        mu.mem_write(FB, bytes(0x10000)); st["pl"][0] = bytearray(0x10000)
                        big = bytearray(rng.randrange(256) for _ in range(0x10000)); mu.mem_write(FB, bytes(big))
                    for k, v in (("wl_tb", sym["tile"]), ("wl_th", th), ("wl_r0", r0), ("wl_k0", k0), ("wl_rows", rows),
                                 ("wl_span", span), ("wl_roff", roff), ("wl_radd", radd), ("wl_wbit", wbit), ("wl_wfix", wfix)):
                        w16(mu, CSEG * 16 + sym[k], v)
                    mu.mem_write(CSEG * 16 + sym["wl_lm"], bytes([lm, rm]))
                    mu.mem_write(CSEG * 16 + sym["wl_code"], b"\xcc" * 2580)
                    for r in (UC_X86_REG_DS, UC_X86_REG_ES): mu.reg_write(r, CSEG)
                    mu.reg_write(UC_X86_REG_CX, np_); mu.reg_write(UC_X86_REG_EFLAGS, 0x0002)
                    run(0, 3)
                    code = bytes(mu.mem_read(CSEG * 16 + sym["wl_code"], 2580)).rstrip(b"\xcc")
                    maxcode = max(maxcode, len(code))
                    mu.reg_write(UC_X86_REG_DS, CSEG); mu.reg_write(UC_X86_REG_ES, FSEG)
                    run(4, 7)
                    if name == "planar":
                        st["pl"][st["cur"]] = bytearray(mu.mem_read(FB, WIN)); outp = st["pl"]; exp = [bytearray(x) for x in pl0]
                        assert st["outs"] == 4 * rows, (st["outs"], rows)
                    else:
                        outp = [bytearray(mu.mem_read(FB, 0x10000))]; exp = [big]
                    di = roff - x1b
                    for y in range(rows):
                        for p in range(np_):
                            tr = t[p][(r0 + y) % th]
                            for b in range(span + 1):
                                m = lm if b == 0 else (rm if b == span else 0xFF)
                                a = di + x1b + b
                                exp[p][a] = (exp[p][a] & ~m & 255) | (tr[(k0 + b + RED) & 7] & m)
                        di = nextrow(di + x1b, radd, wbit, wfix) - x1b
                    runs += 1
                    if any(bytes(outp[p]) != bytes(exp[p]) for p in range(np_)):
                        fails += 1
                        if fails < 6: print("FAIL", name, "k0", k0, "span", span, "lm %02x rm %02x" % (lm, rm), "th", th, "r0", r0, "rows", rows)
shutil.rmtree(TMP, ignore_errors=True)
print("runs", runs, "fails", fails, "max code bytes", maxcode)
if runs == 0 or fails:
    print("FAIL: %d of %d runs differ from the model" % (fails, runs))
    sys.exit(1)
print("ok")
