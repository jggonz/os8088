#!/usr/bin/env python3
"""WireGames under QEMU (SPEC.md 155): the network, the lobby on a guest, and
what its window shows. tests/wgnonet.py and the plan's later rows stand on it.

    python3 tests/wgroom.py                 # the row: a room for each game
    python3 tests/wgroom.py --game 2        # ...for one (--shots DIR: pictures)
    python3 tests/wgroom.py --look DIR      # pictures of the faces, no checks
    python3 tests/wgroom.py --host          # the network's frames, no guest

**QEMU, BY THE CLOSED LIST** (docs/TESTING.md): the subject is a network and
MartyPC has no card.

Cable   walink's NetCable, a hub with a DHCP server, on a port given to it. It
        is also 10.7.0.1: it answers ARP for that address and keeps what is
        sent to it, so a test may be a server there itself (`server`, then
        `say` and `heard`).
Lobby   a guest with the shipped system disk, an NE2000 on the cable (or none)
        and build/wiregame.img in B:, WIREGAME.O88 opened by a double-click.

Two guests, for each of the five games: they find each other by broadcast, one
makes a room, the other joins it and presses Ready, and Start opens the game on
both, each with its ticket (read out of the game's own memory). The game
closed, *Back to the Room*, and the maker leaves. `together` is that much of it
for a game's own row, whose tests/wgprobe_<game>.py goes on from there.

`--look` is the plan's look at the window: it puts a server's datagrams into
the lobby's own ring (`ring`), as if this machine kept the rooms, and
photographs each face. `--video cga` (or herc, ega) builds that adapter's kernel in a tree of
its own (tools/os88build.py) and looks there: the code path, on QEMU's VGA.
"""
import json
import os
import re
import socket
import struct
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# tools/ FIRST: wgproto is the protocol there and its test here
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
import wgproto as wg                                            # noqa: E402

# --mega, for this row and for each that imports it: every machine is kern_mega
# (make mega first), as tests/walink.py --mega has it. Said before os88sym is
# first imported. QEMU accepts code there that faults on a 286 (docs/BOCHS.md).
MEGA = '--mega' in sys.argv
if MEGA:
    os.environ['OS88_BUILD'] = str(ROOT / 'build/megak')
    import wireball
    import os88sym                                              # noqa: E402
    os88sym.default_defines('KERN_BIG', 'KERN_MEGA')
    wireball.SYS_OVERRIDE = wireball.artifact('mega.img')

PORT = 30155
SRV_IP = bytes([10, 7, 0, 1])
DISK = str(ROOT / 'build/wiregame.img')


def _equ(text, name):
    m = re.search(r'^%s\s+equ\s+(0x[0-9A-Fa-f]+|\d+)' % name, text, re.M)
    if not m:
        sys.exit('wgroom: no %s in the sources' % name)
    return int(m.group(1), 0)


_ASM = ''.join((ROOT / 'apps/wiregames' / f).read_text()
               for f in ('wgproto.inc', 'wgui.inc', 'wiregames.asm'))


def equ(name):
    """A number of the package's own, out of its source."""
    return _equ(_ASM, name)


def cable(n=2, port=PORT, dhcp=True):
    """The Cable, made here because walink reads sys.argv when imported."""
    argv, sys.argv = sys.argv, sys.argv[:1]
    try:
        import walink
    finally:
        sys.argv = argv

    class Cable(walink.NetCable):
        def __init__(self):
            super().__init__(n)
            self.udp, self.leases = port, dhcp
            self.server = []            # (ip, port, data) sent to 10.7.0.1
            self.macs = {}              # an IP address: its station address

        def route(self, k, fr):
            kind = fr[12:14]
            if kind == b'\x08\x06' and len(fr) >= 42:
                self.macs[bytes(fr[28:32])] = bytes(fr[22:28])
                if fr[20:22] == b'\0\x01' and fr[38:42] == SRV_IP:
                    self.send(k, fr[22:28] + self.SRV_MAC + b'\x08\x06' +
                              struct.pack('!HHBBH', 1, 0x0800, 6, 4, 2) +
                              self.SRV_MAC + SRV_IP + fr[22:28] + fr[28:32] +
                              bytes(18))
                    return
            elif kind == b'\x08\x00' and len(fr) > 42 and fr[23] == 17:
                u = 14 + (fr[14] & 15) * 4
                sport, dport, size = struct.unpack('!HHH', fr[u:u + 6])
                if dport == 67:
                    if self.leases:
                        self.dhcp(k, fr)
                    return
                src, dst = bytes(fr[26:30]), fr[30:34]
                self.macs[src] = bytes(fr[6:12])
                if dport == self.udp and dst in (SRV_IP, b'\xff' * 4):
                    self.server.append((src, sport, bytes(fr[u + 8:u + size])))
                    if dst == SRV_IP:
                        return
            for j in range(len(self.socks)):
                if j != k and self.socks[j]:
                    self.send(j, fr)

        def attach(self, k):
            """Machine k's end, taken as soon as its QEMU connects."""
            def go():
                try:
                    self.accept(k)
                except OSError:
                    return
                self.run(k)
            threading.Thread(target=go, daemon=True).start()

        def heard(self):
            """What has come for 10.7.0.1, and for everyone; forgotten."""
            got, self.server = self.server, []
            return got

        def frame(self, data, to=None, src=SRV_IP):
            """A datagram from `src` to `to`, or to everyone."""
            dst = to or b'\xff' * 4
            udp = struct.pack('!HHHH', self.udp, self.udp, 8 + len(data), 0) + data
            ip = bytearray(struct.pack('!BBHHHBBH4s4s', 0x45, 0, 20 + len(udp),
                                       0, 0, 64, 17, 0, src, dst))
            ip[10:12] = struct.pack('!H', self.csum(bytes(ip)))
            fr = (self.macs.get(dst, b'\xff' * 6) + self.SRV_MAC + b'\x08\0' +
                  bytes(ip) + udp)
            return fr + bytes(max(0, 60 - len(fr)))

        def say(self, data, to=None, src=SRV_IP):
            fr = self.frame(data, to, src)
            for j in range(len(self.socks)):
                self.send(j, fr)

    return Cable()


def machine():
    """wireball.Machine as a class of the lobby's own."""
    import os88qemu as Q
    import wireball as W
    if MEGA:
        from pciether import MQemu

    class Lobby(W.Machine):
        """`net` is a Cable or None for a machine with no card."""
        if MEGA:                        # (a segment is a selector)
            _gdt = _ldt = None
            _tables, sel_base = MQemu._tables, MQemu.sel_base
            lin, readseg = MQemu.lin, MQemu.readseg

        def __init__(self, d, k=0, net=None, disk=DISK, mem=()):
            extra = list(mem)
            if net:
                net.attach(k)
                extra += ['-netdev', 'socket,id=n0,connect=127.0.0.1:%d' % net.port,
                          '-device', 'ne2k_isa,netdev=n0,iobase=0x300,irq=5,'
                          'mac=52:54:00:12:34:%02x' % (0x60 + k)]
            super().__init__(Path(d), k, app='wiregames', disk=disk, prefix='',
                             filename='WIREGAME.O88', extra=extra)
            self.slotn = equ('UIC') + 1

        # --- what it shows -------------------------------------------------
        def mem(self, name, n, off=0):
            return bytes(self.readseg(self.seg, self.sy[name] + off, n))

        def byte(self, name):
            return self.mem(name, 1)[0]

        def word(self, name):
            return int.from_bytes(self.mem(name, 2), 'little')

        def line(self, slot):
            """(attribute, text) of a line as the glass has it."""
            b = self.mem('ui_cache', self.slotn, slot * self.slotn)
            return b[0], b[1:].decode('latin-1').rstrip(' \0')

        def status(self):
            a = equ('US_ST')
            return ' '.join(x for x in (self.line(a)[1], self.line(a + 1)[1])
                            if x)

        def buttons(self):
            """{label: (can act, x, y)} of the face, as last drawn."""
            n = self.mem('ui_btrec', 8)[6]
            was, rects = self.mem('ui_bwas', 4 * n), self.mem('ui_brect', 8 * n)
            out = {}
            for i in range(n):
                p, flags = struct.unpack_from('<HH', was, 4 * i)
                x1, y1, x2, y2 = struct.unpack_from('<4H', rects, 8 * i)
                label = bytes(self.readseg(self.seg, p, 20)).split(b'\0')[0]
                out[label.decode('latin-1')] = (not flags & 1, (x1 + x2) // 2,
                                                (y1 + y2) // 2)
            return out

        # --- the hand --------------------------------------------------------
        def press(self, label):
            live, x, y = self.buttons()[label]
            if not live:
                raise AssertionError('%s is greyed: %s' % (label, self.status()))
            self.mo.click(x, y)

        def until(self, cond, what, secs=10):
            if not Q.acted(self, cond, secs=secs, what=what):
                raise AssertionError('%s: never. status %r, net %d, want %d' % (
                    what, self.status(), self.byte('wg_net'), self.byte('wg_want')))

        def says(self, text, secs=10):
            self.until(lambda: self.status() == text, repr(text), secs)

        # --- the disks -------------------------------------------------------
        def qmp(self, command, **args):
            with socket.socket(socket.AF_UNIX) as s:
                s.settimeout(10)
                s.connect(self.path)
                f = s.makefile('rw')
                json.loads(f.readline())
                for c in ({'execute': 'qmp_capabilities'},
                          {'execute': command, 'arguments': args}):
                    f.write(json.dumps(c) + '\n')
                    f.flush()
                    while True:
                        r = json.loads(f.readline())
                        if 'event' not in r:
                            break
                if 'return' not in r:
                    raise AssertionError('QMP %s: %r' % (command, r))
                return r['return']

        def reads(self):
            """Transfers off both floppies so far."""
            return sum(b['stats']['rd_operations'] + b['stats']['wr_operations']
                       for b in self.qmp('query-blockstats')
                       if b.get('device', '').startswith('floppy'))

    return Lobby


# --- a server's datagrams, without one ------------------------------------------
SID, KEY, RID = 0xBEEF, b'\x11\x22\x33\x44', 0x5A41


def poke(m, name, data, off=0):
    if hasattr(m, 'poke'):              # (tests/wgface.py's, on MartyPC)
        return m.poke(name, data, off)
    m.sy['wg_poke'] = m.sy[name] + off
    m.put([('wg_poke', int.from_bytes(data, 'little'), len(data))])


def ring(m, data):
    """A datagram to the client half from this machine's own server (155.1),
    taken at the next tick. The ring has to be empty: `m.byte('wg_rn')`."""
    poke(m, 'wg_ring', struct.pack('<H', len(data)) + data, 66 * m.byte('wg_rhead'))
    poke(m, 'wg_rn', b'\x01')


def rooms():
    """A HERE and eight LIST pages: fifteen rooms, one full, one playing, one of
    a game and one of a revision this lobby does not know."""
    rows = [(2, 1, 1, 2, 0, 'FLEET NIGHT', 'PEDRO'), (3, 1, 2, 4, 0, 'ARENA', 'ANA'),
            (1, 1, 2, 2, 0, 'FIRST TO 11', 'DENISE'), (4, 1, 1, 2, 2, 'LONG GAME', 'RICK'),
            (5, 1, 1, 2, 0, 'DOUBLE NINE', 'PAPO'), (9, 1, 1, 2, 0, 'FUTURE', 'EVE'),
            (2, 2, 1, 2, 0, 'OLD RULES', 'SAM')]
    rows += [(1 + i % 5, 1, 1, 2, 0, 'ROOM %d' % i, 'P%d' % i) for i in range(8)]
    recs = [wg.list_record(0x5A30 + i, *x) for i, x in enumerate(rows)]
    return [wg.d_here(SID, 0x7FFF, 'DEN PC', 15, 16, 3, 8)] + [
        wg.d_list(SID, 0x7FFF, recs[i:i + 2]) for i in range(0, 15, 2)]


def seat(you):
    """The room of 155.10's second picture, from seat `you`."""
    return wg.d_seat(SID, RID, 0, 3, 4, you, 'ARENA',
                     [('ANA', 1), ('PEDRO', 1), ('DENISE', 2), ('', 0)], 1, 0, KEY)


def sit(m):
    """ASKING, as if Create had been pressed: the next SEAT is ours."""
    poke(m, 'cl_ask', b'\xB7\x47\x01\x02')
    poke(m, 'cl_ask', KEY, 8)
    poke(m, 'cl_server', bytes(6) + struct.pack('<H', SID))
    poke(m, 'cl_rmain', b'\0', 2)       # (and nothing is asked)
    poke(m, 'cl_state', b'\x01')


def look(m, out, tag):
    """Each face, with something on it, as a picture."""
    import os88qemu as Q
    import shot as S

    def shot(name):
        Q.pace(m, .6)
        ppm = str(Path(m.directory) / 'look.ppm')
        m.hmp('screendump "%s"' % ppm)
        S.png(str(out / ('wiregames-%s-%s.png' % (tag, name))), *S.read_ppm(ppm))
        print('  %-14s %r | %s' % (name, m.line(0)[1], m.status()), flush=True)
        for i in range(1, 12):
            a, t = m.line(i)
            if t and a != 255:
                print('      %d %s' % (a, t))
        print('      %s' % {k: v[0] for k, v in m.buttons().items()}, flush=True)

    def tell(*data):
        for d in data:
            m.until(lambda: m.byte('wg_rn') == 0, 'an empty ring')
            ring(m, d)

    def dirty():
        """...once nothing is being drawn, which would clear the bits after."""
        Q.acted(m, lambda: m.byte('wg_dirty') == 0, secs=3, what='a redraw')
        poke(m, 'wg_dirty', b'\x07')

    shot('empty')
    tell(*rooms())
    shot('browse')
    Q.sendkey(m.path, 'down')
    Q.sendkey(m.path, 'down')
    shot('full-room')
    m.press('Create...')
    Q.sendkey(m.path, 'down')
    Q.sendkey(m.path, 'down')
    shot('create')
    poke(m, 'wg_gst', bytes([equ('WLE_NOGAME') + 1]), 2)
    dirty()
    shot('not-here')
    m.press('Cancel')
    sit(m)
    tell(seat(1))
    shot('room-guest')
    tell(seat(0))
    shot('room-maker')


# --- two machines, from a room into the game ------------------------------------
GAMES = ('wireball', 'wireflet', 'wirerena', 'byteoply', 'domino')


def pair_disk(d, k, nick, pkg):
    """Machine k's disk: the lobby, the five games and a name."""
    import subprocess
    (d / 'WIREGAME.CFG').write_text('nick %s\r\nroom FLEET NIGHT\r\n' % nick, newline='')
    img = str(d / ('pair%d.img' % k))
    subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '1440', '-o', img, pkg] +
                   ['build/%s.o88' % g for g in GAMES] +
                   ['SYSTEM/APPDATA:' + str(d / 'WIREGAME.CFG')],
                   check=True, capture_output=True, cwd=ROOT)
    return img


def again(m):
    """The lobby's region may move while another program comes or goes."""
    import dispapps
    m.seg = dispapps.pkg_seg(m, 0)[1]


def has_ticket(m, text):
    """Is this ticket in the open game's own memory, decoded? mt_arg puts it in
    mt_blk (§155.8) only when it is whole: MT_SEAT, MT_N, MT_WAIT, MT_TAG, MT_PEER.
    Read there and not in the kernel's [lnk_argo], which the game's
    OSAPI_ARG_TEXT clears within a moment of the launch."""
    import dispapps
    t = wg.parse_ticket(text or '')
    if not t:
        return False
    blk = re.compile(re.escape(bytes(t[:2])) + b'.' +
                     re.escape(struct.pack('<H', t[2]) + t[3]), re.S)
    segs = [x[1] for x in (dispapps.pkg_seg(m, i) for i in range(1, 4)) if x]
    return any(blk.search(bytes(m.readseg(s, 0, 65024))) for s in segs)


def together(a, b, game, shot=lambda m, name: None):
    """Two lobbies in Browse, to `game` open on both, each holding its ticket.
    Returns each one's (ticket as the lobby wrote it, the game's window)."""
    import os88qemu as Q
    a.act('Create...')
    for _ in GAMES:
        if a.word('ui_game') == game - 1:
            break
        was = a.word('ui_game')
        Q.sendkey(a.path, 'down' if was < game - 1 else 'up')
        a.until(lambda: a.word('ui_game') != was, 'another game picked')
    shot(a, 'create')
    a.act('Create')
    a.until(lambda: a.state() == wg.ROOM, 'a room made', 60)
    b.until(lambda: len(b.rooms()) == 1, 'the other machine sees it', 20)
    shot(b, 'browse')
    b.join()
    a.until(lambda: len(a.members()) == 2, 'two in the room')
    b.act('Ready')
    a.live('Start')
    shot(a, 'room-maker')
    shot(b, 'room-guest')
    had = {m: len(m.ui.windows()) for m in (a, b)}
    wrote = {}
    a.act('Start')

    def opened():
        for m in (a, b):
            if m not in wrote and m.state() == wg.AWAY:
                wrote[m] = m.mem('cl_ticket', 20).decode('latin-1')
        return all(len(m.ui.windows()) > had[m] for m in (a, b))
    a.until(opened, '%s opens on both' % GAMES[game - 1], 120)
    for m in (a, b):
        again(m)
        m.until(lambda: has_ticket(m, wrote.get(m)),
                '%s has taken the ticket %r' % (GAMES[game - 1], wrote.get(m)), 10)
    return [(wrote.get(m), m.ui.windows()[-1]) for m in (a, b)]


def rooms_for(games, pkg, out=None):
    import time
    import os88qemu as Q
    import shot as S
    import wglan as L
    fails, net, ms = [], L.wire(2), []

    def check(ok, what):
        print('  %s %s' % ('ok  ' if ok else 'FAIL', what), flush=True)
        if not ok:
            fails.append(what)

    def picture(m, name):
        if out:
            Q.pace(m, .6)
            ppm = str(Path(m.directory) / 'look.ppm')
            m.hmp('screendump "%s"' % ppm)
            S.png(str(out / ('pair-%d-%s-%s.png' % (game, 'maker' if m is ms[0] else 'guest',
                                                    name))), *S.read_ppm(ppm))
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        try:
            P = L.player()
            for k, nick in enumerate(('PEDRO', 'ANA')):
                ms.append(P(d, k, net, pair_disk(d, k, nick, pkg)))
                ms[k].up()
            a, b = ms
            for game in games:
                name, t0 = GAMES[game - 1], time.time()
                try:
                    got = together(a, b, game, picture)
                    t = [wg.parse_ticket(x[0] or '') for x in got]
                    check(all(t) and [x[:2] for x in t] == [(0, 2), (1, 2)] and
                          t[0][2] == t[1][2] and [x[3][:4] for x in t] == [L.ip(1), L.ip(0)],
                          '%s: a ticket each, to the other: %r' % (name, t))
                    check(True, '...and its link carried it: each game has taken its own')
                    check(True, '...%r is open on both, %.0f s'
                          % ([x[1].title for x in got], time.time() - t0))
                    Q.pace(a, 2)
                    for m in ms:
                        picture(m, 'game')
                    for m, x in zip(ms, got):
                        m.ui.close(x[1])
                        again(m)
                        m.back()
                    a.until(lambda: a.seat().state == wg.OPEN and len(a.members()) == 2,
                            'the room is open again', 20)
                    picture(a, 'back')
                    check(True, '...and both are back in the room')
                except Exception:
                    for m in ms:
                        picture(m, 'failed')
                        print('  machine %d: state %d, %r, windows %r, toast %r' % (
                            m.k, m.state(), m.status(), m.ui.titles(), m.ui.toast()), flush=True)
                    raise
                a.act('Leave')
                b.until(lambda: b.state() == wg.BROWSE and not b.rooms(), 'the room closed')
        finally:
            for m in ms:
                m.cleanup()
            net.close()
    if fails:
        sys.exit('wgroom: FAIL - ' + '; '.join(fails))
    print('wgroom: ok - %d of the five games, from a room to their windows' % len(games))


def host():
    """The network's own frames, checked with no guest."""
    c = cable()
    sent = []
    c.socks = [True, True]
    c.send = lambda k, fr: sent.append((k, fr))
    me, mac = bytes([10, 7, 0, 20]), bytes.fromhex('525400123460')
    c.route(0, b'\xff' * 6 + mac + b'\x08\x06' + struct.pack(
        '!HHBBH', 1, 0x800, 6, 4, 1) + mac + me + bytes(6) + SRV_IP + bytes(18))
    assert sent[0][0] == 0 and sent[0][1][:6] == mac and \
        sent[0][1][28:32] == SRV_IP and len(sent) == 1, 'ARP for 10.7.0.1'
    del sent[:]
    fr = c.frame(b'\xB7\x47hello', me)
    assert fr[:6] == mac and c.csum(fr[14:34]) == 0, 'a datagram to a guest'
    u = bytearray(c.frame(b'\xB7\x47hello', SRV_IP, src=me))
    u[6:12] = mac
    c.route(0, bytes(u))
    assert c.heard() == [(me, PORT, b'\xB7\x47hello')] and not sent, \
        'a datagram to 10.7.0.1 stays there'
    u = bytearray(c.frame(b'\xB7\x47all', None, src=me))
    c.route(0, bytes(u))
    assert c.heard()[0][2] == b'\xB7\x47all' and [k for k, _ in sent] == [1], \
        'a broadcast goes to the server and the others'
    c.srv.close()
    for name in ('UIC', 'US_ST', 'WLE_NOGAME', 'NW_BAD'):
        equ(name)
    assert len(rooms()) == 9 and len(seat(0)) == 64
    print('wgroom: ok - the network, on the host')


def main():
    os.chdir(ROOT)
    if '--host' in sys.argv:
        return host()

    def arg(name):
        return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None
    if '--look' not in sys.argv:
        shots = arg('--shots')
        return rooms_for([int(arg('--game'))] if arg('--game') else [1, 2, 3, 4, 5],
                         'build/wiregame.o88', shots and Path(shots).resolve())
    out = Path(sys.argv[sys.argv.index('--look') + 1]).resolve()
    tag, image = 'vga', None
    if '--video' in sys.argv:
        import os88build
        tag = sys.argv[sys.argv.index('--video') + 1]
        knobs = ['VIDEO=' + tag] + (['HERCSEG=0x7000'] if tag == 'herc' else [])
        image = os88build.tree(
            *knobs, targets=('os8088.img',)).apply().img('os8088.img')
    import wireball as W                # (after: it reads which kernel it is)
    W.SYS_OVERRIDE = image
    with tempfile.TemporaryDirectory() as d:
        net = cable(1)
        m = machine()(d, 0, net)
        try:
            m.until(lambda: m.byte('wg_net') >= equ('NW_WAIT'), 'the network', 60)
            m.until(lambda: m.byte('wg_net') == equ('NW_UP'), 'an address', 30)
            look(m, out, tag)
        finally:
            m.cleanup()
            net.close()


if __name__ == '__main__':
    main()
