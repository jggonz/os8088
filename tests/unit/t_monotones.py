#!/usr/bin/env python3
"""Check the shipped 1bpp row and packed-pair encoders against §39.4."""
from pathlib import Path
import struct
import sys

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES,
                               UC_X86_REG_SS, UC_X86_REG_SI, UC_X86_REG_SP)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import os88build
import os88sym

KSEG, LOW, SOURCE, VIDEO = 0x1000, 0x3000, 0x5000, 0x7000
TONES = (0, 0, 0, 0, 0, 0, 0, 3, 1, 2, 2, 2, 4, 2, 4, 4)
# Number the four cells in the order they light as the shade gets lighter.
THRESHOLD = ((1, 4), (3, 2))


def verify(build):
    symbols, _, equ = os88sym._parse_map(build / "kernel.map")
    image = (build / "kernel-full.bin").read_bytes()
    machine = Uc(UC_ARCH_X86, UC_MODE_16)
    machine.mem_map(0, 0x100000)
    start = equ["start:.text"]
    machine.mem_write(KSEG << 4, image[start:start + 65536])
    for reg, seg in ((UC_X86_REG_DS, KSEG), (UC_X86_REG_CS, KSEG),
                     (UC_X86_REG_SS, LOW), (UC_X86_REG_ES, SOURCE)):
        machine.reg_write(reg, seg)

    def addr(name):
        return (KSEG << 4) + symbols[name]

    def word(name, value):
        machine.mem_write(addr(name), struct.pack("<H", value))

    def call(name):
        machine.mem_write((LOW << 4) + 0xF000, b"\xf0\xff")
        machine.reg_write(UC_X86_REG_SP, 0xF000)
        machine.emu_start(addr(name), (KSEG << 4) + 0xFFF0, count=30000)
        assert machine.reg_read(UC_X86_REG_SP) == 0xF002, name

    for colour, tone in enumerate(TONES):
        machine.mem_write(addr("gfx_color"), bytes([colour]))
        for y in (0, 1):
            word("gfx_ry1", y)
            call("sw_ink")
            toggle, row = machine.mem_read(addr("sw_altm"), 2)
            for dy in range(2):
                actual = row ^ (toggle if dy else 0)
                expected = sum((tone >= THRESHOLD[(y + dy) & 1][x & 1]) << (7 - x)
                               for x in range(8))
                assert actual == expected, (colour, y, dy, actual, expected)

    call("sw_pairbuild")
    word("vid_rseg", VIDEO)
    word("gfx_blit_ro", 1)       # keep guard bytes around every destination
    source = bytes(range(256)) * 2  # allow a rotated run of all 256 pairs
    machine.mem_write(SOURCE << 4, source)
    for y in (0, 1):
        word("gfx_blit_tb", symbols[f"gfx_pairtab{y}"])
        for x in range(8):
            word("gfx_blit_x", x)
            for width in (*range(1, 26), 511, 512):
                word("gfx_blit_w", width)
                first = (width * 19 + x * 7) & 255
                machine.reg_write(UC_X86_REG_SI, first)
                expected = bytearray([0x96] * 67)
                machine.mem_write(VIDEO << 4, bytes(expected))
                for i in range(width):
                    pair = source[first + i // 2]
                    colour = pair & 15 if i & 1 else pair >> 4
                    pos = x + i
                    mask = 0x80 >> (pos & 7)
                    offset = 1 + pos // 8
                    if TONES[colour] >= THRESHOLD[y][pos & 1]:
                        expected[offset] |= mask
                    else:
                        expected[offset] &= ~mask
                call("sw_blit_row")
                assert machine.mem_read(VIDEO << 4, 67) == expected, (x, y, width)
    print("monotones: 16 inks, 432 packed rows, both y phases and eight x alignments passed")


if __name__ == "__main__":
    verify(Path(os88build.at("build/kernel-full.bin")).resolve().parent)
