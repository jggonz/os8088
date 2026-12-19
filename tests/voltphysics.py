#!/usr/bin/env python3
"""Assemble and step the same Volt Rally race loop used by all four packages."""
from pathlib import Path
import struct
import sys
import subprocess
import tempfile

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
from unicorn.x86_const import UC_X86_REG_IP, UC_X86_REG_SP

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import os88build

SYMBOLS = ('race_init race_tick course controls sx sy heading lap place ammo '
           'finished sfx vr_next vr_speed vr_stun vr_vx vr_vy vr_slip vr_loose '
           'vr_surface altitude model vr_max vr_accel vr_rough course_path '
           'course_data fork_gate fork_x').split()
GAS, BRAKE, LEFT, RIGHT, FIRE, DEMO = 1, 2, 4, 8, 16, 32


class Race:
    def __init__(self):
        with tempfile.TemporaryDirectory() as tmp:
            asm = Path(tmp) / 'fixture.asm'
            binary = asm.with_suffix('.bin')
            asm.write_text('cpu 8086\norg 0\ndw ' + ','.join(SYMBOLS) +
                           '\ncourse db 0\ncontrols db 0\n%include "apps/volt/race.inc"\n'
                           'vr_cells times VR_CELLS_BYTES db 0\n')
            subprocess.run(['nasm', '-f', 'bin', '-w+error', '-I', 'apps/', '-o', binary, asm],
                           cwd=ROOT, check=True)
            code = binary.read_bytes()
        self.offset = dict(zip(SYMBOLS, struct.unpack_from('<' + 'H'*len(SYMBOLS), code)))
        self.cpu = Uc(UC_ARCH_X86, UC_MODE_16)
        self.cpu.mem_map(0, 131072)
        self.cpu.mem_write(0, code)
        self.load('ferry')

    def load(self, name):
        data = (ROOT / os88build.at(f'build/{name}.vrc')).read_bytes()
        assert data[:4]==b'VRC1'
        count = int.from_bytes(data[18:20],'little')
        self.name = name
        self.cpu.mem_write(65536,data)
        self.put('fork_gate', self.offset['course_path'] + 4*(data[117]-1) if data[117] else 0, size=2)
        self.put('fork_x', int.from_bytes(data[118:120],'little'), size=2)
        self.put('course_data',0x1000,size=2)
        self.cpu.mem_write(self.offset['course_path'],data[20:20+4*count]+bytes(2))

    def call(self, proc):
        self.cpu.reg_write(UC_X86_REG_SP, 0xf000)
        self.cpu.mem_write(0xf000, b'\xff\xff')
        self.cpu.emu_start(self.offset[proc], 65535, count=30000 if proc == "race_init" else 5000)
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
    assert r.get('sx', size=2) > 320 and r.get('lap') == 1, 'skipped gates'
    r.step(BRAKE, 32)
    assert r.get('vr_speed') == 0
    assert r.get('vr_vx', size=2) == r.get('vr_vy', size=2) == 0, 'drift after stop'
    r.step(GAS, 500)
    assert r.get('sx', size=2) >= 748 and r.get('vr_speed') <= 16
    assert r.get('lap') == 1 and r.get('place') == 4
    r.reset()
    r.step(LEFT, 8)
    r.step(GAS, 10)
    r.step(BRAKE, 32)
    assert r.get('vr_vy', size=2) == 0, 'northbound drift after stop'


def check_drift(r):
    # Turn on the start straight in each direction, including heading wrap.
    # Check actual ground velocity independently of the HUD's slip flag.
    def velocity(axis):
        return int.from_bytes(r.cpu.mem_read(r.offset['vr_v' + axis], 2),
                              'little', signed=True)

    for turn, sign in ((LEFT, -1), (RIGHT, 1)):
        r.reset()
        r.step(GAS, 30)
        assert r.get('vr_speed') == 90
        # Centre the car behind traffic with room to turn either way.
        r.put('sx', 300, size=2)
        r.put('sy', 112, size=2)
        r.step(BRAKE | turn, 6)
        assert r.get('heading') == (3 * sign) % 16
        assert r.get('vr_speed') == 66
        assert 0 < sign * velocity('y') < velocity('x'), 'rear did not step out'
        r.step(GAS | turn)
        assert r.get('heading') == (4 * sign) % 16
        assert r.get('vr_slip') == (8 * sign) % 256
        assert abs(velocity('x') - sign * velocity('y')) <= 1, '45 degree limit'
        # Rounding the sine table must keep squared speed within 2%.
        target = (69 * 16)**2
        assert abs(velocity('x')**2 + velocity('y')**2 - target) <= target // 50
        # The car still travels diagonally while a rocket goes along its nose.
        r.step(FIRE)
        assert r.get('heading', 4) == r.get('heading')
        assert r.get('sx', 4, 2) == r.get('sx', size=2)
        assert velocity('x') > 0 and r.get('vr_slip')
        for _ in range(7):
            old = velocity('x')
            r.step()
            assert 0 <= velocity('x') < old, 'slide must settle without a snap'
        assert not velocity('x') and not r.get('vr_slip')

    r.reset()
    r.step(GAS, 30)
    r.step(GAS | RIGHT)
    assert not r.get('vr_slip'), 'ordinary turn'
    r.step(BRAKE | RIGHT)  # one-tick tap between steering steps
    r.step(GAS | RIGHT)
    assert r.get('vr_slip'), 'missed tap'
    r.step(BRAKE, 24)
    assert not any(r.get(n) for n in ('vr_loose', 'vr_slip', 'vr_speed'))
    r.step(BRAKE | RIGHT, 4)
    assert not r.get('vr_slip'), 'steering in place'

    r.reset()
    r.step(GAS, 30)
    r.step(BRAKE | RIGHT, 6)
    r.step(GAS | LEFT)
    assert not r.get('vr_slip') and not r.get('vr_loose'), 'countersteer'
    assert r.get('heading') == 2 and velocity('x') > velocity('y') > 0
    r.reset()
    r.step(GAS, 30)
    r.step(GAS | BRAKE, 3)
    assert r.get('vr_speed') == 78 and not velocity('y'), 'straight braking'
    assert not r.get('vr_loose')

    # Interrupt an active slide. No stored rotation on landing or when
    # returning to pavement. Use the actual ramp and grass on Dock Run.
    for x, y, launch in ((432, 101, True), (320, 64, False)):
        r.reset()
        r.step(GAS, 30)
        r.step(BRAKE | RIGHT, 2)
        assert r.get('vr_slip')
        r.put('sx', x, size=2)
        r.put('sy', y, size=2)
        r.step(GAS)
        assert bool(r.get('altitude')) == launch
        assert not r.get('vr_slip') and not r.get('vr_loose')
        if not launch:
            assert r.get('vr_speed') == r.get('vr_rough')


def check_driver_lap(r):
    # Firebird on Ferry Point GT. Only key inputs from the grid onwards.
    # Catch the first bend with opposite lock and link the two slides at
    # the western dogleg. No contact, off-road shortcuts or missed ramps.
    r.put('model', 2)
    r.reset(4)
    right, left = BRAKE | RIGHT, BRAKE | LEFT
    lap = [(GAS, 57), (right, 6), (GAS | LEFT, 2), (GAS, 25),
           (right, 4), (GAS, 13), (right, 4), (GAS, 17),
           (right, 4), (GAS, 47), (right, 4), (GAS, 13),
           (left, 8), (GAS, 7), (right, 8), (GAS, 13),
           (right, 4), (GAS, 16), (right, 4), (GAS, 20),
           (right, 4), (GAS, 26)]
    jumps = 0
    slides = set()
    for keys, ticks in lap:
        for _ in range(ticks):
            r.step(keys)
            assert not r.get('sfx') & (1 | 64), 'contact'
            assert r.get('vr_surface') < 128, 'left the road'
            if r.get('sfx') & 16:
                jumps += 1
            if r.get('vr_slip'):
                assert not r.get('altitude')
                slides.add(keys)
    assert jumps == 2 and {right, left} <= slides
    assert r.get('lap') == 2 and r.get('place') == 1, 'lost the lead'
    r.put('model', 0)


def check_combat(r):
    r.reset()
    r.put('sx', 329, 1, 2)
    r.put('sy', 101, 1, 2)
    r.step(FIRE)
    assert r.get('sfx') & 2, 'missing fire cue'
    r.step(FIRE, 2)
    assert r.get('sfx') & 8, 'missing impact cue'
    assert r.get('ammo') == 4 and r.get('vr_stun', 1) == 22
    assert r.get('sx', 4, 2) == 0, 'rocket consumed'
    stopped = r.get('sx', 1, 2)
    r.step(count=22)
    assert r.get('sx', 1, 2) == stopped
    r.step(FIRE, 120)
    assert r.get('ammo') == 0 and r.get('sx', 4, 2) == 0
    assert r.get('sx', 1, 2) != stopped
    r.reset()
    r.put('sx', 302, 1, 2)
    r.put('sy', 101, 1, 2)
    r.put('vr_speed', 36)
    r.step(GAS)
    assert r.get('vr_speed') == 8, 'contact slows faster driver'
    assert r.get('sfx') & 1, 'missing collision cue'
    r.reset()
    r.put('sx', 318, 1, 2)
    r.put('sy', 101, 1, 2)
    r.step(FIRE)
    assert r.get('sfx') & 10 == 10, 'same-step launch and impact'


def check_jump(r):
    r.reset()
    for _ in range(70):
        r.step(GAS)
        if r.get('altitude'):
            break
    assert r.get('altitude'), 'full-speed launch'
    assert r.get('sfx') & 16, 'missing takeoff cue'
    x = r.get('sx', size=2)
    assert 432 <= x < 448
    y = r.get('sy', size=2)
    # Pass through another car in the air without a collision. Steering,
    # firing and braking return only once the wheels are on the ground.
    r.put('sx', x, 1, 2)
    r.put('sy', y, 1, 2)
    arc = []
    while r.get('altitude') and len(arc) < 20:
        arc.append(r.get('altitude'))
        r.step(BRAKE | LEFT | FIRE)
        assert r.get('heading') == 0
        if r.get('altitude'):
            assert r.get('ammo') == 5 and r.get('vr_speed') == 90
    assert r.get('sfx') & 32, 'missing landing cue'
    assert not r.get('altitude') and max(arc) == 12 and arc == arc[::-1], arc
    assert r.get('sx', size=2) > x + 60 and r.get('sy', size=2) == y
    r.step(LEFT | FIRE)
    assert r.get('heading') == 15 and r.get('ammo') == 4

    r.reset()
    r.put('sx', 432, size=2)
    r.put('vr_speed', 32)
    r.step()
    assert not r.get('altitude'), 'coasting at low speed launches'


def check_race(r, course):
    r.reset(course)
    r.step(DEMO | FIRE)
    assert r.get('ammo') == 4
    laps = [1]
    airborne = [0]*4
    launches = 0
    for tick in range(2, 2601):
        on_ground = not r.get('altitude')
        r.step(DEMO)
        if on_ground and r.get('altitude'):
            launches += 1
        for car in range(4):
            assert 16 <= r.get('sx', car, 2) <= 751
            assert 36 <= r.get('sy', car, 2) <= 495
            assert r.get('heading', car) < 16
            assert r.get('altitude', car) <= 14
            if r.get('altitude', car):
                airborne[car] += 1
        if r.get('lap') != laps[-1]:
            assert r.get('ammo') == 5
            assert r.get('vr_next') == 0
            assert r.get('sfx') & 4, 'missing lap cue'
            laps.append(r.get('lap'))
        if r.get('finished'):
            break
    assert r.get('finished') and laps == [1, 2, 3]
    assert r.get('place') == 1 + sum(r.get('lap', i) == 4 for i in (1, 2, 3))
    assert all(r.get('lap', i) >= 2 for i in (1, 2, 3)), 'stranded rival'
    assert launches == 6 and min(airborne) > 0, ('missed ramps', launches, airborne)
    print(f'Volt Rally {r.name if course==4 else course + 1} finished in {tick} steps, airborne {airborne}')


if __name__ == '__main__':
    race = Race()
    check_controls(race)
    check_drift(race)
    check_driver_lap(race)
    check_combat(race)
    check_jump(race)
    for circuit in range(5):
        check_race(race, circuit)

    tunes = set()
    for model in range(8):
        race.put('model', model)
        if model:  # Fiero already covered by the five-circuit pass.
            check_race(race, 4)
        race.reset(4)
        race.put("sx",210,size=2)
        race.step(GAS)
        assert race.get('vr_speed') == race.get('vr_accel')
        race.step(GAS, 48)
        assert race.get('vr_speed') == race.get('vr_max')
        race.reset(4)
        race.put('sy', 64, size=2)
        race.step(GAS, 22)
        assert race.get('vr_speed') == race.get('vr_rough')
        tunes.add(tuple(race.get(k) for k in ('vr_max','vr_accel','vr_rough')))
    assert len(tunes) == 8
    race.reset(4)
    race.put('heading',4)
    race.step(GAS,70)
    assert 152 <= race.get('sy',size=2) < 176, 'harbor rail'
    race.put('heading',12)
    race.step(GAS,20)
    assert race.get('sy',size=2)<145, 'steer back from quay'


    for name in ('night', 'washout'):
        race.load(name)
        for model in range(8):
            race.put('model',model)
            check_race(race,4)

    # Approach each branch as a human driver and pass the same two gates.
    for x in (88,240):
        race.reset(4)
        race.put('vr_next',20)
        race.put('sx',x,size=2)
        race.put('sy',330,size=2)
        race.put('heading',12)
        for _ in range(110):
            race.step(GAS)
            if race.get('vr_next')==28:
                break
        assert race.get('vr_next') == 28, ('fork',x)
    # Ford grip depends on the off-road setting. The bypass stays dry.
    for model,limit in ((0,32),(6,52)):
        race.put('model',model)
        for x in (88,240):
            race.reset(4)
            race.put('sx',x,size=2)
            race.put('sy',256,size=2)
            race.put('heading',12)
            race.put('vr_speed',race.get('vr_max'))
            race.step(GAS)
            assert race.get('vr_speed') == (limit if x==240 else race.get('vr_max'))
