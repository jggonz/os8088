"""pack(), unpack() and blob(): the LZ4-style coder the browser pages' data is in.

This was the builder of sim/flipper.html, Event Horizon's page alone, which
../web/ replaced on 2026-12-23 (every table on one page). What is left is used by
k640/page/mkpage.py, k640/kprops.py, k640/ball/kball.py and retro/mkplay.py.
"""
import base64

import numpy as np


def pack(src, depth=32):
    """An LZ4-style block: token (literals << 4 | match - 4), 255-runs, a
    16-bit offset; the page's unlz() reads it. The search keeps a chain of
    the last `depth` places each four bytes were seen and takes the longest
    match, one byte later if that is longer still (the first packer took the
    last place only: the same format, a third larger)."""
    src = bytes(src)
    n = len(src)
    out = bytearray()
    table = {}
    anchor = i = 0

    def emit(a, b, mlen, off):
        ll = b - a
        out.append((min(ll, 15) << 4) | (min(mlen - 4, 15) if mlen else 0))
        if ll >= 15:
            rem = ll - 15
            while rem >= 255:
                out.append(255)
                rem -= 255
            out.append(rem)
        out.extend(src[a:b])
        if mlen:
            out.append(off & 255)
            out.append(off >> 8)
            if mlen - 4 >= 15:
                rem = mlen - 4 - 15
                while rem >= 255:
                    out.append(255)
                    rem -= 255
                out.append(rem)

    def best(i):
        bl, bo = 0, 0
        for cand in reversed(table.get(src[i:i + 4], ())[-depth:]):
            if i - cand >= 65536:
                break
            m = 4
            while i + m < n and src[cand + m] == src[i + m]:
                m += 1
            if m > bl:
                bl, bo = m, i - cand
        return bl, bo

    def seen(i):
        table.setdefault(src[i:i + 4], []).append(i)

    while i < n - 4:
        bl, bo = best(i)
        if not bl:
            seen(i)
            i += 1
            continue
        seen(i)
        if i + 1 < n - 4 and best(i + 1)[0] > bl + 1:    # a longer one starts a byte on: a literal first
            i += 1
            continue
        emit(anchor, i, bl, bo)
        for j in range(i + 1, min(i + bl, n - 4)):
            seen(j)
        i += bl
        anchor = i
    emit(anchor, n, 0, 0)
    return bytes(out)


def unpack(src, n):
    """The decoder, as the page has it (used here to check pack())."""
    out = bytearray()
    i = 0
    while i < len(src):
        t = src[i]
        i += 1
        ll = t >> 4
        if ll == 15:
            while True:
                b = src[i]
                i += 1
                ll += b
                if b != 255:
                    break
        out += src[i:i + ll]
        i += ll
        if i >= len(src):
            break
        off = src[i] | (src[i + 1] << 8)
        i += 2
        ml = t & 15
        if ml == 15:
            while True:
                b = src[i]
                i += 1
                ml += b
                if b != 255:
                    break
        ml += 4
        p = len(out) - off
        for _ in range(ml):
            out.append(out[p])
            p += 1
    assert len(out) == n
    return bytes(out)


def blob(a):
    raw = bytes(a) if not isinstance(a, np.ndarray) else a.tobytes()
    z = pack(raw)
    assert unpack(z, len(raw)) == raw
    return dict(n=len(raw), z=base64.b64encode(z).decode("ascii"))
