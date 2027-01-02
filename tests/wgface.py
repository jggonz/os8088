#!/usr/bin/env python3
"""The lobby's window on a real 8088's screen (SPEC.md 155.10, 155.11).

    python3 tests/wgface.py [--machine os8088_5150_cga_gla]   # the row
    python3 tests/wgface.py --red                             # the failing case

MartyPC, one adapter a run: VGA by default, the rows wgfacecga and wgfaceherc
the other two. MartyPC has no card, so the row writes the lobby's *port is up*
byte (wg_net) itself and puts a server's datagrams in its ring, as
tests/wgroom.py --look does. Everything after that is the lobby's own.

  1. A selection moved redraws two rows and the line under the list; a room
     whose count changed, one row; a beacon that changes nothing, no line at
     all and not a pixel. Counted at ui_line's drawing half.
  2. None of them shows a pixel that changes and changes back (m.flicker).
  3. After them the window is, pixel for pixel, what a whole repaint makes.
  4. The Room face: someone ready is one line.

The milliseconds are printed for 155.11 and not judged.

THE FAILING CASE. `--red` takes the comparison out of ui_line, so a line is
drawn whenever it is looked at: 1 goes red.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import wgroom as G
import wglan as L
import wgproto as wg                                            # noqa: E402
import os88build                                                # noqa: E402
import os88marty                                                # noqa: E402
import os88ui                                                   # noqa: E402

CPU_HZ = 4772727.0
check = L.check
# What may change and change back. On one bit a pixel a button that goes grey or
# live has its label cleared and drawn again by os88ui.inc, in one frame: the ink
# of `Join` is 39 pixels and of `Start` 48. On VGA nothing may.
LABEL = 0


class Lobby:
    """wgroom's fixtures on MartyPC: byte, word, mem, poke."""

    def __init__(self, ui, win, sy):
        self.ui, self.m, self.win, self.sy = ui, ui.m, win, sy
        self.pkg = os88marty.Pkg(ui.m, win)

    def mem(self, name, n, off=0):
        return self.pkg.read(self.sy[name] + off, n)

    def byte(self, name):
        return self.mem(name, 1)[0]

    def word(self, name):
        return int.from_bytes(self.mem(name, 2), 'little')

    def poke(self, name, data, off=0):
        self.pkg.write(self.sy[name] + off, data)

    def rest(self, secs=.7):
        os88marty.guest_sleep(self.m, secs)

    held = False                    # the guest is stopped already, by seen()

    def hear(self, d):
        """A datagram into the ring: with the guest stopped, and the ring empty,
        for the lobby's two halves talk through it too."""
        for _ in range(20):
            self.m.pause()
            if not self.byte('wg_rn'):
                break
            self.m.run()
            self.rest(.1)
        G.ring(self, d)
        if not self.held:
            self.m.run()

    def tell(self, *data):
        for d in data:
            self.hear(d)
            self.rest(.3)
        if self.byte('wg_rn'):
            raise AssertionError('the ring was not read')

    # --- one thing that happens ------------------------------------------------
    def drawn(self, act):
        """Lines drawn by it."""
        at = (self.pkg.seg << 4) + self.sy['ui_line.pen']
        with os88marty.bp_trace(self.m, at, log=True) as tr:
            act()
            self.rest(1.5)
            return tr.n if not tr.hits else len(tr.hits)

    def seen(self, act):
        """(ms from the first changed frame to the last, pixels changed, the
        most that changed and changed back)."""
        m = self.m
        m.pause()
        self.held = True
        act()
        self.held = False
        r = m.flicker(frames=60)
        m.run()
        per = r['per_frame']
        on = [i for i, f in enumerate(per) if f['changed']]
        ms = 0
        if on:
            start = per[on[0] - 1]['cycles'] if on[0] else 0
            ms = (per[on[-1]]['cycles'] - start) * 1000 / CPU_HZ
        if not r['settled']:
            L.fails.append('the glass never settled')
        return ms, sum(f['changed'] for f in per), r['worst_transient']


def priced(lob, what, act, undo, want):
    """It, counted; undone; it again, watched."""
    n = lob.drawn(act)
    undo()
    lob.rest(1)
    ms, px, twice = lob.seen(act)
    lob.rest(1)
    check(n in want and twice <= LABEL, '%s: %d lines, %d ms, %d pixels, %d twice' % (
        what, n, ms, px, twice))
    return px


def glass(lob):
    lob.m.pause()
    w, h, d = lob.m.fbuf()
    lob.m.run()
    return w, d


def run(machine, disk, sy):
    with os88ui.boot(os88build.at('build/os8088-360.img'), apps=disk, machine=machine,
                     quick=True) as ui:
        win = ui.path('B:/WIREGAME.O88')
        ui.m.run()
        lob = Lobby(ui, win, sy)
        m = ui.m
        for _ in range(60):
            if lob.byte('wg_net') == G.equ('NW_BAD'):
                break
            lob.rest(.5)
        check(lob.byte('wg_net') == G.equ('NW_BAD'), 'no card, and it says so')
        lob.poke('wg_net', bytes([G.equ('NW_UP')]))
        rooms = G.rooms()
        lob.tell(*rooms)
        lob.rest(2)
        check(lob.word('cl_nrows') == 15, 'fifteen rooms')

        x, y, w, h = ui._rect(win.i if hasattr(win, 'i') else win)
        ui.mo.to(2, y + h // 2)         # (off the window: drawing hides the pointer,
        lob.rest(1)                     # which is then what changes and changes back)
        here, page = rooms[0], rooms[1]
        rec = 8 + 4                     # the first room's seats taken
        more = page[:rec] + b'\x02' + page[rec + 1:]

        def says(d):
            return lambda: lob.hear(d)
        m.key('ArrowDown')              # (from one whose line says otherwise)
        lob.rest(1)
        priced(lob, 'the selection moved', lambda: m.key('ArrowDown'),
               lambda: m.key('ArrowUp'), (3,))
        priced(lob, 'a room\'s count changed', says(more), says(page), (1,))
        says(page)()
        lob.rest(1)
        px = priced(lob, 'a beacon that changes nothing', says(here), says(here), (0,))
        check(px == 0, '...and not a pixel')
        px = priced(lob, 'a page that changes nothing', says(page), says(page), (0,))
        check(px == 0, '...and not a pixel')

        says(here)()                    # (a server silent 15 seconds goes)
        lob.rest(1)
        fw, a = glass(lob)
        ui.menu_pick('WireGames', 'About WireGames')
        lob.rest(2)
        fw, card = glass(lob)
        check(card != a, 'the About card is up')
        says(more)()
        lob.rest(1)
        says(page)()
        lob.rest(1)
        check(glass(lob)[1] == card, '...and a room that changes does not draw over it')
        sel = lob.byte('ui_sel')
        ui.mo.click(x + w // 2, y + h // 2)     # (a click puts the card away)
        ui.mo.to(2, y + h // 2)
        says(here)()
        lob.rest(2)
        check(lob.byte('ui_sel') == sel, 'the click was the card\'s, and no room\'s')
        check(lob.word('cl_nrows') == 15, 'fifteen rooms still')
        fw, b = glass(lob)
        rows = [r for r in range(y + 20, y + h)
                if a[(r * fw + x) * 3:(r * fw + x + w) * 3] !=
                b[(r * fw + x) * 3:(r * fw + x + w) * 3]]
        check(not rows, 'the same as a whole repaint but for %d rows %s' % (len(rows), rows[:5]))

        G.sit(lob)
        lob.tell(G.seat(0))
        lob.rest(2)
        check(lob.byte('cl_state') == wg.ROOM, 'the Room face')
        there = bytearray(G.seat(0))
        there[24 + 9 + 8] = 2           # PEDRO is ready: Start comes alive too
        px = priced(lob, 'someone ready', says(bytes(there)), says(G.seat(0)), (2,))
        check(px > 0, '...and it shows')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--machine', default='os8088_xt_vga')
    ap.add_argument('--red', action='store_true')
    a = ap.parse_args()
    global LABEL
    LABEL = 0 if 'vga' in a.machine else 48
    os.chdir(G.ROOT)
    import dispapps
    disk, sy = os88build.at('build/wiregame360.img'), dispapps._map('wiregames')
    with tempfile.TemporaryDirectory() as d:
        if a.red:
            pkg = L.lobby(Path(d), [('wgui.inc', '    repe cmpsb\n    je .out\n    dec si\n',
                                     '    repe cmpsb\n    dec si\n')])
            disk, sy = str(Path(d) / 'red.img'), dict(L.MAP)
            subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '360', '-o', disk,
                            pkg, '--folder', 'SYSTEM/APPDATA'], check=True, capture_output=True)
        run(a.machine, disk, sy)
    if a.red:
        hit = any('count changed' in f for f in L.fails)
        print('wgface: %s' % ('ok - caught' if hit else 'FAIL - not caught'))
        sys.exit(0 if hit else 1)
    if L.fails:
        sys.exit('wgface: FAIL - %d: %s' % (len(L.fails), '; '.join(L.fails)))
    print('wgface: ok - only what changed is drawn')


if __name__ == '__main__':
    main()
