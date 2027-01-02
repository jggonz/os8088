#!/usr/bin/env python3
"""Two machines and the Python server across a router (SPEC.md 155.2, 155.4).

    python3 tests/wgsrv.py              # the row
    python3 tests/wgsrv.py --red        # the failing case (below)

QEMU, for tests/wgroom.py's reason. tools/wiregames_server.py's own loop
(serve) and room table run here as 10.7.0.1, on the cable in place of a
socket. No broadcast reaches anybody, either way, as through a router:

  1. With nothing typed neither machine finds a room.
  2. PEDRO types 10.7.0.1 with Connect to Address. ANA's is in WIREGAME.CFG.
  3. He makes a room, which is put there and not on his own machine, leaves it
     with every LEAVE lost, and makes another: the server has one room.
  4. ANA joins it. Started, each has a ticket for the other's address.
  5. Back in the room, the server now relaying: each has a ticket for the
     server's.
  6. The server stops: both are told.

THE FAILING CASE. `--red` has the server name the other player in a relayed
GO: 5 goes red.

NOT YET RUN with the launch of W2.3, which it needs: its first whole run is
docs/plans/WIREGAMES-PLAN.md's final soak.
"""
import queue
import socket
import sys
import tempfile
import threading
from pathlib import Path

import wgroom as G
import wglan as L
import wgproto as wg                                            # noqa: E402
import wiregames_server as WS                                   # noqa: E402

SERVER = wg.address('10.7.0.1')


class CablePort:
    """wiregames_server.Port, on a Cable."""

    def __init__(self, net):
        self.net, self.q = net, queue.SimpleQueue()
        self.a, self.b = socket.socketpair()
        self.a.setblocking(False)
        self.all = [self.a]
        net.server = self               # (the Cable appends what it hears)

    def append(self, item):
        src, port, data = item
        self.q.put((src + port.to_bytes(2, 'little'), data))
        self.b.send(b'x')

    def send(self, addr, data):
        if addr != wg.BROADCAST:        # (a router passes none)
            self.net.say(data, addr[:4])
        return True

    def receive(self, most=256):
        for _ in range(most):
            try:
                self.a.recv(1)
                item = self.q.get_nowait()
            except (BlockingIOError, queue.Empty):
                return
            yield item

    def close(self):
        self.a.close()
        self.b.close()


class Server:
    """The PC: .table is its wgproto.Server, .close() is Ctrl-C."""

    def __init__(self, net, relay='auto'):
        self.port, self.on = CablePort(net), True
        self.table = wg.Server(0xBEEF, 'DEN PC', self.port.send, slots=WS.ROOMS, relay=relay,
                               sends=WS.SENDS, waiting=WS.A_TICK,
                               log=lambda s: print('       server: ' + s, flush=True))
        self.thread = threading.Thread(target=WS.serve, daemon=True,
                                       args=(self.table, self.port, lambda: self.on))
        self.thread.start()

    def rooms(self):
        return [(r.members[0].nick.decode().rstrip(), len(r.taken()), r.state)
                for r in self.table.live_rooms()]

    def close(self):
        self.on = False
        self.thread.join(5)


def typed(m):
    """Server > Connect to Address, and 10.7.0.1."""
    import os88qemu as Q
    m.ui.menu_pick('Server', 'Connect to Address')
    m.until(lambda: 'OK' in m.buttons(), 'it asks', 10)
    Q.type_text(m.path, '10.7.0.1')
    m.until(lambda: m.mem('ui_ebuf', 9) == b'10.7.0.1\0', 'typed', 10)
    m.press('OK')
    m.until(lambda: m.byte('cl_typedon') == 1, 'an address', 10)


def start(ms):
    a, b = ms
    b.act('Ready')
    a.act('Start')
    for m in ms:
        m.until(lambda: m.state() == wg.AWAY, 'away', 40)
        m.away()
    return [m.ticket() for m in ms]


def routed(d, pkg, played=lambda m: m.played(), look=lambda m, name: None):
    check, ms = L.check, []
    net = L.wire(2)
    net.lose = lambda k, to, data: to == L.ALL
    pc = Server(net)
    try:
        P = L.player()
        for k, cfg in enumerate((['nick PEDRO', 'room FLEET NIGHT'],
                                 ['nick ANA', 'server 10.7.0.1'])):
            ms.append(P(d, k, net, L.disk(d, k, cfg + ['game %d' % L.GAME], pkg)))
        a, b = ms
        for m in ms:
            m.up()
        a.pace(3)
        check(a.rooms() == [] and a.word('cl_srv') == 0, 'nothing typed, nobody found')
        typed(a)
        for m in ms:
            m.until(lambda: m.mem('cl_srv', 8) == SERVER + b'\xEF\xBE', 'the server found', 10)
        check(True, 'the server, by its address')
        look(a, 'found')
        a.create()
        check(a.mem('cl_server', 6) == SERVER and pc.rooms() == [('PEDRO', 1, 0)],
              'the room is on the server: %r' % pc.rooms())
        net.lose = lambda k, to, data: to == L.ALL or data[3:4] == bytes([wg.LEAVE])
        a.act('Leave')
        a.pace(1)
        was = len(pc.rooms())
        a.create()
        check(was == 1 and pc.rooms() == [('PEDRO', 1, 0)],
              'a LEAVE lost and a new room: one room, %r' % pc.rooms())
        net.lose = lambda k, to, data: to == L.ALL
        rid = pc.table.live_rooms()[0].rid.to_bytes(2, 'little')
        b.until(lambda: len(b.rooms()) == 1 and b.mem('cl_rows', 2) == rid,
                'ANA sees one', 20)
        look(b, 'browse')
        b.join()
        a.until(lambda: len(a.members()) == 2, 'two in the room', 10)
        look(a, 'maker')
        look(b, 'guest')
        ta, tb = start(ms)
        check(ta and tb and (ta[3][:4], tb[3][:4]) == (L.ip(1), L.ip(0)),
              'direct: a ticket each, to the other: %r %r' % (ta, tb))
        look(a, 'away')
        for m in ms:
            played(m)
        pc.table.relay_mode = 'always'
        for m in ms:
            m.back()
        for m in ms:
            m.until(lambda: m.seat().state == wg.OPEN and len(m.members()) == 2,
                    'the room open again', 20)
        ta, tb = start(ms)
        check(ta and tb and ta[3] == tb[3] == SERVER,
              'relayed: both to the server: %r %r' % (ta, tb))
        for m in ms:
            played(m)
        for m in ms:
            m.back()
        pc.close()
        for m in ms:
            m.until(lambda: m.state() == wg.BROWSE, 'told', 10)
            check(m.status() == 'The server stopped.', m.status())
        look(b, 'stopped')
    finally:
        pc.on = False
        for m in ms:
            m.cleanup()
        net.close()


def main():
    red = '--red' in sys.argv
    if red:
        go, peer = wg.d_go, {0: L.ip(1), 1: L.ip(0)}

        def named(sid, rid, key, tag, seat, players, game, listen, relayed, addr, gen):
            if relayed:
                addr = peer[seat] + SERVER[4:]
            return go(sid, rid, key, tag, seat, players, game, listen, relayed, addr, gen)
        wg.d_go = named
    with tempfile.TemporaryDirectory() as d:
        routed(Path(d), 'build/wiregame.o88')
    if red:
        hit = any(f.startswith('relayed') for f in L.fails)
        sys.exit(print('wgsrv: %s' % ('ok - caught' if hit else 'FAIL - not caught')) or
                 (0 if hit else 1))
    if L.fails:
        sys.exit('wgsrv: FAIL - %d: %s' % (len(L.fails), '; '.join(L.fails)))
    print('wgsrv: ok - a server on a PC, direct and relayed')


if __name__ == '__main__':
    main()
