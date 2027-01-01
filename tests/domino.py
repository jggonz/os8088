#!/usr/bin/env python3
"""Cuban Dominoes (SPEC.md 153) in the guest.

    domino.py --play MACHINE [--small | --ega] [--shots DIR]
        the title, a hand played by the keys to its end, the options kept on
        the disk, the match gone on with by mouse after a restart,
        the match's end, and a clean exit
    domino.py --shared MACHINE [--shots DIR]
        the window's cards by mouse and key, then three people at one
        computer: nobody's tiles show before they ask, and the table turns
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
BUILD = ROOT / 'build'
HANDSZ, NONE = 10, 255
# struct match's bytes (apps/domino/dm.h)
PHASE, TURN, WINNER, TARGET, HAND, LEFT, LACKS, TILE = 0, 1, 4, 7, 8, 48, 52, 92
CHLO, CHHI, END, SCORE, PLAYS = 332, 333, 334, 336, 342


def symbols():
    """-> label: offset, from an assembly of the shim that must be the .bin's."""
    with tempfile.TemporaryDirectory() as tmp:
        mp, out = Path(tmp) / 'm', Path(tmp) / 'b'
        subprocess.run(['nasm', '-f', 'bin', '-w+error', '-I', 'apps/', '-I', f'{BUILD}/',
                        '--before', f'[map all {mp}]', '-o', str(out), 'apps/domino/domino.asm'],
                       cwd=ROOT, check=True)
        if out.read_bytes() != (BUILD / 'domino.bin').read_bytes():
            sys.exit('build/domino.bin is not this tree: make dominodisk')
        found = {}
        for line in mp.read_text().splitlines():
            m = re.match(r'\s*([0-9A-F]+)\s+(?:([0-9A-F]+)\s+)?(\S+)\s*$', line)
            if m:
                found[m[3]] = int(m[2] or m[1], 16)
        return found


def play(machine, small, ega, shots):
    if small:
        os.environ.update(OS88_BUILD=str(BUILD / 'smallk'), OS88_DEFINES='KERN_SMALL')
    if ega:                     # the VGA card under a kernel that takes it for an EGA
        import os88build
        tree = os88build.tree('VIDEO=ega').apply()
    import dispapps
    import os88marty as M
    import os88ui
    sym = symbols()
    system = tree.img('os8088-360.img') if ega else BUILD / ('small360.img' if small else 'os8088-360.img')
    with os88ui.boot(str(system), apps=str(BUILD / 'domino360.img'),
                     machine=machine, quick=True) as ui:
        m = ui.m
        n = [0]

        def shot(name):
            if shots:
                n[0] += 1
                out = str(Path(shots) / f'{"ega" if ega else "small" if small else machine}-{n[0]:02}-{name}.png')
                if '_herc' in machine:          # (fbuf crops that card's left edge)
                    M.write_png(out, *m.vram('herc'))
                else:
                    M.write_png_rgb(out, *m.fbuf())

        def launch():
            ui.path('B:/DOMINO.O88')
            ui.still()
            return dispapps.pkg_seg(m, 0)[1]
        seg = launch()

        def get(name, off=0, size=2):
            return int.from_bytes(m.readseg(seg, sym[name] + off, size), 'little')

        def match(off, size=1):
            return get('_m', off, size)

        def until(what, cond, guest=30):
            M.until(m, lambda _: cond(), what, guest=guest)

        def closed():
            return m.read(m.sym('fsx_task'), 1) == b'\xff'

        def key(name):
            M.keystroke(m, name, hold=0.08)
        def hand(shots):
            """Play to the hand's end: what is offered, sometimes another tile or end."""
            turns = 0
            while True:
                until('my turn or the end', lambda: get('_my_turn') == 1 or get('_panel') == 1, 120)
                if get('_panel') == 1:
                    break
                turns += 1
                plays = match(PLAYS, 2)
                if turns % 3 == 0:
                    key('ArrowUp')
                if shots and turns == 2:
                    shot('choose')
                if shots and turns == 6:
                    shot('line')
                # Right goes past tiles that do not fit: Enter there must not play
                left = match(LEFT)
                key('ArrowRight')
                M.guest_sleep(m, 0.2)
                for _ in range(HANDSZ):
                    slot = m.readseg(seg, sym['_ord'] + get('_sel'), 1)[0]
                    t = match(HAND + slot)
                    ends = match(END), match(END + 1)
                    pips = get('_tlo', t, 1), get('_thi', t, 1)
                    fits = match(CHLO) > match(CHHI) or set(ends) & set(pips)
                    key('Enter')
                    if fits:
                        until('the play', lambda: match(PLAYS, 2) > plays)
                        break
                    M.guest_sleep(m, 0.3)
                    assert match(PLAYS, 2) == plays, 'a tile that does not fit was played'
                    key('ArrowRight')
                    M.guest_sleep(m, 0.2)
                else:
                    raise AssertionError('my turn, and nothing fits')
                assert match(LEFT) == left - 1
            return turns

        shot('window')
        key('Enter')
        until('the title', lambda: get('_screen') == 1 and get('_items') > 5, 60)
        M.guest_sleep(m, 1)
        assert get('_title_at') < get('_title_n') or 'cga' in machine, 'the menu waited for the picture'
        until('the picture', lambda: get('_title_at') == get('_title_n'), 60)
        M.guest_sleep(m, 1)
        shot('title')
        # every line with a value takes Right; the values are in `opt`
        was = bytes(m.readseg(seg, sym['_opt'], 8))
        for _ in range(4):
            key('ArrowDown')
        key('ArrowRight')               # the pace, which the play below likes brisk
        until('the brisk pace', lambda: get('_opt', 4, 1) == 1)
        assert was[4] == 0 and was[3] == 100, was
        for _ in range(4):
            key('ArrowUp')
        until('the first line', lambda: get('_at') == 0)
        key('Enter')
        until('a match', lambda: match(PHASE) == 1 and get('_screen') == 2)
        M.guest_sleep(m, 1)
        shot('table')

        turns = hand(True)
        assert turns > 1
        M.guest_sleep(m, 1.5)
        shot('hand-over')
        score = match(SCORE, 2), match(SCORE + 2, 2)
        assert (match(WINNER) == NONE) == (score == (0, 0)), score
        key('Enter')
        until('the next hand', lambda: match(PHASE) == 1 and get('_panel') == 0)
        key('F1')
        until('the help', lambda: get('_panel') == 2)
        M.guest_sleep(m, 0.5)
        shot('help')
        key('Escape')
        until('the table', lambda: get('_panel') == 0)
        M.guest_sleep(m, 1)
        key('Escape')
        until('the menu', lambda: get('_panel') == 3 and get('_items') == 8)
        M.guest_sleep(m, 1)
        shot('menu')
        for _ in range(7):
            key('ArrowDown')
        until('the last line', lambda: get('_at') == 7)
        held = bytes(m.readseg(seg, sym['_m'], 350))
        key('Enter')
        until('the desktop', closed)
        ui.still()
        shot('desktop')

        # What was kept comes back off the disk into a fresh instance.
        ui.close('Cuban Dominoes')
        ui.still()
        seg = launch()
        assert bytes(m.readseg(seg, sym['_m'], 350)) == held, 'the match was not kept'
        assert get('_opt', 4, 1) == 1, 'the options were not kept'
        key('Enter')
        until('the title', lambda: get('_screen') == 1 and get('_items') == 8, 60)

        # ...and now by the mouse: the menu's first line, then a tile, twice
        def click(x, y):
            ui.mo.to(x, y)              # (a read of the title's holds the pointer up)
            until('the pointer', lambda: abs(get('_ms_x') - x) < 9 and abs(get('_ms_y') - y) < 9, 5)
            M.guest_sleep(m, 0.3)
            ui.mo._edge(True)
            M.guest_sleep(m, 0.3)
            ui.mo._edge(False)
            M.guest_sleep(m, 0.3)
        click(get('_menu_x') * 8 + 40, get('_menu_top') + 4)
        until('the match', lambda: get('_screen') == 2)
        until('my turn or the end', lambda: get('_my_turn') == 1 or get('_panel') == 1, 120)
        if get('_my_turn') == 1:
            plays = match(PLAYS, 2)
            x = (get('_L', 2 * 13) + 5 * get('_sel')) * 8 + 16      # DL_HANDX, DL_HANDY
            y = get('_L', 2 * 14) + 10
            click(x, y)
            M.guest_sleep(m, 0.5)
            shot('mouse')
            if match(PLAYS, 2) == plays:        # it fits both ends: the arrow says which
                end = get('_sel_end')
                m.pause()
                c = get('_mark_cell', end, 1)
                m.run()
                n, r = get('_L', 2 * 7), 0      # dm_ui.c where()
                while c >= n + 2:
                    c, r = c - n - 2, r + 1
                k, c = (c - n + 1, n - 1) if c >= n else (0, c)
                c = n - 1 - c if r & 1 else c
                click((get('_L', 2 * 8) + c * 3) * 8 + 12,
                      get('_L', 2 * 9) + (r * 3 + k) * get('_L', 2 * 5) + 5)
            until('the play by mouse', lambda: match(PLAYS, 2) > plays)
        if get('_panel') != 1:
            assert (match(SCORE, 2), match(SCORE + 2, 2)) == score

        # the match's end: both sides one short, so the next hand that scores ends it
        if get('_panel') == 1:
            key('Enter')
            until('a hand', lambda: get('_panel') == 0)
        m.write(m.lin(int(seg), sym['_m'] + SCORE) if hasattr(m, 'lin') else (int(seg) << 4) + sym['_m'] + SCORE,
                bytes([99, 0, 99, 0]))
        while True:
            hand(False)
            if match(PHASE) == 3:
                break
            assert match(WINNER) == NONE, 'a side past the target and no end'
            key('Enter')
            until('a hand', lambda: get('_panel') == 0)
        M.guest_sleep(m, 1)
        shot('match-over')
        assert match(SCORE + 2 * (match(WINNER) & 1), 2) >= 100
        key('Enter')
        until('the title, and nothing to go on with',
              lambda: get('_screen') == 1 and get('_items') == 8 and match(PHASE) == 0, 60)
        key('KeyF')
        until('the desktop', closed)
    print('PASS')


def shared(machine, small, ega, shots):
    if small:
        os.environ.update(OS88_BUILD=str(BUILD / 'smallk'), OS88_DEFINES='KERN_SMALL')
    if ega:                     # the VGA card under a kernel that takes it for an EGA
        import os88build
        tree = os88build.tree('VIDEO=ega').apply()
    import dispapps
    import os88marty as M
    import os88ui
    sym = symbols()
    system = tree.img('os8088-360.img') if ega else BUILD / ('small360.img' if small else 'os8088-360.img')
    with os88ui.boot(str(system), apps=str(BUILD / 'domino360.img'),
                     machine=machine, quick=True) as ui:
        m = ui.m
        n = [0]

        def shot(name):
            if shots:
                n[0] += 1
                out = str(Path(shots) / f'{"ega" if ega else "small" if small else machine}-{n[0]:02}-{name}.png')
                if '_herc' in machine:          # (fbuf crops that card's left edge)
                    M.write_png(out, *m.vram('herc'))
                else:
                    M.write_png_rgb(out, *m.fbuf())

        def launch():
            ui.path('B:/DOMINO.O88')
            ui.still()
            return dispapps.pkg_seg(m, 0)[1]
        seg = launch()

        def get(name, off=0, size=2):
            return int.from_bytes(m.readseg(seg, sym[name] + off, size), 'little')

        def match(off, size=1):
            return get('_m', off, size)

        def until(what, cond, guest=30):
            M.until(m, lambda _: cond(), what, guest=guest)

        def closed():
            return m.read(m.sym('fsx_task'), 1) == b'\xff'

        def key(name):
            M.keystroke(m, name, hold=0.08)

        def who():
            return get('_opt', 7, 1)

        def click(x, y):
            org = get('_org'), get('_org', 2)
            ui.mo.to(org[0] + x, org[1] + y)
            M.guest_sleep(m, 0.3)
            ui.mo._edge(True)
            M.guest_sleep(m, 0.3)
            ui.mo._edge(False)
            M.guest_sleep(m, 0.3)

        def chair(s):
            return get('_ch_x', 2 * s) + 10, get('_ch_y', 2 * s) + 6

        def ivory():
            """Tile faces in the hand's place (VGA, whose ivory nothing else there has)"""
            if 'vga' not in machine:
                return 0
            w, _, px = m.fbuf()
            top = get('_L', 2 * 14)
            # the DAC's own six bits: MartyPC and Bochs widen them to eight differently
            return sum([v >> 2 for v in px[(y * w + x) * 3:(y * w + x) * 3 + 3]] == [63, 58, 49]
                       for y in range(top + 2, top + 60, 3) for x in range(122, 510, 3))

        assert get('_pics'), 'no pictures in the window'
        assert who() == 0x05, who()
        shot('card-one')
        click(*chair(2))                                # no chair is offered here
        assert who() == 0x05
        click(160 + 60, get('_pic_y') + 10)
        until('Friends here', lambda: who() == 0x15)
        click(*chair(1))
        until('a third person', lambda: who() == 0x17)
        shot('card-here')
        key('Digit2')
        until('gone again', lambda: who() == 0x15)
        key('Digit3')                                   # one person is refused
        M.guest_sleep(m, 0.3)
        assert who() == 0x15 and get('_note')
        key('ArrowRight')
        until('Two computers', lambda: who() == 0x25)
        shot('card-cable')
        key('Enter')                                    # Connect first; then not yet
        until('a search', lambda: get('_link_state') == 1)
        key('Enter')
        M.guest_sleep(m, 0.3)
        assert get('_starting') == 0
        shot('card-search')
        key('ArrowLeft')                                # and that lets the port go
        until('back', lambda: who() == 0x15 and get('_link_state') == 0)
        key('Digit2')
        until('three people', lambda: who() == 0x17)
        key('Enter')
        until('the title', lambda: get('_screen') == 1 and get('_items') == 8, 60)
        key('Enter')                                    # the picture is not waited for
        until('a match', lambda: match(PHASE) == 1 and get('_screen') == 2)
        assert get('_crowd') == 7
        sat, turns = set(), 0
        while len(sat) < 3 or turns < 6:
            until('a person asked, or the end', lambda: get('_cover') == 2 or get('_panel') == 1, 120)
            if get('_panel') == 1:
                break
            M.guest_sleep(m, 0.3)
            me, plays = get('_me'), match(PLAYS, 2)
            assert not ivory(), 'a tile shows before its player asks'
            assert match(TURN) == me and 7 >> me & 1
            if turns == 1:
                shot('asked')
            key('ArrowRight')                           # nothing but ENTER looks
            assert get('_cover') == 2 and get('_my_turn') == 0 and match(PLAYS, 2) == plays
            key('Enter')
            until('their tiles', lambda: get('_my_turn') == 1)
            assert get('_cover') == 0 and get('_me') == me
            M.guest_sleep(m, 0.3)
            assert ivory() or 'vga' not in machine
            if turns == 1:
                shot('tiles-up')
            held = match(LEFT + me)
            key('Enter')
            # from the play on, face down - until the next person asks for theirs
            until('the play', lambda: match(PLAYS, 2) > plays)
            assert match(PHASE) != 1 or match(LEFT + me) == held - 1
            # A person sitting next may be asked between two looks; a computer there leaves the
            # tiles down and nobody asked for its whole turn, so then nothing else will do.
            following = 7 >> ((me + 1) & 3) & 1
            until('face down before anyone else is asked',
                  lambda: get('_cover') == 1 or match(PHASE) != 1
                  or following and get('_cover') == 2 and get('_me') != me, 5)
            sat.add(me)
            turns += 1
        assert len(sat) == 3 or get('_panel') == 1, sat
        until('a quiet table', lambda: get('_cover') == 2 or get('_panel') == 1, 120)
        key('KeyF')
        until('the desktop', closed)
        ui.still()
        shot('back')
        print(f'PASS: {turns} turns by people {sorted(s + 1 for s in sat)}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--play', metavar='MACHINE')
    ap.add_argument('--shared', metavar='MACHINE')
    ap.add_argument('--small', action='store_true')
    ap.add_argument('--ega', action='store_true')
    ap.add_argument('--shots')
    a = ap.parse_args()
    (shared if a.shared else play)(a.shared or a.play, a.small, a.ega, a.shots)
