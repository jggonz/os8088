#!/usr/bin/env python3
"""WireFleet from a WireGames room to shots on both boards (SPEC.md 155.8, 114.12).

    python3 tests/wgprobe_fleet.py                  # the row
    python3 tests/wgprobe_fleet.py --red            # the failing cases (below)
    python3 tests/wgprobe_fleet.py --cga            # CGA's fullscreen
    python3 tests/wgprobe_fleet.py --shot F.png     # and a picture of the match

QEMU, for tests/wgroom.py's reason: MartyPC has no card. Two guests, each with
the shipped system disk; wgroom's `together` takes them from a room to the open
game. Everything after that is read out of the two games' memory:

  1. They link with nothing pressed, over the network, and no COM port is open.
  2. The room's maker is captain 0. A stranger's HELLO, which a game at turn 0
     would bind in place of the opponent, changes nothing.
  3. Ships placed and Ready on both. The maker fires: the shot is on the other
     machine's board, and its result on his. She fires back.
  4. Her machine is cut off the wire with his shot in flight: both pause, and
     nothing is lost. Mended, they link again and that shot is resolved once.
  5. Three frames right in every byte but their sender's address (another
     machine; the peer's address and another port; the lobby's first byte
     in front) are not played.
  6. Save and Load on both: the match goes on, over the network still.
  7. Link > Connect COMx on both, with a null modem between them: the port is
     let go and the same match goes on over the cable.
  8. The games closed, each lobby takes the port back (Back to the Room). On
     the way the maker's game has closed with the port held, in a second match.

`--cga` is the same as far as 3 on a CGA kernel (on QEMU's VGA, as wgroom's
--look), and then the 53 bracket: refused while the port is still wanted, a shot
each way and a cut wire inside it, and Connect after Link > Disconnect.

THE FAILING CASES. `--red` builds WireFleet twice: with os88match.inc's address
filter out (2 goes red) and with mt_ident's seat bits flipped (2 does).
"""
import binascii
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import wgroom as G
import wglan as L
import wgproto as wg                                            # noqa: E402

GAME = 2
STRANGER = bytes([10, 7, 0, 99])
HELLO, SYNC, SHOT = 0, 1, 2
fails = []


def check(ok, what):
    print('  %s %s' % ('ok  ' if ok else 'FAIL', what), flush=True)
    if not ok:
        fails.append(what)
    return ok


class Fleet:
    """The game on machine `m`, beside its lobby."""

    def __init__(self, m, sy):
        self.m, self.sy = m, sy
        self.find()

    def find(self):
        """Its segment: the game's window is the newest slot, or the lobby's."""
        import dispapps
        for i in range(8):
            got = dispapps.pkg_seg(self.m, i)
            if got is None:
                break
            at = self.sy['wf_title']
            if bytes(self.m.readseg(got[1], at, 10)) == b'WireFleet\0':
                self.seg = got[1]
                return True
        return False

    def data(self, name, n):
        return bytes(self.m.readseg(self.seg, self.sy[name], n))

    def v(self, name, n=1):
        return int.from_bytes(self.data('wf_' + name, n), 'little')

    def on(self):
        return self.data('mt_blk', 1)[0]

    def says(self):
        at = self.v('message', 2)
        return bytes(self.m.readseg(self.seg, at, 80)).split(b'\0')[0].decode('latin-1')

    def state(self):
        return dict({n: self.v(n, k) for n, k in (
            ('linkopen', 1), ('linkmode', 1), ('connected', 1), ('side', 1), ('ready', 1),
            ('peerready', 1), ('turn', 2), ('peerturn', 2), ('pending', 1), ('conflict', 1),
            ('badframes', 2), ('strx', 2), ('stframes', 2), ('sthello', 2))},
            on=self.on(), says=self.says(), ids=self.data('wf_identity', 12).hex())

    def until(self, cond, what, secs=15):
        import os88qemu as Q
        if not Q.acted(self.m, cond, secs=secs, what=what):
            raise AssertionError('%s: never. %s' % (what, self.state()))

    def key(self, name):
        import os88qemu as Q
        import wireball as W
        Q.sendkey(self.m.path, name)
        Q.pace(self.m, .15)
        W.settle(self.m)

    def fire(self, cell):
        """Enter on `cell`, as the arrows would leave the cursor."""
        self.m.sy['wg_poke'] = self.sy['wf_target']
        lobby, self.m.seg = self.m.seg, self.seg
        try:
            self.m.put([('wg_poke', cell, 1)])
        finally:
            self.m.seg = lobby
        self.key('ret')

    def frame(self, kind, turn=None, cell=0, sender=None, to=None):
        """A frame the OTHER machine should believe came from this one."""
        b = bytearray(64)
        b[:4] = b'WF\1' + bytes([kind])
        ids = self.data('wf_identity', 12)
        b[4:8] = sender or ids[:4]
        b[8:12] = ids[4:8] if to is None else to
        b[12:16] = ids[8:12]
        b[16:18] = struct.pack('<H', self.v('turn', 2) if turn is None else turn)
        b[18] = self.v('ready')
        b[19] = cell
        b[24:26] = self.data('wf_chatrxseq', 2)
        b[59:61] = self.data('wf_hash', 2)
        b[62:] = struct.pack('<H', binascii.crc_hqx(bytes(b[:62]), 0xFFFF))
        return bytes(b)

    def dialog(self, key, pick=None):
        """Save or Load, and its chooser answered."""
        import wireball as W
        box = lambda: int.from_bytes(self.m.read(W.S('fdlg_win'), 2), 'little')
        self.key(key)
        self.until(lambda: box() not in (0, 65535), 'the file chooser')
        if pick:
            self.m.ui.chooser_select(pick)
        self.key('ret')
        self.until(lambda: box() == 0, 'the chooser closes')
        W.settle(self.m)


# --- the wire ------------------------------------------------------------------
def say(net, data, to, src, sport=G.PORT):
    """A datagram from anyone, his port too."""
    fr = bytearray(net.frame(data, to, src))
    fr[34:36] = struct.pack('!H', sport)        # (its UDP checksum is 0: none)
    for j in range(len(net.socks)):
        net.send(j, bytes(fr))


# --- a broken WireFleet ----------------------------------------------------------
def build(d, edits):
    """WIREFLET.O88 with a changed os88match.inc, and its own symbols."""
    src = (G.ROOT / 'apps/os88match.inc').read_text()
    for old, new in edits:
        if src.count(old) != 1:
            sys.exit('wgprobe_fleet: os88match.inc has moved, and the broken copy with it: %r' % old)
        src = src.replace(old, new)
    (d / 'os88match.inc').write_text(src)
    subprocess.run(['nasm', '-f', 'bin', '-w+error', '-I', str(d) + '/', '-I', 'apps/',
                    '-I', 'drivers/net/', '--before', '[map all %s]' % (d / 'wf.map'),
                    '-o', str(d / 'wireflet.bin'), 'apps/wirefleet/wirefleet.asm'],
                   check=True, cwd=G.ROOT)
    subprocess.run([sys.executable, 'tools/os88pkg.py', str(d / 'wireflet.bin'), '-o',
                    str(d / 'WIREFLET.O88'), '--part', 'build/WFLETFX.GFX',
                    '--part', 'build/WFLET.SFX'], check=True, capture_output=True, cwd=G.ROOT)
    return str(d / 'WIREFLET.O88'), symbols(d / 'wf.map')


def symbols(path):
    out = {}
    for x in Path(path).read_text().splitlines():
        f = x.split()
        if len(f) == 3 and all(re.fullmatch('[0-9A-F]+', y) for y in f[:2]):
            out[f[2]] = int(f[0], 16)
    return out


def disk(d, k, nick, game):
    (d / 'WIREGAME.CFG').write_text('nick %s\r\nroom FLEET NIGHT\r\ngame %d\r\n' % (nick, GAME),
                                    newline='')
    img = str(d / ('fleet%d.img' % k))
    subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '1440', '-o', img,
                    'build/wiregame.o88', game,
                    'SYSTEM/APPDATA:' + str(d / 'WIREGAME.CFG')],
                   check=True, capture_output=True, cwd=G.ROOT)
    return img


# --- the match -------------------------------------------------------------------
def linked(a, b):
    for g in (a, b):
        g.until(lambda g=g: g.v('connected') == 1, 'linked', 30)


def shot(shooter, other, cell):
    """`shooter` fires at `cell`: on both boards, or an AssertionError."""
    turn = shooter.v('turn', 2)
    shooter.until(lambda: shooter.v('peerturn', 2) == turn, 'the turn agreed')
    shooter.fire(cell)
    for g in (shooter, other):
        g.until(lambda g=g: g.v('turn', 2) == turn + 1, 'shot %d committed' % turn)
    got = (other.data('wf_inshots', 100)[cell], shooter.data('wf_outshots', 100)[cell])
    hit = other.data('wf_board', 100)[cell] != 0
    return got[0] == got[1] and (got[0] >= 2) == hit and \
        shooter.v('hash', 2) == other.v('hash', 2), got


def match(d, game, sy, picture=None, red=False, cga=False):
    import os88qemu as Q
    import shot as S
    import wireball as W
    net, ms, uart = L.wire(2), [], None
    try:
        P = L.player()
        for k, nick in enumerate(('JORGE', 'ANA')):
            ms.append(P(d, k, net, disk(d, k, nick, game)))
            ms[k].up()
        wrote = [x[0] for x in G.together(ms[0], ms[1], GAME)]
        a, b = (Fleet(m, sy) for m in ms)
        linked(a, b)
        for k, g in enumerate((a, b)):  # (MT_SEAT, MT_N, then the tag and the peer)
            t, blk = wg.parse_ticket(wrote[k]), g.data('mt_blk', 12)
            check(t[:2] == (k, 2) == tuple(blk[1:3]) and blk[6:] == t[3] and
                  wrote[k][4:] == blk[4:].hex().upper(), 'the ticket its lobby wrote: ' + wrote[k])
        check(a.on() == b.on() == 2 and all(
              m.read(W.S('ser_row'), 2) == b'\xff\xff' for m in ms),
              'linked over the network with nothing pressed, and no COM port leased')
        check((a.v('side'), b.v('side')) == (0, 1), 'the maker is captain 0: sides %d %d' % (
              a.v('side'), b.v('side')))
        ids = b.data('wf_peer', 4)
        say(net, a.frame(HELLO, sender=b'\1\2\3\4', to=bytes(4)), L.ip(1), STRANGER)
        Q.pace(b.m, 1)
        check(b.data('wf_peer', 4) == ids, "a stranger's HELLO does not take his place")
        if red:
            return
        for g in (a, b):
            g.key('a')
            g.key('y')
        for g in (a, b):
            g.until(lambda g=g: g.v('ready') == g.v('peerready') == 1, 'both ready')
        b.fire(0)
        check(b.v('pending') == 0 and b.v('turn', 2) == 0, 'captain 1 cannot fire first')
        hits = [i for i, c in enumerate(b.data('wf_board', 100)) if c]
        water = [i for i, c in enumerate(b.data('wf_board', 100)) if not c]
        mine = [i for i, c in enumerate(a.data('wf_board', 100)) if c]
        ok, got = shot(a, b, hits[0])
        check(ok and got[0] == 2, 'his shot is a hit on her board, and its result on his: %r' % (got,))
        if cga:
            return bracket(net, a, b, hits, mine, water, picture)
        ok, got = shot(b, a, mine[0])
        check(ok and got[0] == 2, 'her shot back: %r' % (got,))

        # silence and recovery, with a shot in flight
        net.cut.add(1)
        a.fire(water[0])
        for g in (a, b):
            g.until(lambda g=g: g.v('connected') == 0, 'the pause', 10)
        check(a.v('pending') == 1 and a.v('turn', 2) == b.v('turn', 2) == 2 and a.on() == 2,
              'cut off: both pause, the shot waits: %s' % a.says())
        Q.pace(a.m, 4)
        net.cut.clear()
        linked(a, b)
        for g in (a, b):
            g.until(lambda g=g: g.v('turn', 2) == 3, 'the waiting shot')
        check(b.data('wf_inshots', 100)[water[0]] == a.data('wf_outshots', 100)[water[0]] == 1
              and not a.v('conflict') and not b.v('conflict'),
              'mended: linked again, and the shot played once')

        # a stranger's shot, right but for where it is from: her turn, at him
        a.until(lambda: a.v('peerturn', 2) == 3, 'the turn agreed')
        b.until(lambda: b.v('peerturn', 2) == 3, 'the turn agreed')
        forged = b.frame(SHOT, cell=mine[1])
        was, heard = a.data('wf_inshots', 100), a.v('strx', 2)
        say(net, forged, L.ip(0), STRANGER)
        say(net, forged, L.ip(0), L.ip(1), 4000)
        say(net, b'\xB7' + forged[1:], L.ip(0), L.ip(1))
        Q.pace(a.m, 2)
        check(a.data('wf_inshots', 100) == was and a.v('turn', 2) == 3 and a.v('connected'),
              "a stranger's shots are not played (%d frames heard meanwhile)"
              % (a.v('strx', 2) - heard))
        ok, got = shot(b, a, mine[1])
        check(ok and got[0] >= 2, '...and the same shot from her is: %r' % (got,))
        if picture:
            a.m.ui.raise_window(a.m.front('WireFleet'))
            Q.pace(a.m, 2)
            ppm = str(d / 'fleet.ppm')
            a.m.hmp('screendump "%s"' % ppm)
            S.png(str(picture), *S.read_ppm(ppm))

        # Save and Load stay in the room
        for g in (a, b):
            g.dialog('s')
            check(g.v('message', 2) == sy['wf_savedmessage'], 'saved: ' + g.says())
            g.find()
        before = [g.data('wf_board', 300) for g in (a, b)]
        for g in (a, b):
            g.key('n')
            check(g.data('wf_board', 100) == bytes(100), 'New fleet clears it')
        for g in (a, b):
            g.find()
            g.dialog('o', 'FLEET.WFL')
            g.find()
        linked(a, b)
        check([g.data('wf_board', 300) for g in (a, b)] == before and
              a.on() == b.on() == 2 and a.v('linkmode') == b.v('linkmode') == 0 and
              all(g.m.read(W.S('ser_row'), 2) == b'\xff\xff' for g in (a, b)),
              'loaded on both: the same match, on the network still')
        ok, got = shot(a, b, hits[1])
        check(ok, 'and it goes on: %r' % (got,))

        # the cable, chosen
        uart = W.Cable(ms)
        for g in (a, b):
            g.m.ui.raise_window(g.m.front('WireFleet'))
            g.m.ui.menu_pick('Link', 'Connect COM%d' % (g.m.linkport + 1))
            g.find()
            g.until(lambda g=g: g.on() == 0 and g.v('linkopen') == 1, 'the lease')
        linked(a, b)
        sent = len([s for s in net.said if s[2][:2] == b'WF'])
        ok, got = shot(b, a, mine[2])
        check(ok and len([s for s in net.said if s[2][:2] == b'WF']) == sent and
              min(uart.counts) > 66,
              'Link > Connect COMx: the same match goes on by the cable (%r, %d and %d bytes)'
              % ((got,) + tuple(uart.counts)))
        home(ms)
        check(True, 'the games closed, both lobbies have the port')

        # a second match from the same room, and its game closed with the port held
        ms[1].act('Leave')
        ms[0].act('Leave')
        for m in ms:
            m.until(lambda m=m: m.state() == wg.BROWSE and not m.rooms(), 'Browse', 20)
        G.together(ms[0], ms[1], GAME)
        a, b = (Fleet(m, sy) for m in ms)
        linked(a, b)
        check((a.v('side'), b.v('side'), a.on(), b.on()) == (0, 1, 2, 2),
              'a second match, the maker first again')
        home(ms)
        check(all(m.byte('wg_net') == G.equ('NW_UP') for m in ms),
              'closed with the port up: it is free, and both lobbies have it')
    except AssertionError:
        for m in ms:
            try:
                g = Fleet(m, sy)
                print('  machine %d: %s | windows %r' % (m.k, g.state(), m.ui.titles()), flush=True)
            except Exception as e:                              # noqa: BLE001
                print('  machine %d: no game (%r), lobby %r' % (m.k, e, m.status()), flush=True)
            if picture:
                ppm = str(d / 'fail.ppm')
                m.hmp('screendump "%s"' % ppm)
                S.png(str(picture) + '.fail%d.png' % m.k, *S.read_ppm(ppm))
        raise
    finally:
        if uart:
            uart.close()
        for m in ms:
            m.cleanup()
        net.close()


def bracket(net, a, b, hits, mine, water, picture):
    import os88qemu as Q
    import shot as S

    def tap(g, name):
        Q.sendkey(g.m.path, name)
        Q.pace(g.m, .5)

    def enter(g, cell, name='ret'):
        poke(g, 'wf_target', cell)
        tap(g, name)

    def poke(g, name, value, n=1):
        g.m.sy['wg_poke'] = g.sy[name]
        lobby, g.m.seg = g.m.seg, g.seg
        try:
            g.m.put([('wg_poke', value, n)])
        finally:
            g.m.seg = lobby

    poke(a, 'mt_blk', 1 | 127 << 24, 4)         # MT_ON wanted, MT_WAIT 7 seconds
    # (the seat and the players, which that cleared)
    poke(a, 'mt_blk', 1 | a.v('side') << 8 | 2 << 16 | 127 << 24, 4)
    tap(a, 'f')
    check(not a.v('infs') and a.v('message', 2) == a.sy['wf_roomwait'],
          'the port wanted: fullscreen waits: %s' % a.says())
    a.until(lambda: a.on() == 2, 'the port again', 12)
    linked(a, b)
    for g in (a, b):
        g.until(lambda g=g: g.v('fxmode') == 0, 'the missile down')
        tap(g, 'f')
        g.until(lambda g=g: g.v('infs') == 1, 'the bracket')
    linked(a, b)
    enter(b, mine[0])
    for g in (a, b):
        g.until(lambda g=g: g.v('turn', 2) == 2, 'her shot, in the bracket')
    check(a.data('wf_inshots', 100)[mine[0]] == b.data('wf_outshots', 100)[mine[0]] == 2,
          'in CGA fullscreen, her shot on his board')
    net.cut.add(1)
    enter(a, hits[1])
    for g in (a, b):
        g.until(lambda g=g: not g.v('connected'), 'the pause', 10)
    net.cut.clear()
    for g in (a, b):
        g.until(lambda g=g: g.v('connected') and g.v('turn', 2) == 3, 'the waiting shot', 20)
    check(b.data('wf_inshots', 100)[hits[1]] >= 2, 'silence and recovery in it')
    if picture:
        Q.pace(a.m, 2)
        for g in (a, b):
            ppm = str(Path(g.m.directory) / 'fs.ppm')
            g.m.hmp('screendump "%s"' % ppm)
            S.png(str(picture) + '.%d.png' % g.m.k, *S.read_ppm(ppm))
    for g in (a, b):
        tap(g, 'f')
        g.until(lambda g=g: not g.v('infs'), 'the desktop again')
        g.find()
    a.m.ui.menu_pick('Link', 'Disconnect')
    a.until(lambda: a.on() == 3, 'the port let go')
    b.until(lambda: not b.v('connected'), 'she is told by the silence', 10)
    x1, y1, x2, y2 = struct.unpack('<4H', a.data('wf_btnrects', 40)[24:32])
    a.m.mo.click((x1 + x2) // 2, (y1 + y2) // 2)
    linked(a, b)
    check(a.on() == 2 and a.v('linkmode') == 0, 'Disconnect, and the Connect button: the room again')
    if picture:
        Q.pace(a.m, 1)
        ppm = str(Path(a.m.directory) / 'fs.ppm')
        a.m.hmp('screendump "%s"' % ppm)
        S.png(str(picture) + '.desk.png', *S.read_ppm(ppm))


def home(ms):
    """Both games closed, both lobbies back in the room with the port."""
    for m in ms:
        m.ui.close(m.front('WireFleet'))
        m.until(lambda m=m: not m.front('WireFleet'), 'WireFleet closes', 20)
        G.again(m)
    for m in ms:
        m.back()


RED = [
    ('the address filter is off', "a stranger's HELLO",
     [('    cmp byte [mt_blk+MT_N], 2\n    jne .ours\n', '    jmp .ours\n')]),
    ('the seat bits are flipped', 'the maker is captain 0',
     [('    or ah, dh\n', '    or ah, dh\n    xor ah, 0x40\n')]),
]


def main():
    if '--red' not in sys.argv:
        at = Path(sys.argv[sys.argv.index('--shot') + 1]).resolve() if '--shot' in sys.argv else None
        import dispapps
        cga = '--cga' in sys.argv
        if cga:
            import os88build
            image = os88build.tree('VIDEO=cga', targets=('os8088.img',)).apply().img('os8088.img')
            import wireball as W        # (after: it reads which kernel it is)
            W.SYS_OVERRIDE = image
        with tempfile.TemporaryDirectory() as d:
            match(Path(d), 'build/wireflet.o88', dispapps._map('wirefleet'), at, cga=cga)
        if fails:
            sys.exit('wgprobe_fleet: FAIL - %d: %s' % (len(fails), '; '.join(fails)))
        return print('wgprobe_fleet: ok - a room, a match, the cable, and the port back')
    bad = 0
    for what, where, edits in RED:
        with tempfile.TemporaryDirectory() as d:
            del fails[:]
            try:
                match(Path(d), *build(Path(d), edits), red=True)
            except AssertionError as e:
                fails.append(str(e))
            hit = len(fails) == 1 and fails[0].startswith(where)
            print('%s %s: %s' % ('ok  ' if hit else 'FAIL', what, fails or 'not caught'))
            bad += not hit
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
