#!/usr/bin/env python3
"""Compare incremental camera movement with freshly painted Volt Rally frames."""
from pathlib import Path
import sys

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
from unicorn.x86_const import UC_X86_REG_ES, UC_X86_REG_IP, UC_X86_REG_SP, UC_X86_REG_SS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import os88sym
import os88build


def check(package):
    build = (ROOT / os88build.at('build/voltcga.bin')).parent
    labels, _, constants = os88sym._parse_map(build / (package + '.map'))
    offsets = constants | labels
    cpu = Uc(UC_ARCH_X86, UC_MODE_16)
    cpu.mem_map(0, 0x40000)
    cpu.mem_write(0, (build / (package + '.bin')).read_bytes())
    cpu.reg_write(UC_X86_REG_SS, 0x1000)
    cpu.reg_write(UC_X86_REG_ES, 0x2000)

    def run(proc):
        cpu.reg_write(UC_X86_REG_SP, 0xfffe)
        cpu.mem_write(0x1fffe, b'\xff\xff')
        cpu.emu_start(offsets[proc], 65535, count=300000)
        assert cpu.reg_read(UC_X86_REG_IP) == 65535, proc
        assert not cpu.reg_read(UC_X86_REG_SP), proc

    def write(name, n, size=2):
        cpu.mem_write(offsets[name], n.to_bytes(size, 'little'))

    def word(name):
        return int.from_bytes(cpu.mem_read(offsets[name], 2), 'little')

    herc = package == 'voltherc'
    vga = package == 'voltmega'
    banks = 4 if herc else 2

    def draw():
        run('draw_view')
        start = 0x20000 + word('page_base')
        if vga:
            return cpu.mem_read(start, 64000)
        out = bytearray()
        for bank in range(banks):
            raw = cpu.mem_read(start + bank*8192, 8192)
            origin = word('origin')
            out.extend((raw+raw)[origin:origin+(7830 if herc else 8000)])
        return out

    write('adapter', 1 if herc else 2, 1)
    write('course', 2, 1)
    write('controls', 32, 1)
    run('race_init')
    run('scroll_reset')
    # Cover the elevated sprite footprint, both scroll directions, the wrap
    # inside a tile, and car removal as opponents go off screen.
    for t in range(295):
        run('race_tick')
        if herc:
            write('page_base', (t & 1)*32768)
        got = draw()
        if t % 5 and not 38 <= t <= 54:
            continue
        cpu.mem_write(word('active'), b'\xff\xff')
        fresh = draw()
        if got != fresh:
            i = next(i for i, (a,b) in enumerate(zip(got, fresh)) if a != b)
            raise AssertionError((package,t,word('cam_x'),word('cam_y'),i,got[i],fresh[i]))
    print(package, 'incremental frames match fresh draws')


if __name__ == '__main__':
    for stem in ('voltcga', 'volt640', 'voltherc', 'voltmega'):
        check(stem)
