#!/usr/bin/env python3
"""A WireGames server for a PC that is always on (SPEC.md 155).

    python3 tools/wiregames_server.py
    python3 tools/wiregames_server.py --name "DEN PC" --bind 192.168.1.5
    python3 tools/wiregames_server.py --relay always

os8088 machines on the same network list its rooms by themselves. From another
network they use Server > Connect to Address, and UDP port 30155 must reach
this PC. --relay auto passes two players' datagrams through this PC when they
may not be able to reach each other, always does so for every two-player room,
and never leaves it to them. Standard library only. Ctrl-C tells the players.

There is no password and no encryption: anyone who can reach the port can make
a room.
"""
import argparse
import secrets
import select
import signal
import socket
import sys
import time
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wgproto as wg                                            # noqa: E402

ROOMS = 16
A_TICK = 32             # lobby datagrams answered, and waiting, at most (155.4)
SENDS = 8


def own_address():
    """The address of the way out. Connecting a UDP socket sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(('192.0.2.1', 9))
            return s.getsockname()[0]
        except OSError:
            return '127.0.0.1'


def say(line):
    print(time.strftime('%H:%M:%S ') + line, flush=True)


class Port:
    """The socket, and a second for broadcasts where --bind would lose them."""

    def __init__(self, bind, port, beacon):
        self.beacon, self.failed = beacon, False
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.sock.bind((bind, port))
        self.number = self.sock.getsockname()[1]
        self.all = [self.sock]
        if bind not in ('', '0.0.0.0') and not bind.startswith('127.'):
            # a socket bound to one address is not given broadcasts on most
            # systems. Without this one a SEEK waits for the next beacon
            extra = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                extra.bind(('255.255.255.255', port))
                self.all.append(extra)
            except OSError:
                extra.close()
        for s in self.all:
            s.setblocking(False)

    def send(self, addr, data):
        if addr == wg.BROADCAST and not self.beacon:
            return True
        try:
            self.sock.sendto(data, wg.unaddress(addr))
            return True
        except (OSError, OverflowError) as e:
            if addr == wg.BROADCAST:
                if not self.failed:
                    say('the beacon cannot be sent (%s): players must type the address' % e)
                self.failed = True
                return True             # (its time again at the next beat)
            return False

    def receive(self, most=256):
        """What has come, as (address, datagram)."""
        for s in self.all:
            for _ in range(most):
                try:
                    data, (ip, port) = s.recvfrom(2048)
                except BlockingIOError:
                    break
                except OSError:         # (Windows: an earlier send was refused)
                    continue
                yield wg.address(ip, port), data

    def close(self):
        for s in self.all:
            s.close()


def serve(server, port, going):
    began = time.monotonic()

    def now():
        return int((time.monotonic() - began) * wg.TICK_HZ)

    waiting, last, clock = deque(), now(), wg.Clock()
    while going():
        wait = max(0.0, began + (last + 1) / wg.TICK_HZ - time.monotonic())
        if select.select(port.all, [], [], wait)[0]:
            for src, data in port.receive():
                if data[:1] and data[0] != wg.MAGIC:
                    server.relay(src, data, clock(now()))     # at once, not at a tick
                elif data[:2] == b'\xb7\x47' and data[3:4] >= b'\x10':
                    pass                # a server's beacon, our own among them
                elif len(waiting) < A_TICK:
                    waiting.append((src, data))
                else:
                    server.dropped += 1
        if now() > last:
            last = now()
            tick = clock(last)
            while waiting:
                src, data = waiting.popleft()
                server.take(src, data, tick, secrets.randbits(16))
            server.tick(tick)
    for _ in range(3):
        server.stop_round()
        time.sleep(1 / wg.TICK_HZ)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0],
                                 epilog=__doc__.split('\n\n', 2)[2],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--name', default=socket.gethostname().split('.')[0] or 'PC',
                    help='what players see, at most 12 characters (this PC\'s name)')
    ap.add_argument('--bind', default='0.0.0.0', metavar='ADDRESS',
                    help='serve on the interface with this address (all of them)')
    ap.add_argument('--relay', choices=('auto', 'always', 'never'), default='auto')
    ap.add_argument('--port', type=int, default=wg.WG_PORT,
                    help='for tests: os8088 only asks %d' % wg.WG_PORT)
    ap.add_argument('--no-beacon', action='store_true',
                    help='send no broadcasts: players type the address')
    a = ap.parse_args()
    try:
        port = Port(a.bind, a.port, not a.no_beacon)
    except (OSError, OverflowError) as e:
        sys.exit('wiregames_server: cannot serve on %s port %d: %s' % (a.bind, a.port, e))
    server = wg.Server(secrets.randbits(16), a.name, port.send, slots=ROOMS,
                       relay=a.relay, sends=SENDS, waiting=A_TICK, log=say)
    say('WireGames server "%s" at %s port %d, relay %s' % (
        server.name.decode().rstrip(), own_address() if a.bind in ('', '0.0.0.0') else a.bind,
        port.number, a.relay))
    stopped = []
    for s in (signal.SIGINT, signal.SIGTERM):
        signal.signal(s, lambda *_: stopped.append(1))
    try:
        serve(server, port, lambda: not stopped)
    finally:
        port.close()
    say('stopped: %d game datagrams passed, %d bad, %d dropped' % (
        server.relayed, server.bad, server.dropped))


if __name__ == '__main__':
    main()
