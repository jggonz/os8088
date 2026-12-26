#!/usr/bin/env python3
"""Zepton (SPEC.md 151).

    zepton.py --rules          the package's own 8086 code on the host, held to
                               numbers recorded once from the PICO-8 cart
                               (tests/zepton_cart.json): a scripted flight must
                               agree to the unit, chance events in number
    zepton.py --play MACHINE [--small]
                               the guest (on kern_small): title, flight, pause, a crash, the
                               score table, SYSTEM/APPDATA and a clean exit
"""
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
BUILD = ROOT / 'build'


def symbols():
    out = {}
    for line in (BUILD / 'zepton.map').read_text().splitlines():
        m = re.match(r'\s*([0-9A-F]+)\s+(?:([0-9A-F]+)\s+)?(\S+)\s*$', line)
        if m:
            out[m[3]] = int(m[2] or m[1], 16)
    return out


class Game:
    """One game under Unicorn: the package at SEG, its stack elsewhere (SS is
    not DS on the real thing) and every OS call a bare far return."""
    SEG, STACK, KERNEL = 0x2000, 0x1000, 0x60

    def __init__(self, sym, image, seed):
        import unicorn as U
        import unicorn.x86_const as X
        self.sym, self.X, self.U = sym, X, U
        u = self.u = U.Uc(U.UC_ARCH_X86, U.UC_MODE_16)
        u.mem_map(0, 0x100000)
        u.mem_write(self.SEG << 4, image)
        u.mem_write(self.KERNEL << 4, b'\xcb' * 0x2000)
        u.mem_write((self.SEG << 4) + 0xFFF0, b'\xf4')
        u.reg_write(X.UC_X86_REG_SS, self.STACK)
        for i in range(48):
            self.put(sym['row_ofs'] + 2 * i, sym['cells'] + 360 * i)
        for name, v in (('rated', 1), ('far_rows', 48), ('mode_', 0)):
            self.poke(name, v)
        self.put('seed', seed)
        self.call('game_init')

    def at(self, name):
        return (self.SEG << 4) + (self.sym[name] if isinstance(name, str) else name)

    def read(self, name, n):
        return bytes(self.u.mem_read(self.at(name), n))

    def get(self, name):
        return int.from_bytes(self.read(name, 2), 'little', signed=True)

    def put(self, name, v):
        self.u.mem_write(self.at(name), (v & 0xFFFF).to_bytes(2, 'little'))

    def poke(self, name, v):
        self.u.mem_write(self.at(name), bytes([v]))

    def count(self, name):
        seen = [0]

        def hit(*_):
            seen[0] += 1
        self.u.hook_add(self.U.UC_HOOK_CODE, hit, None, self.at(name), self.at(name))
        return seen

    def call(self, name):
        X, u = self.X, self.u
        for r in (X.UC_X86_REG_CS, X.UC_X86_REG_DS, X.UC_X86_REG_ES):
            u.reg_write(r, self.SEG)
        u.reg_write(X.UC_X86_REG_SP, 0xF000)
        u.mem_write((self.STACK << 4) + 0xF000, b'\xf0\xff')
        u.emu_start(self.at(name), (self.SEG << 4) + 0xFFF0, count=4_000_000)
        assert u.reg_read(X.UC_X86_REG_IP) == 0xFFF0, name + ' did not return'

    def step(self, pad=0):
        self.poke('pad', pad)
        self.call('step')


def rules():
    cart = json.loads((ROOT / 'tests/zepton_cart.json').read_text())
    sym, image = symbols(), (BUILD / 'zepton.bin').read_bytes()

    def pad(keys, f):
        return sum({m for a, b, m in keys if a <= f < b})

    # 1. The scripted flight: position, speed, distance and clock.
    fly = cart['fly']
    g = Game(sym, image, 7919)
    scale = dict(speed=8192, tn=1, t=1)
    for i, row in enumerate(fly['rows']):
        for f in range(i * fly['every'] + 1, (i + 1) * fly['every'] + 1):
            g.step(pad(fly['keys'], f))
        for name, want in zip(fly['fields'], row):
            k = scale.get(name, 64)
            assert abs(g.get(name) - want * k) <= 1, (
                f'step {f}: {name} is {g.get(name) / k}, the cart has {want}')

    # 2. Nobody at the stick: how often foes fire, and how often they hit.
    idle, shots, hits = cart['idle'], 0, 0
    for s in range(idle['runs']):
        g = Game(sym, image, s * 40503 + 12345)
        fired = g.count('add_laser.free')
        for _ in range(idle['frames']):
            was = g.read('energy', 1)
            g.step()
            hits += g.read('energy', 1) < was
        shots += fired[0]
    print(f"foes: {shots} shots, {hits} steps hit; the cart {idle['shots']}, {idle['hits']} hits")
    assert abs(shots - idle['shots']) < idle['shots'] * .15
    assert idle['hits'] * .5 < hits < idle['hits'] * 1.4

    # 3. Guns held in a weave: the same share of flights must score.
    guns, scores = cart['guns'], []
    for s in range(guns['runs']):
        g = Game(sym, image, s * 40503 + 99)
        for f in range(1, guns['frames'] + 1):
            g.step(pad(guns['keys'], f))
        scores.append(g.get('score'))
    mine, theirs = (sum(v > 0 for v in q) for q in (scores, guns['scores']))
    print(f"guns: {mine} of {guns['runs']} flights scored; the cart {theirs}")
    assert theirs - 7 <= mine <= theirs + 9

    # 4. One foe dead ahead: six rounds, a point each and a fifth of its 60.
    g = Game(sym, image, 5)
    for _ in range(30):
        g.step()
    word = lambda *v: b''.join((x & 0xFFFF).to_bytes(2, 'little') for x in v)  # noqa: E731
    g.u.mem_write(g.at('foes'), bytes([1, 14, 20, 0])
                  + word(g.get('mx'), g.get('my'), g.get('dist') + 200 * 64)
                  + bytes([6, 6]) + word(60, 60, 16) + bytes(4) + word(g.get('t')))
    for _ in range(40):
        g.step(sym['B_X'])
    assert g.get('score') == 17, g.get('score')
    print('PASS')


def play(machine, small=False):
    if small:
        os.environ.update(OS88_BUILD=str(BUILD / 'smallk'), OS88_DEFINES='KERN_SMALL')
    import dispapps
    import os88drvsym
    import os88marty as M
    import os88ui
    sym = symbols()
    system = 'small360.img' if small else 'os8088-360.img'
    with os88ui.boot(str(BUILD / system), apps=str(BUILD / 'zepton360.img'),
                     machine=machine, quick=True) as ui:
        m = ui.m
        ui.path('B:/ZEPTON.O88')
        ui.still()
        seg = dispapps.pkg_seg(m, 0)[1]

        def val(name, n=1):
            return int.from_bytes(m.readseg(seg, sym[name], n), 'little')

        def poke(name, data):
            base = m.lin(int(seg), 0) if hasattr(m, 'lin') else int(seg) << 4
            m.write(base + sym[name], data)

        def until(what, cond, guest=20):
            M.until(m, lambda _: cond(), what, guest=guest)

        def closed():
            return m.read(m.sym('fsx_task'), 1) == b'\xff'

        def chip(name):
            base = int.from_bytes(m.read(m.sym('drv_fseg'), 2), 'little') << 4
            return base + driver[name]

        sound = '_sb' in machine
        driver = os88drvsym.symbols('sound.bin') if sound else {}
        voices = lambda: any(b & 32 for b in m.read(chip('opl_b0'), 9))  # noqa: E731

        M.keystroke(m, 'Enter')
        until('the title page', lambda: val('mode_') == 1 and val('frames', 2) > 3)
        if sound:
            assert val('snd_fm') == 1, 'no FM on a Sound Blaster'
            until('the title music', voices)
        M.keystroke(m, 'KeyX')
        until('a game', lambda: val('mode_') == 0 and val('now', 2) > 20)
        assert val('rated') == (not small), 'the rate hook'
        assert val('energy') > 80 and val('sy', 2) == 96 * 64

        m.key('ArrowLeft', down=True, up=False)
        until('a turn', lambda: 0 < val('sx', 2) < 0x8000)
        m.key('ArrowLeft', down=False, up=True)

        M.keystroke(m, 'KeyP')
        until('pause', lambda: val('paused') == 1)
        M.guest_sleep(m, 1)
        now = val('now', 2)
        M.guest_sleep(m, 1)
        assert val('now', 2) == now, 'the game ran on in pause'
        if sound:
            assert not voices(), 'a note hangs in pause'
        M.keystroke(m, 'KeyP')
        until('play', lambda: val('now', 2) > now + 8)

        # On its last five units with a score on the board: the next laser that
        # lands, and one always does on a ship nobody steers, ends the game.
        poke('score', (777).to_bytes(2, 'little'))
        poke('energy', b'\5')
        until('a hit', lambda: val('energy') == 0, 60)
        assert val('scores', 2) == 777, val('scores', 2)
        M.guest_sleep(m, 3)
        M.keystroke(m, 'KeyZ')
        until('the score table', lambda: val('mode_') == 2)
        M.guest_sleep(m, 1)
        M.keystroke(m, 'Escape')
        until('the title', lambda: val('mode_') == 1)
        M.keystroke(m, 'Escape')
        until('the desktop', closed)
        if sound:
            assert m.read(chip('opl_own'), 8) == b'\xff' * 8, 'FM voices leaked'
        ui.still()

        # A fresh start reads the table back from the disk.
        ui.close('Zepton')
        ui.still()
        ui.path('B:/ZEPTON.O88')
        ui.still()
        seg = dispapps.pkg_seg(m, 0)[1]
        assert val('scores', 2) == 777, 'the table was not saved'
    print('PASS')


if __name__ == '__main__':
    if sys.argv[1:2] == ['--rules']:
        rules()
    elif sys.argv[1:2] == ['--play'] and len(sys.argv) in (3, 4):
        play(sys.argv[2], sys.argv[3:] == ['--small'])
    else:
        sys.exit(__doc__)
