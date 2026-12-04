#!/usr/bin/env python3
"""Check the Frotz reader's real 8086 pair copier against two 8192-byte rings."""
from pathlib import Path
import struct
import subprocess
import tempfile

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INSN
from unicorn.x86_const import (UC_X86_INS_OUT, UC_X86_REG_CS, UC_X86_REG_DI,
                               UC_X86_REG_DS, UC_X86_REG_SI, UC_X86_REG_SS,
                               UC_X86_REG_SP)

ROOT = Path(__file__).resolve().parents[2]
PKG, STACK, VRAM = 0x3000, 0x5000, 0xB800
BANK, STRIDE = 8192, 80


def assemble():
    # Publish offsets from this assembly. The live package's BSS symbols are
    # NASM macros and its image size varies with the build options.
    probes = ["zr_pair", "zr_present", "zr_origin", "zr_fsi", "zr_band"]
    with tempfile.TemporaryDirectory() as tmp:
        src, binary = Path(tmp) / "test.asm", Path(tmp) / "test.bin"
        src.write_text((ROOT / "apps/frotz/frotz.asm").read_text() + "\ndw " +
                       ", ".join(probes) + "\ncall OSAPI_FSX_WAIT\n")
        subprocess.run(["nasm", "-f", "bin", "-w+error", "-I", str(ROOT / "apps") + "/",
                        "-I", str(ROOT / "apps/frotz") + "/", "-o", binary, src],
                       check=True)
        blob = binary.read_bytes()
    assert blob[-5] == 0x9a
    symbols = struct.unpack_from("<5H", blob, len(blob) - 15)
    offset, segment = struct.unpack("<HH", blob[-4:])
    return blob[:-15], dict(zip(probes, symbols)), (segment << 4) + offset


def main():
    blob, sym, wait = assemble()
    m = Uc(UC_ARCH_X86, UC_MODE_16)
    m.mem_map(0, 1 << 20)
    m.mem_write(PKG << 4, blob)
    m.mem_write(wait, b"\xcb")  # OSAPI_FSX_WAIT returns; timing is MartyPC's
    m.reg_write(UC_X86_REG_CS, PKG)
    m.reg_write(UC_X86_REG_DS, PKG)
    m.reg_write(UC_X86_REG_SS, STACK)

    def word(name, value):
        m.mem_write((PKG << 4) + sym[name], struct.pack("<H", value))

    def call(name):
        m.reg_write(UC_X86_REG_SP, 0x1000)
        m.mem_write((STACK << 4) + 0x1000, b"\xf0\xff")
        m.emu_start((PKG << 4) + sym[name], (PKG << 4) + 0xfff0, count=1000)
        assert m.reg_read(UC_X86_REG_SP) == 0x1002, name

    word("zr_fsi", VRAM)
    writes = []
    m.hook_add(UC_HOOK_INSN, lambda uc, port, size, val, _: writes.append((port, val)),
               None, 1, 0, UC_X86_INS_OUT)
    guard = b"\xab" * 16
    video = VRAM << 4
    m.mem_write(video-16, guard)
    m.mem_write(video+2*BANK, guard)
    expected = bytearray(2 * BANK)
    origins = list(range(0, BANK, 16))
    for index, origin in enumerate(origins):
        # +80 modulo 8192 reaches every multiple of 16, and can split a strip
        # inside the scanline. The pattern distinguishes bank, column and step.
        strip = bytes((index + 7*x) & 255 for x in range(2*STRIDE))
        m.mem_write((PKG << 4) + sym["zr_band"], strip)
        m.reg_write(UC_X86_REG_SI, sym["zr_band"])
        m.reg_write(UC_X86_REG_DI, origin)
        call("zr_pair")
        for i, pix in enumerate(strip):
            bank, x = divmod(i, STRIDE)
            expected[bank * BANK + (origin+x) % BANK] = pix
        assert m.mem_read(video, 2*BANK) == expected, f"strip at {origin}"
        word("zr_origin", origin)
        writes.clear()
        call("zr_present")
        address = origin // 2
        assert writes == [(0x3d4, 12), (0x3d5, address >> 8),
                          (0x3d4, 13), (0x3d5, address & 255)], origin
    assert m.mem_read(video-16, 16) == guard
    assert m.mem_read(video+2*BANK, 16) == guard
    print(f"Frotz CGA reader: {len(origins)} strip and CRTC addresses, both banks and guards")


if __name__ == "__main__":
    main()
