#!/usr/bin/env python3
"""Two machines, no server, nothing typed (SPEC.md 155.1, 155.5).

    python3 tests/wglan.py              # the row
    python3 tests/wglan.py --red        # the failing cases (below)

QEMU, for tests/wgroom.py's reason. PEDRO's machine and ANA's, each with a
card, the shipped system disk and a WireGames disk whose WIREGAME.CFG holds a
name and a game (WireFleet, which plays in a window). In order:

  1. Each says SEEK by itself as it opens.
  2. PEDRO presses Create... and Create: a room on his own machine. ANA's list
     shows it with nothing typed; she joins; each sees the other's name.
  3. Start is greyed until ANA presses Ready. Start: both go AWAY with a ticket
     for the other's address, both let the port go, and WireFleet opens on both.
  4. The game closed, Back to the Room on both: the room is open again with the
     same two in it.
  5. ANA leaves and every LEAVE is lost: her seat empties after 273 ticks.
  6. She joins again and PEDRO's machine is cut off the wire: she is back in
     Browse with *No answer.* and an empty list.
  7. The wire mended, she joins once more and PEDRO leaves: the room goes from
     her list at once and she is told why.

Not here: the game's own use of the port with the system disk out, which is
the games' rows' (docs/plans/WIREGAMES-PLAN.md section 3).

THE FAILING CASES. `--red` builds the lobby twice: with the broadcast SEEK not
sent (1 goes red), and with a maker who leaves keeping quiet (7 does).

NOT YET RUN (docs/plans/WIREGAMES-PLAN.md W2.2): it needs W2.1's server half
and W2.3's launch. Its first run is the plan's final soak.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import wgroom as G
import wgproto as wg                                            # noqa: E402

GAME = 2                                # WireFleet
ALL = b'\xff' * 4
fails = []


def check(ok, what):
    print('  %s %s' % ('ok  ' if ok else 'FAIL', what), flush=True)
    if not ok:
        fails.append(what)
    return ok


def ip(k):
    return bytes([10, 7, 0, 20 + k])


# --- the disk, and the wire ---------------------------------------------------
MAP = {}                                # a broken copy's own symbols


def lobby(d, edits):
    """WIREGAME.O88 of a broken copy: [(file, old, new)]. Its symbols go into
    MAP: an edit moves everything after it, the bss with it."""
    for name, old, new in edits:
        at = d / name
        src = (at if at.exists() else G.ROOT / 'apps/wiregames' / name).read_text()
        if src.count(old) != 1:
            sys.exit('wglan: %s has moved, and the broken copy with it: %r' % (name, old))
        at.write_text(src.replace(old, new))
    (d / 'mapped.asm').write_text('[map symbols %s]\n%%include "wiregames.asm"\n'
                                  % (d / 'wg.map'))
    subprocess.run(['nasm', '-f', 'bin', '-w+error', '-I', str(d) + '/', '-I', 'apps/',
                    '-I', 'apps/wiregames/', '-I', 'drivers/net/', '-o',
                    str(d / 'wiregame.bin'), str(d / 'mapped.asm')],
                   check=True, cwd=G.ROOT)
    MAP.clear()
    for x in (d / 'wg.map').read_text().splitlines():
        f = x.split()
        if len(f) == 3 and re.fullmatch('[0-9A-F]+', f[0]) and re.fullmatch('[0-9A-F]+', f[1]):
            MAP[f[2]] = int(f[0], 16)
        elif len(f) == 2 and re.fullmatch('[0-9A-F]+', f[0]):
            MAP[f[1]] = int(f[0], 16)   # (an equate)
    subprocess.run([sys.executable, 'tools/os88pkg.py', str(d / 'wiregame.bin'), '-o',
                    str(d / 'WIREGAME.O88')], check=True, capture_output=True, cwd=G.ROOT)
    return str(d / 'WIREGAME.O88')


def disk(d, k, cfg, pkg='build/wiregame.o88'):
    """Machine k's disk: the lobby, WireFleet and a WIREGAME.CFG."""
    (d / 'WIREGAME.CFG').write_bytes(''.join(x + '\r\n' for x in cfg).encode())
    img = str(d / ('wg%d.img' % k))
    subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '1440', '-o', img,
                    pkg, 'build/wireflet.o88', 'SYSTEM/APPDATA:' + str(d / 'WIREGAME.CFG')],
                   check=True, capture_output=True, cwd=G.ROOT)
    return img


def wire(n):
    """wgroom's Cable, with machines that can be cut off and datagrams that can
    be lost: `cut` a set of machines, `lose(machine, to, datagram)`. `said` is
    every lobby datagram a machine sent, lost ones too."""
    net = G.cable(n)
    net.cut, net.lose, net.said = set(), lambda k, to, d: False, []
    route, send = net.route, net.send

    def routed(k, fr):
        if k in net.cut:
            return
        if fr[12:14] == b'\x08\x00' and len(fr) > 42 and fr[23] == 17:
            u = 14 + (fr[14] & 15) * 4
            if int.from_bytes(fr[u + 2:u + 4], 'big') == G.PORT:
                d = bytes(fr[u + 8:u + int.from_bytes(fr[u + 4:u + 6], 'big')])
                net.said.append((k, bytes(fr[30:34]), d))
                if net.lose(k, bytes(fr[30:34]), d):
                    return
        route(k, fr)
    net.route = routed
    net.send = lambda k, fr: None if k in net.cut else send(k, fr)
    return net


def player():
    """wgroom's Lobby, and what a player does with it."""
    import dispapps
    import os88qemu as Q
    import wireball as W
    from wirefleetlink import UI, Mouse

    class Guest:
        """The machine as os88ui wants it: a `status` there is MartyPC's
        clock, and Lobby's is the window's line."""
        def __init__(self, m):
            self.m = m

        def __getattr__(self, name):
            if name == 'status':
                raise AttributeError(name)
            return getattr(self.m, name)

    class Player(G.machine()):
        def __init__(self, d, k, net, img):
            super().__init__(d, k, net, img)
            self.sy = dict(self.sy, **MAP)
            self.ui = UI(Guest(self), mouse=Mouse(self), sym=W.S, verbose=False)
            self.k = k

        def up(self):
            self.until(lambda: self.byte('wg_net') == G.equ('NW_UP'), 'an address', 90)

        def state(self):
            return self.byte('cl_state')

        def seat(self):
            """The newest SEAT, or None."""
            d = self.mem('cl_seat', 64)
            return wg.fields(wg.envelope(d, wg.TO_CLIENT), d) if d[3] else None

        def members(self):
            m = self.seat()
            return [(n.decode().rstrip(), s) for n, s in m.members if s] if m else []

        def rooms(self):
            """(room, taken, seats, state) of each row."""
            n = self.word('cl_nrows')
            b = self.mem('cl_rows', 28 * n) if n else b''
            return [(b[i + 8:i + 20].decode().rstrip(), b[i + 4], b[i + 5], b[i + 6])
                    for i in range(0, 28 * n, 28)]

        def live(self, label, secs=20):
            self.until(lambda: self.buttons().get(label, (0,))[0], label + ' can act', secs)

        def act(self, label, secs=20):
            self.live(label, secs)
            self.press(label)

        def create(self):
            self.act('Create...')
            self.act('Create')
            self.until(lambda: self.state() == wg.ROOM, 'a room made', 40)

        def join(self):
            self.until(lambda: any(r[3] == wg.OPEN and r[1] < r[2] for r in self.rooms()),
                       'a room to join', 20)
            self.act('Join')
            self.until(lambda: self.state() == wg.ROOM, 'joined', 40)

        def front(self, title):
            """The window `title`, when it is up (None within 60 seconds: no)."""
            for w in self.ui.windows():
                if w.title.strip().upper().startswith(title.upper()):
                    return w

        def played(self):
            """The game opened, and closed again. The lobby's own record is
            looked up again after: its region may have moved."""
            self.until(lambda: self.front('WireFleet'), 'WireFleet opens', 90)
            self.ui.close(self.front('WireFleet'))
            self.until(lambda: not self.front('WireFleet'), 'WireFleet closes', 20)
            self.seg = dispapps.pkg_seg(self, 0)[1]

        def ticket(self):
            return wg.parse_ticket(self.mem('cl_ticket', 20).decode())

        def away(self):
            self.until(lambda: self.byte('wg_net') == G.equ('NW_AWAY'), 'the port let go', 40)

        def back(self):
            self.ui.raise_window(self.front('WireGames'))
            self.act('Back to the Room')
            self.until(lambda: self.state() == wg.ROOM and
                       self.byte('wg_net') == G.equ('NW_UP'), 'back in the room', 30)

    def pace(m, secs):
        Q.pace(m, secs)
    Player.pace = pace
    return Player


# --- the row ------------------------------------------------------------------
def lan(d, pkg):
    net, ms = wire(2), []
    try:
        P = player()
        for k, nick in enumerate(('PEDRO', 'ANA')):
            ms.append(P(d, k, net, disk(d, k, ['nick ' + nick, 'room FLEET NIGHT',
                                               'game %d' % GAME], pkg)))
        a, b = ms
        for m in ms:
            m.up()
            m.pace(2)
        check(all(any(s == (k, ALL, wg.d_seek()) for s in net.said) for k in (0, 1)),
              'each asks who is there')
        a.create()
        check(a.members() == [('PEDRO', 1)] and a.mem('cl_server', 6) == wg.LOCAL,
              'a room on his own machine')
        b.until(lambda: b.rooms() == [('FLEET NIGHT', 1, 2, 0)], 'ANA sees it', 10)
        b.join()
        both = [('PEDRO', 1), ('ANA', 1)]
        a.until(lambda: a.members() == both, 'he sees her', 10)
        check(b.members() == both, 'two in the room')
        check(not a.buttons()['Start'][0], 'Start is greyed: %s' % a.status())
        b.act('Ready')
        a.act('Start')
        for m in ms:
            m.until(lambda: m.state() == wg.AWAY, 'away', 40)
            m.away()
        ta, tb = a.ticket(), b.ticket()
        check(ta and tb and ta[:2] == (0, 2) and tb[:2] == (1, 2) and ta[2] == tb[2] and
              ta[3] == ip(1) + wg.address('0.0.0.0')[4:] and
              tb[3] == ip(0) + wg.address('0.0.0.0')[4:],
              'a ticket each, to the other: %r %r' % (ta, tb))
        for m in ms:
            m.played()
        for m in ms:
            m.back()
        a.until(lambda: a.seat().state == wg.OPEN and a.members() == both,
                'the room is open again', 20)
        b.until(lambda: b.seat().state == wg.OPEN and b.members() == both, '...for her too', 20)
        check(True, 'the game opened on both, and both are back')

        net.lose = lambda k, to, data: k == 1 and data[3:4] == bytes([wg.LEAVE])
        b.act('Leave')
        b.pace(1)
        lost = [s for s in net.said if s[0] == 1 and s[2][3] == wg.LEAVE]
        check(len(lost) == 3 and len(a.members()) == 2, 'her LEAVE, three times, lost')
        a.until(lambda: len(a.members()) == 1, 'her seat empties by itself', 20)
        net.lose = lambda k, to, data: False

        b.join()
        net.cut.add(0)
        b.until(lambda: b.state() == wg.BROWSE, 'the maker cut off', 25)
        check(b.status() == 'No answer.', b.status())
        b.until(lambda: not b.rooms(), 'his rooms go', 20)
        net.cut.clear()

        a.until(lambda: len(a.members()) == 1, 'he waits alone', 20)
        b.join()
        a.act('Leave')
        try:
            b.until(lambda: b.state() == wg.BROWSE and not b.rooms(), 'the room closed', 5)
        except AssertionError:
            pass
        check(b.state() == wg.BROWSE and not b.rooms(), 'the maker leaves, the room with '
              'him: %s' % b.status())
    finally:
        for m in ms:
            m.cleanup()
        net.close()


RED = [
    ('SEEK is not sent', 'each asks who is there',
     [('wgclient.inc', '    mov di, wg_bcast\n    call cl_seek\n',
       '    mov di, wg_bcast\n    clc\n')]),
    ('the room outlives its maker', 'the maker leaves, the room with',
     [('wgclient.inc', '    mov byte [cl_lvn], 3\n', '    mov byte [cl_lvn], 0\n')]),
]


def main():
    if '--red' not in sys.argv:
        with tempfile.TemporaryDirectory() as d:
            MAP.clear()
            lan(Path(d), 'build/wiregame.o88')
        if fails:
            sys.exit('wglan: FAIL - %d: %s' % (len(fails), '; '.join(fails)))
        return print('wglan: ok - a room found, played and left')
    bad = 0
    for what, where, edits in RED:
        with tempfile.TemporaryDirectory() as d:
            del fails[:]
            try:
                lan(Path(d), lobby(Path(d), edits))
            except AssertionError as e:
                fails.append(str(e))
            hit = any(where in f for f in fails)
            print('%s %s: %s' % ('ok  ' if hit else 'FAIL', what, fails or 'not caught'))
            bad += not hit
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
