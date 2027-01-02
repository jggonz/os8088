#!/usr/bin/env python3
"""Byteopoly in a WireGames room: from the room to a move (SPEC.md 155.8, 131.5.1).

    python3 tests/wgprobe_byteo.py              # the row
    python3 tests/wgprobe_byteo.py --shots DIR  # ...with pictures
    python3 tests/wgprobe_byteo.py --red        # the failing cases (below)

QEMU, for tests/wgroom.py's reason, and built on its `together`: two machines
with a card, the lobby and Byteopoly, from Create to the game open on both.
From there, nothing but what Byteopoly itself asks for, and everything read out
of the two guests (tests/byteopoly_link.py's record layouts and players):

  1. Both are in Byteopoly's own lobby with nothing pressed: seat 0 the banker
     and seat 1 the client, the room's port up, no COM port leased.
  2. She presses Leave and then Connect: the room's port again, the lobby again.
  3. Ready on both, Start, and moves until each machine has made one. Each is
     on the other at the same revision with the same digest.
  4. A RESULT, an ACK and an INTENT lost: the next moves land, once each.
  5. A stranger says BYE in her partner's name and HELLO in his own, from
     another address and from the partner's address on another port. Every one
     of them reaches her stack, and none of them reaches the game.
  6. The wire cut: both pause, a move pressed meanwhile does not happen, and
     the match goes on when the wire is mended.
  7. He closes his game and says Yes: his real BYE, which is byte for byte the
     stranger's, does stop hers. Her Retry Link asks for the room's port again.
  8. She closes too. Both lobbies get the port back, and the room is open.

THE FAILING CASES. `--red` builds the game twice: with the address filter off
(5 goes red), and with the seat flipped as the ticket is read (1 does).
"""
import binascii
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
import wgroom as G                                              # noqa: E402
import wgproto as wg                                            # noqa: E402
import wglan as L                                               # noqa: E402

GAME = 4
ROOM_PORT, UP = 3, 2                    # bp_cable.inc BPK_ROOM, os88match.inc MT_ON
UD_NRX = 14                             # os88udp.inc
HELLO, INTENT, RESULT, ACK, BYE = 1, 7, 9, 11, 23
STRANGER = bytes([10, 7, 0, 99])
fails = []


def check(ok, what):
    print('  %s %s' % ('ok  ' if ok else 'FAIL', what), flush=True)
    if not ok:
        fails.append(what)
    return ok


# --- the game -----------------------------------------------------------------
def build(d, edits=()):
    """(BYTEOPLY.O88, its symbols) from build/'s C and art. `edits` are
    [(file under apps/, old, new)] for a broken copy."""
    for name, old, new in edits:
        src = (ROOT / 'apps' / name).read_text()
        if src.count(old) != 1:
            sys.exit('wgprobe_byteo: %s has moved, and the broken copy with it: %r' % (name, old))
        (d / name).parent.mkdir(exist_ok=True)
        (d / name).write_text(src.replace(old, new))
    (d / 'mapped.asm').write_text((ROOT / 'apps/byteopoly/byteoply.asm').read_text() +
                                  '\n[map symbols %s]\n' % (d / 'bp.map'))

    def run(*a):
        subprocess.run([str(x) for x in a], check=True, capture_output=True, cwd=ROOT)
    run('nasm', '-f', 'bin', '-w+error', '-I', str(d) + '/', '-I', 'apps/', '-I', 'drivers/net/',
        '-I', 'build/', '-o', d / 'bp.bin', d / 'mapped.asm')
    syms = {}
    for line in (d / 'bp.map').read_text().splitlines():
        f = line.split()
        if len(f) in (2, 3):            # (an equate has one number)
            try:
                syms[f[-1]] = int(f[0], 16)
            except ValueError:
                pass
    if not edits:                       # the shipped package, if it is this one
        if (d / 'bp.bin').read_bytes() != (ROOT / 'build/byteoply.bin').read_bytes():
            sys.exit('wgprobe_byteo: build/byteoply.bin is not this source: make byteopoly')
        return 'build/byteoply.o88', syms
    run(sys.executable, 'tools/os88ovl.py', d / 'bp.bin', '-o', d / 'BYTEOPLY.OVL',
        '--trim', d / 'bp.trim')
    run(sys.executable, 'tools/os88pkg.py', '--compress-if=lz4', d / 'bp.trim', '-o',
        d / 'byteoply.o88', '--part-compress', 'lz4', '--part', d / 'BYTEOPLY.OVL',
        '--part', 'build/BPART.BIN', '--part', 'build/BPART2.BIN')
    return str(d / 'byteoply.o88'), syms


def disk(d, k, nick, pkg):
    (d / 'WIREGAME.CFG').write_bytes(b'nick %s\r\nroom FLEET NIGHT\r\n' % nick.encode())
    img = str(d / ('bp%d.img' % k))
    subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '1440', '-o', img,
                    'build/wiregame.o88', pkg, 'SYSTEM/APPDATA:' + str(d / 'WIREGAME.CFG')],
                   check=True, capture_output=True, cwd=ROOT)
    return img


def frame(body):
    """A body as os88cable.inc seals it, which is the whole datagram."""
    return body + struct.pack('<H', binascii.crc_hqx(body, 0xFFFF))


def player_of(BL, syms):
    import dispapps
    import os88qemu as Q

    class Game(BL.Machine):
        """The open game on a machine that wgroom started, as
        byteopoly_link's functions want a machine."""

        def __init__(self, m):
            self.__dict__.update(m.__dict__)
            self.lobby, self.sy = m, syms
            self.seg = dispapps.pkg_seg(m, 1)[1]

        def room(self):
            """(MT_ON, whether a COM port is leased)."""
            return self.mem('mt_blk'), self.mem('lk_blk', syms['LK_OPEN'])

        def strangers(self):
            """Datagrams the stack gave the bridge, less those the session
            took: what the filter (or a check after it) dropped."""
            while True:                 # (no datagram between the two reads)
                n = self.mem('ud_blk', UD_NRX, 2)
                r = self.mem('_bp_diag', DIAG_RX, 2)
                if n == self.mem('ud_blk', UD_NRX, 2):
                    return (n - r) & 0xFFFF

        def drive(self, cond, what, secs=20):
            self.wait_for(cond, what, secs)

    def pause(ms, secs):
        Q.pace(ms[0], secs)
    Game.pause = staticmethod(pause)
    return Game


# BPDiag (bp.h): crc, retry, frame, overrun, resync, chatdrop, rx, tx - words
DIAG_RX = None


def diag_rx():
    import re
    s = re.search(r'typedef struct \{([^}]*)\} BPDiag;',
                  (ROOT / 'apps/byteopoly/bp.h').read_text()).group(1)
    names = re.findall(r'\b(\w+)(?=\s*[,;])', re.sub(r'/\*.*?\*/', '', s, flags=re.S))
    return 2 * names.index('rx')


# --- the row --------------------------------------------------------------------
def probe(d, pkg, syms, out=None):
    global DIAG_RX
    import byteopoly_link as BL
    import os88qemu as Q
    import os88ui
    import shot as S
    DIAG_RX = diag_rx()
    net, ms = L.wire(2), []

    def picture(name, *who):
        for m in who or ms:
            if out:
                ppm = str(Path(m.directory) / 'look.ppm')
                m.hmp('screendump "%s"' % ppm)
                S.png(str(out / ('byteo-%s-%s.png' % ('seat0' if m.k == 0 else 'seat1', name))),
                      *S.read_ppm(ppm))

    def both(what, cond, secs=30):
        for g in (a, b):
            g.drive(lambda g=g: cond(g), what, secs)

    def play(what):
        """One decision on the machine whose turn it is: which one it was."""
        who = a.mem('_bp_game', BL.GAME['machine'] + a.game_at('decider'))
        before = a.rev()
        BL.move(a, b, what)
        assert a.rev() == b.rev() == before + 1 and a.dig() == b.dig()
        return who
    try:
        P = L.player()
        for k, nick in enumerate(('JORGE', 'ANA')):
            ms.append(P(d, k, net, disk(d, k, nick, pkg)))
            ms[k].up()
        got = G.together(ms[0], ms[1], GAME)
        t = [wg.parse_ticket(x[0] or '') for x in got]
        assert all(t) and [x[:2] for x in t] == [(0, 2), (1, 2)], t
        Game = player_of(BL, syms)
        a, b = Game(ms[0]), Game(ms[1])

        # 1
        both('in the lobby with nothing pressed', lambda g: g.link('ph') == BL.BPL_LOBBY, 60)
        if not check((a.mem('_bp_mode'), a.mem('_bp_here'), b.mem('_bp_mode'), b.mem('_bp_here'))
                     == (1, 0, 2, 1), 'seat 0 is the banker and seat 1 the client'):
            return
        check([g.room() for g in (a, b)] == [(UP, 0)] * 2, "...on the room's port, no COM port leased")
        Q.pace(a, 1)
        picture('lobby')

        # 2
        b.press(BL.SU_LINK)
        b.drive(lambda: b.link('on') == 0, 'she leaves')
        check(any(x[0] == 1 and x[2][:1] == bytes([BYE]) for x in net.said), 'Leave says BYE')
        check(b.room()[0] == 3, 'Leave lets the port go')
        a.drive(lambda: a.link('ph') == 0, 'he sees her go')
        b.press(BL.SU_LINK)
        both('the lobby again', lambda g: g.link('ph') == BL.BPL_LOBBY)
        check(b.room() == (UP, 0) and b.mem('_su_port') == ROOM_PORT, 'Connect is the room again')

        # 3
        BL.lobby_start(a, b)
        made = []
        while len(made) < 4 or set(made) != {0, 1}:
            assert len(made) < 16, made
            made.append(play('a move'))
        check(True, 'moves by machines %s, each on the other at its revision and digest, to rev %d'
              % (made, a.rev()))
        Q.pace(a, 3)
        picture('game')

        # 4
        todo = [(0, RESULT), (1, ACK), (1, INTENT)]

        def lose(k, to, data):
            if data and (k, data[0]) in todo:
                todo.remove((k, data[0]))
                return True
            return False
        net.lose = lose
        n = 0
        while todo and n < 16:
            play('a move with a frame lost')
            n += 1
        net.lose = lambda k, to, data: False
        check(not todo, 'a RESULT, an ACK and an INTENT lost, and %d moves landed once each' % n)

        # 5
        tag = a.link('me', 2)
        bye = frame(bytes([BYE]) + struct.pack('<H', tag) + b'\0')
        hi = bytearray(next(x[2] for x in net.said if x[0] == 0 and x[2][:1] == bytes([HELLO])))
        hi[7:11] = b'\x77\x66\x55\x44'  # (a real HELLO of the banker's, another id)
        hello = frame(bytes(hi[:-2]))
        b.drive(lambda: BL.in_sync(a, b), 'nothing outstanding')
        was = (b.strangers(), b.mem('_bp_diag', 4, 2), b.link('msg', 2))
        for data in (bye, hello):
            net.say(data, L.ip(1), STRANGER)
            fr = bytearray(net.frame(data, L.ip(1), L.ip(0)))
            fr[34:36] = struct.pack('!H', G.PORT + 1)   # (the partner's address, another port)
            net.send(1, bytes(fr))
        Q.acted(b, lambda: b.strangers() - was[0] >= 4, secs=5, what='the four to arrive')
        Q.pace(b, 1)
        now = (b.strangers(), b.mem('_bp_diag', 4, 2), b.link('msg', 2))
        check(now == (was[0] + 4, was[1], was[2]) and not b.link('left'),
              "a stranger's four frames came and were refused: dropped %d, counted by the session "
              '%d, left %d' % (now[0] - was[0], now[1] - was[1], b.link('left')))
        if b.link('left'):
            return
        play('a move after the stranger')

        # 6
        r0 = a.rev()
        net.cut.add(1)
        both('paused on silence', lambda g: g.quiet() >= 128, 40)
        for g in (a, b):
            g.key('spc')
            g.key('b')
        Q.pace(a, 2)
        picture('paused')
        check(a.rev() == b.rev() == r0, 'the wire cut: both paused, and a move pressed then is not made')
        net.cut.clear()
        both('the match resumes', lambda g: g.quiet() < 20 and BL.in_sync(a, b), 40)
        made = [play('a move after the silence') for _ in range(3)]
        check(True, 'the wire mended: the match goes on, rev %d' % a.rev())

        # 7
        w = ms[0].ui.windows()[-1]
        ms[0].mo.click(*os88ui.geom.close_xy(w.x, w.y, w.w, ms[0], ms[0].ui.sym))
        Q.pace(a, 1)
        picture('leave', ms[0])
        check(len(ms[0].ui.windows()) >= 2 and a.link('on') == 1, 'closing a match asks first')
        a.key('ret')
        ms[0].until(lambda: not ms[0].front('Byteopoly'), 'his game closes', 20)
        b.drive(lambda: b.link('left') == 1, 'she is told')
        check(any(x == (0, L.ip(1), bye) for x in net.said),
              "...by the BYE the stranger had sent, from the partner's own address")
        Q.pace(b, 1)
        picture('left', ms[1])
        b.key('r')
        b.drive(lambda: b.link('ph') == 0 and not b.link('left') and b.room() == (UP, 0), 'Retry Link')
        check(True, "Retry Link asks for the room's port again, and has it")

        # 8
        ms[1].ui.close(ms[1].front('Byteopoly'))
        for m in ms:
            G.again(m)
            m.back()
        ms[0].until(lambda: ms[0].seat().state == wg.OPEN and len(ms[0].members()) == 2,
                    'the room is open again', 20)
        check(True, 'the port is free: both lobbies have it, and both are back in the room')
    except BaseException:
        for m in ms:
            print('  machine %d: state %d, %r, windows %r' % (
                m.k, m.state(), m.status(), m.ui.titles()), flush=True)
        for g in (x for x in (locals().get('a'), locals().get('b')) if x):
            print('  game %d: %r room %r' % (g.k, g.state(), g.room()), flush=True)
        for k in (0, 1):
            print('  machine %d last sent: %s' % (k, ' '.join(
                x[2][:6].hex() for x in net.said if x[0] == k)[-120:]), flush=True)
        picture('failed')
        raise
    finally:
        for m in ms:
            m.cleanup()
        net.close()


RED = [
    ('the address filter is off', "a stranger's four frames",
     [('os88match.inc', '    cmp byte [mt_blk+MT_N], 2\n    jne .ours\n', '    jmp .ours\n')]),
    ('the seat is flipped', 'seat 0 is the banker',
     [('byteopoly/bp_cable.inc', '    mov al, [mt_blk+MT_SEAT]\n    inc ax\n',
       '    mov al, [mt_blk+MT_SEAT]\n    xor al, 1\n    inc ax\n')]),
]


def main():
    shots = sys.argv[sys.argv.index('--shots') + 1] if '--shots' in sys.argv else None
    if '--red' not in sys.argv:
        with tempfile.TemporaryDirectory() as d:
            probe(Path(d), *build(Path(d)), shots and Path(shots).resolve())
        if fails:
            sys.exit('wgprobe_byteo: FAIL - %d: %s' % (len(fails), '; '.join(fails)))
        return print('wgprobe_byteo: ok - a room, a match in it, and the room again')
    bad = 0
    for what, where, edits in RED:
        with tempfile.TemporaryDirectory() as d:
            del fails[:]
            try:
                probe(Path(d), *build(Path(d), edits))
            except AssertionError as e:
                fails.append(str(e))
            hit = any(where in f for f in fails)
            print('%s %s: %s' % ('ok  ' if hit else 'FAIL', what, fails or 'not caught'), flush=True)
            bad += not hit
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
