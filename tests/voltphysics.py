#!/usr/bin/env python3
"""Assemble and step the same Volt Rally race loop used by all four packages."""
from pathlib import Path
import struct
import subprocess
import tempfile

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
from unicorn.x86_const import UC_X86_REG_IP, UC_X86_REG_SP

ROOT = Path(__file__).resolve().parents[1]
SYMBOLS = ('race_init race_tick course controls sx sy heading lap place ammo '
           'finished vr_next vr_speed vr_stun vr_vx vr_vy').split()
GAS, BRAKE, LEFT, RIGHT, FIRE, DEMO = 1, 2, 4, 8, 16, 32


class Race:
    def __init__(self):
        with tempfile.TemporaryDirectory() as tmp:
            asm = Path(tmp) / 'fixture.asm'
            binary = asm.with_suffix('.bin')
            asm.write_text('cpu 8086\norg 0\ndw ' + ','.join(SYMBOLS) +
                           '\ncourse db 0\ncontrols db 0\n%include "apps/volt/race.inc"\n')
            subprocess.run(['nasm', '-f', 'bin', '-w+error', '-o', binary, asm],
                           cwd=ROOT, check=True)
            code = binary.read_bytes()
        self.offset = dict(zip(SYMBOLS, struct.unpack_from('<' + 'H'*len(SYMBOLS), code)))
        self.cpu = Uc(UC_ARCH_X86, UC_MODE_16)
        self.cpu.mem_map(0, 65536)
        self.cpu.mem_write(0, code)

    def call(self, proc):
        self.cpu.reg_write(UC_X86_REG_SP, 0xf000)
        self.cpu.mem_write(0xf000, b'\xff\xff')
        self.cpu.emu_start(self.offset[proc], 65535, count=5000)
        assert self.cpu.reg_read(UC_X86_REG_IP) == 65535, proc
        assert self.cpu.reg_read(UC_X86_REG_SP) == 0xf002, proc

    def get(self, name, index=0, size=1):
        return int.from_bytes(self.cpu.mem_read(self.offset[name]+index*size, size), 'little')

    def put(self, name, value, index=0, size=1):
        self.cpu.mem_write(self.offset[name]+index*size, value.to_bytes(size, 'little'))

    def reset(self, course=0):
        self.put('course', course)
        self.call('race_init')
        assert self.get('lap') == 1 and self.get('ammo') == 5 and not self.get('finished')

    def step(self, keys=0, count=1):
        self.put('controls', keys)
        for _ in range(count):
            self.call('race_tick')


def check_controls(r):
    r.reset()
    r.step(LEFT)
    assert r.get('heading') == 15
    r.step()
    r.step(RIGHT)
    assert r.get('heading') == 0
    r.step(GAS, 18)
    assert r.get('sx', size=2) > 160 and r.get('lap') == 1, 'skipped gates'
    r.step(BRAKE, 32)
    assert r.get('vr_speed') == 0
    assert r.get('vr_vx', size=2) == r.get('vr_vy', size=2) == 0, 'drift after stop'
    r.step(GAS, 200)
    assert r.get('sx', size=2) == 311 and r.get('vr_speed') <= 12
    assert r.get('lap') == 1 and r.get('place') == 4
    r.reset()
    r.step(LEFT, 8)
    r.step(GAS, 10)
    r.step(BRAKE, 32)
    assert r.get('vr_vy', size=2) == 0, 'northbound drift after stop'


def check_combat(r):
    r.reset()
    r.put('sx', 168, 1, 2)
    r.put('sy', 36, 1, 2)
    r.step(FIRE, 3)
    assert r.get('ammo') == 4 and r.get('vr_stun', 1) == 22
    assert r.get('sx', 4, 2) == 0, 'rocket consumed'
    stopped = r.get('sx', 1, 2)
    r.step(count=22)
    assert r.get('sx', 1, 2) == stopped
    r.step(FIRE, 120)
    assert r.get('ammo') == 0 and r.get('sx', 4, 2) == 0
    assert r.get('sx', 1, 2) != stopped
    r.reset()
    r.put('sx', 151, 1, 2)
    r.put('sy', 36, 1, 2)
    r.put('vr_speed', 36)
    r.step(GAS)
    assert r.get('vr_speed') == 8, 'contact slows faster driver'


def check_race(r, course):
    r.reset(course)
    r.step(DEMO | FIRE)
    assert r.get('ammo') == 4
    laps = [1]
    for tick in range(2, 1201):
        r.step(DEMO)
        for car in range(4):
            assert 8 <= r.get('sx', car, 2) <= 311
            assert 22 <= r.get('sy', car, 2) <= 193
            assert r.get('heading', car) < 16
        if r.get('lap') != laps[-1]:
            assert r.get('ammo') == 5
            assert r.get('vr_next') == 0
            laps.append(r.get('lap'))
        if r.get('finished'):
            break
    assert r.get('finished') and laps == [1, 2, 3] and r.get('place') == 1
    assert all(r.get('lap', i) >= 2 for i in (1, 2, 3)), 'stranded rival'
    print(f'Volt Rally circuit {course + 1} finished in {tick} steps')


if __name__ == '__main__':
    race = Race()
    check_controls(race)
    check_combat(race)
    for circuit in (0, 1):
        check_race(race, circuit)
