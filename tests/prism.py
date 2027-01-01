#!/usr/bin/env python3
"""Exercise Prism through its desktop window (§152). No pokes or timing sleeps."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import os88build
import os88geom
import os88marty as M
import os88sym
import os88ui

BUILD = (ROOT / os88build.at('build/prism.bin')).parent
SYMS = os88sym._parse_map(BUILD / 'prism.map')[0]


class Gallery:
    def __init__(self, ui):
        self.ui, self.m = ui, ui.m
        ui.path('B:/PRISM.O88')
        self.w = ui.wait_window('Prism')
        self.owner = self.m.sym('inst_tab') + os88geom.I_RECSZ * self.m.read(
            self.m.sym('wm_owner') + self.w.i, 1)[0]
        self.wait('initial motion', lambda: self.word('tick') >= 2)
        assert self.byte('hired') == 1

    def read(self, name, size):
        return int.from_bytes(M.pkg_read(self.m, self.w, SYMS['pr_' + name], size), 'little')

    def byte(self, name):
        return self.read(name, 1)

    def word(self, name):
        return self.read(name, 2)

    def wait(self, what, cond, limit=20):
        M.until(self.m, lambda _: cond(), what, poll=.02, guest=limit)

    def shown(self, group, item):
        self.wait(f'picture {group + 1}/{item + 1}', lambda: (
            self.byte('valid') and self.byte('kind') == group and
            self.byte('item') == item and self.word('tick') > 0))

    def picture(self):
        start = self.word('front')
        return bytes(M.pkg_read(self.m, self.w, start, self.word('height') * 32))

    def click(self, x, y):
        left, top, *_ = self.ui.window('Prism').content
        self.ui.mo.click(left + x, top + y, settle=0)
        self.ui.still()

    def close(self):
        self.ui.close(self.ui.window('Prism'))
        self.wait('worker and package release', lambda:
                  self.m.read(self.owner + os88geom.I_STATE, 1)[0] == 0)


def exercise(ui):
    g = Gallery(ui)
    g.shown(0, 0)
    assert g.byte('mono') == 1 and g.word('height') == 60, 'XT CGA surface'
    ui.press('Space')
    assert g.byte('paused'), 'Space did not hold the picture'
    frame, old = g.word('tick'), g.picture()
    assert any(old), 'empty projection'
    ui.press('Period')
    g.wait('one step', lambda: g.word('tick') == frame + 1)
    assert old != g.picture(), 'the object did not rotate'
    ui.press('KeyR')
    g.shown(0, 0)
    assert g.word('tick') == 1 and g.byte('paused')
    # Reverse wrap, a progressive step and cancellation by another tab.
    ui.press('ArrowLeft')
    g.shown(4, 5)
    assert g.byte('row') == 2
    ui.press('Period')
    g.wait('second band', lambda: g.byte('row') == 4)
    g.click(88 + 72 + 36, 12)
    g.shown(1, 5)
    ui.press('Digit1')
    g.shown(1, 0)
    assert g.byte('row') == 2 and not g.byte('done')
    ui.press('Space')
    g.wait('ray trace in progress', lambda: g.byte('row') >= 8)
    ui.press('ArrowDown')
    g.shown(2, 0)
    g.click(320, 32 + g.word('pitch') * 3 + 2)
    g.shown(2, 3)
    ui.press('ArrowDown')
    g.shown(3, 3)
    ui.press('KeyT')
    g.wait('tour advance', lambda: g.byte('choice') == 4, 18)
    ui.press('KeyT')
    assert not g.byte('tour')
    g.shown(3, 4)
    # Sierpinski finishes in 72 bands even on an XT. Step from the end
    # must return to the first band, held, with the old picture cleared.
    ui.press('ArrowDown')
    ui.press('Digit4')
    g.shown(4, 3)
    g.wait('completed Sierpinski', lambda: g.byte('done'), 35)
    assert g.byte('row') == 144 and g.word('tick') == 72
    assert any(g.picture()[32:])
    ui.press('Period')
    g.wait('first band after completion', lambda: g.byte('valid') and g.word('tick') == 1)
    assert g.byte('paused') and g.byte('row') == 2 and not g.byte('done')
    assert not any(g.picture()[32:]), 'remnants of the previous picture'
    g.close()
    print('Prism: CGA step, restart, wrap, bands, cancellation, mouse, tour and teardown')


if __name__ == '__main__':
    with os88ui.boot(str(BUILD / 'os8088-360.img'), apps=str(BUILD / 'prism360.img'),
                     machine='os8088_5150_cga_gla', quick=True) as desktop:
        exercise(desktop)
