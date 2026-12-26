#!/usr/bin/env python3
"""Floppy Flipper's packer: matches and Huffman codes, made for an 8088 to unpack
(docs/FLIPPER-SPEC.md 117; apps/flipper/ffunz.inc is the unpacker).

    python3 tools/ffpack.py --selfcheck [FILE ...]
    python3 tools/ffpack.py FILE -o OUT

A STREAM is bits, a byte's lowest first:

    byte t                  the output's last t bytes are at the stream's end as they are, TAIL at least
    byte n, n words         offsets that have a code of their own, negated
    8 bytes, and 8          the first code of each length in table B, and in A
    table B                 the codes of 256 HIGH BYTES of an offset (255: another one, its
                            8 bits follow; then the low byte's 8), then of the n offsets
    table A                 the codes of the 256 literals, then of 256 more: 0 a literal of 8 bits
                            that has no code; 3 to 127 a LENGTH and one; 128 a length without (LONG)
    symbols                 A's; behind a length one of B's, and the copy; until the output,
                            whose size the reader knows, is t bytes short
    t bytes                 from the next whole byte on

THE TAIL is as os88lz.py's (SPEC.md 20.13.7): with it a stream that ends where its output will is unpacked
over itself, for what is written never passes what is still to be read (`ahead`). And no symbol begun before
it can read past the stream's end, whatever its bits say: it is as long as a symbol can be.

A TABLE is a code's length a symbol, 4 bits: 0 to 8; 9 to 14, that many less 7 without a code;
15 and 8 bits more, that many and 8 without. No code is longer than 8 bits, so one look at 256
places says a symbol. Those of one length are counted up in the symbols' order. LONG
is 8 bits: 2 and up a length; 0, and 16 bits have it.

What makes it small is the offsets with a code: in a picture nearly every match is one of
some sixty (a dither's 2, a line above, a line above and two aside), and such a match takes 9 or 10
bits where LZ4 takes 24. What makes it cheap is that a match is still a copy.

THE PARSE weighs bytes against an 8088's clocks (`CLOCKS`), at what a byte of a table
file costs a launch: BYTE clocks, its read off a floppy and its place there (the owner's trade,
FLIPPER-SPEC 102.2). Whole numbers all through: the same bytes on every host.
"""
import argparse
import hashlib
import heapq
import os
import struct
import sys
from operator import add
from pathlib import Path

MAXBITS = 8
TAIL = 9
BYTE = 640                      # clocks: 85 us of reading and 49 us of the disk's room, at 4.77 MHz
CLOCKS = dict(lit=122, match=440, byte=18, raw=185, long=250, word=13, high=200)
TOPLEN = 33                     # every length to here is weighed at every place; a longer match goes whole
MAXOFFS = 160                   # offsets with a code, at most
ROUNDS = 7
B2, C2 = BYTE // 4, 2           # a bit and a clock, in half clocks
INF = 1 << 40


# --------------------------------------------------------------------------
# codes
# --------------------------------------------------------------------------
def limited(freq):
    """{symbol: count} -> {symbol: length}, none over MAXBITS: package-merge, so the best there
    is. A lone symbol gets a length of 1 (and `closed` the other code)."""
    items = sorted((f, s) for s, f in freq.items() if f)
    if not items:
        return {}
    if len(items) == 1:
        return {items[0][1]: 1}
    assert len(items) <= 1 << MAXBITS
    base = [(f, (s,)) for f, s in items]
    row = base
    for _ in range(MAXBITS - 1):
        pairs = [(row[i][0] + row[i + 1][0], row[i][1] + row[i + 1][1]) for i in range(0, len(row) - 1, 2)]
        row = list(heapq.merge(base, pairs, key=lambda x: x[0]))
    out = dict.fromkeys((s for _, s in items), 0)
    for _, ss in row[:2 * len(items) - 2]:
        for s in ss:
            out[s] += 1
    return out


def codes(lengths):
    """The code of each symbol: {symbol: (code, its bits), read lowest bit first}. The codes of a length are
    counted up in the symbols' order, from where the shorter ones end (`firsts`)."""
    out, at = {}, [turn(c, n) for n, c in enumerate(firsts(lengths), 1)]
    for s in sorted(lengths):
        n = lengths[s]
        out[s] = turn(at[n - 1], n), n
        at[n - 1] += 1
    return out


def turn(c, n):
    return int(format(c, "0%db" % n)[::-1], 2) if n else 0


def firsts(lengths):
    """The first code of each length, 1 to 8, turned as it is read; the code must be full."""
    out, c = [], 0
    for n in range(1, MAXBITS + 1):
        c <<= 1
        out.append(turn(c & (1 << n) - 1, n))
        c += sum(v == n for v in lengths.values())
    assert c == 1 << MAXBITS, "the code is not full"
    return bytes(out)


def closed(lengths, spare):
    """`lengths` made full: where there is one symbol, another gets the other code."""
    if len(lengths) == 1:
        lengths = dict(lengths)
        lengths[next(s for s in spare if s not in lengths)] = 1
    return lengths


class Bits:
    def __init__(self):
        self.v, self.n = 0, 0
        self.parts = bytearray()

    def put(self, v, n):
        self.v |= v << self.n
        self.n += n
        while self.n >= 8:
            self.parts.append(self.v & 255)
            self.v >>= 8
            self.n -= 8

    def done(self):
        if self.n:
            self.parts.append(self.v)
        self.v = self.n = 0
        return bytes(self.parts)


def table_nibbles(lengths, n):
    """A table's symbols 0 to n - 1 as (value, bits)."""
    out, i = [], 0
    while i < n:
        if i in lengths:
            out.append((lengths[i], 4))
            i += 1
            continue
        j = i
        while j < n and j not in lengths:
            j += 1
        k = min(j - i, 263)
        if k >= 8:
            out += [(15, 4), (k - 8, 8)]
        elif k >= 2:
            out.append((k + 7, 4))
        else:
            out.append((0, 4))
        i += k
    return out


def cost(freq, lengths):
    return sum(f * lengths[s] for s, f in freq.items() if f)


# --------------------------------------------------------------------------
# which symbols get a code
# --------------------------------------------------------------------------
RAW = 256                       # a symbol of A: a literal that has no code
LEN = 257                       # from 259 on: a length of 2 and up, to TOP
TOP = 126
LONG = LEN + TOP + 1


def plan_a(lits, lens):
    """({symbol: length} of A, by what a symbol costs {literal or 256 + length: bits})."""
    every = {**lits, **{LEN + n: f for n, f in lens.items() if n <= TOP}}
    over, wide = (sum(f for n, f in lens.items() if n > t) for t in (TOP, 255))
    best = None
    for t in sorted(set([0] + [f for f in every.values() if f <= 40])):
        freq = {s: f for s, f in every.items() if f > t}
        raw = sum(f for s, f in every.items() if f <= t and s < 256)
        lng = sum(f for s, f in every.items() if f <= t and s >= 256) + over
        if raw:
            freq[RAW] = raw
        if lng:
            freq[LONG] = lng
        if len(freq) > 256 or not freq:
            continue
        ls = closed(limited(freq), (RAW, LONG, 0))
        bits = cost(freq, ls) + 8 * (raw + lng) + 16 * wide + (raw * CLOCKS["raw"] + lng * CLOCKS["long"]) * 8 // BYTE + sum(n for _, n in table_nibbles(ls, 512))
        if best is None or bits < best[0]:
            best = bits, ls
    return best[1]


def plan_b(offs):
    """(the offsets with a code, {symbol: length} of B): 0 to 255 a high byte, 256 on the offsets."""
    order = sorted(offs, key=lambda o: (-offs[o], o))
    best = None
    for n in (0, 4, 8, 12, 16, 24, 32, 40, 48, 64, 80, 96, 128, MAXOFFS):
        own = sorted(order[:n])
        if n and offs[order[min(n, len(order)) - 1]] < 2:
            break
        high = {}
        for o in order[n:]:
            high[o >> 8] = high.get(o >> 8, 0) + offs[o]
        rest = sum(high.values())
        for t in sorted(set([0] + [f for f in high.values() if f <= 12])):
            freq = {h: f for h, f in high.items() if f > t}
            esc = sum(f for f in high.values() if f <= t)
            if esc:
                freq[255] = esc
            freq.update((256 + i, offs[o]) for i, o in enumerate(own))
            if len(freq) > 256 or not freq:
                continue
            ls = closed(limited(freq), (0, 255, 1))
            bits = 16 * len(own) + cost(freq, ls) + 8 * esc + 8 * rest + (esc + rest) * CLOCKS["high"] * 8 // BYTE + sum(k for _, k in table_nibbles(ls, 256 + len(own)))
            if best is None or bits < best[0]:
                best = bits, own, ls
        if n >= len(order):
            break
    return best[1:] if best else ([], {0: 1, 255: 1})


# --------------------------------------------------------------------------
# the parse
# --------------------------------------------------------------------------
class Matches:
    """Every match worth weighing, for one input."""

    def __init__(self, src):
        import numpy as np
        self.np, self.src = np, src
        self.n = n = len(src)
        self.a = a = np.frombuffer(src, np.uint8)
        # near[k]: how far back the nearest place is whose k + 2 bytes are these (0: none)
        self.near = np.zeros((TOPLEN - 1, n), np.int32)
        key = a.astype(np.int64)
        for length in range(2, TOPLEN + 1):
            m = n - length + 1
            if m < 2:
                break
            # (a string of `length` bytes as a number: the last one's and one byte more)
            _, key = np.unique(key[:m] * 256 + a[length - 1:], return_inverse=True)
            key = key.reshape(-1).astype(np.int64)
            o = np.argsort(key, kind="stable")
            same = key[o[1:]] == key[o[:-1]]
            if not same.any():
                break
            self.near[length - 2, o[1:][same]] = (o[1:] - o[:-1])[same]
        self.far = {}                                  # place: (its longest match over TOPLEN, the offset)
        i = np.nonzero(self.near[TOPLEN - 2])[0]
        run = {}
        for p, d in zip(i.tolist()[::-1], self.near[TOPLEN - 2][i].tolist()[::-1]):
            q = run.get(d)
            if q and q[0] == p + 1:                    # (the place behind it has the same match)
                got = q[1] + 1
            else:
                got = TOPLEN
                while p + got < n and src[p + got] == src[p + got - d]:
                    got += 1
            run[d] = p, got
            self.far[p] = got, d

    def runs(self, offs):
        """For each of these offsets, at each place, how many bytes match."""
        np, n, a = self.np, self.n, self.a
        out = np.zeros((len(offs), n), np.int32)
        for k, o in enumerate(offs):
            if o >= n:
                continue
            ne = np.nonzero(a[o:] != a[:-o])[0] + o
            end = np.concatenate([ne, [n]])
            at = np.arange(o, n)
            out[k, o:] = end[np.searchsorted(end, at)] - at
        return out


def copy(n):
    """A copy's bytes, clocks: a long one goes by words."""
    return CLOCKS["byte"] * n if n <= TOP else CLOCKS["word"] * n


def parse(m, la, own, lb):
    """The cheapest way through, for these code lengths: [(a literal, 0) or (a length, its offset)]."""
    np, src, n = m.np, m.src, m.n
    c = CLOCKS
    ra, rl = la.get(RAW, 10) * B2 + 8 * B2 + c["raw"] * C2, la.get(LONG, 10) * B2 + 8 * B2 + c["long"] * C2
    lit = [(la[s] * B2 if s in la else ra) + c["lit"] * C2 for s in range(256)]
    lens = np.array([(la[LEN + v] * B2 if LEN + v in la else rl) + (c["match"] + c["byte"] * v) * C2 for v in range(2, TOPLEN + 1)], np.int64)
    esc = lb.get(255, 10) * B2 + 8 * B2 + c["high"] * C2
    high = np.array([lb[h] * B2 if h in lb and h != 255 else esc for h in range(256)], np.int64) + 8 * B2 + c["high"] * C2
    offc = np.where(m.near > 0, high[m.near >> 8], INF)
    pick = m.near.copy()
    r = m.runs(own)
    code = [lb[256 + k] * B2 for k in range(len(own))]
    for k in sorted(range(len(own)), key=lambda k: -code[k]):         # (the cheapest last: it stays)
        rk = r[k]
        for v in range(2, TOPLEN + 1):
            w = np.nonzero((rk >= v) & (offc[v - 2] >= code[k]))[0]
            if not len(w):
                break
            offc[v - 2, w] = code[k]
            pick[v - 2, w] = own[k]
    many = (offc < INF).sum(0)
    offc += lens[:, None]
    rows, many = offc.T.tolist(), many.tolist()
    # a match over TOPLEN goes whole
    longs = {}
    for p, (got, d) in m.far.items():
        longs[p] = [(int(high[d >> 8]), got, d)]
    for k in range(len(own)):
        for p in np.nonzero(r[k] > TOPLEN)[0].tolist():
            q = longs.setdefault(p, [])
            q.append((code[k], int(r[k, p]), own[k]))
    best = [0] * (n + TOPLEN + 2)
    step, off = [1] * n, [0] * n
    wide = rl + 16 * B2 + c["high"] * C2
    fixed = c["match"] * C2
    for i in range(n - 1, -1, -1):
        b = lit[src[i]] + best[i + 1]
        w = many[i]
        if w:
            ways = list(map(add, rows[i][:w], best[i + 2:i + 2 + w]))
            v = min(ways)
            if v < b:
                b = v
                step[i] = k = ways.index(v) + 2
                off[i] = -k
        for oc, got, d in longs.get(i, ()):
            v = oc + fixed + (la[LEN + got] * B2 if got <= TOP and LEN + got in la else rl if got < 256 else wide) + copy(got) * C2 + best[i + got]
            if v < b:
                b, step[i], off[i] = v, got, d
        best[i] = b
    out, i = [], 0
    while i < n:
        k, d = step[i], off[i]
        if not d:
            out.append((src[i], 0))
            i += 1
            continue
        out.append((k, int(pick[k - 2, i]) if d < 0 else d))
        i += k
    return out, best[0]


def plan(way):
    lits, lens, offs = {}, {}, {}
    for v, o in way:
        if o:
            lens[v] = lens.get(v, 0) + 1
            offs[o] = offs.get(o, 0) + 1
        else:
            lits[v] = lits.get(v, 0) + 1
    return (plan_a(lits, lens),) + tuple(plan_b(offs))


def pack(src):
    """bytes -> the stream, or None: these do not pack."""
    src = bytes(src)
    assert 16 <= len(src) < 65536
    m = Matches(src)
    la = {s: 6 for s in range(256)}
    la.update({LEN + v: 6 for v in range(2, 34)})
    own, lb = [], {h: 6 for h in range(256)}
    got = None
    for _ in range(ROUNDS):
        way, _ = parse(m, la, own, lb)
        la, own, lb = plan(way)
        z = write(way, la, own, lb)
        w = worth(z, way)
        if got is None or w < got[0]:
            got = w, z, way, la, own, lb
        else:
            break
    _, z, way, la, own, lb = got
    # the tail: the last symbols given up for their bytes, a match's end before all of it, until the
    # stream can be unpacked over itself
    tail = 0
    while tail < TAIL or ahead(z, len(src)):
        v, o = way.pop()
        most = v - (TAIL - tail) if o and tail < TAIL else 0         # (what may stay of a match)
        less = 0 if most < 2 else most if LONG in la else max((k for k in range(2, min(most, TOP) + 1) if LEN + k in la), default=0)
        if less:
            way.append((less, o))
            v -= less
        tail += v if o else 1
        if tail > 255:
            return None
        z = write(way, la, own, lb, src[len(src) - tail:])
    return z


# --------------------------------------------------------------------------
# kept from build to build
# --------------------------------------------------------------------------
def _made(src, where):
    """(stream or None, clocks) of `src`, from `where` or made and put there. The name is the input's and
    this file's own sum, so a change of either is another file."""
    at = where and Path(where) / hashlib.sha256(SELF + hashlib.sha256(src).digest()).hexdigest()
    if at and at.exists():
        b = at.read_bytes()
    else:
        z, t = pack(src), 0
        if z is not None:
            assert unpack(z, len(src)) == src and not ahead(z, len(src))
            t = sum(took(z, len(src)))
        b = struct.pack("<I", t) + (z or b"")
        if at:
            at.parent.mkdir(parents=True, exist_ok=True)
            new = at.with_name("%s.%d" % (at.name, os.getpid()))
            new.write_bytes(b)
            new.replace(at)
    return b[4:] or None, struct.unpack_from("<I", b)[0]


SELF = hashlib.sha256(Path(__file__).read_bytes()).digest()


def packed(src, where=None):
    """(the stream, or None where there is none; the clocks it takes to unpack), kept in the
    directory `where`."""
    return _made(bytes(src), where)


def part(src, where):
    """tools/os88pkg.py --part-packer's: a part's stream, or None (SPEC.md 20.12.7.8)."""
    return packed(src, Path(where) / "ffpack")[0]


def ahead_of(many, where):
    """These inputs packed and kept, a process a core: `packed` finds them."""
    todo = sorted({bytes(b) for b in many if not (Path(where) / hashlib.sha256(
        SELF + hashlib.sha256(bytes(b)).digest()).hexdigest()).exists()}, key=len, reverse=True)
    if len(todo) > 1:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(min(len(todo), os.cpu_count() or 1)) as ex:
            list(ex.map(_made, todo, [where] * len(todo)))


def clocks(way):
    """What the unpacking takes, clocks."""
    c = CLOCKS
    return sum(c["match"] + copy(v) if o else c["lit"] for v, o in way)


def took(z, n):
    """What each symbol of a stream takes to unpack, clocks."""
    made, was = [], 0
    unpack(z, n, made)
    for m, _, coded, *_ in made:
        yield clocks([(m - was, 1) if coded else (0, 0)])
        was = m


def worth(z, way):
    return len(z) * BYTE + clocks(way)


def write(way, la, own, lb, tail=b""):
    out = Bits()
    out.put(len(tail), 8)
    out.put(len(own), 8)
    for o in own:
        out.put(-o & 0xFFFF, 16)
    for ls in (lb, la):
        for v in firsts(ls):
            out.put(v, 8)
    for ls, n in ((lb, 256 + len(own)), (la, 512)):
        for v, k in table_nibbles(ls, n):
            out.put(v, k)
    ca, cb = codes(la), codes(lb)
    at = {o: 256 + i for i, o in enumerate(own)}
    for v, o in way:
        if not o:
            if v in ca:
                out.put(*ca[v])
            else:
                out.put(*ca[RAW])
                out.put(v, 8)
            continue
        if v <= TOP and LEN + v in ca:
            out.put(*ca[LEN + v])
        else:
            out.put(*ca[LONG])
            out.put(v if v < 256 else 0, 8)
            if v > 255:
                out.put(v, 16)
        if o in at:
            out.put(*cb[at[o]])
            continue
        h = o >> 8
        if h in cb and h != 255:
            out.put(*cb[h])
        else:
            out.put(*cb[255])
            out.put(h, 8)
        out.put(o & 255, 8)
    return out.done() + tail


# --------------------------------------------------------------------------
# the reference unpacker
# --------------------------------------------------------------------------
def unpack(z, n, trace=None):
    """The stream's n bytes. trace: a list that gets (bytes made, whole bytes read, a match?) a symbol."""
    at = 0

    def bits(k):
        nonlocal at
        v = (int.from_bytes(z[at >> 3:(at >> 3) + 4], "little") >> (at & 7)) & ((1 << k) - 1)
        at += k
        return v

    def table(count, first):
        ls, i = {}, 0
        while i < count:
            v = bits(4)
            if v == 15:
                i += 8 + bits(8)
            elif v > 8:
                i += v - 7
            else:
                if v:
                    ls[i] = v
                i += 1
        assert i == count
        look = [None] * 256
        assert first == firsts(ls)
        for s, (c, k) in codes(ls).items():
            for j in range(c, 256, 1 << k):
                look[j] = s, k
        return look

    def symbol(look):
        nonlocal at
        s, k = look[bits(8)]
        at += k - 8
        return s
    t = bits(8)
    own = [bits(8)]
    own = [-bits(16) & 0xFFFF for _ in range(own[0])]
    fb, fa = (bytes(bits(8) for _ in range(8)) for _ in "ba")
    b, a = table(256 + len(own), fb), table(512, fa)
    out = bytearray()
    while len(out) < n - t:
        s = symbol(a)
        if s <= RAW:
            out.append(s if s < RAW else bits(8))
        else:
            v = s - LEN
            if s == LONG:
                v = bits(8) or bits(16)
            o = symbol(b)
            high = o < 256
            if o > 255:
                o = own[o - 256]
            else:
                o = (bits(8) if o == 255 else o) << 8
                o |= bits(8)
            assert v > 1 and 0 < o <= len(out)
            if o >= v:
                out += out[-o:len(out) - o + v]
            else:
                out += (out[-o:] * (v // o + 1))[:v]
        if trace is not None:
            trace.append((len(out), at >> 3, s > RAW, s == RAW, s == LONG, s > RAW and high))
    assert len(out) == n - t and (at + 7 >> 3) + t == len(z), (at, len(z))
    return bytes(out) + z[len(z) - t:]


def ahead(z, n):
    """How many bytes further back than its output's end a stream would have to end, to be unpacked over
    itself: 0 of any that `pack` makes. (A symbol's bits are all read before a byte of it is written, and the
    byte the next one begins in is read again.)"""
    made = []
    unpack(z, n, made)
    return max(0, max((m - (n - len(z) + r) for m, r, *_ in made[:-1]), default=0), made[-1][0] - (n - z[0]) if made else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    if a.selfcheck:
        some = [b"ab" * 9, b"\0" * 5000, bytes(range(256)) * 3, hashlib.sha256(b"x").digest() * 2, b"\0\1" * 700 + b"\0" * 3000,
                b"".join(hashlib.sha256(bytes([i])).digest() for i in range(40)), b"ab" * 40 + b"xyzw" * 90 + b"ab" * 200]
        for b in some + [f.read_bytes() for f in a.files]:
            z = pack(b)
            if z is None:
                print("ffpack: %6d do not pack" % len(b))
                continue
            assert unpack(z, len(b)) == b
            assert not ahead(z, len(b)) and z[0] >= TAIL
            print("ffpack: %6d -> %6d, a tail of %d" % (len(b), len(z), z[0]))
        return
    for f in a.files:
        z = pack(f.read_bytes())
        if a.out:
            a.out.write_bytes(z)
        print("%s: %d -> %d" % (f, f.stat().st_size, len(z)))


if __name__ == "__main__":
    sys.exit(main())
