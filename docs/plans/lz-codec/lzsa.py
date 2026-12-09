#!/usr/bin/env python3
"""LZSA-family codecs for the os8088 compression proof - host encoders with an
OPTIMAL parse, and host decoders that prove the round trip.

Every stream carries os8088's container (SPEC.md 20.13.7): a T word, the
symbols, then T raw bytes - the cut made by os88lz._cut at the first peak of
(produced - consumed), so in-place expansion needs no margin, exactly as for
the tree's LZ4 and LZB. The symbols are NOT terminated: the decoder stops when
SI reaches the tail, as kernel/lz.inc's arms do.

Formats (FORMAT IDs are local to this proof):

  LZSA1  Emmanuel Marty's byte-aligned block format, token O|LLL|MMMM, min
         match 3, 8- or 16-bit offset. The literal/match length extension
         bytes follow the published scheme (7+byte, 249=>256+byte,
         250=>word; 18+byte, 239=>256+byte, 238=>word). Offsets are stored
         as the POSITIVE distance-1 here (the published format stores them
         negated; that is a sign flip in the decoder, no ratio change).
  LZSA2  the nibble-aligned sibling: token XYZ|LL|MMM, min match 2,
         5/9/13/16-bit offsets and a REP-OFFSET, nibbles packed two a byte.
  LZT    this proof's variant: LZSA1's bytes, token re-laid for the 8088
         (literal count in the LOW three bits - no shift), plus a REP-OFFSET
         mode taken from LZSA2: token bits 7-6 = offset mode
           00  1-byte offset (1..256)   01 2-byte offset
           10  rep (no offset bytes)    11 2-byte offset, match len >= 3 nibble+16
         see FORMATS below; the parse decides whether rep pays.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "wt", "tools"))
import os88lz
from os88lz import Chains, _cut, _tail_bounds, LZ_MAXLEN
from collections import deque

INF = 1 << 60


# =============================================================================
# match candidates: the frontier (nearest first, each longer than all nearer)
# =============================================================================
def frontier_all(src, minlen, depth):
    ch = Chains(src, minlen)
    n = len(src)
    out = [None] * n
    skip_l, skip_o = 0, 0
    for i in range(n):
        if skip_l > 300:            # inside a very long match: follow it
            skip_l -= 1
            out[i] = [(min(skip_l, n - i), skip_o)]
            continue
        f = ch.find_all(i, 65535, min(n - i, LZ_MAXLEN), depth)
        out[i] = f
        if f:
            skip_l, skip_o = f[-1]
        else:
            skip_l = 0
    return out


# =============================================================================
# LZSA1 - backward exact DP over sequence starts (os88lz.lz4_compress's shape)
# =============================================================================
def l1_litext(k):
    if k < 7: return 0
    if k < 256: return 1
    if k < 512: return 2
    return 3


def l1_mext(m):                     # m = match length (>= 3)
    e = m - 3
    if e < 15: return 0
    if m < 256: return 1            # 18 + 0..237 = 18..255
    if m < 512: return 2
    return 3


def _lengths(L, mn, dense=40, tiers=(18, 256, 512)):
    if L <= dense:
        return range(mn, L + 1)
    s = list(range(mn, dense + 1))
    for t in tiers:
        if dense < t <= L:
            s.append(t - 1); s.append(t)
    s.append(L)
    return sorted(set(x for x in s if mn <= x <= L))


def byte_parse(src, cands, minm, litext, mext, offcost, rep=False, lam=0.0):
    """Backward optimal parse for a byte-aligned token format whose literal run
    and following match share one token. Returns the list of sequences
    (litrun, mlen, off) - off -1 = rep - covering src up to the last match.
    `rep`: not handled here (see rep_parse)."""
    n = len(src)
    F = [0] * (n + 1)
    D = [-1] * (n + 1)
    G = [INF] * (n + 1)
    GL = [0] * (n + 1)
    GO = [0] * (n + 1)
    H = [INF] * (n + 1)
    # literal tiers: (lo, hi, extra) windows over k
    tiers = []
    k = 0
    while k <= n:
        e = litext(k)
        hi = k
        while hi + 1 <= n and litext(hi + 1) == e and hi - k < 1 << 20:
            hi += 1
        tiers.append((k, hi, e))
        k = hi + 1
        if len(tiers) > 6:
            break
    tiers = [t for t in tiers if t[0] <= n]
    wins = [deque() for _ in tiers]
    F[n] = 0
    for i in range(n - 1, -1, -1):
        cl = cands[i]
        if cl:
            best, bl, bo = INF, 0, 0
            pl = minm - 1
            for L, off in cl:
                if L < minm:
                    continue
                oc = offcost(off)
                for m in _lengths(L, pl + 1 if pl + 1 > minm else minm):
                    c = oc + mext(m) + F[i + m]
                    if c < best:
                        best, bl, bo = c, m, off
                pl = L
            if bl:
                G[i] = best
                GL[i] = bl
                GO[i] = bo
                H[i] = best + i
        # F[i] = min( rem (all raw), min_k 1 + litext(k) + k + G[i+k] )
        best = n - i
        bd = -1
        for t, (lo, hi, e) in enumerate(tiers):
            if lo > n - i:
                break
            w = wins[t]
            # window of j = i+lo .. i+hi ; add j=i+lo, drop j>i+hi
            j = i + lo
            if j <= n:
                hj = H[j]
                while w and H[w[-1]] >= hj:
                    w.pop()
                w.append(j)
            while w and w[0] > i + hi:
                w.popleft()
            if w:
                jj = w[0]
                c = 1 + lam + e - i + H[jj]
                if c < best:
                    best, bd = c, jj
        F[i] = best
        D[i] = bd
    seqs = []
    i = 0
    while D[i] >= 0:
        j = D[i]
        seqs.append((j - i, GL[j], GO[j]))
        i = j + GL[j]
    return seqs, i


def _bounds_emit(src, seqs, emit_seq):
    out = bytearray(2)
    bounds = [(0, 2)]
    i = 0
    for lit, m, off in seqs:
        emit_seq(out, src[i:i + lit], m, off)
        i += lit + m
        bounds.append((i, len(out)))
    return _cut(src, out, bounds)


def _ext(out, v, base, small_max, mark_byte, mark_word):
    """published LZSA1 extension: v >= base. byte v-base if < small_max,
    mark_byte + (v-256) for 256..511, mark_word + word otherwise"""
    if v - base < small_max:
        out.append(v - base)
    elif v < 512:
        out.append(mark_byte); out.append(v - 256)
    else:
        out.append(mark_word); out.append(v & 0xFF); out.append(v >> 8)


def lzsa1_emit(out, lits, m, off):
    k = len(lits)
    tok = (0x80 if off > 256 else 0) | (min(k, 7) << 4) | min(m - 3, 15)
    out.append(tok)
    if k >= 7:
        _ext(out, k, 7, 249, 249, 250)
    out += lits
    d = (-off) & 0xFFFF             # NEGATIVE, as published: 8-bit is FFxx
    out.append(d & 0xFF)
    if off > 256:
        out.append(d >> 8)
    if m - 3 >= 15:
        _ext(out, m, 18, 238, 239, 238)


def lzsa1_compress(src, cands=None, lam=0.0):
    src = bytes(src)
    if cands is None:
        cands = frontier_all(src, 3, 256)
    seqs, _ = byte_parse(src, cands, 3, l1_litext, l1_mext,
                         lambda o: 1 if o <= 256 else 2, lam=lam)
    return _bounds_emit(src, seqs, lzsa1_emit)


def _rext(buf, p, base, mark_byte, mark_word):
    b = buf[p]; p += 1
    if b == mark_word:
        v = buf[p] | buf[p + 1] << 8; p += 2
    elif b == mark_byte:
        v = 256 + buf[p]; p += 1
    else:
        v = base + b
    return v, p


def lzsa1_decompress(buf, outlen):
    p, end = _tail_bounds(buf)
    out = bytearray()
    while p < end:
        tok = buf[p]; p += 1
        k = (tok >> 4) & 7
        if k == 7:
            k, p = _rext(buf, p, 7, 249, 250)
        out += buf[p:p + k]; p += k
        if p >= end:
            raise ValueError("LZSA1: symbols end in literals")
        d = buf[p] | 0xFF00; p += 1
        if tok & 0x80:
            d = (d & 0xFF) | buf[p] << 8; p += 1
        off = (-d) & 0xFFFF
        m = (tok & 15) + 3
        if m == 18:
            m, p = _rext(buf, p, 18, 239, 238)
        if off > len(out):
            raise ValueError("LZSA1: bad offset")
        s = len(out) - off
        for q in range(m):
            out.append(out[s + q])
    if p != end:
        raise ValueError("LZSA1: overran")
    out += buf[end:]
    if len(out) != outlen:
        raise ValueError("LZSA1: length %d != %d" % (len(out), outlen))
    return bytes(out)


# =============================================================================
# REP-OFFSET formats: forward DP, K arrivals a position (lzsa's own approach)
# =============================================================================
class RepFmt:
    """cost model in BITS. Subclasses define litext_bits(k) (cumulative extra
    bits for a run of k), tok_bits, off_bits(off) (None = not encodable),
    rep_bits, mext_bits(m), minm, minm_rep"""
    K = 4


def rep_parse(src, cands, f):
    n = len(src)
    K = f.K
    # arrival: (cost, rep, run, prev_pos, prev_idx, kind, mlen, off)
    arr = [[] for _ in range(n + 1)]
    arr[0] = [(0, 0, 0, -1, -1, 0, 0, 0)]
    litx = f.litext_bits
    rmx = getattr(f, 'rep_mext_bits', f.mext_bits)

    def add(j, entry):
        a = arr[j]
        c, rep = entry[0], entry[1]
        for q, e in enumerate(a):
            if e[1] == rep:
                if c < e[0]:
                    a[q] = entry
                    a.sort(key=lambda x: x[0])
                return
        if len(a) < K:
            a.append(entry); a.sort(key=lambda x: x[0])
        elif c < a[-1][0]:
            a[-1] = entry; a.sort(key=lambda x: x[0])

    for i in range(n):
        a = arr[i]
        if not a:
            continue
        cl = cands[i]
        for idx, (c, rep, run, *_r) in enumerate(a):
            # a literal
            add(i + 1, (c + 8 + litx(run + 1) - litx(run), rep, run + 1,
                        i, idx, 0, 0, 0))
            base = c + f.tok_bits
            # rep match
            if rep and i - rep >= 0:
                L = 0
                lim = min(n - i, LZ_MAXLEN)
                s = i - rep
                if src[s] == src[i]:
                    while L + 32 <= lim and src[s + L:s + L + 32] == src[i + L:i + L + 32]:
                        L += 32
                    while L < lim and src[s + L] == src[i + L]:
                        L += 1
                if L >= f.minm_rep:
                    for m in _lengths(L, f.minm_rep, 24, f.mtiers):
                        add(i + m, (base + f.rep_bits + rmx(m), rep, 0,
                                    i, idx, 1, m, -1))
            if cl and idx < 2:          # explicit offsets from the best two
                pl = f.minm - 1
                for L, off in cl:
                    ob = f.off_bits(off)
                    if ob is None or L < f.minm:
                        pl = max(pl, L)
                        continue
                    lo = pl + 1 if pl + 1 > f.minm else f.minm
                    for m in _lengths(L, lo, 24, f.mtiers):
                        add(i + m, (base + ob + f.mext_bits(m), off, 0,
                                    i, idx, 2, m, off))
                    pl = L
    # walk back from the cheapest arrival at n
    e = min(arr[n], key=lambda x: x[0])
    syms = []
    j = n
    while e[3] >= 0:
        syms.append((e[5], e[6], e[7]))
        j = e[3]
        e = arr[j][e[4]]
    syms.reverse()
    # into sequences (litrun, mlen, off) ; trailing literals -> raw tail
    seqs = []
    run = 0
    for kind, m, off in syms:
        if kind == 0:
            run += 1
        else:
            seqs.append((run, m, off))
            run = 0
    return seqs


# ---- LZSA2 ------------------------------------------------------------------
class L2(RepFmt):
    tok_bits = 8
    minm = 2
    minm_rep = 2
    rep_bits = 0
    mtiers = (9, 24, 256)

    @staticmethod
    def litext_bits(k):
        if k < 3: return 0
        if k < 18: return 4
        if k < 256: return 12
        return 28

    @staticmethod
    def mext_bits(m):
        if m < 9: return 0
        if m < 24: return 4
        if m < 256: return 12
        return 28

    @staticmethod
    def off_bits(off):
        if off <= 32: return 4
        if off <= 512: return 8
        if off <= 8704: return 12
        return 16


class Nib:
    def __init__(self, out):
        self.out = out
        self.pend = None

    def nib(self, v):
        if self.pend is None:
            self.pend = len(self.out)
            self.out.append(v << 4)
        else:
            self.out[self.pend] |= v
            self.pend = None


def lzsa2_emit_all(src, seqs):
    out = bytearray(2)
    nb = Nib(out)
    bounds = [(0, 2)]
    i = 0
    rep = 0
    for lit, m, off in seqs:
        k = lit
        if off == -1:
            mode = 7
        elif off <= 32:
            mode = 0
        elif off <= 512:
            mode = 2
        elif off <= 8704:
            mode = 4
        else:
            mode = 6
        d = (-off) & 0xFFFF if off != -1 else 0
        if mode == 0:
            v = d & 31
            xyz = v & 1
            nib5 = v >> 1
        elif mode == 2:
            v = d & 0x1FF
            xyz = 2 | (v >> 8)
        elif mode == 4:
            v = (d + 512) & 0x1FFF
            xyz = 4 | ((v >> 8) & 1)
        elif mode == 6:
            xyz = 6
        else:
            xyz = 7
        tok = (xyz << 5) | (min(k, 3) << 3) | min(m - 2, 7)
        out.append(tok)
        if k >= 3:
            if k < 18:
                nb.nib(k - 3)
            else:
                nb.nib(15)
                if k < 256:
                    out.append(k - 18)
                else:
                    out.append(239); out.append(k & 0xFF); out.append(k >> 8)
        out += src[i:i + k]
        if mode == 0:
            nb.nib(nib5)
        elif mode == 2:
            out.append(v & 0xFF)
        elif mode == 4:
            nb.nib(v >> 9); out.append(v & 0xFF)
        elif mode == 6:
            out.append(d & 0xFF); out.append(d >> 8)
        if m - 2 >= 7:
            if m < 24:
                nb.nib(m - 9)
            else:
                nb.nib(15)
                if m < 256:
                    out.append(m - 24)
                else:
                    out.append(233); out.append(m & 0xFF); out.append(m >> 8)
        i += k + m
        # a nibble left half-open belongs to the NEXT symbol's reading too:
        # the cut can only be made where no nibble is pending
        # a cut where a nibble is pending is legal: the half-used byte is
        # consumed, and the symbol that would have used its other half is in
        # the raw tail
        bounds.append((i, len(out)))
    return _cut(src, out, bounds)


def lzsa2_decompress(buf, outlen):
    p, end = _tail_bounds(buf)
    out = bytearray()
    st = {"p": p, "nib": None}

    def nib():
        if st["nib"] is None:
            b = buf[st["p"]]; st["p"] += 1
            st["nib"] = b & 15
            return b >> 4
        v = st["nib"]; st["nib"] = None
        return v

    def byte():
        b = buf[st["p"]]; st["p"] += 1
        return b
    rep = 0
    while st["p"] < end:
        tok = byte()
        k = (tok >> 3) & 3
        if k == 3:
            v = nib()
            if v != 15:
                k = 3 + v
            else:
                b = byte()
                if b == 239:
                    k = byte(); k |= byte() << 8
                else:
                    k = 18 + b
        out += buf[st["p"]:st["p"] + k]; st["p"] += k
        xyz = tok >> 5
        if xyz < 2:
            d = 0xFFE0 | (nib() << 1) | (xyz & 1)
        elif xyz < 4:
            d = 0xFE00 | ((xyz & 1) << 8) | byte()
        elif xyz < 6:
            hi = nib(); lo = byte()
            d = ((0xE000 | (hi << 9) | ((xyz & 1) << 8) | lo) - 512) & 0xFFFF
        elif xyz == 6:
            d = byte(); d |= byte() << 8
        else:
            d = (-rep) & 0xFFFF
        off = (-d) & 0xFFFF
        rep = off
        m = (tok & 7) + 2
        if m == 9:
            v = nib()
            if v != 15:
                m = 9 + v
            else:
                b = byte()
                if b == 233:
                    m = byte(); m |= byte() << 8
                else:
                    m = 24 + b
        if off == 0 or off > len(out):
            raise ValueError("LZSA2: bad offset")
        s = len(out) - off
        for q in range(m):
            out.append(out[s + q])
    if st["p"] != end:
        raise ValueError("LZSA2: overran")
    out += buf[end:]
    if len(out) != outlen:
        raise ValueError("LZSA2: length")
    return bytes(out)


def lzsa2_compress(src, cands=None):
    src = bytes(src)
    if cands is None:
        cands = frontier_all(src, 2, 128)
    seqs = rep_parse(src, cands, L2)
    # a rep match must not be first, and its offset is the previous one -
    # the parse guarantees that; drop a rep that would have no predecessor
    return lzsa2_emit_all(src, seqs)


# =============================================================================
# LZT - this proof's variant: LZSA1's byte alignment + a rep-offset,
# token laid out for an 8088 decoder
#
#   token  MM|OO... see below. Final layout (settled by the measurements):
#     bits 7-6  offset mode: 00 = 1 byte (1..256), 01 = 2 bytes,
#                            10 = REP (no offset bytes)
#                            11 = 2 bytes (same as 01, reserved for symmetry:
#                                 the parse never emits it)
#     bits 5-3  match length - 3 (0..6), 7 = extended: byte, + 10; 255+... as
#               LZSA1's 238/239 escapes, relative to 10
#     bits 2-0  literal count 0..6, 7 = extended: byte + 7 (249/250 escapes)
#   then the literals, then the offset bytes, then the match extension.
# =============================================================================
class LT(RepFmt):
    tok_bits = 8
    minm = 3
    minm_rep = 2
    rep_bits = 0
    mtiers = (10, 256, 512)
    K = 4

    @staticmethod
    def litext_bits(k):
        if k < 7: return 0
        if k < 256: return 8
        if k < 512: return 16
        return 24

    @staticmethod
    def mext_bits(m):
        if m < 10: return 0
        if m < 256: return 8
        if m < 512: return 16
        return 24

    @staticmethod
    def off_bits(off):
        return 8 if off <= 256 else 16


def lzt_emit_all(src, seqs, minrep=2):
    out = bytearray(2)
    bounds = [(0, 2)]
    i = 0
    for lit, m, off in seqs:
        k = lit
        if off == -1:
            mode, mb = 2, m - minrep
        elif off <= 256:
            mode, mb = 0, m - 3
        else:
            mode, mb = 1, m - 3
        tok = (mode << 6) | (min(mb, 7) << 3) | min(k, 7)
        out.append(tok)
        if k >= 7:
            _ext(out, k, 7, 249, 249, 250)
        out += src[i:i + k]
        if mode != 2:
            d = off - 1
            out.append(d & 0xFF)
            if mode == 1:
                out.append(d >> 8)
        if mb >= 7:
            base = m - mb + 7               # the length at mb == 7
            if m - base < 238 and m < 256:
                out.append(m - base)
            elif m < 512 and m >= 256:
                out.append(239); out.append(m - 256)
            else:
                out.append(238); out.append(m & 0xFF); out.append(m >> 8)
        i += k + m
        bounds.append((i, len(out)))
    return _cut(src, out, bounds)


def lzt_decompress(buf, outlen, minrep=2):
    p, end = _tail_bounds(buf)
    out = bytearray()
    rep = 0
    while p < end:
        tok = buf[p]; p += 1
        k = tok & 7
        if k == 7:
            k, p = _rext(buf, p, 7, 249, 250)
        out += buf[p:p + k]; p += k
        mode = tok >> 6
        mb = (tok >> 3) & 7
        if mode == 2:
            off = rep
            m = mb + minrep
            base = 7 + minrep
        else:
            d = buf[p]; p += 1
            if mode & 1:
                d |= buf[p] << 8; p += 1
            off = d + 1
            m = mb + 3
            base = 10
        if mb == 7:
            b = buf[p]; p += 1
            if b == 238:
                m = buf[p] | buf[p + 1] << 8; p += 2
            elif b == 239:
                m = 256 + buf[p]; p += 1
            else:
                m = base + b
        rep = off
        if off == 0 or off > len(out):
            raise ValueError("LZT: bad offset")
        s = len(out) - off
        for q in range(m):
            out.append(out[s + q])
    if p != end:
        raise ValueError("LZT: overran")
    out += buf[end:]
    if len(out) != outlen:
        raise ValueError("LZT: length")
    return bytes(out)


class LT_(LT):
    pass


def lzt_compress(src, cands=None):
    src = bytes(src)
    if cands is None:
        cands = frontier_all(src, 3, 256)
    seqs = rep_parse(src, cands, LTcost)
    return lzt_emit_all(src, seqs)


class LTcost(LT):
    @staticmethod
    def rep_mext_bits(m):       # rep: inline 2..8
        if m < 9: return 0
        if m < 256: return 8
        if m < 512: return 16
        return 24

    # the rep length base is minrep=2: rep m-2 in 3 bits => 2..8 inline, then
    # base 9 extension. Model it:
    @staticmethod
    def mext_bits(m):           # explicit offsets: inline 3..9
        if m < 10: return 0
        if m < 256: return 8
        if m < 512: return 16
        return 24


# rep lengths: 2..8 inline; the parse uses mext_bits for both, which is off by
# one for rep at m == 9 (rep needs an extension byte there). Patch by a
# dedicated rep_ext in rep_parse via minm_rep: m == 9 rep is rare; the EMITTER
# is exact regardless - the parse cost error only costs ratio, never
# correctness.


# =============================================================================
# the filter wrapper - as os88lz.compress(filt=True): keep the shorter
# =============================================================================
def with_filter(fn, data, code=True):
    z = fn(data)
    if code and 3 <= len(data) <= 0xFFFF:
        f = os88lz.bcj_encode(data)
        if f != bytes(data):
            try:
                zf = fn(f)
            except ValueError:
                zf = z
            if len(zf) + 2 < len(z):
                return os88lz.LZ_ESC.to_bytes(2, "little") + zf, True
    return z, False


def unfilter(dec, z, n):
    if os88lz.is_filtered(z, n):
        return os88lz.bcj_decode(dec(z[2:], n))
    return dec(z, n)

# ---- LZ4 with a per-token price (speed-aware parse); a copy of
# os88lz.lz4_compress with `lam` added to every sequence's cost ----
from os88lz import (Chains, MINMATCH, MFLIMIT, LASTLITS, LZ4_SKIP, _lz4_emit,
                    _lz4_lazy)
def lz4_compress_lam(src, depth=512, tail=True, parse="opt", prefix=0,
                 tight=False, lam=0.0):
    """An OPTIMAL parse over hash chains - the cheapest LZ4 stream for the
    matches the chains find, priced in the format's real bytes.

    LZ4 carries a literal run and the match after it in ONE token, and a run
    of 15 or more costs extension bytes (one more every 255), so the price of
    a literal depends on how long its run already is and a forward
    shortest-path over positions is not exact. A BACKWARD one over SEQUENCE
    STARTS is: F[i], the cheapest encoding of src[i:] when a sequence begins
    at i, is the cheaper of "all literals to the end" and

        1 + k + litext(k) + G[i + k]          over every run length k >= 0

    where G[j] is a match at j plus F after it. litext(k) is 0 below 15 and
    1 + (k - 15) // 255 above, so k < 15 is fifteen lookups and the rest is
    one quantity per position computed off the one 255 places on - a sliding
    window minimum and a recurrence, which makes it exact for every run
    length at O(1) a position. Every match length from 4 to the longest at
    that offset is legal and costs the same two offset bytes, so G[j] tries
    lengths 4..32 exactly and, past that, the longest and the last length of
    each 255-step extension tier.

    The two places it is not exact are the MATCH FINDER's, and both are for
    time: each position's search is seeded with the previous position's match
    a byte shorter (so a candidate must beat it, and the cheap reject throws
    nearly all of them out), and inside a match longer than LZ4_SKIP the
    search is not made at all - which took GBDEMO.GB, 32KB of mostly one
    pattern, from 3.0 s to 0.2 s for 0 bytes and BEVERLY.MOD's 1.8 s to 1.3.

    It replaced a two-step lazy parse whose docstring said an exact parse
    "costs far more than the fraction of a percent it buys": it buys 0.3-0.8%
    on code and ~1.3% on BEVERLY.MOD (docs/reports/DOS-PACKED-COST-2026-11-01.md
    section 4 row 3) - 9,794 bytes over a clean `make`'s 220 streams - for
    ~11 s more encoder CPU spread over make's jobs. SAME FORMAT, same
    raw tail (SPEC.md 20.13.7, `_cut`), same MFLIMIT and LASTLITS rules, so
    every decoder in the tree reads it unchanged. Deterministic: no hashing
    of anything but the input, ties broken by position.

    `tight=True` (size pass vsp1) drops the two rules the raw tail made
    redundant - MFLIMIT and LASTLITS are the reference decoder's wildcopy
    margins, and kernel/lz.inc copies exactly with `rep movsb` and finds the
    end of the symbols by the tail's offset - and prices the stream's END as
    what it really is: raw bytes behind the T word, with no closing literal
    token. So a match may start in the last 12 bytes and end on the last one,
    and the symbols end on a match (T may be 0). The DECODER is unchanged, and
    so is the format: lz4_decompress here and both arms of kernel/lz.inc read
    a stream that ends on a match, as they read the one `_cut` made whenever
    its peak fell after a match. It is an encoder fact, and it is OPT-IN
    because the streams the packagers do not write - a package's own data,
    packed by its own generator for a decoder of its own - are not this
    file's to re-shape: os88pkg.py and cz_wrap pass it, nothing else does.
    -1,349 bytes over the 477 LZ4 inputs a `make` repack hands compress()
    (filtered twins included), none longer, no slower.

    `tail=False` is the CLASSIC block - no T word, the last sequence literals
    only - and exists for one caller: the boot blob's own decoder
    (tools/os88kz.py, boot/boot2.asm kz_expand). `parse="lazy"` is the old
    encoder, for an A/B.

    `prefix` is a DICTIONARY (SPEC.md 2.9.13.6): the first `prefix` bytes of
    `src` are already in the decoder's output when the block starts and are
    not encoded - the stream says `src[prefix:]`, and its matches may reach
    back into the prefix as into anything else already produced. One caller
    again, the boot blob's (tools/os88kz.py), and only with `tail=False`:
    kernel/lz.inc and the packagers start every stream on an empty window.
    """
    if prefix:
        if tail or parse != "opt":
            raise ValueError("a dictionary is the classic block's alone "
                             "(tail=False, the optimal parse)")
        if not 0 < prefix <= len(src):
            raise ValueError(f"a prefix of {prefix} in {len(src)} bytes")
    if parse == "lazy":
        return _lz4_lazy(src, depth, tail)
    src = bytes(src)
    n = len(src)
    if n - prefix <= MFLIMIT and not (tight and tail):  # one literal sequence
        if not prefix:
            return _lz4_lazy(src, depth, tail)
        out = bytearray()
        _lz4_emit(out, src[prefix:], 0, 0)
        return bytes(out)
    tight = tight and tail
    ch = Chains(src, MINMATCH)
    lim = n - MINMATCH + 1 if tight else n - MFLIMIT
    mend = n if tight else n - LASTLITS
    INF = 1 << 60
    # the longest match at every legal start, each seeded by the one before.
    # Chains inserts every position in order, the dictionary's included, so a
    # search from `prefix` on finds candidates inside it too
    ml = [0] * n
    mo = [0] * n
    pl = po = 0
    for i in range(prefix, lim):
        mx = min(mend - i, LZ_MAXLEN)
        if pl > LZ4_SKIP:
            pl, po = min(pl - 1, mx), po
        else:
            pl, po = ch.find(i, 65535, mx, depth,
                             pl - 1 if pl > MINMATCH else 0, po)
        ml[i] = pl
        mo[i] = po
    F = [0] * (n + 1)           # cheapest from a sequence starting at i
    D = [-1] * (n + 1)          # ...whose match starts at D[i]; -1 = literals
    G = [INF] * (n + 1)         # a match at j, and everything after it
    GL = [0] * (n + 1)          # ...of this length
    H = [INF] * (n + 256)       # G[j] + j
    Q = [INF] * (n + 256)       # min over j >= x of H[j] + (j - x) // 255
    QA = [-1] * (n + 256)       # ...at this j
    win = deque()               # sliding minimum of H over [x, x + 254]
    F[n] = 0 if tight else 1    # the empty last-literals token
    for i in range(n - 1, prefix - 1, -1):
        L = ml[i] if i < lim else 0
        if L:
            top = L if L < 33 else 32
            best, bl = INF, 0
            for k in range(MINMATCH, top + 1):
                c = F[i + k] if k < 19 else F[i + k] + 1
                if c <= best:
                    best, bl = c, k
            if top < L:
                t, e = 273, 1
                while t < L:
                    c = F[i + t] + e
                    if c <= best:
                        best, bl = c, t
                    t += 255
                    e += 1
                c = F[i + L] + 1 + (L - 19) // 255
                if c <= best:
                    best, bl = c, L
            G[i] = best + 2
            GL[i] = bl
            H[i] = best + 2 + i
        x = i + 15
        if x <= n:
            hx = H[x]
            while win and H[win[0]] >= hx:
                win.popleft()
            win.appendleft(x)
            while win[-1] > x + 254:
                win.pop()
            wj = win[-1]
            if Q[x + 255] + 1 < H[wj]:
                Q[x], QA[x] = Q[x + 255] + 1, QA[x + 255]
            else:
                Q[x], QA[x] = H[wj], wj
        rem = n - i
        best = rem if tight else \
            1 + rem + (0 if rem < 15 else 1 + (rem - 15) // 255)
        bd = -1
        for j in range(i, min(i + 15, lim)):
            c = 1 + lam + (j - i) + G[j]
            if c < best:
                best, bd = c, j
        if x <= n and QA[x] >= 0 and 2 + lam - i + Q[x] < best:
            best, bd = 2 + lam - i + Q[x], QA[x]
        F[i] = best
        D[i] = bd
    out = bytearray(2)
    bounds = [(0, 2)]
    i = prefix
    while D[i] >= 0:
        j = D[i]
        _lz4_emit(out, src[i:j], GL[j], mo[j])
        i = j + GL[j]
        bounds.append((i, len(out)))
    if not tight:
        _lz4_emit(out, src[i:n], 0, 0)
        bounds.append((n, len(out)))
    return _cut(src, out, bounds) if tail else bytes(out[2:])
