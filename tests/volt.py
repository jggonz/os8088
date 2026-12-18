#!/usr/bin/env python3
"""Volt Rally captures and input smoke test. Run from the checkout after
make voltdisk build/os8088-360.img build/mega.img and make marty.
Pass one package stem, e.g. python3 tests/volt.py voltcga.
"""
import argparse
import os
from pathlib import Path
import sys
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build'
sys.path.insert(0, str(ROOT / 'tools'))


def symbols(package):
    import os88sym
    labels, _, constants = os88sym._parse_map(BUILD / (package + '.map'))
    return constants | labels


def save(image, name):
    colors = image.getcolors(65536)
    assert colors and max(n for n, _ in colors) < image.width * image.height * .99, name
    if name.startswith('voltcga'):
        assert len(colors) == 4, 'CGA color palette'
    elif name.startswith('voltmega'):
        assert len(colors) > 4, 'VGA palette'
    else:
        assert len(colors) == 2, 'monochrome palette'
    image.save(BUILD / (name + '.png'))
    print(name, image.size, len(colors), 'colors', flush=True)


def xt(package):
    import dispapps
    import os88marty as M
    import os88ui
    adapter = 'herc' if package == 'voltherc' else 'cga'
    with os88ui.boot(str(BUILD / 'os8088-360.img'), apps=str(BUILD / 'volt360.img'),
                     machine=f'os8088_5150_{adapter}_gla', quick=True) as ui:
        ui.path('B:/' + package.upper() + '.O88')
        ui.still()
        m = ui.m
        seg = dispapps.pkg_seg(m, 0)[1]
        offsets = symbols(package)

        def val(name, n=1):
            return int.from_bytes(m.readseg(seg, offsets[name], n), 'little')

        def shot(label):
            w, h, pixels = m.fbuf()
            save(Image.frombytes('RGB', (w, h), pixels), package + label)

        M.keystroke(m, 'Enter')
        M.until(m, lambda _: m.read(m.sym('fsx_task'), 1) != b'\xff',
                'fullscreen', guest=8)
        M.pace(m, 2)
        shot('-title')
        M.keystroke(m, 'Enter')
        M.until(m, lambda _: val('phase') == 1 and val('frames', 2) >= 4,
                'race started', guest=8)
        m.pause()
        m.key('ArrowUp', up=False)
        m.advance(cycles=round(M.GUEST_HZ / 3))
        m.key('Space', up=False)
        m.advance(cycles=round(M.GUEST_HZ / 6))
        m.key('Space', down=False)
        assert val('ammo') == 4 and val('sx', 2) > 148, 'fire and accelerate'
        m.key('ArrowRight', up=False)
        m.advance(cycles=round(M.GUEST_HZ / 6))
        m.key('ArrowRight', down=False)
        assert val('heading') > 0, 'turn'
        counters = ('frames', 'steps')
        before = [val(n, 2) for n in counters]
        start = m.status()['cycles']
        m.advance(cycles=round(M.GUEST_HZ * 3))
        duration = (m.status()['cycles'] - start) / M.GUEST_HZ
        for name, initial in zip(counters, before):
            delta = (val(name, 2) - initial) & 65535
            assert delta > 0, name
            print(package, name, delta, f'{delta / duration:.2f}/s')
        m.key('ArrowUp', down=False)
        m.go()
        M.keystroke(m, 'KeyP')
        M.until(m, lambda _: val('phase') == 2, 'pause', guest=3)
        M.keystroke(m, 'KeyP')
        M.until(m, lambda _: val('phase') == 1, 'resume', guest=3)
        M.keystroke(m, 'Escape')
        M.until(m, lambda _: val('phase') == 0, 'title', guest=4)
        M.pace(m, 1)
        if package == 'voltcga':
            M.keystroke(m, 'Tab')
            M.until(m, lambda _: val('course') == 1, 'second circuit', guest=5)
            M.pace(m, 1)
        M.keystroke(m, 'KeyD')
        M.until(m, lambda _: val('phase') == 1 and val('steps', 2) >= 124,
                'demonstration', guest=15)
        shot('')
        if package == 'voltcga':
            M.until(m, lambda _: val('phase') == 3, 'finish', guest=100, poll=.5)
            assert val('lap') == 3
            M.keystroke(m, 'Enter')
            M.until(m, lambda _: val('phase') == 1 and val('lap') == 1,
                    'restart after finish', guest=5)
        M.keystroke(m, 'Escape')
        M.until(m, lambda _: val('phase') == 0, 'return from demonstration', guest=4)
        M.pace(m, 1)
        M.keystroke(m, 'Escape')
        M.until(m, lambda _: m.read(m.sym('fsx_task'), 1) == b'\xff',
                'desktop restored', guest=5)


def mega(package):
    # Use WireBall's QMP desktop driver and the selector decoder from walink.
    os.environ['OS88_BUILD'] = str(BUILD / 'megak')
    import wireball as W
    import os88sym
    import os88qemu as Q
    from pciether import MQemu
    os88sym.default_defines('KERN_BIG', 'KERN_MEGA')
    W.SYS_OVERRIDE = str(BUILD / 'mega.img')

    class Machine(W.Machine):
        _gdt = _ldt = None
        _tables, sel_base = MQemu._tables, MQemu.sel_base
        lin, readseg = MQemu.lin, MQemu.readseg

        def press(self, name):
            self.key_state(name, True)
            Q.pace(self, .1)
            self.key_state(name, False)
            Q.pace(self, .2)

        def shot(self, label):
            path = self.directory / 'screen.ppm'
            self.hmp(f'screendump "{path}"')
            save(Image.open(path).convert('RGB'), package + label)

    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        W.dispapps._map = symbols
        m = Machine(Path(tmp), 0, app=package, filename='VOLTMEGA.O88',
                    disk=str(BUILD / 'volt.img'))
        try:
            m.press('ret')
            m.shot('-title')
            m.press('tab')
            m.press('d')
            assert Q.acted(m, lambda: m.value('phase') == 1, what='race')
            first = m.value('frames', 2)
            assert m.value('course') == 1, 'second circuit'
            Q.pace(m, 6.8)
            assert m.value('frames', 2) != first
            m.shot('')
            m.press('esc')
            m.press('esc')
            assert Q.acted(m, lambda: m.read(W.S('fsx_task'), 1) == b'\xff',
                           what='desktop restored')
        finally:
            m.cleanup()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', choices=('voltcga', 'volt640', 'voltherc', 'voltmega'))
    args = parser.parse_args()
    (mega if args.package == 'voltmega' else xt)(args.package)
