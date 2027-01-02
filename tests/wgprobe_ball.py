#!/usr/bin/env python3
"""WireBall from a WireGames room (SPEC.md 109.8, 155.8).

    python3 tests/wgprobe_ball.py               # the row: wgball
    python3 tests/wgprobe_ball.py --shot FILE   # ...and a picture of each court
    python3 tests/wgprobe_ball.py --red         # the failing cases (below)
    python3 tests/wgprobe_ball.py --rate        # frames and stack, on MartyPC

QEMU, for tests/wgroom.py's reason, whose `together` takes two machines from
their lobbies to WireBall's window. From there, and with nothing pressed:

  1. both courts link; the room's maker is LEFT and serves, the guest RIGHT,
     and both identities have the ticket's tag. No UART is touched;
  2. a paddle moved on each is seen on the other, the guest's P pauses both, and
     the serve crosses to the guest's court;
  3. with the wire cut and both courts asking, frames that would end or change
     the match come from 10.7.0.99: nothing happens. The SAME bytes from the
     peer's address are taken (or the check proves nothing). An INPUT older
     than the last does not pause, a newer one does;
  4. silence: both say so within WB_TIMEOUT, and the match comes back by itself
     with the same sides when the wire does;
  5. Esc on one: the other is told (BYE) and does not wait for the silence. R
     at the splash goes back into the match;
  6. Esc on both, the windows closed: the lobbies have the port again. While
     the game is open they do not.
It also prints task 0's high water from the court opening on, a floor only:
QEMU's ROM is not a period one (docs/KERNEL-MEMORY.md).

THE FAILING CASES. `--red` builds WireBall twice: with os88match.inc's address
filter off (3 goes red), and with mt_ident's seat bit the other way (1 does).

`--rate` is the plan's measurement. MartyPC has no card, so a private copy has
STAND-INS for the driver's two verbs: each holds the CPU for 1.64 ms (SPEC.md
72.18.1) and VERB_STACK bytes of stack, and every third poll hands over a
frame. Practice then polls and sends as a room match does, and tests/wireball.py
--video times it: at least 45 frames and 68 steps a second.
"""
import os
import re
import socket
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import wgroom as G
import wgproto as wg                                            # noqa: E402

BALL = 1                                # WireBall's id, and in G.GAMES + 1
STRANGER = bytes([10, 7, 0, 99])
VERB_STACK = 160                        # eth_v_udprx 106, the door about 40
VERB_LOOPS = 458                        # 17 cycles a LOOP: 1.64 ms
fails = []


def check(ok, what):
    print('  %s %s' % ('ok  ' if ok else 'FAIL', what), flush=True)
    if not ok:
        fails.append(what)
    return ok


# --- a WireBall of one's own ---------------------------------------------------
def ball(d, edits):
    """A broken copy: [(file, old, new)]. (its .o88, its symbols)"""
    for name, old, new in edits:
        at = d / name
        src = at if at.exists() else next(
            p for p in (G.ROOT / 'apps/wireball' / name, G.ROOT / 'apps' / name) if p.exists())
        text = src.read_text()
        if text.count(old) != 1:
            sys.exit('wgprobe_ball: %s has moved, and the broken copy with it: %r' % (name, old))
        at.write_text(text.replace(old, new))
    # wireball.asm names its own files by folder, and this copy's come first
    main = d / 'wireball.asm'
    text = (main if main.exists() else G.ROOT / 'apps/wireball/wireball.asm').read_text()
    for name in re.findall(r'%include "wireball/(\w+\.inc)"', text):
        if (d / name).exists():
            text = text.replace('"wireball/%s"' % name, '"%s"' % name)
    (d / 'mapped.asm').write_text('[map symbols %s]\n%s' % (d / 'ball.map', text))
    subprocess.run(['nasm', '-f', 'bin', '-w+error', '-I', str(d) + '/', '-I', 'apps/',
                    '-I', 'drivers/net/', '-o', str(d / 'ball.bin'), str(d / 'mapped.asm')],
                   check=True, cwd=G.ROOT)
    sy = {}
    for x in (d / 'ball.map').read_text().splitlines():
        f = x.split()
        if len(f) in (2, 3) and all(re.fullmatch('[0-9A-F]+', v) for v in f[:-1]):
            sy[f[-1]] = int(f[0], 16)
    subprocess.run([sys.executable, 'tools/os88pkg.py', str(d / 'ball.bin'), '-o',
                    str(d / 'wireball.o88')], check=True, capture_output=True, cwd=G.ROOT)
    return str(d / 'wireball.o88'), sy


def disk(d, k, nick, pkg):
    """Machine k's disk: the lobby, WireBall and a name."""
    (d / 'WIREGAME.CFG').write_text('nick %s\r\nroom FIRST TO 11\r\n' % nick, newline='')
    img = str(d / ('ball%d.img' % k))
    subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '1440', '-o', img,
                    'build/wiregame.o88', pkg, 'SYSTEM/APPDATA:' + str(d / 'WIREGAME.CFG')],
                   check=True, capture_output=True, cwd=G.ROOT)
    return img


# --- the game on a guest --------------------------------------------------------
def gdb(m, writes):
    """[(linear address, bytes)] written while the guest is stopped. The stub
    resumes the guest as it lets go, so what is written must be safe to."""
    m.hmp('stop')
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(10)
            s.connect(m.gdbpath)
            for at, data in writes:
                for i in range(0, len(data), 128):
                    part = data[i:i + 128]
                    p = b'M%x,%x:%s' % (at + i, len(part), part.hex().encode())
                    s.sendall(b'$' + p + b'#%02x' % (sum(p) & 255))
                    got = b''
                    while b'#' not in got:
                        got += s.recv(1024)
                    assert b'$OK#' in got, got
                    s.sendall(b'+')
    finally:
        m.hmp('cont')


class Court:
    """WireBall's own words on machine m."""

    def __init__(self, m, sy):
        import dispapps
        self.m, self.sy = m, sy
        self.seg = dispapps.pkg_seg(m, 1)[1]    # (the lobby's is the first)

    def v(self, name, n=1):
        name = name if name.startswith(('mt_', 'ud_', 'wv_')) else 'wb_' + name
        return int.from_bytes(self.m.readseg(self.seg, self.sy[name], n), 'little')

    def put(self, **values):
        gdb(self.m, [(self.m.lin(self.seg, self.sy['wb_' + k]), bytes([x]))
                     for k, x in values.items()])

    def until(self, cond, what, secs=8):
        import os88qemu as Q
        if not Q.acted(self.m, lambda: cond(self), secs=secs, what=what):
            raise AssertionError('%s: never. %s' % (what, self.state()))

    def state(self):
        return {k: self.v(k, n) for k, n in (
            ('phase', 1), ('side', 1), ('bound', 1), ('owner', 1), ('generation', 2),
            ('left', 1), ('right', 1), ('flags', 1), ('command', 1), ('ack', 1),
            ('peerack', 1), ('scorel', 1), ('scorer', 1), ('room', 1), ('mt_blk', 1))}

    def hud(self):
        return bytes(self.m.readseg(self.seg, self.sy['wb_hud'], 80)).decode('latin-1')

    def ids(self):
        return self.v('identity_value', 4), self.v('peer', 4)

    def frame(self, kind, **change):
        """A frame as this court's PEER would send it now, with changes."""
        me, peer = self.ids()
        f = dict(left=self.v('left'), right=self.v('right'), scorel=0, scorer=0, flags=0,
                 count=20, command=0, owner=self.v('owner'), generation=self.v('generation', 2))
        f.update(change)
        b = b'WB\x03' + bytes([kind]) + struct.pack(
            '<IIBBHHbbBBBBBBHB', peer, me, f['left'], f['right'], 300, 40, 8, 2, f['scorel'],
            f['scorer'], f['flags'], f['count'], f['command'], f['owner'], f['generation'], 0)
        x = 0
        for c in b:
            x ^= c
        assert len(b) == 29
        return b + bytes([x])


STATE, INPUT, BYE = 1, 2, 3


class Water:
    """Task 0's high water on a QEMU guest, from `fill` on."""

    def __init__(self, m):
        import os88sym
        eq = os88sym.equates(())
        self.m, self.low = m, eq['LOW_SEG'] * 16
        self.bot, self.top = self.low + eq['STK0_BOT'], self.low + eq['STK0_TOP'] + 2
        for _ in range(200):            # caught on task 0's stack, by chance
            m.hmp('stop')
            r = m.hmp('info registers')
            sp = self.low + (int(re.search(r'ESP=([0-9a-f]+)', r).group(1), 16) & 0xffff)
            ss = int(re.search(r'SS =([0-9a-f]+)', r).group(1), 16)
            if ss * 16 == self.low and self.bot + 16 < sp <= self.top:
                break
            m.hmp('cont')
        else:
            raise AssertionError('task 0 was never on its stack')
        # (stopped here, so what lies below SP is nobody's)
        gdb(m, [(self.bot + 2, b'\xCC' * (sp - self.bot - 4))])

    def used(self):
        b = bytes(self.m.read(self.bot + 2, self.top - self.bot - 2))
        deep = next((i for i, c in enumerate(b) if c != 0xCC), len(b))
        return len(b) - deep


def match(d, pkg, sy, shot=None):
    """The row's two machines, from the lobby to the lobby."""
    import os88qemu as Q
    import shot as S
    import wglan as L
    net, ms = L.wire(2), []
    try:
        P = L.player()
        for k, nick in enumerate(('JORGE', 'ANA')):
            ms.append(P(d, k, net, disk(d, k, nick, pkg)))
            ms[k].up()
        a, b = ms
        got = G.together(a, b, BALL)
        t = [wg.parse_ticket(x[0] or '') for x in got]
        A, B = (Court(m, sy) for m in ms)
        # (out of the game: it has taken the link's own text, which clears it)
        has = [bytes(c.m.readseg(c.seg, sy['mt_blk'], 12)) for c in (A, B)]
        check(all(t) and [(h[1], h[2], h[4] | h[5] << 8, h[6:]) for h in has] == t and
              [x[:2] for x in t] == [(0, 2), (1, 2)] and t[0][2] == t[1][2],
              'the game has the ticket the lobby wrote: %r' % (t,))
        # --- 1
        for c in (A, B):
            c.until(lambda c: c.v('phase') == 2, 'linked, with nothing pressed', 15)
        water = [Water(m) for m in ms]
        tag = t[0][2]
        check((A.v('side'), B.v('side')) == (0, 1),
              "the room's maker is LEFT and serves, the guest is RIGHT")
        check([c.v('identity_value', 4) >> 16 for c in (A, B)] == [tag] * 2 and
              A.ids() == B.ids()[::-1], 'both carry the tag %04X' % tag)
        check([c.v('ports', 2) for c in (A, B)] == [0, 0] and
              not any(c.v('async') or c.v('mt_blk') != 2 for c in (A, B)), 'no UART is touched')
        for c, side in ((A, 'LEFT'), (B, 'RIGHT')):
            c.until(lambda c: c.hud()[12:].startswith(side + ' - room match') and
                    c.hud()[36:39] == 'LAN', 'its line: %r' % c.hud(), 3)
        # --- 2
        b.key_state('down', True)
        try:
            B.until(lambda c: c.v('right') >= 56, 'her paddle moves')
        finally:
            b.key_state('down', False)
        A.until(lambda c: c.v('right') >= 56, '...and is seen on his')
        a.key_state('up', True)
        try:
            A.until(lambda c: c.v('left') <= 8, 'his paddle moves')
        finally:
            a.key_state('up', False)
        B.until(lambda c: c.v('left') <= 8, '...and is seen on hers')
        check(True, 'a paddle moved on each is seen on the other')
        if shot:
            for m, tail in ((a, ''), (b, '-guest')):
                Q.pace(m, .3)
                ppm = str(Path(m.directory) / 'court.ppm')
                m.hmp('screendump "%s"' % ppm)
                S.png(str(shot.with_name(shot.stem + tail + shot.suffix)), *S.read_ppm(ppm))
        b.key('p')
        for c in (A, B):
            c.until(lambda c: c.v('flags') & 1, 'the pause')
        check(True, "the guest's P pauses both")
        b.key('p')
        for c in (A, B):
            c.until(lambda c: c.v('owner') == 1 and c.v('generation', 2) == 1, 'the ball', 12)
        check(True, 'the serve crosses to the guest, and both know whose ball it is')
        b.key('p')
        for c in (A, B):
            c.until(lambda c: c.v('flags') & 1, 'the pause')
        # --- 3
        def deaf(c):
            """The wire cut, with the whole of WB_TIMEOUT to use it in."""
            net.enabled = True
            for x in (A, B):
                x.until(lambda x: x.v('phase') == 2, 'linked')
            Q.pace(c.m, .4)
            net.enabled = False
            Q.pace(c.m, .2)

        def to(c, data, src):
            net.say(data, L.ip(c.m.k), src)
        owner, other = (A, B) if A.v('owner') == 0 else (B, A)
        deaf(other)
        peer = L.ip(owner.m.k)
        fake = other.frame(STATE, scorel=7, flags=1)
        to(other, fake, STRANGER)
        to(other, other.frame(BYE), STRANGER)
        Q.pace(other.m, .5)
        check(other.v('scorel') != 7 and other.v('bound') == 1,
              "a stranger's STATE and BYE are refused")
        if other.v('bound'):
            to(other, fake, peer)
            other.until(lambda c: c.v('scorel') == 7, 'the same bytes from the peer are taken', 1)
            check(True, '...and from the peer the same bytes are taken')
        deaf(owner)
        n, me = owner.v('peerack'), L.ip(other.m.k)
        was = owner.v('flags')
        to(owner, owner.frame(INPUT, flags=1, command=(n - 1) & 255), me)
        Q.pace(owner.m, .4)
        check(owner.v('flags') == was and owner.v('peerack') == n, 'an old command does nothing')
        to(owner, owner.frame(INPUT, flags=1, command=(n + 1) & 255), me)
        owner.until(lambda c: c.v('flags') != was, 'a new one is obeyed', 1)
        check(owner.v('peerack') == (n + 1) & 255, '...and a new one is obeyed')
        # --- 4
        for c in (A, B):
            c.until(lambda c: c.v('phase') == 0, 'the silence is noticed', 5)
            c.until(lambda c: c.hud()[12:].startswith('Room match: calling'), 'and said', 2)
        net.enabled = True
        for c in (A, B):
            c.until(lambda c: c.v('phase') == 2, 'linked again', 10)
        check((A.v('side'), B.v('side')) == (0, 1),
              'silence is noticed, and the match comes back with the same sides')
        # --- 5
        a.key('esc')
        B.until(lambda c: c.v('phase') == 0, 'the BYE', 1.6)
        check(True, 'Esc on one: the other is told at once')
        import wireball as W
        a.until(lambda: a.read(W.S('fsx_task'), 1) == b'\xff', 'his desktop is back', 5)
        W.settle(a)
        check(A.v('mt_blk') == 2, 'his port stays up at the splash')
        a.key('r')
        for c in (A, B):
            c.until(lambda c: c.v('phase') == 2, 'R goes back into the match', 15)
        check((A.v('side'), B.v('side')) == (0, 1), 'R goes back into the match')
        # --- 6
        deep = [w.used() for w in water]
        print('  task 0: at most %d and %d of 512 bytes used, on QEMU' % tuple(deep), flush=True)
        check(max(deep) <= 384, 'a quarter of task 0 to spare')
        for m in ms:
            m.key('esc')
            m.until(lambda: m.read(W.S('fsx_task'), 1) == b'\xff', 'the desktop is back', 5)
            W.settle(m)
        a.ui.raise_window(a.front('WireGames'))
        a.act('Back to the Room')
        a.says('The game is still using the network.')
        for m, x in zip(ms, got):
            m.ui.close(x[2])
            G.again(m)
            if m is a:                  # (he has asked already: it is kept up)
                m.until(lambda: m.state() == wg.ROOM and
                        m.byte('wg_net') == G.equ('NW_UP'), 'the port is free', 30)
            else:
                m.back()
        a.until(lambda: a.seat().state == wg.OPEN and len(a.members()) == 2, 'the room', 20)
        check(True, 'the windows closed, the lobbies have the port again')
    except BaseException:
        for m in ms:
            print('  machine %d: %r, windows %r' % (m.k, m.status(), m.ui.titles()), flush=True)
        raise
    finally:
        for m in ms:
            m.cleanup()
        net.close()


RED = [
    ('the address filter is off', "a stranger's STATE and BYE",
     [('os88match.inc', '    jne .ours\n    mov ax, [bx]\n', '    jmp .ours\n    mov ax, [bx]\n')]),
    ('the seat bit is flipped', "the room's maker is LEFT",
     [('os88match.inc', '    mov dh, [mt_blk+MT_SEAT]\n    ror dh, 1\n',
       '    mov dh, [mt_blk+MT_SEAT]\n    xor dh, 1\n    ror dh, 1\n')]),
]


# --- the frame rate, on MartyPC -------------------------------------------------
STUBS = [
    # practice as a room match: linked to nobody, polling and sending
    ('wireball.asm', '    mov [wb_room], ah\n',
     '    mov [wb_room], al\n    mov [mt_blk+MT_SEAT], ah\n'
     '    mov word [mt_blk+MT_PEER], 1\n    or al, al\n    jz .cableonly\n'
     '    mov byte [mt_blk+MT_ON], 2\n.cableonly:\n'),
    ('wireball.asm', '.loop:\n    cmp byte [wb_practice], 0\n    jne .keys\n', '.loop:\n'),
    ('wireball.asm', '.present:\n    call wb_draw\n    cmp byte [wb_practice], 0\n    jne .loop\n',
     '.present:\n    call wb_draw\n'),
    ('wireball.asm', '%include "os88match.inc"\n', '''%include "os88match.inc"
wbt_verb:                       ; the driver's verb: its stack and its time
    push bp
    mov bp, sp
    sub sp, WBT_STACK - 6
    push bp                     ; (the deepest word, touched)
    mov cx, WBT_LOOPS
    loop $
    mov sp, bp
    pop bp
    clc
    ret
wbt_poll:
    inc word [wbt_polls]
    call wbt_verb
    inc byte [wbt_n]
    cmp byte [wbt_n], 3
    jb .out
    mov byte [wbt_n], 0
    mov word [ud_blk+UD_BUF], 0x4257
    mov byte [ud_blk+UD_BUF+2], WB_PROTOCOL
    mov cl, WB_FRAME
    mov si, ud_blk+UD_BUF
    jmp mt_take
.out:
    ret
wbt_send:
    inc word [wbt_sends]
    jmp wbt_verb
wbt_n: db 0
wbt_polls: dw 0
wbt_sends: dw 0
'''.replace('WBT_STACK', str(VERB_STACK)).replace('WBT_LOOPS', str(VERB_LOOPS))),
    ('os88match.inc', '    jne mt_tick.out\n    jmp ud_poll\n',
     '    jne mt_tick.out\n    jmp wbt_poll\n'),
    ('os88match.inc', '    mov di, mt_blk+MT_PEER\n    jmp ud_send\n',
     '    mov di, mt_blk+MT_PEER\n    jmp wbt_send\n'),
]


def rate(adapters):
    """tests/wireball.py --video over the copy with the stand-ins."""
    import dispapps
    import os88marty as M
    import wireball as W
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        pkg, sy = ball(d, STUBS)
        img = str(d / 'rate360.img')
        subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '360', '-o', img, pkg],
                       check=True, capture_output=True, cwd=G.ROOT)
        W.DISK_OVERRIDE = img
        dispapps._map = lambda app, defines=(), real=dispapps._map: \
            sy if app == 'wireball' else real(app, defines)
        # the last reading of each adapter's guest, before it goes
        write = M.write_png_rgb
        seen = {}

        def note(path, w, h, rgb):
            m = seen.get('m')
            if m is not None:
                seg = dispapps.pkg_seg(m, 0)[1]
                n = [int.from_bytes(m.readseg(seg, sy[k], 2), 'little')
                     for k in ('wbt_polls', 'wbt_sends', 'wb_ticksim')]
                seen['n'] = n
            return write(path, w, h, rgb)
        M.write_png_rgb = note
        import os88ui
        boot = os88ui.boot

        def booted(*a, **k):
            ui = boot(*a, **k)
            enter = ui.__enter__

            class With:
                def __enter__(self):
                    u = enter()
                    seen['m'] = u.m
                    self.w = MartyWater(u.m)
                    return u

                def __exit__(self, *e):
                    print('  polls, sends and ticks: %r. Task 0: %d of 512 bytes used' % (
                        seen.get('n'), self.w.used()), flush=True)
                    seen.clear()
                    return ui.__exit__(*e)
            return With()
        os88ui.boot = booted
        W.mono(adapters)


class MartyWater:
    """tests/stk0water.py's fill, on a guest at its desktop."""

    def __init__(self, m):
        import os88marty as M
        import os88sym
        eq = os88sym.equates(())
        low = eq['LOW_SEG'] * 16
        self.m, self.bot, self.top = m, low + eq['STK0_BOT'], low + eq['STK0_TOP'] + 2
        for _ in range(80):
            tasks = m.read(m.sym('sch_tasks'), 4)
            sp = int.from_bytes(tasks[2:4], 'little')
            if m.read(m.sym('sch_cur'), 1)[0] and tasks[0] == 2 and \
                    eq['STK0_TOP'] - 64 < sp <= eq['STK0_TOP']:
                break
            M.ui_done(m)
        else:
            raise AssertionError('task 0 never slept with a shallow frame')
        m.write(self.bot + 2, b'\xCC' * (self.top - 64 - self.bot - 2))

    def used(self):
        b = bytes(self.m.read(self.bot + 2, self.top - self.bot - 2))
        return len(b) - next((i for i, c in enumerate(b) if c != 0xCC), len(b))


def main():
    os.chdir(G.ROOT)
    if '--rate' in sys.argv:
        i = sys.argv.index('--rate')
        return rate(tuple(sys.argv[i + 1:]) or ('vga', 'cga', 'herc', 'herc-dual'))
    if '--red' not in sys.argv:
        import dispapps
        shot = sys.argv[sys.argv.index('--shot') + 1] if '--shot' in sys.argv else None
        with tempfile.TemporaryDirectory() as d:
            match(Path(d), 'build/wireball.o88', dispapps._map('wireball'),
                  shot and Path(shot).resolve())
        if fails:
            sys.exit('wgprobe_ball: FAIL - %d: %s' % (len(fails), '; '.join(fails)))
        return print('wgprobe_ball: ok - from a room to a match, and back')
    bad = 0
    for what, where, edits in RED:
        with tempfile.TemporaryDirectory() as d:
            del fails[:]
            try:
                match(Path(d), *ball(Path(d), edits))
            except AssertionError as e:
                fails.append(str(e))
            hit = any(where in f for f in fails)
            print('%s %s: %s' % ('ok  ' if hit else 'FAIL', what, fails or 'not caught'))
            bad += not hit
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
