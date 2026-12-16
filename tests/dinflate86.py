#!/usr/bin/env python3
# =============================================================================
# os8088 - tests/dinflate86.py - apps/duke3d/di_inflate.inc, the decoder the
# Duke3D installer ships (SPEC.md 144.6), run under Unicorn's 8086 against
# Python's zlib
#
#     python3 tests/dinflate86.py
#
# tests/inflate86.py is apps/os88inflate.inc's; this is its sibling for the
# installer's own 9-bit LUT inflater, which has a different contract: DS = ES,
# its DI_INF_WS work space in DS, the stream at DS:SI of DX bytes, CX the exact
# output, each 1..16384 (one DUKE3D.Pk record). A stub assembles the shipped
# include alone with CS in a segment of its own, so a table read without its
# `cs:` reads the wrong segment, and every store outside the output and the
# work space is a failure - kern_mega faults a store through CS.
# Streams: zlib's raw DEFLATE at levels 0 (stored), 1 and 9 and with Z_FIXED,
# of text, zeros, random and skewed bytes (long codes: the slow decoder), up to
# 16KB, and streams flushed 24 times (empty stored blocks between coded ones).
# The output must be zlib's byte for byte, DI past it, SP back.
# Then a hand-built dynamic block whose code lengths put a 16 straight after a
# 17 and after an 18 - the 16 repeats the 17/18's zero, as zlib reads it; a
# decoder that repeats the last literal length instead oversubscribes the code
# and refuses a good stream. Its 2-bit end-of-block leaves a byte read ahead,
# so the stored block behind it checks the bit rewind (zlib's own streams
# never get that far ahead). Then the refusals: cut short, block type 3, a
# distance further back than the output, a byte more or fewer asked, CX = 0 -
# each CF=1 with nothing past the output written.
# Needs `pip install unicorn`. Exit 0 = all of it.
# =============================================================================
import os
import random
import subprocess
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

CODE = 0x10000                      # CS = 1000h: the stub and the include
DATA = 0x20000                      # DS = ES = 2000h: work space, stream, output
WS = 0x0100                         # DI_INF_WS's offset in DS
INP = 0x1000                        # the stream
OUTP = 0x8000                       # the output (16KB, then a guard)
SP0 = 0xFFFE

STUB = """
    cpu 8086
    org 0
DI_INF_WS equ 0x%04X
    mov ax, 0x2000
    mov ds, ax
    mov es, ax
    mov si, 0x%04X
    mov di, 0x%04X
    mov cx, [cs:cnt]
    mov dx, [cs:len]
    call di_inflate
    hlt
cnt:    dw 0
len:    dw 0
%%include "di_inflate.inc"
""" % (WS, INP, OUTP)


def build():
    td = tempfile.mkdtemp(prefix='dinflate86-')
    src = os.path.join(td, 's.asm')
    out = os.path.join(td, 's.bin')
    mapf = os.path.join(td, 's.map')
    open(src, 'w').write('[map symbols %s]\n' % mapf + STUB)
    subprocess.run(['nasm', '-f', 'bin', '-w+error',
                    '-I', os.path.join(ROOT, 'apps', 'duke3d') + '/',
                    '-o', out, src], check=True)
    syms = {}
    for ln in open(mapf):
        f = ln.split()
        if len(f) == 3 and all(c in '0123456789ABCDEFabcdef' for c in f[0] + f[1]):
            syms[f[2]] = int(f[1], 16)
    return open(out, 'rb').read(), syms


def ws_size():
    for ln in open(os.path.join(ROOT, 'apps', 'duke3d', 'di_inflate.inc')):
        f = ln.split()
        if len(f) >= 3 and f[0] == 'DI_INF_WS_SZ' and f[1] == 'equ':
            return int(f[2], 0)
    raise SystemExit('dinflate86: no DI_INF_WS_SZ in di_inflate.inc')


def run(code, syms, wssz, stream, n, clen=None):
    """-> (CF, DI, SP, output region, stray writes)"""
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_MEM_WRITE
    from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_SS,
                                   UC_X86_REG_SP, UC_X86_REG_DI, UC_X86_REG_EFLAGS)
    clen = len(stream) if clen is None else clen
    uc = Uc(UC_ARCH_X86, UC_MODE_16)
    uc.mem_map(0, 0x100000)
    uc.mem_write(CODE, code)
    uc.mem_write(CODE + syms['cnt'], (n & 0xFFFF).to_bytes(2, 'little'))
    uc.mem_write(CODE + syms['len'], (clen & 0xFFFF).to_bytes(2, 'little'))
    uc.mem_write(DATA + INP, bytes([0x5A]) * (OUTP - INP))   # past the stream
    uc.mem_write(DATA + INP, stream)
    uc.mem_write(DATA + OUTP, bytes([0xA5]) * 0x4010)
    stray = []

    def wr(u, a, ad, sz, v, d):
        o = ad - DATA
        if not (WS <= o and o + sz <= WS + wssz) and not (OUTP <= o and o + sz <= OUTP + n):
            stray.append(ad)
    uc.hook_add(UC_HOOK_MEM_WRITE, wr, begin=CODE, end=DATA + 0xFFFF)
    uc.reg_write(UC_X86_REG_CS, CODE >> 4)
    uc.reg_write(UC_X86_REG_DS, CODE >> 4)
    uc.reg_write(UC_X86_REG_SS, 0x9000)
    uc.reg_write(UC_X86_REG_SP, SP0)
    uc.emu_start(CODE, CODE + code.index(b'\xf4'), count=50_000_000)
    cf = uc.reg_read(UC_X86_REG_EFLAGS) & 1
    return (cf, uc.reg_read(UC_X86_REG_DI), uc.reg_read(UC_X86_REG_SP),
            bytes(uc.mem_read(DATA + OUTP, 0x4010)), stray)


def raw(data, level, strategy=zlib.Z_DEFAULT_STRATEGY):
    c = zlib.compressobj(level, zlib.DEFLATED, -15, 8, strategy)
    return c.compress(data) + c.flush()


class Bits:
    """An LSB-first DEFLATE bit writer."""

    def __init__(self):
        self.acc, self.n, self.out = 0, 0, bytearray()

    def put(self, v, k):
        self.acc |= v << self.n
        self.n += k
        while self.n >= 8:
            self.out.append(self.acc & 0xFF)
            self.acc >>= 8
            self.n -= 8

    def huff(self, code, k):            # Huffman codes go most significant first
        for i in range(k - 1, -1, -1):
            self.put((code >> i) & 1, 1)

    def done(self):                     # to a byte boundary, zeros
        if self.n:
            self.out.append(self.acc & 0xFF)
        self.acc = self.n = 0
        return bytes(self.out)

    def stored(self, data):             # a last stored block
        self.put(1, 1)
        self.put(0, 2)
        self.done()
        self.out += len(data).to_bytes(2, 'little') + (len(data) ^ 0xFFFF).to_bytes(2, 'little')
        self.out += data


def canon(lens):
    """Canonical codes (RFC 1951 3.2.2) for a list of lengths."""
    bl = [0] * 16
    for x in lens:
        if x:
            bl[x] += 1
    code, nxt = 0, [0] * 16
    for b in range(1, 16):
        code = (code + bl[b - 1]) << 1 if b > 1 else 0
        nxt[b] = code
    out = {}
    for s, x in enumerate(lens):
        if x:
            out[s] = (nxt[x], x)
            nxt[x] += 1
    return out


ORDER = (16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15)


def sixteen_after_zero_run(k):
    """A dynamic block: 'A', 'B', 'C' and end-of-block at length 2, one
    distance code at length 1, its lengths sent with a 16 after a 17 and a 16
    after an 18. Read right, a complete code; with the 16s repeating 2, twelve
    more length-2 codes - an oversubscribed one. Then a stored block: the
    2-bit end-of-block leaves up to 11 bits read ahead, which it gives back,
    at a place that moves with k."""
    # (code-length symbol, extra bits value, extra bit count)
    seq = [(18, 65 - 11, 7),                       # 0..64 zero
           (2, 0, 0), (2, 0, 0), (2, 0, 0),        # 'A' 'B' 'C'
           (17, 10 - 3, 3),                        # 68..77 zero
           (16, 6 - 3, 2),                         # 78..83: the 17's zero
           (18, 138 - 11, 7),                      # 84..221 zero
           (16, 6 - 3, 2),                         # 222..227: the 18's zero
           (18, 28 - 11, 7),                       # 228..255 zero
           (2, 0, 0),                              # 256 end-of-block
           (1, 0, 0)]                              # distance code 0
    cllen = [0] * 19
    for s, ln in ((2, 2), (16, 2), (18, 2), (17, 3), (1, 3)):
        cllen[s] = ln
    clc = canon(cllen)
    lit = [0] * 257
    lit[65] = lit[66] = lit[67] = lit[256] = 2
    lc = canon(lit)
    hclen = max(i for i, s in enumerate(ORDER) if cllen[s]) + 1
    b = Bits()
    b.put(0, 1)                                     # not the last block
    b.put(2, 2)                                     # dynamic
    b.put(257 - 257, 5)                             # HLIT
    b.put(1 - 1, 5)                                 # HDIST
    b.put(hclen - 4, 4)
    for i in range(hclen):
        b.put(cllen[ORDER[i]], 3)
    for s, v, k in seq:
        b.huff(*clc[s])
        b.put(v, k)
    data = (b'ABCCBAABACAB' * 37)[:440 + k]
    for ch in data:
        b.huff(*lc[ch])
    b.huff(*lc[256])
    b.stored(b'stored')
    return data + b'stored', b.done()


def distance_too_far():
    """Fixed codes: 'A', then a length 3 at distance 2 - one byte made."""
    b = Bits()
    b.put(1, 1)
    b.put(1, 2)
    b.huff(0x30 + 0x41, 8)                          # 'A'
    b.huff(1, 7)                                    # 257: length 3
    b.huff(1, 5)                                    # distance code 1: 2 back
    b.huff(0, 7)                                    # end-of-block
    return b.done()


def main():
    code, syms = build()
    wssz = ws_size()
    bad = []

    def check(name, data, stream):
        cf, di, sp, out, stray = run(code, syms, wssz, stream, len(data))
        n = len(data)
        why = []
        if cf:
            why.append('refused')
        elif out[:n] != data:
            why.append('output differs at %d' % next(i for i in range(n) if out[i] != data[i]))
        if not cf and di != OUTP + n:
            why.append('DI %04Xh, not %04Xh' % (di, OUTP + n))
        if out[n:n + 16] != bytes([0xA5]) * 16:
            why.append('written past the output')
        if sp != SP0:
            why.append('SP %04Xh' % sp)
        if stray:
            why.append('%d stray stores (first at %05Xh)' % (len(stray), stray[0]))
        if why:
            bad.append('%s: %s' % (name, ', '.join(why)))

    rnd = random.Random(8088)
    text = open(os.path.join(ROOT, 'SPEC.md'), 'rb').read()[:16384]
    skew = bytes(min(255, int(rnd.expovariate(0.08))) for _ in range(16384))
    cases = []
    for size in (1, 2, 100, 4096, 8192, 16384):
        for name, data in (('text', text[:size]), ('zeros', bytes(size)),
                           ('random', bytes(rnd.getrandbits(8) for _ in range(size))),
                           ('skewed', skew[:size])):
            for level, strat, tag in ((0, 0, '0'), (1, 0, '1'), (9, 0, '9'),
                                      (9, zlib.Z_FIXED, 'fixed')):
                cases.append(('%s %d level %s' % (name, size, tag), data,
                              raw(data, level, strat or zlib.Z_DEFAULT_STRATEGY)))
    for level in (1, 9):                            # an empty stored block per flush,
        c = zlib.compressobj(level, zlib.DEFLATED, -15)   # behind a coded one's end
        cuts = sorted(rnd.sample(range(1, 12000), 24)) + [12000]
        s, at = b'', 0
        for i, cut in enumerate(cuts):
            s += c.compress(text[at:cut]) + c.flush(zlib.Z_FULL_FLUSH if i & 1
                                                    else zlib.Z_SYNC_FLUSH)
            at = cut
        cases.append(('flushed 24 times, level %d' % level, text[:12000], s + c.flush()))
    ran = skipped = 0
    for name, data, stream in cases:
        if len(stream) > 16384:                     # a record's packer stores it plain
            skipped += 1
            continue
        assert zlib.decompress(stream, -15) == data
        ran += 1
        check(name, data, stream)
    print('dinflate86: %d streams (%d over 16KB packed, not a record), %d wrong'
          % (ran, skipped, len(bad)))

    was = len(bad)
    for k in range(4):
        data, s = sixteen_after_zero_run(k)
        assert zlib.decompress(s, -15) == data, 'the hand-built stream is not zlib\'s'
        check('16 after a 17 and after an 18, %d' % k, data, s)
    print('dinflate86: 16 after a 17 and after an 18 -> %s'
          % ('ok' if len(bad) == was else 'WRONG'))

    data = text[:5000]
    s = raw(data, 9)
    far = distance_too_far()
    try:
        zlib.decompress(far, -15)
        bad.append('the too-far stream is good to zlib')
    except zlib.error:
        pass
    for why, stream, n, clen in (('cut short', s[:len(s) // 2], len(data), None),
                                 ('block type 3', bytes([0x07]) + s, len(data), None),
                                 ('distance too far', far, 4, None),
                                 ('one byte more asked', s, len(data) + 1, None),
                                 ('one byte fewer asked', s, len(data) - 1, None),
                                 ('CX = 0', s, 0, None)):
        cf, di, sp, out, stray = run(code, syms, wssz, stream, n, clen)
        ok = cf == 1 and sp == SP0 and not stray and all(b == 0xA5 for b in out[n:n + 16])
        if not ok:
            bad.append('refusal: %s' % why)
        print('dinflate86: %s -> %s' % (why, 'refused' if cf else 'ACCEPTED'))

    for b in bad[:20]:
        print('dinflate86: FAIL - ' + b)
    if bad:
        return 1
    print('dinflate86: ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())
