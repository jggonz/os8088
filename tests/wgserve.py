#!/usr/bin/env python3
"""An os8088 machine as a standing WireGames server (SPEC.md 155.4).

    python3 tests/wgserve.py            # the row: a guest under QEMU
    python3 tests/wgserve.py --host     # the same walk, wgserv.inc under Unicorn
    python3 tests/wgserve.py --red      # both, with --host: the failing cases

QEMU, for tests/wgroom.py's reason. The guest serves. Nine machines on its
network are tools/wgproto.py's Clients with an address each: **more than the four
entries of ETHER.DRV's ARP table**, so most answers meet a first send that
fails. The clients' clock is the guest's.

  1. Five find the server by its beacon and sit in three rooms, and for ten
     seconds each gets the SEAT its STAY is owed.
  2. The two of the first room stop answering ARP, and go on asking. Four more
     machines ask for the list by typed address, which also keeps the table
     turning. The other three members still get theirs, and the four the list.
  3. The two answer again and are served again. Then the maker of that room falls
     silent, and after 15 seconds the other is told that the maker left.
  4. The second room starts. Each of its two gets GO with the other's address, and
     RUN. The fifth leaves, and its room goes from the list.

Serving is turned on by writing `sv_takes`, which Server > Serve Rooms writes.

THE FAILING CASES (`--red`) are two of tests/wgengine_sv.py's broken copies of
wgserv.inc: an answer whose send failed is forgotten, and the turn never passes a
member who cannot be reached. Each must fail. `--host` has a four-entry table in
the driver's manner in place of the driver, and shows what the walk can see; it
does not show that the driver, the card or the window's timer do their part.

NOT YET RUN on a guest (docs/plans/WIREGAMES-PLAN.md W2.1): its first run is the
plan's final soak.
"""
import os
import random
import struct
import subprocess
import sys
import tempfile
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
import wgproto as wg                                            # noqa: E402

GUEST = bytes([10, 7, 0, 20])
SERVER = GUEST + struct.pack('<H', wg.WG_PORT)
ALL = b'\xff' * 4
REDS = ('the owed bit cleared on a failed send', 'the turn never passes a dead member')


class Failed(AssertionError):
    pass


def check(ok, what):
    print('  %s %s' % ('ok  ' if ok else 'FAIL', what), flush=True)
    if not ok:
        raise Failed(what)


def csum(b):
    t = sum(struct.unpack('!%dH' % (len(b) // 2), b))
    while t >> 16:
        t = (t & 0xFFFF) + (t >> 16)
    return ~t & 0xFFFF


def datagram(mac_to, mac_from, src, dst, data):
    udp = struct.pack('!HHHH', wg.WG_PORT, wg.WG_PORT, 8 + len(data), 0) + data
    ip = bytearray(struct.pack('!BBHHHBBH4s4s', 0x45, 0, 20 + len(udp), 0, 0, 64, 17, 0, src, dst))
    ip[10:12] = struct.pack('!H', csum(bytes(ip)))
    fr = mac_to + mac_from + b'\x08\0' + bytes(ip) + udp
    return fr + bytes(max(0, 60 - len(fr)))


class Box:
    """One machine of the crowd."""

    def __init__(self, crowd, n):
        self.ip, self.mac = bytes([10, 7, 0, 30 + n]), bytes.fromhex('5254007700') + bytes([n])
        self.crowd, self.nick = crowd, 'BOX%d' % n
        self.key = b'KEY%d' % n
        self.deaf = self.mute = self.off = False
        self.kinds = dict.fromkeys(range(16, 22), 0)
        self.c = wg.Client(self.nick, self.send)

    def send(self, to, data):
        if not self.mute:
            dst = ALL if to == wg.BROADCAST else to[:4]
            self.crowd.out(datagram(self.crowd.mac, self.mac, self.ip, dst, data))
        return True

    @property
    def room(self):
        return self.c.state == wg.ROOM


class Crowd:
    """The nine, on the guest's wire. `guest` has now(), step() and say(frame);
    what the guest sends comes to hear(), from any thread."""

    def __init__(self, guest):
        self.guest, self.mac = guest, b'\xff' * 6
        self.came, self.unanswered = deque(), 0
        self.boxes = [Box(self, n) for n in range(9)]
        for b in self.boxes[5:]:
            b.off = True
        self.t = guest.now()

    def out(self, fr):
        self.guest.say(fr)

    def hear(self, fr):
        self.came.append(bytes(fr))

    def frame(self, fr):
        if fr[12:14] == b'\x08\x06' and len(fr) >= 42:
            self.mac = fr[22:28]
            for b in self.boxes:
                if fr[20:22] == b'\0\x01' and fr[38:42] == b.ip:
                    if b.deaf or b.off:
                        self.unanswered += 1
                        continue
                    self.out(fr[22:28] + b.mac + b'\x08\x06' + struct.pack(
                        '!HHBBH', 1, 0x800, 6, 4, 2) + b.mac + b.ip + fr[22:32] + bytes(18))
        elif fr[12:14] == b'\x08\0' and len(fr) > 42 and fr[23] == 17 and fr[26:30] == GUEST:
            u = 14 + (fr[14] & 15) * 4
            sport, dport, size = struct.unpack('!HHH', fr[u:u + 6])
            if dport != wg.WG_PORT:
                return
            self.mac = fr[6:12]
            data, src = fr[u + 8:u + size], GUEST + struct.pack('<H', sport)
            for b in self.boxes:
                mine = fr[30:34] == b.ip and fr[:6] == b.mac
                if not b.off and not b.deaf and (mine or fr[30:34] == ALL):
                    if mine and data[3:4] and data[3] in b.kinds:
                        b.kinds[data[3]] += 1
                    b.c.take(src, data, self.t & 0xFFFF)

    def run(self, until=None, ticks=400):
        """Guest ticks, until something is so."""
        end = self.t + ticks
        while self.t < end:
            if until and until():
                return True
            self.guest.step()
            now = self.guest.now()
            while self.came:
                self.frame(self.came.popleft())
            for _ in range(min(40, now - (self.t & 0xFFFF) & 0xFFFF)):
                self.t += 1
                for b in self.boxes:
                    if not b.off:
                        b.c.tick(self.t & 0xFFFF)
        return bool(until and until())


def walk(crowd):
    """The docstring's four steps. Raises Failed."""
    b = crowd.boxes
    five, lookers = b[:5], b[5:]

    def now():
        return crowd.t & 0xFFFF

    def counted(ticks, kind=wg.SEAT):
        was = [x.kinds[kind] for x in b]
        crowd.run(ticks=ticks)
        return [x.kinds[kind] - w for x, w in zip(b, was)]

    def row(maker):
        return lambda x: next((r for r in x.c.rows if r.maker.decode().strip() == maker.nick), None)

    check(crowd.run(lambda: all(x.c.servers for x in five), 120), 'five hear the beacon')
    check(all(x.c.servers[0].addr == SERVER and x.c.servers[0].flags == 1 for x in five),
          'it takes rooms, and cannot relay')
    for maker, guest, name in ((b[0], b[1], 'ONE'), (b[2], b[3], 'TWO'), (b[4], None, 'THREE')):
        maker.c.make(2, 1, name, 2, maker.key, now())
        check(crowd.run(lambda: maker.room, 100), '%s makes %s' % (maker.nick, name))
        if guest:
            find = row(maker)
            check(crowd.run(lambda: find(guest), 120), '%s lists it' % guest.nick)
            guest.c.join(find(guest), guest.key, now())
            check(crowd.run(lambda: guest.room, 100), '%s is in' % guest.nick)
    got = counted(182)[:5]
    check(min(got) >= 8, 'SEATs in ten seconds, of ten each: %r' % got)

    for x in lookers:                   # (apart: the card's queue has four slots, and
        x.off = False                   # four who ask in one tick would do so for ever)
        x.c.connect(SERVER)
        crowd.run(ticks=4)
    b[0].deaf = b[1].deaf = True
    crowd.run(ticks=40)
    asked, was = crowd.unanswered, [x.kinds[wg.HERE] + x.kinds[wg.LIST] for x in lookers]
    got = counted(182)[2:5]
    check(crowd.unanswered - asked >= 8, 'two cannot be reached: %d questions nobody answered'
          % (crowd.unanswered - asked))
    check(min(got) >= 7, 'the other three are still served: %r' % got)
    got = [x.kinds[wg.HERE] + x.kinds[wg.LIST] - w for x, w in zip(lookers, was)]
    # (four places for strangers, and two dead members take half the sends: one who
    # asks at the wrong moment each time gets few of his ten)
    check(min(got) >= 1 and sum(got) >= 20 and all(len(x.c.rows) == 3 for x in lookers),
          'and the list sent to four who typed the address, pages each: %r' % got)

    b[0].deaf = b[1].deaf = False
    got = counted(91)[:2]
    check(min(got) >= 2 and b[0].room and b[1].room, 'the two are served again: %r' % got)
    b[0].mute = True
    check(crowd.run(lambda: not b[1].room, 340) and b[1].c.reason == wg.R_MAKERLEFT,
          'a silent maker: reason %d' % b[1].c.reason)
    b[0].off = True

    b[3].c.set_ready(True, now())
    check(crowd.run(lambda: b[2].c.seat.members[1][1] == wg.M_READY, 60), 'BOX3 is ready')
    b[2].c.start(now())
    check(crowd.run(lambda: b[2].c.state == b[3].c.state == wg.AWAY, 120), 'both go to the game')
    for me, other, seat in ((b[2], b[3], 0), (b[3], b[2], 1)):
        t = wg.parse_ticket(me.c.ticket)
        check(t[0] == seat and t[1] == 2 and t[3][:4] == other.ip and t[2] == b[2].c.tag,
              '%s links to %s: %s' % (me.nick, other.nick, me.c.ticket))
    b[4].c.leave()
    gone = row(b[4])
    check(crowd.run(lambda: not gone(b[5]), 120), 'the room of one who left is off the list')


# --- the two guests ------------------------------------------------------------------

class Model:
    """wgserv.inc under Unicorn, behind a card like ETHER.DRV's: ARP_N entries,
    the oldest replaced, and a send to an unknown address asks and fails."""
    MAC = bytes.fromhex('525400123460')

    def __init__(self, source=None):
        import wgengine_sv as E
        self.E, self.h, self.t = E, E.Half(source), 0
        self.h.write(self.h.at['sv_takes'], b'\1')
        self.h.write(self.h.at['sv_name'], wg.text('OS8088', 12))
        self.h.call('sv_init', ax=0xBEEF)
        self.table, self.q, self.r = [], deque(), random.Random(8088)
        self.fates = lambda: self.sent(*self.h.sent[-1])
        self.crowd = None

    def now(self):
        return self.t & 0xFFFF

    def say(self, fr):
        if fr[12:14] == b'\x08\x06':
            ip, mac = fr[28:32], fr[22:28]
            if ip not in [i for i, _ in self.table]:
                self.table = (self.table + [(ip, mac)])[-4:]
        elif len(self.q) < 4:           # (72.24's queue: a fifth is lost)
            self.q.append((fr[26:30] + struct.pack('<H', wg.WG_PORT),
                           fr[42:42 + struct.unpack('!H', fr[38:40])[0] - 8]))

    def sent(self, to, data):
        mac = b'\xff' * 6 if to == wg.BROADCAST else dict(self.table).get(to[:4])
        if mac:
            self.crowd.hear(datagram(mac, self.MAC, GUEST, to[:4], data))
            return True
        self.crowd.hear(b'\xff' * 6 + self.MAC + b'\x08\x06' + struct.pack(
            '!HHBBH', 1, 0x800, 6, 4, 1) + self.MAC + GUEST + bytes(6) + to[:4] + bytes(18))
        return False

    def step(self):
        self.t += 1
        while self.q:
            src, data = self.q.popleft()
            if data[0] == wg.MAGIC and data[3] < 16:
                self.h.write(self.E.DGRAM, data)
                self.h.write(self.E.FROM, src)
                self.h.call('sv_take', self.fates, ax=self.r.randrange(65536), bx=self.E.FROM, cx=len(data),
                          dx=self.now(), si=self.E.DGRAM, di=1)
        self.h.call('sv_tick', self.fates, dx=self.now())


class Guest:
    """The lobby on a QEMU machine."""

    def __init__(self, directory, disk):
        import os88qemu as Q
        import wgroom as G
        self.Q, self.crowd = Q, None
        self.net = G.cable(1)
        dhcp = self.net.route

        def route(k, fr):
            if self.crowd:
                self.crowd.hear(fr)
            dhcp(k, fr)
        self.net.route = route
        try:
            self.m = G.machine()(directory, 0, self.net, disk or G.DISK)
        except BaseException:
            self.net.close()
            raise
        up = G.equ('NW_UP')
        self.m.until(lambda: self.m.byte('wg_net') == up, 'an address', 90)
        self.m.put([('sv_takes', 1, 1)])

    def now(self):
        return self.Q.ticks(self.m)

    def say(self, fr):
        self.net.send(0, fr)

    def step(self):
        time.sleep(.01)                 # (the guest's clock is read, not this)

    def close(self):
        self.m.cleanup()
        self.net.close()


def broken(name):
    """wgserv.inc with one of wgengine_sv's faults in it."""
    import wgengine_sv as E
    text = (ROOT / 'apps/wiregames/wgserv.inc').read_text()
    old, new = E.RED[name]
    if text.count(old) != 1:
        sys.exit('wgserve: wgserv.inc has moved, and --red with it')
    return text.replace(old, new)


def red_disk(d, source):
    """A 360 KB disk with that lobby on it."""
    (d / 'wgserv.inc').write_text(source)
    subprocess.run(['nasm', '-f', 'bin', '-w+error', '-I', str(d) + '/', '-I', 'apps/', '-I',
                    'apps/wiregames/', '-I', 'drivers/net/', '-o', str(d / 'wiregame.bin'),
                    'apps/wiregames/wiregames.asm'], check=True)
    if (d / 'wiregame.bin').stat().st_size != (ROOT / 'build/wiregame.bin').stat().st_size:
        sys.exit('wgserve: the broken lobby is another size, and build/\'s map is not its own')
    subprocess.run([sys.executable, 'tools/os88pkg.py', str(d / 'wiregame.bin'), '-o',
                    str(d / 'WIREGAME.O88')], check=True, capture_output=True)
    subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '360', '-o', str(d / 'red.img'),
                    str(d / 'WIREGAME.O88'), '--folder', 'SYSTEM/APPDATA'],
                   check=True, capture_output=True)
    return str(d / 'red.img')


def once(source=None):
    """One walk. What failed, or None."""
    guest = None
    with tempfile.TemporaryDirectory() as d:
        try:
            if '--host' in sys.argv:
                guest = Model(source)
            else:
                guest = Guest(d, source and red_disk(Path(d), source))
            guest.crowd = Crowd(guest)
            walk(guest.crowd)
        except Failed as e:
            return str(e)
        finally:
            if hasattr(guest, 'close'):
                guest.close()


def main():
    os.chdir(ROOT)
    if '--red' not in sys.argv:
        why = once()
        print('wgserve: %s' % ('FAIL - ' + why if why else 'ok - nine machines, four ARP entries'))
        sys.exit(bool(why))
    seen = True
    for name in REDS:
        print('%s:' % name)
        why = once(broken(name))
        seen &= why is not None
        print('  fails, as it must' if why else '  NOT SEEN')
    sys.exit(not seen)


if __name__ == '__main__':
    main()
