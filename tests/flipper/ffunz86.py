#!/usr/bin/env python3
"""apps/flipper/ffunz.inc under Unicorn's 8086, against tools/ffpack.py (docs/FLIPPER-SPEC.md 117).

    python3 tests/flipper/ffunz86.py [FILE ...] [--break offset|end|source]

A stub assembles the include alone. Whole streams first - made runs and noise, long copies, offsets
that have no code, literals that have none, and each FILE's (none given: build/'s five parts of the
game and every chunk of its table files) - unpacked behind their own packed bytes in ONE segment, as a
launch has them, and in one of its own. Then every stream damaged: a bit, some bytes, half of it noise,
its end cut off, its size told wrong. Of a damaged one it asks what a bad disk must never do:

    a byte written outside its place, or into the code's segment but for the unpacker's own; a byte READ
    outside the stream and the place of its output (kern_mega stops a package that reads past a
    segment's end); a run that does not end.

And THE PACKER IS THE SAME EVERYWHERE: the made streams' sum is PACKED below, whatever Python and numpy this
is. A change of tools/ffpack.py's choices moves it, and then it is written again.

--break takes a check out of the include - a copy's offset, where a copy ends, where the stream does - and
the row must go red.
"""
import argparse
import hashlib
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import ffpack              # noqa: E402

STUB = """
    cpu 8086
    org 0
[map symbols %s]
%%define OP_BSS 0
    call fpk_unpack
    hlt
%%include "%s"
code_end:
    align 16, db 0
os88_image_end:
    times FPK_ROOM db 0
"""
PACKED = "9428f3e76045ea8b"
BREAKS = {"offset": ("    jnc .bad3", 2), "end": ("    ja .bad2", 1), "source": ("    jb .bad\n", 1)}
CODE, SRC, DST, STK = 0x1000, 0x2000, 0x4000, 0x7000


def build(broken):
    src = (ROOT / "apps/flipper/ffunz.inc").read_text()
    if broken:
        what, n = BREAKS[broken]
        assert src.count(what) == n
        src = src.replace(what, "    nop\n")
    with tempfile.TemporaryDirectory(prefix="ffunz86-") as d:
        d = Path(d)
        (d / "x.inc").write_text(src)
        (d / "s.asm").write_text(STUB % (d / "s.map", d / "x.inc"))
        subprocess.run(["nasm", "-f", "bin", "-w+error", "-o", str(d / "s.bin"), str(d / "s.asm")], check=True)
        sy = {f[2]: int(f[0], 16) for f in map(str.split, (d / "s.map").read_text().splitlines()) if len(f) == 3 and f[2] in (
            "code_end", "os88_image_end", "fpk_unpack")}
        return (d / "s.bin").read_bytes(), sy


class Machine:
    def __init__(self, code, sy):
        import unicorn
        import unicorn.x86_const as X
        self.X, self.uc, self.code, self.sy = X, unicorn, code, sy
        self.u = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_16)
        self.u.mem_map(0, 0x100000)

    def watch(self, kind, good, what):
        """A hook on every address that is in none of `good`, [(first, past)]."""
        def hit(u, k, at, size, value, _):
            self.bad = self.bad or "%s %d at %05Xh" % (what, size, at)
        at, hooks = 0, []
        for a, b in sorted(good) + [(0x100000, 0)]:
            if a > at:
                hooks.append(self.u.hook_add(kind, hit, begin=at, end=a - 1))
            at = max(at, b)
        return hooks

    def run(self, z, n, said=None, over=True):
        """-> (CF, the n bytes, what it did that it must not). over: in the output's own segment, the stream's end
        where the output's is (or as low as the stream goes)."""
        u, X, uc = self.u, self.X, self.uc
        size = said or n
        u.mem_write(CODE * 16, self.code)
        seg, at = (DST, max(0, size - len(z))) if over else (SRC, 7)
        u.mem_write(DST * 16, b"\xA5" * 0x10000)
        u.mem_write(seg * 16 + at, z)
        out, own = (DST * 16, DST * 16 + size), (CODE * 16 + self.sy["fpk_unpack"], CODE * 16 + len(self.code))
        stack = (STK * 16, STK * 16 + 0x10000)
        self.bad = None
        # (a hook sees where an access BEGINS: a word at an end's last byte goes over it, which `last` is for)
        hooks = self.watch(uc.UC_HOOK_MEM_WRITE, [out, own, stack], "wrote")
        hooks += self.watch(uc.UC_HOOK_MEM_READ, [out, (seg * 16 + at, seg * 16 + at + len(z)), (CODE * 16, own[1]), stack], "read")

        def last(u, k, at, size, value, _):
            if size > 1:
                self.bad = self.bad or "%d bytes at %05Xh, over an end" % (size, at)
        hooks.append(u.hook_add(uc.UC_HOOK_MEM_WRITE, last, begin=out[1] - 1, end=out[1] - 1))
        if not over:
            hooks.append(u.hook_add(uc.UC_HOOK_MEM_READ, last, begin=seg * 16 + at + len(z) - 1, end=seg * 16 + at + len(z) - 1))
        for r, v in dict(CS=CODE, DS=CODE, ES=DST, SS=STK, SP=0xFFFE, BP=seg, SI=at, DI=0, CX=len(z), DX=size, EFLAGS=2).items():
            u.reg_write(getattr(X, "UC_X86_REG_" + r), v)
        u.emu_start(CODE * 16, CODE * 16 + 3, count=60 * (size + len(z)) + 100000)
        ip, ds, es, sp = (u.reg_read(getattr(X, "UC_X86_REG_" + r)) for r in ("IP", "DS", "ES", "SP"))
        for h in hooks:
            u.hook_del(h)
        if ip != 3:
            self.bad = self.bad or "did not end"
        elif (ds, es, sp) != (CODE, DST, 0xFFFE):
            self.bad = self.bad or "left DS, ES or SP another"
        return u.reg_read(X.UC_X86_REG_EFLAGS) & 1, bytes(u.mem_read(DST * 16, size)), self.bad


def made():
    r = random.Random(117)
    noise = bytes(r.randrange(256) for _ in range(3000))
    yield "a run", b"\0" * 9000
    yield "two in turn", b"\1\2" * 3000 + b"\0" * 70 + noise[:40]
    yield "noise there twice", noise + noise + noise[100:900]
    yield "many symbols", bytes(r.choice((r.randrange(256), r.randrange(16), 7)) for _ in range(9000)) + b"\7" * 300
    yield "far copies", b"".join(noise[k:k + 4 + k % 130] for k in (r.randrange(2800) for _ in range(900)))
    yield "a small one", b"abcabcabcabcabcabcabcabc"


def files(names):
    if names:
        for f in names:
            yield Path(f).name, Path(f).read_bytes()
        return
    import fftable as T
    A, seen = T.A, set()
    for n in ("ffeng", "ffvga", "ffcga", "ffherc", "ffshell"):
        yield n, (ROOT / "build" / (n + ".bin")).read_bytes()
    for t in sorted((ROOT / "build").glob("*.FFT")):
        f = t.read_bytes()
        for i in range(struct.unpack_from("<H", f, A["FFT_NCHUNK"])[0]):
            cid, card, fl, seq, off, plen, ulen = struct.unpack_from("<BBBBIHH", f, A["FFT_DIR"] + A["FFD_SIZE"] * i)
            if fl & A["FFDF_PACKED"] and not fl & A["FFDF_INLINE"] and off:
                z = f[off:off + plen]
                if z not in seen:
                    seen.add(z)
                    yield "%s %s #%d" % (t.stem, T.NAMES[cid], seq), (z, ulen + (fl & A["FFDF_LIST"]))


def damaged(z, n, r):
    """(what, the stream, the size told)"""
    y = bytearray(z)
    y[r.randrange(len(y))] ^= 1 << r.randrange(8)
    yield "a bit", bytes(y), n
    y = bytearray(z)
    for _ in range(r.choice((3, 20))):
        y[r.randrange(len(y))] = r.randrange(256)
    yield "some bytes", bytes(y), n
    y = bytearray(z)
    if y[1]:
        y[2:2 + 2 * y[1]] = bytes(r.randrange(256) for _ in range(2 * y[1]))
        yield "other offsets", bytes(y), n
        y = bytearray(z)
    y[r.randrange(min(300, len(y)))] = r.randrange(256)
    yield "a byte of its tables", bytes(y), n
    k = r.randrange(len(z))
    yield "noise from the middle", z[:k] + bytes(r.randrange(256) for _ in range(len(z) - k)), n
    yield "cut short", z[:max(1, r.randrange(len(z)))], n
    yield "its size less", z, max(1, r.randrange(n))
    yield "its size more", z, min(65000, n + 1 + r.randrange(500))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--break", dest="broken", choices=BREAKS)
    a = ap.parse_args()
    m, r, wrong, whole, hurt, refused = Machine(*build(a.broken)), random.Random(8088), 0, 0, 0, 0

    def say(what):
        nonlocal wrong
        wrong += 1
        if wrong <= 20:
            print("ffunz86: " + what)
    own = hashlib.sha256(b"".join(ffpack.pack(b) for _, b in made())).hexdigest()[:16]
    if own != PACKED:
        say("the packer packs the made streams to %s and not to %s" % (own, PACKED))
    for name, b in [*made(), *files(a.files)]:
        z, n = b if isinstance(b, tuple) else (ffpack.packed(b, ROOT / "build/ffpack")[0], len(b))
        b = ffpack.unpack(z, n)
        for over in (True, False):
            cf, out, did = m.run(z, n, over=over)
            whole += 1
            if cf or out != b or did:
                say("%s, %s: CF %d, %s%s" % (name, "over itself" if over else "apart", cf, "right" if out == b else "WRONG", ", " + did if did else ""))
        for over in (True, False):
            for what, y, size in damaged(z, n, r):
                if over and len(y) > size:
                    continue
                cf, out, did = m.run(y, size, over=over)
                hurt += 1
                refused += cf
                if did:
                    say("%s, %s, %s: it %s" % (name, what, "over itself" if over else "apart", did))
    print("ffunz86: %d streams whole, %d damaged (%d of them refused; the others end where they should with other "
          "bytes, which a sum is for): %s" % (whole, hurt, refused, "%d WRONG" % wrong if wrong else "right"))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
