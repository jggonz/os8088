#!/usr/bin/env python3
"""docs/plans/O88-COMPRESSION-PLAN.md 13 wave 0 - the compression formats round-trip.

`tools/os88lz.py` is the REFERENCE implementation of both formats and the
kernel's decoders are the copy, so this row is what makes that claim mean
something: everything it compresses, it decompresses back to the same bytes.

It is the FAST tier, so the corpus is small and fixed. **The point of the
fixed part is the awkward cases, not the volume** - an empty file, one byte,
a file shorter than LZ4's 12-byte match limit, a run of one value long enough
to need extended lengths, and incompressible noise are each a place a length
field or an end-of-block rule is got wrong, and none of them appears in a real
package. `python3 tools/os88lz.py --selfcheck` is the same check over every
binary the tree builds and runs in soak (`lzfmt-all`).

**The in-place margin is asserted here too, at ZERO** (SPEC.md 20.13.7). The
loader reads a compressed image into the TOP of the region it is about to
decompress into, `image - file` above the base, so the writer must never
overtake the reader; every stream ends in a raw tail cut at the peak of
(produced - consumed), which is what makes exactly that placement enough,
and `os88lz.in_place_margin` simulates the decode to check it. A cut that
went wrong would otherwise be found by the loader, at run time, on a machine.

**And the `CZ` container's two refusals** (SPEC.md 20.14.5), because both are
silent: a file that does not get smaller and a file whose PACKED form reaches
64KB are stored plain, the second because `lz_decomp_x` reads its source inside
one segment. BEVERLY.MOD is the subject that matters and it is checked here as
a whole - 116,085 bytes through the container and back - which is also the only
place the tree checks a stream whose OUTPUT crosses a segment without booting
a machine to do it.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
import os88lz                                             # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
MARGIN_MAX = 0           # the loader reserves NOTHING above image - file:
                         # the tail is what makes that enough, so a stream
                         # that needs more must say so HERE and not by
                         # corrupting a neighbour's region


def half_text(n, seed=7):
    """n bytes that pack to about half: words from a small vocabulary with
    runs of noise between them. Deterministic, and nothing in it matches
    further back than a window can see."""
    x, words = seed, []
    def rnd():
        nonlocal x
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        return x >> 16
    for _ in range(400):
        words.append(bytes(97 + rnd() % 26 for _ in range(3 + rnd() % 6)))
    out = bytearray()
    while len(out) < n:
        if rnd() % 100 < 35:
            out += bytes(rnd() & 0xFF for _ in range(1 + rnd() % 5))
        else:
            out += words[rnd() % 400] + b" "
    return bytes(out[:n])


def big_lzb():
    """SPEC.md 20.14.5.1, 20.14.5.2 and 20.15.4: a stream over 64KB is a FILE.

    The decoder's input crosses a segment in BOTH formats now, so cz_wrap must
    accept a packed form past 64KB in each and round-trip it; and the machine
    encoder's mirror must round-trip a source that big, with a match longer
    than its 32KB cap in it so the cap is exercised rather than assumed."""
    fails = []
    data = half_text(150000)
    blob, did = os88lz.cz_wrap(data, os88lz.LZB)
    if not did or len(blob) <= 0x10000:
        fails.append("150,000 bytes of half-text: cz_wrap LZB gave %d bytes "
                     "(%s) - wanted a packed form PAST 64KB, accepted"
                     % (len(blob), "packed" if did else "refused"))
    elif os88lz.cz_unwrap(blob) != data:
        fails.append("the >64KB LZB 'CZ' file does not round-trip")
    lz4, did4 = os88lz.cz_wrap(data, os88lz.LZ4)
    if not did4 or len(lz4) <= 0x10000:
        fails.append("150,000 bytes of half-text: cz_wrap LZ4 gave %d bytes "
                     "(%s) - wanted a packed form PAST 64KB, accepted "
                     "(SPEC.md 20.14.5.2)"
                     % (len(lz4), "packed" if did4 else "refused"))
    elif os88lz.cz_unwrap(lz4) != data:
        fails.append("the >64KB LZ4 'CZ' file does not round-trip")
    run = data[:40000] + b"\x5A" * 70000 + data[40000:100000]
    for subj, src in (("half-text", data), ("a 70KB run", run)):
        z = os88lz.lzb_compress_machine(src)
        if z is None:
            fails.append("the machine encoder refused %d bytes of %s"
                         % (len(src), subj))
            continue
        try:
            back = os88lz.lzb_decompress(z, len(src))
        except ValueError as e:
            back = None
            fails.append("machine LZB of %s: %s" % (subj, e))
        if back is not None and back != src:
            fails.append("machine LZB of %s does not round-trip" % subj)
        m = os88lz.in_place_margin(src, os88lz.LZB, packed=z)
        if m:
            fails.append("machine LZB of %s needs a margin of %d" % (subj, m))
        print("t_lzfmt: machine LZB, %s: %d -> %d bytes"
              % (subj, len(src), len(z)))
    return fails


def lengths():
    """SPEC.md 20.14.5.3: no length the kernel's decoder cannot count.

    kernel/lz.inc holds a match length - and an LZ4 literal run - in ONE
    16-bit register. Both encoders once wrote a single match for a run of one
    byte past 64KB, which the host decoder expanded and the kernel's refused,
    so the build's round trip passed a file the machine could not read. So:
    the encoder must split such a run, AND the host decoder must refuse a
    hand-built stream that does not - the second is the negative control,
    because a cap that is never tested against an over-length stream is a
    cap nobody knows the decoder agrees with."""
    fails = []
    run = b"\x00" * 70000
    z = os88lz.compress(run, os88lz.LZ4)
    try:
        ok = os88lz.decompress(z, os88lz.LZ4, len(run)) == run
    except ValueError as e:
        ok = False
        fails.append("LZ4 of a 70,000-byte run: %s" % e)
    if not ok and not fails:
        fails.append("LZ4 of a 70,000-byte run does not round-trip")
    # ...and the over-length streams, built by hand: a 70,000-byte match
    lz4 = bytearray(b"\x05\x00")              # T = 5
    os88lz._lz4_emit(lz4, b"A", 70000, 1)
    lz4 += b"AAAAA"
    w = os88lz._BitOut()
    w.bit(0)
    w.byte(0x41)                               # a literal...
    w.bit(1)
    w.gamma(70000)                             # ...then a 70,000-byte match
    w.gamma(2)
    w.byte(1)                                  # at offset 1
    lzb = (5).to_bytes(2, "little") + bytes(w.buf) + b"AAAAA"
    for fmt, blob in ((os88lz.LZ4, lz4), (os88lz.LZB, lzb)):
        try:
            os88lz.decompress(bytes(blob), fmt, 70006)
            fails.append("the host %s decoder accepted a 70,000-byte match: "
                         "the kernel's counts it in one register and refuses "
                         "it, so the two disagree (SPEC.md 20.14.5.3)"
                         % os88lz.NAMES[fmt])
        except ValueError:
            pass
    print("t_lzfmt: a 70KB run: LZ4 %d bytes, and both decoders refuse a "
          "match past a word" % len(z))
    return fails


def calls(n=12000, seed=3):
    """n bytes shaped like 8086 code: short runs of unique bytes, each ending
    in a `call rel16` to one of a dozen routines. At its own site every call
    is different bytes; once the filter has made the targets absolute they
    are a dozen three-byte strings - which is the whole of SPEC.md 20.13.9."""
    x, out = seed, bytearray()
    def rnd():
        nonlocal x
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        return x >> 16
    targets = [rnd() % n for _ in range(12)]
    while len(out) < n - 3:
        for _ in range(rnd() % 7):
            out.append(rnd() & 0x7F)            # never E8 by accident
        t = targets[rnd() % len(targets)]
        rel = (t - (len(out) + 3)) & 0xFFFF
        out += bytes((0xE8, rel & 0xFF, rel >> 8))
    return bytes(out[:n])


def filtered():
    """The near-call filter (SPEC.md 20.13.9): a bijection on ANY input, taken
    only when it makes the stream shorter, invisible to every reader that goes
    through os88lz.decompress, at zero in-place margin like every stream - and
    REFUSED by a decoder that predates it, which is what makes it safe to ship
    with no format code. That last one is asserted against this module's own
    plain decoders, which read the escape as a tail longer than the stream
    exactly as an older kernel's lz_decomp_x does."""
    fails = []
    edge = [b"", b"\xE8", b"\xE8\xE8", b"\xE8\xE8\xE8", b"\xE8\xE8\xE8\xE8",
            b"ab\xE8", b"a\xE8\x01", b"\xE8\xFF\xFF" * 50, b"\xE8" * 999,
            bytes(range(256)) * 9]
    for d in edge + [calls()] + [d for _, d in corpus()]:
        if os88lz.bcj_decode(os88lz.bcj_encode(d)) != d:
            fails.append("the filter does not invert on %d bytes" % len(d))
    code = calls()
    for fmt in (os88lz.LZ4, os88lz.LZB):
        tag = "filtered/%s" % os88lz.NAMES[fmt]
        z = os88lz.compress(code, fmt, filt=True)
        plain = os88lz.compress(code, fmt)
        if not os88lz.is_filtered(z):
            fails.append("%s: a call-dense image (%d -> %d plain) did not take "
                         "the filter" % (tag, len(code), len(plain)))
            continue
        if len(z) >= len(plain):
            fails.append("%s: took the filter at %d against %d plain"
                         % (tag, len(z), len(plain)))
        if os88lz.decompress(z, fmt, len(code)) != code:
            fails.append("%s: does not round-trip" % tag)
        m = os88lz.in_place_margin(code, fmt, packed=z)
        if m:
            fails.append("%s: in-place margin %d - the escape is consumed "
                         "before anything is produced, so it must be 0" % (tag, m))
        try:
            (os88lz.lz4_decompress(z, len(code)) if fmt == os88lz.LZ4
             else os88lz.lzb_decompress(z, len(code)))
            fails.append("%s: a decoder that predates the filter ACCEPTED a "
                         "filtered stream - an older kernel would run "
                         "scrambled code" % tag)
        except ValueError:
            pass
        noise = os88lz.compress(bytes(edge[-1]), fmt, filt=True)
        if os88lz.is_filtered(noise) and len(noise) >= len(
                os88lz.compress(bytes(edge[-1]), fmt)):
            fails.append("%s: took the filter where it did not pay" % tag)
    big = code * 6
    if os88lz.is_filtered(os88lz.compress(big, os88lz.LZ4, filt=True)):
        fails.append("an output past 64KB was filtered - the decoder runs the "
                     "inverse over ES:0..DI and cannot reach it")
    print("t_lzfmt: the filter - %d bytes of calls, LZ4 %d plain / %d filtered"
          % (len(code), len(os88lz.compress(code, os88lz.LZ4)),
             len(os88lz.compress(code, os88lz.LZ4, filt=True))))
    return fails


def escape_reserved():
    """A T word of 0xFFFF is the filter's ESCAPE (SPEC.md 20.13.9.4), and a
    real tail of exactly that many bytes was legal before it: so _cut, which
    every encoder ends in, refuses it as it refuses a longer one, and a
    decoder given an output past FILT_MAX reads it as the plain tail an
    earlier kernel's Compress verb could have written."""
    fails = []
    for n, ok in ((0xFFFE, True), (0xFFFF, False)):
        src = b"A" * 10 + bytes(range(256)) * (n // 256) + bytes(n % 256)
        try:
            z = os88lz._cut(src, bytearray(2) + b"sym", [(10, 5)])
            if not ok:
                fails.append("_cut wrote a T of 0x%04X - the filter's escape"
                             % int.from_bytes(z[:2], "little"))
        except ValueError:
            if ok:
                fails.append("_cut refused a tail of 0x%04X" % n)
    tail = bytes(range(256)) * 255 + bytes(255)
    old = b"\xFF\xFF" + bytes([0x15, 0x41, 0x01, 0x00]) + tail
    want = b"A" * 10 + tail
    if os88lz.is_filtered(old, len(want)):
        fails.append("a plain stream with a T of 0xFFFF and %d bytes of "
                     "output was taken for a filtered one" % len(want))
    try:
        if os88lz.decompress(old, os88lz.LZ4, len(want)) != want:
            fails.append("a plain stream with a T of 0xFFFF decodes wrong")
    except ValueError as e:
        fails.append("a plain stream with a T of 0xFFFF was refused: %s" % e)
    return fails


def corpus():
    """the awkward cases, then whatever of the real tree happens to be built"""
    yield "empty", b""
    yield "one byte", b"A"
    yield "shorter than MFLIMIT", b"0123456789"
    yield "exactly MFLIMIT", b"0123456789ab"
    yield "one long run", b"\x00" * 5000
    yield "two long runs", b"\xAA" * 3000 + b"\x55" * 3000
    yield "long literal run", bytes((i * 37 + i // 251) & 0xFF
                                    for i in range(600))
    # deterministic pseudo-noise: nothing matches, so every token is literal
    x = 12345
    noise = bytearray()
    for _ in range(4000):
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        noise.append((x >> 16) & 0xFF)
    yield "incompressible noise", bytes(noise)
    yield "noise then its own copy", bytes(noise) + bytes(noise)
    for name in ("hello.o88", "mines.o88", "calc.o88"):
        p = os.path.join(ROOT, "build", name)
        if os.path.exists(p):
            yield name, open(p, "rb").read()


# The numbers each side of the compression boundary has to agree on. They are
# spelled DIFFERENTLY on the two sides - the kernel names a decoder's margin,
# a host tool names what it refuses on, and the parts SDK names what it reads
# a run HIGH by - so tests/unit/t_mirror.py, which matches by NAME, cannot see
# any of them. This is the same job for this one
# family, and every row is a pair that assembles and runs cleanly while
# disagreeing.
MIRROR = [
    ("kernel/lz.inc", "LZ_LZ4", "tools/os88lz.py", "LZ4"),
    ("kernel/lz.inc", "LZ_LZB", "tools/os88lz.py", "LZB"),
    ("kernel/lz.inc", "LZ_LZ4", "apps/os88api.inc", "OSAPI_LZ_LZ4"),
    ("kernel/lz.inc", "LZ_LZB", "apps/os88api.inc", "OSAPI_LZ_LZB"),
    ("kernel/lz.inc", "LZ_BIG", "apps/os88api.inc", "OSAPI_LZ_BIG"),
    ("kernel/disk.inc", "DSK_CZ_MARK", "tools/os88disk.py", "CZ_HINT"),
    ("kernel/disk.inc", "DSK_CZ_HDR", "tools/os88lz.py", "CZ_HDR"),
    ("kernel/disk.inc", "DSK_R_CZM", "tools/os88disk.py", "CZ_H_MARK"),
    ("kernel/disk.inc", "DSK_R_CZH", "tools/os88disk.py", "CZ_H_HI"),
    ("kernel/disk.inc", "DSK_R_CZL", "tools/os88disk.py", "CZ_H_LO"),
    ("apps/os88parts.inc", "OP_SECMAX", "tools/os88pkg.py", "OP_SECMAX"),
    ("kernel/lzfilt.inc", "LZ_ESC", "tools/os88lz.py", "LZ_ESC"),
    ("kernel/lzfilt.inc", "LZ_E8", "tools/os88lz.py", "LZ_E8"),
]
TUPLE = re.compile(r"^([A-Z_0-9]+(?:\s*,\s*[A-Z_0-9]+)+)\s*=\s*"
                   r"([0-9A-Fa-fxX]+(?:\s*,\s*[0-9A-Fa-fxX]+)+)\s*(?:#|$)",
                   re.M)


def _int(t):
    return int(t, 16) if t.lower().startswith("0x") else int(t, 0)


def constant(rel, name):
    """One integer constant out of a nasm `equ` or a Python assignment.

    The Python side has to understand `A, B = 0, 1` as well as `A = 0`,
    because both spellings are in the tools this checks and a parser that
    quietly failed to find one would report the pair as unchecked - which is
    the answer this whole function exists to avoid giving silently."""
    src = open(os.path.join(ROOT, rel)).read()
    if rel.endswith((".inc", ".asm")):
        pat = r"^%s\s+equ\s+([0-9A-Fa-fxX]+)\s*(?:;|$)" % re.escape(name)
    else:
        pat = r"^%s\s*=\s*([0-9A-Fa-fxX]+)\s*(?:#|$)" % re.escape(name)
    mm = re.search(pat, src, re.M)
    if mm:
        return _int(mm.group(1))
    if not rel.endswith((".inc", ".asm")):
        for tm in TUPLE.finditer(src):
            names = [x.strip() for x in tm.group(1).split(",")]
            if name in names:
                vals = [x.strip() for x in tm.group(2).split(",")]
                if len(vals) == len(names):
                    return _int(vals[names.index(name)])
    return None


def mirrors():
    out = []
    for af, an, bf, bn in MIRROR:
        a, b = constant(af, an), constant(bf, bn)
        if a is None or b is None:
            out.append("%s:%s / %s:%s - one of them is no longer there, so "
                       "nothing is checking the other" % (af, an, bf, bn))
        elif a != b:
            out.append("%s:%s = %d but %s:%s = %d - there is no linker here, "
                       "and both sides assemble and run while disagreeing"
                       % (af, an, a, bf, bn, b))
    return out


def deep_parse(name, data):
    """SPEC.md 20.12.7.6: LZB's FRONTIER parse (lzb_compress's `deep`, what
    os88pkg's --part-deep asks for) writes the same format - so the same
    decoder must give the bytes back, the stream must need no margin, and no
    match may be one the kernel's decoder cannot count or reach.

    The decoder is the judge: `lzb_decompress` refuses an offset past the
    output and a length past a word, and it is the reference the kernel
    copies. Three depths, because a walk cut short and a walk run to the
    end take different paths through Frontier.at: 1 stops at the first step
    above the dense keys, LZB_DEEP is the shipped figure, and the last is
    longer than any chain here."""
    fails = []
    for deep in (1, os88lz.LZB_DEEP, 1 << 30):
        tag = "%s/lzb deep %d" % (name, deep)
        try:
            z = os88lz.lzb_compress(data, deep=deep)
            back = os88lz.lzb_decompress(z, len(data))
        except Exception as e:                            # noqa: BLE001
            fails.append("%s: raised %s" % (tag, e))
            continue
        if back != data:
            fails.append("%s: round trip differs (%d -> %d -> %d bytes)"
                         % (tag, len(data), len(z), len(back)))
        elif data and os88lz.in_place_margin(data, os88lz.LZB, packed=z):
            fails.append("%s: the stream needs an in-place margin" % tag)
    if not fails and len(data) > 64:
        # ...and the point of it: with the walk unbounded it is never a BIT
        # worse than the parse it replaces. Bytes can differ by the cut, so
        # the comparison allows the tail's own granule and no more.
        a = len(os88lz.lzb_compress(data))
        b = len(os88lz.lzb_compress(data, deep=1 << 30))
        if b > a + 2:
            fails.append("%s: the frontier parse packs %d bytes, the parse "
                         "it replaces %d" % (name, b, a))
    return fails


def dictionary():
    """SPEC.md 20.12.7.7, 20.13.3: an LZB stream packed against a PRESET
    DICTIONARY decodes with it in front and to the same bytes, needs no
    margin, takes matches out of the dictionary (it packs smaller), and
    refuses to decode without it (an offset past what was produced: the
    kernel's refusal) - and a stream packed with NO dictionary decodes the
    same with one in front, which is why a caller may hold one for any row.
    A dictionary of 70KB tests the reach: no match goes further back than
    65,535, so the decoder never refuses one."""
    fails = []
    x, d = 77, bytearray()
    while len(d) < 70000:
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        d += bytes(((x >> 16) & 0x1F,)) * (1 + (x >> 8) % 3)
    d = bytes(d)
    src = d[:3000] + half_text(4000) + d[-5000:] + d[30000:31000]
    for deep in (0, os88lz.LZB_DEEP):
        tag = "dictionary/deep %d" % deep
        try:
            z = os88lz.compress(src, os88lz.LZB, deep=deep, prefix=d)
            back = os88lz.decompress(z, os88lz.LZB, len(src), prefix=d)
        except Exception as e:                            # noqa: BLE001
            fails.append("%s: raised %s" % (tag, e))
            continue
        if back != src:
            fails.append("%s: round trip differs" % tag)
        if os88lz.in_place_margin(src, os88lz.LZB, packed=z):
            fails.append("%s: the stream needs an in-place margin" % tag)
        z0 = os88lz.compress(src, os88lz.LZB, deep=deep)
        if len(z) >= len(z0):
            fails.append("%s: %d bytes against %d without it: no match came "
                         "out of the dictionary" % (tag, len(z), len(z0)))
        try:
            os88lz.lzb_decompress(z, len(src))
            fails.append("%s: decoded WITHOUT its dictionary" % tag)
        except ValueError:
            pass
        if os88lz.lzb_decompress(z0, len(src), prefix=d) != src:
            fails.append("%s: a stream with no dictionary decodes otherwise "
                         "with one in front" % tag)
    for bad in ({"filt": True}, {"fmt": os88lz.LZ4}):
        kw = dict({"fmt": os88lz.LZB}, **bad)
        try:
            os88lz.compress(src, kw.pop("fmt"), prefix=d, **kw)
            fails.append("dictionary: compress took %s with a prefix" % bad)
        except ValueError:
            pass
    return fails


def main():
    fails = []
    worst = 0
    n = 0
    for name, data in corpus():
        n += 1
        # `tight` is the packagers' LZ4 (os88pkg, cz_wrap): no MFLIMIT or
        # LASTLITS, and symbols that END ON A MATCH, T possibly 0 - the
        # empty and the twelve-byte subjects are its edges
        for fmt, tight in ((os88lz.LZ4, False), (os88lz.LZB, False),
                           (os88lz.LZ4, True)):
            tag = "%s/%s%s" % (name, os88lz.NAMES[fmt],
                               "-tight" if tight else "")
            try:
                z = os88lz.compress(data, fmt, tight=tight)
                back = os88lz.decompress(z, fmt, len(data))
            except Exception as e:                        # noqa: BLE001
                fails.append("%s: raised %s" % (tag, e))
                continue
            if back != data:
                fails.append("%s: round trip differs (%d -> %d -> %d bytes)"
                             % (tag, len(data), len(z), len(back)))
            elif data and os88lz.in_place_margin(data, fmt, packed=z):
                fails.append("%s: a stream with a tail needs a margin" % tag)
        if data:
            for fmt in (os88lz.LZ4, os88lz.LZB):
                m = os88lz.in_place_margin(data, fmt)
                worst = max(worst, m)
                if m > MARGIN_MAX:
                    fails.append("%s/%s: in-place margin %d exceeds the %d "
                                 "the loader reserves"
                                 % (name, os88lz.NAMES[fmt], m, MARGIN_MAX))
        fails += deep_parse(name, data)

    # --- the CZ container, and the file the feature is for -----------------
    beverly = os.path.join(ROOT, "apps", "tracker", "beverly.mod")
    if os.path.exists(beverly):
        plain = open(beverly, "rb").read()
        blob, did = os88lz.cz_wrap(plain)
        if not did:
            fails.append("BEVERLY.MOD no longer compresses: SPEC.md 20.14.5's "
                         "whole case rests on it")
        elif os88lz.cz_unwrap(blob) != plain:
            fails.append("BEVERLY.MOD does not survive the CZ container")
        else:
            print("t_lzfmt: BEVERLY.MOD %d -> %d bytes (%.1f%%), margin %d, "
                  "output crosses %d segments"
                  % (len(plain), len(blob), 100.0 * len(blob) / len(plain),
                     os88lz.in_place_margin(plain, os88lz.LZ4),
                     len(plain) >> 16))

    # noise does not get smaller, so cz_wrap must store it PLAIN and hand
    # back the input unchanged. (This used to be the test that an LZ4 packed
    # form past 64KB was refused for its SIZE; SPEC.md 20.14.5.2 withdrew
    # that, and big_lzb below now asserts the opposite.)
    x, big = 999, bytearray()
    while len(big) < 200000:
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        big.append((x >> 16) & 0xFF)
    blob, did = os88lz.cz_wrap(bytes(big))
    if did:
        fails.append("200,000 bytes of noise came back compressed to %d: "
                     "noise does not get smaller" % (len(blob) - 8))
    elif blob != bytes(big):
        fails.append("a refused cz_wrap did not return the input unchanged")

    fails += big_lzb()
    fails += dictionary()
    fails += filtered()
    fails += escape_reserved()
    fails += lengths()
    fails += mirrors()

    print("t_lzfmt: %d subjects x 2 formats, worst in-place margin %d bytes"
          % (n, worst))
    for f in fails:
        print("  FAIL: " + f)
    if fails:
        print("t_lzfmt: %d FAILED - tools/os88lz.py is the reference the "
              "kernel's decoders copy; a break here is a break everywhere"
              % len(fails))
        return 1
    print("t_lzfmt: PASS - both formats round-trip every subject")
    return 0


if __name__ == "__main__":
    sys.exit(main())
