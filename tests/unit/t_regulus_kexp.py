#!/usr/bin/env python3
"""t_regulus_kexp - Regulus Run's LINE LISTS MADE AGAIN (REGULUS-SPEC
19.11.7): the spine's own rr_kfix / rr_kwrap (apps/regulus/regulus.asm, the
bytes of build/regulus.bin called by label off its listing) on an 8086
emulated by unicorn, held to the host's whole form byte for byte.

A topic or an encounter chunk is STORED without its paragraphs' two line
lists and the spine makes them again at the open. A Python model that agrees
with the host's wrap does not test the guest's code (the size pass's lesson,
docs/plans/completed/REGULUS-SIZE-PASS.md), so this runs the GUEST's:

  * every topic of THE STORE, as rr_tpcopy opens it: its stored image at
    RRK_WIN, the window's is rrtext.window_bytes - TUTOR too, which is
    stored whole (the plain arm: nothing moved);
  * every chunk of every set of build/rrgen/regulus.enc, as rr_sv_enctop
    opens it: the stored image behind THE BASE's 4,096 bytes, the window's
    is rrenc.chunk_of's - and every stored image expands to no more than
    the window (RRK_ROOM), the bound the walk's no-overtake rests on;
  * the model: rrtext.expand_lists gives the same bytes as the guest;
  * the wrap alone on made-up texts at widths 1..60: blanks at the cut, a
    word past the width, a token at its widest, a text that ends in a blank,
    the empty text;
  * RED ARMS, watched go red: the guest with its token table's first width
    doctored, and with the blank's `cl` test made a no-op, must part from
    the host on the shipped text.

    python3 tests/unit/t_regulus_kexp.py
"""
import os
import random
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, done                             # noqa: E402
import rrenc as E                                           # noqa: E402
import rrtalk as R                                          # noqa: E402
import rrtext as X                                          # noqa: E402
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16             # noqa: E402
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_DX, UC_X86_REG_SI,  # noqa: E402
                               UC_X86_REG_DI, UC_X86_REG_DS, UC_X86_REG_ES,
                               UC_X86_REG_SS, UC_X86_REG_SP, UC_X86_REG_CS,
                               UC_X86_REG_BX, UC_X86_REG_BP)

BUILD = os.environ.get("OS88_BUILD", os.path.join(ROOT, "build"))
SPINE, MODELS, STACK = 0x1000, 0x3000, 0x5000
WIN, ROOM = X.TOPIC_WIN, X.TOPIC_ROOM


def labels(lst):
    out = {}
    L = open(lst, errors="replace").read().split("\n")
    for k, ln in enumerate(L):
        m = re.search(r"\s([a-z_][a-z_0-9]*):(\s|$)", ln)
        if not m or ";" in ln[:m.start()] or "'" in ln[:m.start()]:
            continue
        for j in range(k, min(k + 8, len(L))):
            a = re.match(r"\s*\d+ ([0-9A-F]{8}) [0-9A-F]", L[j])
            if a:
                out.setdefault(m.group(1), int(a.group(1), 16))
                break
    return out


class Guest(object):
    def __init__(self, image):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_16)
        self.uc.mem_map(0, 0x100000)
        self.uc.mem_write(SPINE << 4, bytes(image))
        self.uc.mem_write((SPINE << 4) + 0xFFF0, b"\xF4")   # hlt: a near ret's end

    def call(self, off, regs):
        uc = self.uc
        for r, v in regs.items():
            uc.reg_write(r, v)
        uc.reg_write(UC_X86_REG_SS, STACK)
        uc.reg_write(UC_X86_REG_SP, 0xFFFE)
        uc.mem_write((STACK << 4) + 0xFFFE, struct.pack("<H", 0xFFF0))
        uc.reg_write(UC_X86_REG_CS, SPINE)
        uc.emu_start((SPINE << 4) + off, (SPINE << 4) + 0xFFF0, count=4000000)

    def fix(self, kfix, img, at, pre=b""):
        """rr_kfix on `img` stored at MODELS:at (`pre` the bytes before it:
        THE BASE) -> the window's topic, by its own size word"""
        uc = self.uc
        uc.mem_write(MODELS << 4, bytes([0xA5]) * 0x10000)
        uc.mem_write((MODELS << 4) + at - len(pre), pre + img)
        self.call(kfix, {UC_X86_REG_ES: MODELS, UC_X86_REG_DS: SPINE, UC_X86_REG_SI: at,
                         UC_X86_REG_DI: at + len(img), UC_X86_REG_BP: 0x1234})
        check(uc.reg_read(UC_X86_REG_DS) == SPINE and uc.reg_read(UC_X86_REG_BP) == 0x1234
              and uc.reg_read(UC_X86_REG_SP) == 0, "rr_kfix keeps DS, BP and the stack",
              "its callers hold [bp - n] and DS across it")
        size = struct.unpack("<H", uc.mem_read((MODELS << 4) + WIN + 4, 2))[0]
        return bytes(uc.mem_read((MODELS << 4) + WIN, size))

    def wrap(self, kwrap, text, width):
        uc = self.uc
        uc.mem_write((MODELS << 4) + 0x100, text + b"\0" + bytes(300))
        di = 0x100 + len(text) + 1
        self.call(kwrap, {UC_X86_REG_ES: MODELS, UC_X86_REG_DS: MODELS, UC_X86_REG_DX: 0x100,
                          UC_X86_REG_AX: width << 8, UC_X86_REG_DI: di, UC_X86_REG_BX: 0x77})
        end = uc.reg_read(UC_X86_REG_DI)
        b = bytes(uc.mem_read((MODELS << 4) + di, end - di))
        return list(b[1:]) if b and b[0] == len(b) - 1 else None


def shipped(g, kfix, say=True):
    """every topic and every chunk through the guest -> how many parted"""
    bad = n = 0
    for name in X.TOPIC_ORDER:
        want = X.window_bytes(name)
        sb = X.stored_bytes(name)
        zn = struct.unpack_from("<H", sb, 10)[0]
        import os88lz
        raw = os88lz.decompress(bytes(sb[X.RRZ_HEAD:X.RRZ_HEAD + zn]), os88lz.LZB,
                                struct.unpack_from("<H", sb, 8)[0], prefix=X.window_prefix())
        got = g.fix(kfix, raw, WIN)
        n += 1
        bad += got != want
        if say:
            check(got == want, "topic %s: the guest's open is the whole topic (%d stored -> %d)"
                  % (name, len(raw), len(want)), "a page would draw another topic's lines")
            check(bool(raw[X.RRKH_FLAGS]) == (name in X.STRIPPED) and X.expand_lists(raw) == want,
                  "topic %s: stored %s, and the model is the guest" % (
                      name, "without its lists" if name in X.STRIPPED else "whole"))
    pk = E.pack_read(open(os.path.join(BUILD, "rrgen", "regulus.enc"), "rb").read())
    base = E.pack_base(pk)
    chunks = over = model = 0
    for s in pk["sets"][1:]:
        for p, rl in s["chunks"]:
            mem = bytearray(0x10000)
            mem[0:len(base)] = base
            E.guest_unlzb(p, 0, len(p), mem, len(base))
            raw = bytes(mem[len(base):len(base) + rl])
            want = X.expand_lists(raw)
            got = g.fix(kfix, raw, WIN + len(base), pre=base)
            chunks += 1
            bad += got != want
            model += got != want
            over += len(want) > ROOM or rl > ROOM - len(base) or not raw[X.RRKH_FLAGS]
    if say:
        check(chunks > 40 and not model, "%d chunks of REGULUS.ENC: the guest's open is the "
              "model's whole chunk, every one" % chunks, "a talk would draw broken lines")
        check(not over, "every chunk is stored without its lists, behind the base, and whole "
              "inside the window", "the walk would overtake what it has still to read")
    return bad


def main():
    lst = os.path.join(BUILD, "regulus.lst")
    lab = labels(lst)
    image = bytearray(open(os.path.join(BUILD, "regulus.bin"), "rb").read())
    for k in ("rr_kfix", "rr_kwrap", "rr_ktokw"):
        check(k in lab, "the spine has %s" % k)
    if not all(k in lab for k in ("rr_kfix", "rr_kwrap", "rr_ktokw")):
        return done("t_regulus_kexp")
    kfix, kwrap, ktokw = lab["rr_kfix"], lab["rr_kwrap"], lab["rr_ktokw"]
    check(list(image[ktokw:ktokw + len(X._tokw())]) == X._tokw(),
          "rr_ktokw is rrtalk.TOKW's widths", "a token would wrap at another width")
    g = Guest(image)
    check(shipped(g, kfix) == 0, "everything shipped opens whole")

    # the chunks' whole form is the talks' own (the builder's reference)
    n = bad = 0
    for sd in E.SETS:
        ts = E.set_talks(sd)
        for ch in E.chunk_talks(ts):
            want = E.chunk_of(ch)
            n += 1
            bad += X.expand_lists(X.strip_lists(want)) != want
    check(n > 40 and not bad, "%d chunks' stored form expands to rrenc.chunk_of's bytes" % n)

    # the wrap alone
    rnd = random.Random(1213)
    words = [b"A", b"TO", b"THE", b"CARGO", b"INVOICE", b"FORESEEN", b"EXTRAORDINARILY",
             bytes([R.T_NAME]), bytes([R.T_V0]), bytes([R.T_PLACE]), bytes([R.T_B1]),
             b"SUPERCALIFRAGILISTICEXPIALIDOCIOUSLYLONGWORDTHATNEVERENDSATALL"]
    cases = [(b"", 25), (b"A", 1), (b"AB CD", 2), (b"ABC ", 3), (b"A B C D E F", 1),
             (b"ABCDEF GH", 3), (bytes([R.T_SVC]), 25)]
    for _ in range(600):
        t = b" ".join(rnd.choice(words) for _ in range(rnd.randrange(1, 14)))
        if rnd.random() < 0.1:
            t += b" "
        cases.append((t, rnd.randrange(1, 61)))
    bad = ran = 0
    for t, w in cases:
        try:
            want = R.wrap(t, w)
        except AssertionError:          # (a token split by the wrap: the host
            continue                    # refuses the text, nothing ships it)
        ran += 1
        bad += g.wrap(kwrap, t, w) != want
    check(ran > 300 and not bad, "rr_kwrap is rrtalk.wrap on %d made-up texts" % ran,
          "the guest's lines would not be the host's")

    # RED ARMS
    red = bytearray(image)
    red[ktokw] ^= 3
    check(shipped(Guest(red), kfix, say=False) > 0,
          "red arm: a doctored token width parts the guest from the host")
    L = open(lst, errors="replace").read().split("\n")
    at = None
    for k, ln in enumerate(L):
        if re.search(r"\sor cl, cl\b", ln) and "blank that begins" in ln:
            at = int(re.match(r"\s*\d+ ([0-9A-F]{8}) ", L[k + 1]).group(1), 16)
    check(at is not None and image[at] == 0x74, "the blank's test is found in the listing")
    if at is not None:
        red = bytearray(image)
        red[at:at + 2] = b"\x90\x90"
        g2 = Guest(red)
        check(g2.wrap(kwrap, b" AB CD", 2) != R.wrap(b" AB CD", 2),
              "red arm: the blank's `cl` test a no-op parts the wrap from the host")
    done("t_regulus_kexp")


if __name__ == "__main__":
    main()
