#!/usr/bin/env python3
"""Cuban Dominoes over a null modem (SPEC.md 153.4): two QEMU guests, each on
the other's serial port through tests/wireball.py's byte bridge, which here
also damages bytes and is unplugged once. The port search, the deal, a hand
as rivals with the two tables alike at every count, and a peer that starts
again. The protocol alone, over far worse, is apps/domino/hosttest/t_link.c.

    domino_link.py [--mega] [--shots DIR]
"""
import os
from pathlib import Path
import random
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
MEGA = '--mega' in sys.argv[1:]
if MEGA:
    os.environ.update(OS88_BUILD=str(ROOT / 'build/megak'), OS88_DEFINES='KERN_MEGA')
import dispapps                                         # noqa: E402
import domino as D                                      # noqa: E402
import os88qemu as Q                                    # noqa: E402
import wireball as W                                    # noqa: E402
from os88geom import MBAR_H, MENU_ITEM_H, MB_ENTSZ, MB_XL, MB_XR    # noqa: E402

S = W.S
if MEGA:
    W.SYS_OVERRIDE = str(D.BUILD / 'mega.img')
MAP = D.symbols()
MAP['os88_image_end'] = MAP['cc_image_end']
dispapps._MAPS[('domino', ())] = MAP
CABLE, AUTOMATIC, DISCONNECT = 2, 0, 3                  # the bar's cells: system, Game, Cable
SEEK, UP, LOST = 1, 2, 3


def u16(raw, i=0):
    return raw[i] | raw[i + 1] << 8


class Machine(W.Machine):
    if MEGA:                            # (a package's segment is a selector there)
        from pciether import MQemu
        _ldt = _gdt = None
        _tables, sel_base, lin, readseg = MQemu._tables, MQemu.sel_base, MQemu.lin, MQemu.readseg

    def __init__(self, directory, index):
        super().__init__(directory, index, app='domino', filename='DOMINO.O88',
                         disk=str(D.BUILD / 'domino360.img'), prefix='_')

    def get(self, name, off=0, n=2):
        return int.from_bytes(self.readseg(self.seg, MAP[name] + off, n), 'little')

    def table(self):
        return bytes(self.readseg(self.seg, MAP['_m'], 350))

    def tap(self, name):
        self.hmp('sendkey ' + name)
        Q.pace(self, 0.12)

    def until(self, cond, what, secs=20):
        assert Q.acted(self, cond, secs=secs, what=what), (what, self.index, self.state())

    def state(self):
        return {n: self.get('_' + n) for n in 'link_state link_host link_peer link_match link_bad screen panel my_turn at'.split()}

    def pick(self, cell, item):
        raw = self.read(S('menu_bar'), (cell + 1) * MB_ENTSZ)
        x = (u16(raw, cell * MB_ENTSZ + MB_XL) + u16(raw, cell * MB_ENTSZ + MB_XR)) // 2
        Q.mouse_to(self, S, self.hmp, x, MBAR_H // 2)
        self.hmp('mouse_button 1')
        try:
            assert Q.acted(self, lambda: u16(self.read(S('menu_y1'), 2)) and self.read(S('menu_dropd'), 1)[0],
                           secs=4, what='menu drop'), 'menu never dropped'
            y1, x1 = u16(self.read(S('menu_y1'), 2)), u16(self.read(S('menu_x1'), 2))
            Q.mouse_to(self, S, self.hmp, x1 + 8, y1 + 1 + item * MENU_ITEM_H + MENU_ITEM_H // 2, btn=1)
            assert Q.acted(self, lambda: u16(self.read(S('menu_sel'), 2)) == item, secs=4, what='item')
        finally:
            self.hmp('mouse_button 0')
        Q.ui_done(self, S, cap=1.0)


class Noise:
    """Every so many bytes, one of them damaged; or nothing at all."""
    def __init__(self):
        self.cut, self.rate, self.hurt, self.rng = False, 0, 0, random.Random(4)

    def __call__(self, direction, data):
        if self.cut:
            return b''
        out = bytearray(data)
        for i in range(len(out)):
            if self.rate and self.rng.randrange(self.rate) == 0:
                out[i] ^= 1 << self.rng.randrange(8)
                self.hurt += 1
        return bytes(out)


def same(machines, seen):
    """The two tables, whenever both stand at one count, byte for byte. The guests run while
    they are read, and a play raises the count before it moves the turn, so a difference counts
    only if it is there again in later reads at the same count."""
    for look in range(4):
        a, b = (m.table() for m in machines)
        if a[D.PLAYS:D.PLAYS + 4] != b[D.PLAYS:D.PLAYS + 4] or a[0] != b[0]:
            return
        if look and u16(a, D.PLAYS) != count:
            return
        count = u16(a, D.PLAYS)
        if a == b:
            seen.add(count)
            return
        Q.pace(machines[0], 0.05)
    raise AssertionError(f'the tables differ at {count}: {[i for i in range(len(a)) if a[i] != b[i]]}')


def play(machines, seen, done, secs):
    def turn():
        for m in machines:
            assert not m.get('_link_bad')
            if m.get('_my_turn') and m.get('_link_state') == UP:
                m.tap('ret')
        same(machines, seen)
        return done()
    assert Q.acted(machines[0], turn, secs=secs, what='play'), [m.state() for m in machines]


def main():
    shots = sys.argv[sys.argv.index('--shots') + 1] if '--shots' in sys.argv else None
    with tempfile.TemporaryDirectory(prefix='dml-', dir=ROOT / 'build') as td:
        machines, cable = [], None
        try:
            for i in (0, 1):
                machines.append(Machine(Path(td), i))
            noise = Noise()
            cable = W.Cable(machines)
            cable.filter = noise

            def shot(name):
                if shots:
                    for i, m in enumerate(machines):
                        m.hmp(f'screendump "{shots}/link-{name}-{i}.ppm"')
            for m in machines:
                m.pick(CABLE, AUTOMATIC)
            for m in machines:
                m.until(lambda m=m: m.get('_link_state') == UP, 'the two find each other', 40)
            shot('window')
            for m in machines:
                m.tap('ret')
                m.until(lambda m=m: m.get('_screen') == 1 and m.get('_items') > 5, 'the title')
            hosts = [m.get('_link_host') for m in machines]
            assert sorted(hosts) == [0, 1], hosts
            host, join = machines if hosts[0] else machines[::-1]
            for m in machines:
                m.until(lambda m=m: m.get('_link_peer') == 1, 'each sees the other at the title')
            # host: rivals, brisk; the joiner's "deal" line must do nothing
            host.tap('down')
            host.tap('right')
            host.until(lambda: host.get('_opt', 6, 1) == 1, 'rivals')
            for m, n in ((host, 3), (join, 3)):
                for _ in range(n):
                    m.tap('down')
                m.tap('right')
                m.until(lambda m=m: m.get('_opt', 4, 1) == 1, 'the brisk pace')
            for _ in range(3):
                join.tap('up')
            join.tap('ret')
            for _ in range(4):
                host.tap('up')
            host.until(lambda: host.get('_at') == 0, 'the first line')
            shot('title')
            assert join.get('_screen') == 1
            noise.rate = 150
            host.tap('ret')
            for m in machines:
                m.until(lambda m=m: m.get('_screen') == 2 and m.get('_link_match') == 1, 'the deal on both')
            assert (host.get('_me'), join.get('_me')) == (0, 1), 'rivals sit side by side'
            seen = set()
            play(machines, seen, lambda: len(seen) >= 8, 60)
            shot('table')
            noise.cut = True
            for m in machines:
                m.until(lambda m=m: m.get('_link_state') == LOST, 'the pulled cable is noticed', 15)
            shot('lost')
            noise.cut = False
            play(machines, seen, lambda: all(m.get('_panel') == 1 for m in machines), 150)
            same(machines, seen)
            shot('hand')
            for m in machines:
                m.tap('ret')
            count = len(seen)
            play(machines, seen, lambda: len(seen) > count + 4, 60)
            # one of them leaves and comes back a stranger
            host.tap('f')
            host.until(lambda: host.read(S('fsx_task'), 1) == b'\xff', 'the desktop')
            Q.ui_done(host, S, cap=1.0)
            W.settle(host)
            host.pick(CABLE, DISCONNECT)
            host.pick(CABLE, AUTOMATIC)
            join.until(lambda: join.get('_link_match') == 0 and join.get('_screen') == 1, 'the match is called off', 40)
            assert noise.hurt > 5, noise.hurt
            print(f'PASS: {len(seen)} counts alike on both, {noise.hurt} bytes damaged')
        finally:
            if cable:
                cable.close()
            for m in machines:
                m.cleanup()


if __name__ == '__main__':
    main()
