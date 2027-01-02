#!/usr/bin/env python3
"""WireArena from a WireGames room (SPEC.md 155.8): QEMU guests on wglan's
wire, the lobby, the shipped package, nothing typed.

    python3 tests/wgprobe_arena.py              # the legs, one after another
    python3 tests/wgprobe_arena.py --leg pair   # one of: pair four beside
    python3 tests/wgprobe_arena.py --red        # the failing cases (below)
    python3 tests/wgprobe_arena.py --red filter # ...one of them
    --shot FILE     with --leg pair the linked game, with four the maker's window
                    while he waits, as a picture
    --pkg FILE      another WIRERENA.O88 of the same image

pair    `together` takes two machines from a room to the game. A stranger says
        HELLO to both the whole time, with the match's own tag and the lowest
        identity there is: in a room of two the ADDRESS keeps him out. The
        match starts with nothing pressed, the maker in slot 0 and nothing
        broadcast. W held on one walks its player, and the other machine sees
        the walk, both ways. The stranger's SNAPs move nobody. The wire cut:
        LINK LOST on both, and the match goes on when it is mended. Both
        leave, both press Ready, and it starts again. Then one picks Link >
        Automatic and the other closes the game: both lobbies have the port
        again and the room is open.
four    Four machines in one room and a FIFTH running WireArena as another
        room's guest, its HELLOs aimed at this maker: bound by nobody. The
        fourth is off the wire at first: the three that are ready wait for it,
        and the four play in the seats the room gave them, each seeing the
        other three. Again with the fourth gone: its maker presses Ready, and
        three play.
beside  One machine, its lobby open, and WireArena opened by itself: Play >
        Local Network says who has the network and sends no raw frame, and the
        lobby still has its port. The lobby closed, the game gets the port by
        itself. Then, with no DHCP server, it goes to raw frames with the UDP
        port given back first.

Read from the guests' memory and off the wire. `--red` builds broken copies of
the package and runs the leg each must fail in.
"""
import binascii
import os
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import wgroom as G
import wgproto as wg                                            # noqa: E402

ARGV, sys.argv = sys.argv, sys.argv[:1]         # (walink reads it)
import walink as A                                              # noqa: E402
import wglan as L                                               # noqa: E402
import os88qemu as Q                                            # noqa: E402
import walift                                                   # noqa: E402
sys.argv = ARGV

GAME = 3
NAMES = ('JORGE', 'ANA', 'RICK', 'DENISE', 'EVE')
MEM = '1M'                      # the least a QEMU PC of ours boots with
STRANGER = bytes([10, 7, 0, 99])
WL_PORT = 30088
fails = A.fails
check = A.check


# --- the package, as it is or broken --------------------------------------------
class Package:
    def __init__(self, d=None, edits=(), o88='build/wirerena.o88'):
        if not edits:
            self.o88, self.sy = o88, walift.amap()
            return
        for name, old, new in edits:
            at = d / name
            src = (at if at.exists() else next(
                p for p in (G.ROOT / 'apps/wirearena' / name, G.ROOT / 'apps' / name)
                if p.exists())).read_text()
            if src.count(old) != 1:
                sys.exit('wgprobe_arena: %s has moved, and the broken copy with it: %r'
                         % (name, old))
            at.write_text(src.replace(old, new))
        b, out = G.ROOT / 'build', d / 'wirearena.bin'
        subprocess.run(['nasm', '-f', 'bin', '-w+error', '-I', str(d) + '/', '-I', 'apps/',
                        '-I', 'apps/wirearena/', '-I', 'drivers/net/', '-I', 'build/',
                        '--before', '[map all %s]' % (d / 'map'), '-o', str(out),
                        'apps/wirearena/wirearena.asm'], check=True, cwd=G.ROOT)
        self.sy = {}
        for line in (d / 'map').read_text().splitlines():
            f = line.split()
            if len(f) == 3 and all(re.fullmatch('[0-9A-F]+', x) for x in f[:2]):
                self.sy[f[2]] = int(f[0], 16)
        subprocess.run([sys.executable, 'tools/wadelta.py', '--tab', 'build/watab.inc',
                        '--sin', str(out), str(d / 'wirearena.dlt')], check=True,
                       capture_output=True, cwd=G.ROOT)
        arenas = re.search(r'^WAARENAS := ((?:.*\\\n)*.*)', (G.ROOT / 'Makefile').read_text(),
                           re.M).group(1).replace('\\\n', ' ').replace('$(BUILD)', str(b))
        parts = [str(b / 'wrpart.dlt'), str(b / 'wapose.dlt')] + arenas.split()
        self.o88 = str(d / 'WIRERENA.O88')
        subprocess.run([sys.executable, 'tools/os88pkg.py', str(d / 'wirearena.dlt'), '-o',
                        self.o88] + [x for p in parts for x in ('--part', p)] +
                       ['--part-compress', 'lzb'], check=True, capture_output=True, cwd=G.ROOT)


def disk(d, k, pkg):
    """Machine k's: the lobby, WireArena and a name."""
    (d / 'WIREGAME.CFG').write_text('nick %s\r\nroom ARENA\r\n' % NAMES[k], newline='')
    img = str(d / ('arena%d.img' % k))
    game = d / 'WIRERENA.O88'
    if Path(pkg.o88).resolve() != game.resolve():
        game.write_bytes((G.ROOT / pkg.o88).read_bytes())
    subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '1440', '-o', img,
                    'build/wiregame.o88', str(game),
                    'SYSTEM/APPDATA:' + str(d / 'WIREGAME.CFG')],
                   check=True, capture_output=True, cwd=G.ROOT)
    return img


# --- the machines ---------------------------------------------------------------
def player():
    """wglan's Player in MEM of memory."""
    whole = G.machine

    def small():
        Lobby = whole()

        class Small(Lobby):
            def __init__(self, d, k, net, img):
                super().__init__(d, k, net, img, mem=['-m', MEM])
        return Small
    G.machine = small
    try:
        return L.player()
    finally:
        G.machine = whole


class Game(A.Arena):
    """walink's view of WireArena (`v`, `fig`, `at`, `key`, `fire`) on a guest
    that is already up, its package's segment found by its window."""
    def __init__(self, m, pkg):                 # (no machine of its own)
        self.__dict__.update(m.__dict__)
        self.m, self.varprefix, self.app = m, 'wa_', 'wirearena'
        self.sy = dict(pkg.sy)
        self.peer_names(0)
        self.find()

    def find(self):
        import dispapps
        w = next(w for w in self.m.ui.windows() if w.title.strip() == 'Wire Arena')
        slots = [dispapps.pkg_seg(self, i) for i in range(8)]
        self.seg = next(s[1] for s in slots if s and s[0] == w.i)
        return w

    def blk(self, name, off, n=1):
        return int.from_bytes(self.readseg(self.seg, self.sy[name] + off, n), 'little')

    def peers(self):
        """{identity: address} of the records bound"""
        out = {}
        for k in range(self.v('wa_lkpn')):
            r = self.readseg(self.seg, self.sy['wa_pt'] + A.WP_SZ * k, A.WP_SZ)
            i = struct.unpack_from('<I', r, 0)[0]
            if i:
                out[i] = bytes(r[4:10])
        return out

    def slot(self, s):
        """the figure this machine draws slot s as"""
        me = self.v('wa_lkme')
        return self.fig(s if s < me else s - 1)

    def leave(self):
        self.key('esc')
        self.key('y')
        self.wait_for(lambda: self.v('wa_lkon') == 0, 'machine %d leaves the match'
                      % self.m.k, secs=6)

    def line(self):
        return self.readseg(self.seg, self.sy['wa_lkcache'], 49).decode('latin-1').rstrip(' \0')

    def say(self):
        print('   machine %d: %r, on %d, st %d, gate %d, net %d, want %d, tag %02x, id %08x, '
              'peers %s, lost %d, room %s' % (
                  self.m.k, self.line(), self.v('wa_lkon'), self.v('wa_lkst'),
                  self.v('wa_rmgate'), self.v('wa_lknet'), self.v('wa_lkwant'),
                  self.v('wa_lktag'), self.v('wa_lkid', 4),
                  {'%08x' % i: a.hex() for i, a in self.peers().items()}, self.v('wa_lklost'),
                  self.readseg(self.seg, self.sy['mt_blk'], 12).hex()), flush=True)


def must(cond, what):
    check(cond, what)
    if not cond:
        raise AssertionError(what)


def machines(d, net, pkg, n, k0=0, up=True):
    P, ms = player(), []
    try:
        for k in range(k0, k0 + n):
            ms.append(P(d, k, net, disk(d, k, pkg)))
        for m in ms if up else ():
            m.up()
    except BaseException:
        for m in ms:
            m.cleanup()
        raise
    return ms


def sealed(body):
    return body + struct.pack('<H', binascii.crc_hqx(body, 0xffff))


def hello(ident, state=1, peer=0, tag=0, bound=0):
    return sealed(b'\x01WA\x02' + struct.pack('<II', ident, peer) +
                  bytes([state, 2, 1, 0, tag, bound]) + b'STRANGER')


class Stranger(threading.Thread):
    """10.7.0.99, which says HELLO to each machine four times a second, with
    the tag of the match as soon as a GO has shown it on the wire."""
    def __init__(self, net, to):
        super().__init__(daemon=True)
        self.net, self.to, self.said, self.tag, self.stop = net, to, 0, None, False

    def run(self):
        while not self.stop:
            if self.tag is None:
                self.tag = next((int.from_bytes(s[2][12:14], 'little') for s in
                                 list(self.net.said) if s[2][:2] == b'\xB7\x47' and
                                 s[2][3] == wg.GO), None)
            if self.tag is not None:
                for a in self.to:
                    self.net.say(hello(self.tag << 16 | 1), to=a, src=STRANGER)
                self.said += 1
            time.sleep(.25)


def games_said(net, since=0):
    """(machine, to, datagram) of what was not the lobby's"""
    return [s for s in net.said[since:] if s[2][:1] != b'\xB7']


def playing(gs, what, secs=40):
    for g in gs:
        g.wait_for(lambda g=g: g.v('wa_lkon') == 1, '%s: machine %d is in the match'
                   % (what, g.m.k), secs=secs)
    if not all(g.v('wa_lkon') for g in gs):
        for g in gs:
            g.say()
        raise AssertionError(what)


def near(g, s, x, y, by=8):
    f = g.slot(s)
    return not f['dead'] and abs(f['x'] - x) <= by and abs(f['y'] - y) <= by


def walk(one, other, who):
    """W held on `one`: its player walks, and `other` sees where to."""
    s = one.v('wa_lkme')
    x0 = one.v('wa_px', 2)
    other.wait_for(lambda: near(other, s, x0, one.v('wa_py', 2)), '%s stands at %d on both'
                   % (who, x0), secs=6)
    seen0 = other.slot(s)['x']
    one.key_state('w', True)
    Q.pace(one, .6)
    one.key_state('w', False)
    Q.pace(one, .3)
    x = one.v('wa_px', 2)
    other.wait_for(lambda: near(other, s, x, one.v('wa_py', 2)),
                   '%s walks %d -> %d on its own machine' % (who, x0, x), secs=6)
    seen = other.slot(s)['x']
    check(abs(x - x0) > 40 and abs(seen - seen0) > 40,
          '...and the other machine saw it: %d -> %d' % (seen0, seen))


def picture(g, out):
    import shot as S
    Q.pace(g, .5)
    ppm = str(Path(g.directory) / 'arena.ppm')
    g.hmp('screendump "%s"' % ppm)
    S.png(str(out), *S.read_ppm(ppm))


# --- two ------------------------------------------------------------------------
def pair(d, pkg, shot=None):
    net, ms, other = L.wire(2), [], None
    try:
        ms = a, b = machines(d, net, pkg, 2)
        other = Stranger(net, [L.ip(0), L.ip(1)])
        other.start()
        got = G.together(a, b, GAME)
        t = [wg.parse_ticket(x[0] or '') for x in got]
        must(all(t) and [x[:2] for x in t] == [(0, 2), (1, 2)], 'a ticket each: %r' % t)
        tag = t[0][2]
        ga, gb = gs = [Game(m, pkg) for m in ms]
        # (not `together`'s look at the kernel's word, which is there for a
        # moment and can be missed: what the game took from it)
        must(all(g.readseg(g.seg, g.sy['mt_blk'], 12) == bytes([1, x[0], x[1], 0]) +
                 struct.pack('<H', x[2]) + x[3] for g, x in zip(gs, t)),
             '...and each game has its own')
        Q.acted(ga, lambda: all(g.v('wa_lkon') for g in gs), secs=40, what='the match')
        said = other.said
        who = [[i.to_bytes(4, 'big').hex() for i, x in g.peers().items()
                if x[:4] == STRANGER] for g in gs]
        must(said > 3 and other.tag == tag and who == [[], []],
             'THE STRANGER: %d rounds of HELLO with this match\'s tag %04x, bound by nobody %r'
             % (said, tag, who))
        playing(gs, 'READY BY ITSELF')
        check([g.v('wa_lkme') for g in gs] == [0, 1], 'SEAT 0 FIRST: the maker is slot 0, '
              'the guest slot 1 (%r)' % [g.v('wa_lkme') for g in gs])
        check([(g.v('wa_lkid', 4) >> 14) for g in gs] == [tag << 2, tag << 2 | 1],
              '...the tag and the seat in their identities (%s)'
              % ', '.join('%08x' % g.v('wa_lkid', 4) for g in gs))
        said = games_said(net)
        check(said and not [s for s in said if s[1] == L.ALL] and
              {(s[0], s[1]) for s in said} == {(0, L.ip(1)), (1, L.ip(0))},
              'nothing broadcast: %d of the game\'s datagrams, each to the other' % len(said))
        check([(g.v('lk_blk'), g.v('wa_udport', 2)) for g in gs] == [(0, G.PORT)] * 2,
              'no COM port searched, port %d' % G.PORT)

        # THE EVENTS: the host's rolls, one for each pickup
        ga.wait_for(lambda: ga.v('wa_lkqn') == 0 and ga.v('wa_lkseq') > 1,
                    'EVENTS: the host\'s queue is acknowledged', secs=8)
        times = {}
        for k, _, x in games_said(net):
            if k == 0 and x[0] == 4:
                times[x[2]] = times.get(x[2], 0) + 1
        check(len(times) == ga.v('wa_lkseq') - 1 and ga.v('wa_pkon') == gb.v('wa_pkon') != 0,
              '...%d of them, %d datagrams in all, the same pickups on both (%02x, %02x)'
              % (len(times), sum(times.values()), ga.v('wa_pkon'), gb.v('wa_pkon')))

        A.place_after_spawn([(ga, 1000, 300, 0), (gb, 1160, 300, 512)])
        ga.wait_for(lambda: near(ga, 1, 1160, 300), 'the guest in front of the maker', secs=6)
        if shot:
            picture(ga, shot)
        ga.at(900, 300, 0)
        gb.at(1160, 300, 512)
        walk(ga, gb, 'THE MAKER')
        ga.at(900, 300, 0)
        gb.at(1160, 300, 512)
        walk(gb, ga, 'THE GUEST')

        # a stranger's SNAPs, this match's tag byte and all
        x, y = gb.v('wa_px', 2), gb.v('wa_py', 2)
        byte = ga.v('wa_lktag')
        moved = 0
        for i in range(12):
            net.say(sealed(bytes([2, byte]) + struct.pack('<HHBBBBHB', 300, 900, 0, 0, 0, 1,
                                                          200 * (i + 1), 0)),
                    to=L.ip(0), src=STRANGER)
            Q.pace(ga, .1)
            moved += not near(ga, 1, x, y)
        dealt = ga.blk('wa_pt', 19, 2)          # (WP_DIN: not health, which the
        check(moved == 0 and dealt == 0 and len(ga.peers()) == 1,   # bots take)
              'THE STRANGER: twelve SNAPs with the match\'s tag move nobody (%d) and deal no '
              'damage (%d)' % (moved, dealt))

        net.cut.add(1)
        for g in gs:
            g.wait_for(lambda g=g: g.v('wa_lklost') == 1, 'SILENCE: LINK LOST on machine %d'
                       % g.m.k, secs=6)
        net.cut.clear()
        for g in gs:
            g.wait_for(lambda g=g: g.v('wa_lklost') == 0, 'RECOVERY: machine %d hears again'
                       % g.m.k, secs=6)
        ga.at(900, 300, 0)
        gb.at(1160, 300, 512)
        walk(ga, gb, 'RECOVERY: the maker')

        # THE END of it, and another
        gb.leave()
        ga.wait_for(lambda: ga.v('wa_lkgone') == 1, 'the maker sees him gone', secs=6)
        ga.leave()
        Q.pace(ga, 4)
        check(not any(g.v('wa_lkon') or g.v('wa_lkst') for g in gs) and
              all(len(g.peers()) == 1 for g in gs),
              'AGAIN: back in the window, linked, and nothing starts by itself')
        for g in gs:
            check(g.line() == 'Room match, players here: 2 of 2', '...%r' % g.line())
            g.key('spc')
        playing(gs, 'AGAIN: both Ready', 20)
        gb.leave()
        ga.leave()

        # the port: one leaves the room for the cable, the other closes
        a.ui.menu_pick('Link', 'Automatic')
        ga.wait_for(lambda: ga.blk('ud_blk', 6, 2) == 0 and ga.v('wa_udport', 2) == WL_PORT and
                    ga.blk('mt_blk', 0) == 0 and ga.v('wa_splay') == 1 and ga.v('lk_blk') == 1,
                    'THE CABLE: Link > Automatic leaves the room, lets the port go and '
                    'searches', secs=5)
        check(ga.v('wa_lkid', 4) >> 16 != tag and ga.v('wa_lkst') == 0 and not ga.peers(),
              '...with an identity of its own, not ready, nobody bound')
        b.ui.close(gb.find())
        for m in ms:
            G.again(m)
            m.back()
        check(True, 'THE PORT: both lobbies have it, one beside a game on the cable')
        a.until(lambda: a.seat().state == wg.OPEN and len(a.members()) == 2,
                'the room is open again', 20)
        a.ui.close(a.front('Wire Arena'))
    finally:
        if other:
            other.stop = True
        for m in ms:
            m.cleanup()
        net.close()


# --- four, and a fifth ----------------------------------------------------------
def gather(ms):
    """`together` for more than two: the maker's room of len(ms), to the
    game's window on each. The last machine is cut off as its game opens."""
    a = ms[0]
    a.act('Create...')
    Q.sendkey(a.path, 'down')
    a.until(lambda: a.word('ui_game') == 1, 'the second game')
    Q.sendkey(a.path, 'down')
    a.until(lambda: a.word('ui_game') == GAME - 1, 'WireArena picked')
    G.poke(a, 'ui_seats', struct.pack('<H', len(ms) - 2))
    a.act('Create')
    a.until(lambda: a.state() == wg.ROOM, 'a room made', 60)
    for i, m in enumerate(ms[1:]):
        m.join()
        a.until(lambda: len(a.members()) == i + 2, '%d in the room' % (i + 2), 20)
        m.act('Ready')


def start(ms, net, pkg):
    a = ms[0]
    had = {m: len(m.ui.windows()) for m in ms}
    a.act('Start')

    def opened():
        if ms[-1].state() == wg.AWAY:
            net.cut.add(ms[-1].k)
        return all(len(m.ui.windows()) > had[m] for m in ms)
    a.until(opened, 'WireArena opens on all', 150)
    check(ms[-1].k in net.cut, 'the last one is off the wire')
    return [Game(m, pkg) for m in ms]


def outsider(m, pkg, maker):
    """The fifth machine: WireArena opened by hand, and given the ticket of a
    guest of another room whose maker's address is this one's."""
    m.ui.open('WIRERENA.O88')
    g = Game(m, pkg)
    other = 0x1234
    for name, off in (('on', 0), ('seat', 1), ('n', 2), ('tag', 4), ('peer', 6)):
        g.sy['wa_mt' + name] = g.sy['mt_blk'] + off
    g.put([('mtseat', 1, 1), ('mtn', 4, 1), ('mttag', other, 2),
           ('mtpeer', int.from_bytes(maker, 'little'), 6), ('mton', 1, 1),
           ('udport', G.PORT, 2), ('lkid', other << 16 | 0x4001, 4), ('splay', 4, 1),
           ('lkst', 1, 1), ('rmgate', 1, 1), ('lkwant', 4, 1)])
    return g


def four(d, pkg, shot=None):
    net, ms, fifth = L.wire(5), [], []
    try:
        ms = machines(d, net, pkg, 4)
        fifth = machines(d, net, pkg, 1, 4)
        fifth[0].ui.close(fifth[0].front('WireGames'))
        maker = L.ip(0) + struct.pack('<H', G.PORT)
        gather(ms)
        gs = start(ms, net, pkg)
        o = outsider(fifth[0], pkg, maker)
        o.wait_for(lambda: o.v('wa_lknet') == 2, 'THE FIFTH: on the port', secs=20)
        tag = gs[0].blk('mt_blk', 4, 2)

        def outs():
            return sum(1 for s in games_said(net) if s[0] == 4 and s[1] == L.ip(0))
        o.wait_for(lambda: outs() > 5, 'THE FIFTH: its HELLOs go to the maker', secs=10)

        # the count gate
        three = gs[:3]
        Q.acted(gs[0], lambda: all(len(g.peers()) >= 2 for g in three), secs=40,
                what='three bound')
        bound = [sorted(x[3] for x in g.peers().values()) for g in three]
        must(bound == [[21, 22], [20, 22], [20, 21]], 'THE TAG: the three bind each other, '
             'the guests directly, and not the fifth (%r)' % bound)
        Q.pace(gs[0], 6)
        check(not any(g.v('wa_lkon') or g.v('wa_lktag') for g in three) and
              all(g.v('wa_lkst') == 1 for g in three),
              'THE COUNT: three Ready, and they wait for the fourth (%r)'
              % gs[0].line())
        must(not any(g.v('wa_lkon') for g in three), 'THE COUNT: nobody has started')
        if shot:
            picture(gs[0], shot)
        net.cut.clear()
        playing(gs, 'FOUR')
        check([g.v('wa_lkme') for g in gs] == [0, 1, 2, 3] and
              all((g.v('wa_lknp'), g.v('wa_lknb')) == (4, 0) for g in gs),
              'FOUR: the slots are the room\'s seats (%r)' % [g.v('wa_lkme') for g in gs])
        check(all(i >> 16 == tag for g in gs for i in g.peers()) and
              not o.v('wa_lkon') and not o.peers(), 'THE FIFTH: bound by nobody, binds nobody')
        check(not [s for s in games_said(net) if s[1] == L.ALL], 'nothing broadcast')
        A.place_after_spawn([(g, 1000 + 100 * s, 300 + 40 * s, 0) for s, g in enumerate(gs)])
        for s, g in enumerate(gs):
            for t in range(4):
                if t != s:
                    g.wait_for(lambda: near(g, t, 1000 + 100 * t, 300 + 40 * t),
                               'FOUR: seat %d seen where it is by seat %d' % (t, s), secs=6)
        gs[2].at(700, 300, 0)
        walk(gs[2], gs[3], 'FOUR: seat 2')

        # the room again, the fourth gone for good
        for g in reversed(gs):
            g.leave()
        for g, m in zip(gs, ms):
            m.ui.close(g.find())
            G.again(m)
        for m in ms:
            m.back()
        ms[0].until(lambda: ms[0].seat().state == wg.OPEN and len(ms[0].members()) == 4,
                    'THE PORT: all four are back in the room', 30)
        for m in ms[1:]:
            m.act('Ready')
        gs = start(ms, net, pkg)
        three = gs[:3]
        gs[0].wait_for(lambda: all(len(g.peers()) == 2 for g in three), 'three again', secs=40)
        check(not any(g.v('wa_lkon') for g in three), 'they wait: %r' % gs[0].line())
        gs[0].key('spc')
        playing(three, 'THREE: the maker\'s Ready', 20)
        check([g.v('wa_lkme') for g in three] == [0, 1, 2] and
              all(g.v('wa_lknp') == 3 for g in three), 'THREE: seats 0 to 2')
    finally:
        for m in ms + fifth:
            m.cleanup()
        net.close()


# --- its own network play, beside a lobby ---------------------------------------
def beside(d, pkg):
    for leases in (True, False):
        net, ms = L.wire(1), []
        try:
            net.leases = leases
            ms = [m] = machines(d, net, pkg, 1, up=leases)
            raw = net.observed[0]

            def raws():
                return sum(1 for f in list(raw) if f[12:14] == b'\x88\xb5')
            if not leases:
                m.until(lambda: m.byte('wg_net') == G.equ('NW_WAIT'), 'no address', 60)
                m.ui.close(m.front('WireGames'))
            m.ui.open('WIRERENA.O88')
            g = Game(m, pkg)
            g.wait_for(lambda: g.blk('mt_blk', 0) == 0 and g.v('wa_splay') == 0 and
                       g.line() == 'Wire Arena - match setup',
                       'ALONE: no ticket, the match setup', secs=5)
            if leases:
                g.setup_play(2)
                g.wait_for(lambda: g.line() == 'Another program is using the network.',
                           'BESIDE A LOBBY: it says who has the network', secs=8)
                Q.pace(g, 8)
                check(raws() == 0 and g.v('wa_lknet') == 0 and g.blk('rw_blk', 6) == 0,
                      'BESIDE A LOBBY: no raw frame in eight seconds more')
                check(m.byte('wg_net') == G.equ('NW_UP'), '...and the lobby has its port')
                m.ui.close(m.front('WireGames'))
                g.find()
                g.wait_for(lambda: g.v('wa_lknet') == 2 and g.line().startswith('On the network'),
                           'the lobby closed: UDP', secs=10)
                check(g.v('wa_udport', 2) == WL_PORT, '...on its own port, %r' % g.line())
            else:
                g.setup_play(2)
                g.wait_for(lambda: g.v('wa_lknet') != 0, 'NO ADDRESS: it goes on without one',
                           secs=20)
                print('   %r, ud %04x' % (g.line(), g.blk('ud_blk', 6, 2)), flush=True)
                check(g.v('wa_lknet') == 1 and raws() > 0, 'NO ADDRESS: raw frames')
                check(g.blk('ud_blk', 6, 2) == 0, '...and the UDP port given back first')
        finally:
            for m in ms:
                m.cleanup()
            net.close()


LEGS = {'pair': pair, 'four': four, 'beside': beside}
RED = {
    'filter': ('the address filter is off', 'pair', 'THE STRANGER',
               [('walink.inc', '    cmp byte [mt_blk+MT_N], 2\n    jne rw_take\n',
                 '    jmp rw_take\n')]),
    'seat': ('the seat bit is flipped', 'pair', 'SEAT 0 FIRST',
             [('os88match.inc', '    mov dh, [mt_blk+MT_SEAT]\n',
               '    mov dh, [mt_blk+MT_SEAT]\n    xor dh, 1\n')]),
    'four': ('the address filter is on for four', 'four', 'THE TAG',
             [('walink.inc', '    cmp byte [mt_blk+MT_N], 2\n    jne rw_take\n', '')]),
    'tag': ('the tag is not checked', 'four', 'THE TAG',
            [('walink.inc', '    cmp ax, [mt_blk+MT_TAG]\n', '    cmp ax, ax\n')]),
    'gate': ('the count gate is off', 'four', 'THE COUNT',
             [('walink.inc', '    call wa_rmwait              ; (a room\'s', '    cmp ax, ax ; (')]),
    'raw': ('the port is not given back before raw frames', 'beside', 'given back first',
            [('walink.inc', '    call ud_close               ; (the port is ours',
              '    clc ; (')]),
}


def main():
    os.chdir(G.ROOT)

    def arg(name):
        i = ARGV.index(name) + 1 if name in ARGV else len(ARGV)
        return ARGV[i] if i < len(ARGV) else None
    shot = arg('--shot')
    if '--red' not in ARGV:
        pkg = Package(o88=arg('--pkg') or 'build/wirerena.o88')
        for name in [arg('--leg')] if arg('--leg') else LEGS:
            print('--- %s' % name, flush=True)
            with tempfile.TemporaryDirectory() as d:
                LEGS[name](Path(d), pkg, **({'shot': Path(shot).resolve()}
                                            if shot and arg('--leg') == name else {}))
        if fails:
            sys.exit('wgprobe_arena: FAIL - %d: %s' % (len(fails), '; '.join(fails)))
        return print('wgprobe_arena: ok - a room, a match in it, and the port free after')
    bad = 0
    for key in [arg('--red')] if arg('--red') in RED else RED:
        what, leg, where, edits = RED[key]
        print('--- %s' % what, flush=True)
        with tempfile.TemporaryDirectory() as d:
            del fails[:]
            src = Path(d) / 'src'
            src.mkdir()
            try:
                LEGS[leg](Path(d), Package(src, edits))
            except AssertionError as e:
                fails.append(str(e))
            hit = any(where in f for f in fails)
            print('%s %s: %s' % ('ok  ' if hit else 'FAIL', what, fails or 'not caught'))
            bad += not hit
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
