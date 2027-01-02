#!/usr/bin/env python3
"""Cuban Dominoes from a WireGames room (SPEC.md 153.8, 155.8).

    python3 tests/wgprobe_domino.py             # the row: wgdomino
    python3 tests/wgprobe_domino.py --shot FILE # ...and pictures: FILE the
                                                # table, FILE-window the window
    python3 tests/wgprobe_domino.py --video cga # ...on that adapter's kernel
    python3 tests/wgprobe_domino.py --red       # the failing cases (below)

QEMU, for tests/wgroom.py's reason, whose `together` takes two machines from
their lobbies to Dominoes' window. From there:

  1. with nothing pressed the two find each other. The room's maker hosts, and
     his is the nonce with the top bit. No serial port is opened;
  2. ENTER on both, and the maker's New match: both tables, he at seat 0 and she
     at 1 (rivals). A tile played on each machine lies on the other's table,
     and the two tables are alike at every shared count;
  3. with the wire cut, 10.7.0.99 says HELLO as the peer and as a newcomer, and
     START: nothing happens. The SAME bytes from the peer's address are taken
     (or the check proves nothing), and damaged ones are not;
  4. silence: both say so, and play goes on by itself when the wire is back;
  5. his window: Disconnect lets the port go, and Cable > Automatic searches the
     serial ports. Room Match comes back to the network: Play is greyed until
     the peer is heard, and he hosts again;
  6. while the game is open the lobby cannot have the port. The games closed,
     both lobbies have it and are in the room again;
  7. opened from its disk, it is as it always was, its card the one it had
     before the room.
Task 0's high water is printed: a floor, as QEMU's ROM is not a period one.

THE FAILING CASES. `--red` builds Dominoes twice: with os88match.inc's address
filter off (3 goes red), and with the nonce's seat bit the other way (1 does).
"""
import binascii
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import wgroom as G
import wgproto as wg                                            # noqa: E402

DOMINO = 5                              # its id, and in G.GAMES + 1
STRANGER = bytes([10, 7, 0, 99])
HELLO, START = 1, 2
SEEK, UP, LOST = 1, 2, 3
TILE, BY, CHLO = 92, 252, 332           # struct match's bytes (apps/domino/dm.h)
LK_OPEN = 1                             # apps/os88cable.inc's
fails = []


def check(ok, what):
    print('  %s %s' % ('ok  ' if ok else 'FAIL', what), flush=True)
    if not ok:
        fails.append(what)
    return ok


# --- a Dominoes of one's own ----------------------------------------------------
def broken(d, edits):
    """A copy with edits: [(file, old, new)]. (its .o88, its symbols)"""
    run = lambda *a, **k: subprocess.run([str(x) for x in a], check=True, cwd=G.ROOT,
                                         capture_output=True, **k)
    shutil.copytree(G.ROOT / 'apps/domino', d / 'domino', ignore=shutil.ignore_patterns('art'))
    for name, old, new in edits:
        at = d / name
        src = (at if at.exists() else G.ROOT / 'apps' / name).read_text()
        if src.count(old) != 1:
            sys.exit('wgprobe_domino: %s has moved, and the broken copy with it: %r' % (name, old))
        at.write_text(src.replace(old, new))
    cc = G.ROOT / 'build/cc/SmallerC'       # (apps/cc/Makefile.inc's CC_PACKAGE)
    inc = cc / 'v0100/include'
    run(cc / 'smlrcc', '-tiny', '-S', '-SI', inc, '-I', inc, '-I', 'apps/cc', d / 'domino/domino.c',
        '-o', d / 'domino.raw.asm', env=dict(os.environ, PATH='%s:%s' % (cc, os.environ['PATH'])))
    run(sys.executable, 'tools/cc8086.py', d / 'domino.raw.asm', '-o', d / 'domino.gen.asm',
        '--max-frame', 96)
    run('nasm', '-f', 'bin', '-w+error', '-I', str(d) + '/', '-I', 'apps/', '-I', 'drivers/net/',
        '--before', '[map symbols %s]' % (d / 'domino.map'), '-o', d / 'domino.bin',
        d / 'domino/domino.asm')
    sy = {}
    for x in (d / 'domino.map').read_text().splitlines():
        f = x.split()
        if len(f) in (2, 3) and all(re.fullmatch('[0-9A-F]+', v) for v in f[:-1]):
            sy[f[-1]] = int(f[0], 16)
    parts = re.search(r'^DOMINO_PARTS := ((?:.*\\\n)*.*)', (G.ROOT / 'Makefile').read_text(), re.M)[1]
    names = re.sub(r'\$\(foreach n,([\d ]+),(\w+)\$\(n\)\.BIN\)', lambda m: ' '.join(
        '%s%s.BIN' % (m[2], n) for n in m[1].split()), parts)
    names = re.findall(r'\w+\.BIN', names)
    assert len(names) == 28, names
    run(sys.executable, 'tools/os88pkg.py', '--compress-if=lz4', d / 'domino.bin', '-o',
        d / 'domino.o88', '--part-compress', 'lz4',
        *[y for n in names for y in ('--part', 'build/domino/' + n)])
    return str(d / 'domino.o88'), sy


def disk(d, k, nick, pkg):
    """Machine k's disk: the lobby, Dominoes and a name."""
    (d / 'WIREGAME.CFG').write_text('nick %s\r\nroom DOUBLE NINE\r\n' % nick, newline='')
    img = str(d / ('dom%d.img' % k))
    subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '1440', '-o', img,
                    'build/wiregame.o88', pkg, 'SYSTEM/APPDATA:' + str(d / 'WIREGAME.CFG')],
                   check=True, capture_output=True, cwd=G.ROOT)
    return img


# --- the game on a guest ----------------------------------------------------------
class Table:
    """Dominoes on machine m: what tests/domino_link.py's helpers ask of one."""

    def __init__(self, m, sy):
        import dispapps
        import domino_link
        self.m, self.sy, self.K = m, sy, domino_link
        self.index = m.k
        self.seg = dispapps.pkg_seg(m, 1)[1]    # (the lobby's is the first)

    def __getattr__(self, name):                # (the guest's own: read, hmp, path)
        return getattr(self.m, name)

    def get(self, name, off=0, n=2):
        return int.from_bytes(self.m.readseg(self.seg, self.sy[name] + off, n), 'little')

    def table(self):
        return bytes(self.m.readseg(self.seg, self.sy['_m'], 350))

    def text(self, name):
        at = self.get(name)
        return bytes(self.m.readseg(self.seg, at, 48)).split(b'\0')[0].decode('latin-1') if at else ''

    def port(self):
        return self.get('mt_blk', 0, 1)

    def tap(self, name):
        import os88qemu as Q
        self.m.hmp('sendkey ' + name)
        Q.pace(self.m, .12)

    def state(self):
        return dict({n: self.get('_' + n) for n in
                     'link_state link_host link_peer link_match link_bad link_room screen panel '
                     'my_turn at port'.split()}, mt=self.port(), plays=self.get('_m', 342),
                    note=self.text('_note'), said=self.text('_said'))

    def until(self, cond, what, secs=10):
        import os88qemu as Q
        if not Q.acted(self.m, cond, secs=secs, what=what):
            raise AssertionError('%s: never, on machine %d. %s' % (what, self.m.k, self.state()))

    def pick(self, item):
        """The Cable menu's line `item`."""
        self.K.Machine.pick(self, self.K.CABLE, item)

    def desktop(self):
        import wireball as W
        self.until(lambda: self.m.read(W.S('fsx_task'), 1) == b'\xff', 'the desktop is back')
        W.settle(self.m)


def sealed(body):
    return body + struct.pack('<H', binascii.crc_hqx(body, 0xffff))


def hello(nonce, place):
    return sealed(struct.pack('<BBHBB', HELLO, 1, nonce, place, 0))


class Water:
    """Task 0's high water on a QEMU guest, from here on."""

    def __init__(self, m):
        import os88sym
        import wireball as W
        eq = os88sym.equates(())
        self.m, low = m, eq['LOW_SEG'] * 16
        self.bot, self.top = low + eq['STK0_BOT'], low + eq['STK0_TOP'] + 2
        for _ in range(200):
            m.hmp('stop')
            r = m.hmp('info registers')
            ss = int(re.search(r'SS =([0-9a-f]+)', r).group(1), 16)
            tasks = m.read(W.S('sch_tasks'), 4)
            if m.read(W.S('sch_cur'), 1)[0]:        # (asleep: where it was left)
                sp = low + int.from_bytes(tasks[2:4], 'little')
            else:
                sp = low + (int(re.search(r'ESP=([0-9a-f]+)', r).group(1), 16) & 0xffff) \
                    if ss * 16 == low else 0
            if self.bot + 16 < sp <= self.top:
                break
            m.hmp('cont')
        else:
            raise AssertionError('task 0 was never on its stack')
        # (stopped here, so what lies below SP is nobody's)
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(10)
            s.connect(m.gdbpath)
            for at in range(self.bot + 2, sp - 2, 128):
                n = min(128, sp - 2 - at)
                p = b'M%x,%x:%s' % (at, n, b'cc' * n)
                s.sendall(b'$' + p + b'#%02x' % (sum(p) & 255))
                got = b''
                while b'#' not in got:
                    got += s.recv(1024)
                assert b'$OK#' in got, got
                s.sendall(b'+')
        m.hmp('cont')

    def used(self):
        b = bytes(self.m.read(self.bot + 2, self.top - self.bot - 2))
        return len(b) - next((i for i, c in enumerate(b) if c != 0xCC), len(b))


def crossed(tables, seen):
    """Play until a tile of each machine's person lies on the other's table."""
    import os88qemu as Q
    left = {t.m.k: t for t in tables}

    def turn():
        for t, other in (tables, tables[::-1]):
            assert not t.get('_link_bad'), t.state()
            if t.get('_panel') == 1:                    # (a hand over: deal)
                t.tap('ret')
            elif t.get('_my_turn') and t.get('_link_state') == UP:
                t.tap('ret')
                t.until(lambda: not t.get('_my_turn'), 'the tile is laid', 5)
                if t.m.k not in left:
                    continue
                count, tile, seat = t.get('_my_index'), t.get('_my_tile', 0, 1), t.get('_me')

                def there():
                    b = other.table()
                    return any(b[TILE + i] == tile and b[BY + i] == seat
                               for i in range(b[CHLO], b[CHLO + 1] + 1))
                other.until(there, 'tile %d, played on the other machine' % tile)
                del left[t.m.k]
                print('       count %d: seat %d laid tile %d on machine %d, and it lies on machine %d'
                      % (count, seat, tile, t.m.k, other.m.k), flush=True)
        tables[0].K.same(tables, seen)
        return not left
    if not Q.acted(tables[0].m, turn, secs=120, what='play'):
        raise AssertionError('no tile crossed: %s' % [t.state() for t in tables])


def match(d, pkg, sy, shot=None):
    """The row's two machines, from the lobby to the lobby."""
    import os88qemu as Q
    import shot as S
    import wglan as L
    import wireball as W
    net, ms, tables = L.wire(2), [], []

    def picture(m, tail):
        if not shot:
            return
        Q.pace(m, .3)
        ppm = str(Path(m.directory) / 'table.ppm')
        m.hmp('screendump "%s"' % ppm)
        S.png(str(shot.with_name(shot.stem + tail + shot.suffix)), *S.read_ppm(ppm))

    def both(cond, what, secs=10):
        for t in tables:
            t.until(lambda: cond(t), what, secs)
    try:
        P = L.player()
        for k, nick in enumerate(('PEDRO', 'ANA')):
            ms.append(P(d, k, net, disk(d, k, nick, pkg)))
            ms[k].up()
        a, b = ms
        got = G.together(a, b, DOMINO)
        t = [wg.parse_ticket(x[0] or '') for x in got]
        tables += [Table(m, sy) for m in ms]
        A, B = tables
        has = [bytes(x.m.readseg(x.seg, sy['mt_blk'], 12)) for x in tables]
        check(all(t) and [(h[1], h[2], h[4] | h[5] << 8, h[6:]) for h in has] == t and
              [x[:2] for x in t] == [(0, 2), (1, 2)] and t[0][2] == t[1][2],
              'the game has the ticket the lobby wrote: %r' % (t,))
        # --- 1
        both(lambda x: x.get('_link_state') == UP, 'linked, with nothing pressed', 20)
        ids = [x.get('_me_id') for x in tables]
        check([x.get('_link_host') for x in tables] == [1, 0] and [i >> 15 for i in ids] == [1, 0],
              "the room's maker hosts: nonces %04X and %04X" % tuple(ids))
        check([x.get('_peer_id') for x in tables] == ids[::-1], 'each has the other\'s nonce')
        check([(x.port(), x.get('lk_blk', LK_OPEN, 1)) for x in tables] == [(2, 0)] * 2,
              'the port is up, and no serial port is open')
        Q.pace(a, 1)
        picture(a, '-window')
        water = [Water(m) for m in ms]
        # --- 2
        for x in tables:
            x.tap('ret')
            x.until(lambda: x.get('_screen') == 1 and x.get('_items') > 5, 'the title', 20)
        both(lambda x: x.get('_link_peer') == 1, 'each sees the other at the title')
        if not A.get('_link_host'):
            raise AssertionError('the maker does not host: no match can be dealt')
        A.tap('down')
        A.tap('right')
        A.until(lambda: A.get('_opt', 6, 1) == 1, 'rivals')
        for _ in range(3):
            A.tap('down')
        A.tap('right')
        A.until(lambda: A.get('_opt', 4, 1) == 1, 'the brisk pace')
        for _ in range(4):
            A.tap('up')
        B.tap('ret')                    # ("The other computer deals": nothing)
        Q.pace(b, .5)
        check(B.get('_screen') == 1, 'her first line does not deal')
        A.until(lambda: A.get('_at') == 0, 'the first line')
        A.tap('ret')
        both(lambda x: x.get('_screen') == 2 and x.get('_link_match') == 1, 'the deal on both', 20)
        check((A.get('_me'), B.get('_me')) == (0, 1), 'he sits at seat 0, she at seat 1')
        seen = set()
        crossed(tables, seen)
        check(True, 'a tile played on each is seen on the other')
        picture(a, '')
        picture(b, '-guest')
        # --- 3
        net.enabled = False
        Q.pace(a, .3)

        def to(x, data, src):
            net.say(data, L.ip(x.m.k), src)
        other = [B, A]
        for x, y in zip(tables, other):
            true = y.get('_me_id')
            to(x, hello(true, 0), STRANGER)
            to(x, hello(true ^ 0x155, 2), STRANGER)
            to(x, sealed(struct.pack('<BHHHBBB', START, 0x7777, 1, 2, 1, 100, 0)), STRANGER)
        Q.pace(a, .6)
        check(all(x.get('_link_match') and x.get('_screen') == 2 and x.get('_link_peer') == 2 and
                  x.get('_peer_id') == y.get('_me_id') for x, y in zip(tables, other)),
              "a stranger's HELLOs and START are refused")
        if not fails:
            for x, y in zip(tables, other):
                bad = bytearray(hello(y.get('_me_id'), 0))
                bad[3] ^= 1
                to(x, bytes(bad), L.ip(y.m.k))
                to(x, hello(y.get('_me_id'), 0)[:-1], L.ip(y.m.k))
            Q.pace(a, .3)
            check(all(x.get('_link_peer') == 2 for x in tables),
                  "...and the peer's damaged and short ones")
            for x, y in zip(tables, other):
                to(x, hello(y.get('_me_id'), 0), L.ip(y.m.k))
            both(lambda x: x.get('_link_peer') == 0, 'the same bytes from the peer', 2)
            check(True, '...and from the peer the same bytes are taken')
        # --- 4
        both(lambda x: x.get('_link_state') == LOST, 'the silence is noticed', 12)
        both(lambda x: x.text('_said') == 'LINK LOST: waiting', 'and said', 5)
        plays = [x.get('_m', 342) for x in tables]
        picture(a, '-lost')
        net.enabled = True
        both(lambda x: x.get('_link_state') == UP, 'linked again')
        crossed(tables, seen)
        check(all(x.get('_m', 342) > p for x, p in zip(tables, plays)) and
              [x.get('_link_host') for x in tables] == [1, 0],
              'silence is noticed, and play goes on when the wire is back')
        check(len(seen) > 3, '%d counts, the tables alike at each' % len(seen))
        # --- 5
        deep = [w.used() for w in water]
        print('  task 0: at most %d and %d of 512 bytes used, on QEMU' % tuple(deep), flush=True)
        check(max(deep) <= 384, 'a quarter of task 0 to spare')
        A.tap('f')
        A.desktop()
        check(A.port() == 2, 'his port stays up at the window')
        # (cut while the port is his: with no port nothing empties the card, and
        # what waits in it is heard by the next one)
        net.enabled = False
        Q.pace(a, .5)
        A.pick(3)
        A.until(lambda: A.port() == 3 and A.get('_link_state') == 0, 'Disconnect')
        B.until(lambda: B.get('_link_state') == LOST, 'she hears nothing', 12)
        A.pick(0)
        A.until(lambda: A.port() == 0 and A.get('_link_state') == SEEK and
                A.get('lk_blk', LK_OPEN, 1), 'the serial search')
        check(A.text('_note').startswith('The room match is left'), 'the cable: %r' % A.text('_note'))
        A.pick(4)
        A.until(lambda: A.port() == 2 and not A.get('lk_blk', LK_OPEN, 1), 'Room Match')
        Q.pace(a, .5)
        A.tap('ret')
        Q.pace(a, .5)
        check(not A.get('_starting') and a.read(W.S('fsx_task'), 1) == b'\xff' and
              A.text('_game_items') == '\1Play', 'Play is greyed: %r' % A.text('_note'))
        picture(a, '-greyed')
        net.enabled = True
        A.until(lambda: A.get('_link_state') == UP and A.text('_game_items') == 'Play',
                'the peer again')
        B.until(lambda: B.get('_link_match') == 0 and B.get('_screen') == 1, 'the match is off')
        check([x.get('_link_host') for x in tables] == [1, 0],
              'to the cable and back to the room: he hosts again, and her match is called off')
        # --- 6
        B.tap('f')
        B.desktop()
        a.ui.raise_window(a.front('WireGames'))
        a.act('Back to the Room')
        a.says('The game is still using the network.')
        for m, x in zip(ms, got):
            m.ui.close(x[1])
            G.again(m)
            if m is a:                  # (he has asked already: it is kept up)
                m.until(lambda: m.state() == wg.ROOM and
                        m.byte('wg_net') == G.equ('NW_UP'), 'the port is free', 30)
            else:
                m.back()
        a.until(lambda: a.seat().state == wg.OPEN and len(a.members()) == 2, 'the room', 20)
        check(True, 'the games closed, the lobbies have the port again')
        # --- 7
        b.ui.path('B:/DOMINO.O88')
        b.until(lambda: b.front('Cuban Dominoes'), 'opened from its disk', 60)
        C = Table(b, sy)
        check((C.get('_room'), C.get('_port'), C.port(), C.get('_opt', 7, 1) >> 4,
               C.get('_link_state')) == (0, 0, 0, 0, 0), 'opened from its disk it knows no room, '
              'and its card is the one it had')
    except BaseException:
        for m in ms:
            print('  machine %d: %r, windows %r' % (m.k, m.status(), m.ui.titles()), flush=True)
            picture(m, '-failed%d' % m.k)
        raise
    finally:
        for m in ms:
            m.cleanup()
        net.close()


RED = [
    ('the address filter is off', "a stranger's HELLOs and START",
     [('os88match.inc', '    jne .ours\n    mov ax, [bx]\n', '    jmp .ours\n    mov ax, [bx]\n')]),
    ('the seat bit is flipped', "the room's maker hosts",
     [('domino/dm_link.c', 'if (link_room == 1) v |=', 'if (link_room != 1) v |=')]),
]


def main():
    os.chdir(G.ROOT)
    shot = sys.argv[sys.argv.index('--shot') + 1] if '--shot' in sys.argv else None
    video = sys.argv[sys.argv.index('--video') + 1] if '--video' in sys.argv else None
    red, sys.argv[1:] = '--red' in sys.argv, []     # (domino_link reads the rest when imported)
    if video:                           # (before anything reads which kernel it is)
        import os88build
        image = os88build.tree('VIDEO=' + video, targets=('os8088.img',)).apply().img('os8088.img')
        import wireball
        wireball.SYS_OVERRIDE = image
    import domino_link
    if not red:
        with tempfile.TemporaryDirectory() as d:
            match(Path(d), 'build/domino.o88', domino_link.MAP, shot and Path(shot).resolve())
        if fails:
            sys.exit('wgprobe_domino: FAIL - %d: %s' % (len(fails), '; '.join(fails)))
        return print('wgprobe_domino: ok - from a room to a tile on both tables, and back')
    bad = 0
    for what, where, edits in RED:
        with tempfile.TemporaryDirectory() as d:
            del fails[:]
            try:
                match(Path(d), *broken(Path(d), edits))
            except AssertionError as e:
                fails.append(str(e))
            hit = any(where in f for f in fails)
            print('%s %s: %s' % ('ok  ' if hit else 'FAIL', what, fails or 'not caught'), flush=True)
            bad += not hit
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
