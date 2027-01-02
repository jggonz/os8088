#!/usr/bin/env python3
"""WireGames' datagrams and its two state machines (SPEC.md 155.3-155.7).

Three users: tools/wiregames_server.py, tests/wgproto.py, and the harnesses
that check apps/wiregames/ against it. Nothing here opens a socket, reads a
clock or draws a random number: every entry is given the tick (a 16-bit count
of 1/18.2 s) and, where one is wanted, a random word.

  Server.take(src, data, tick, rnd, card)   a datagram in
  Server.tick(tick)                   the timers, the beacon, what is owed
  Client.take(src, data, tick, card)  the same for the window's half
  Client.tick(tick)

The tick both are given is Clock's, and not the machine's own count.

What goes out goes through `send(address, datagram)`, which answers False when
it could not (ETHER.DRV's first send to a new address). An address is the six
bytes ETHER.DRV uses: the IP in dotted order, then the port little-endian.

How the random word is spent, so that two engines can be compared: a room's
rid is its bits 4-15 (0 reads as 1) over the slot, a tag is the whole word (0
reads as 1).
"""
import struct
from collections import deque

WG_PORT = 30155
MAGIC = 0xB7
VERSION = 1
DGRAM_MAX = 64
TICK_HZ = 1193182 / 65536

WG_BEAT = 18            # the beacon, and the client's repeats
WG_SEEK = 91            # a broadcast SEEK while nothing is heard
WG_GONE = 273           # silence that empties a seat
WG_GOMAX = 364          # the longest STARTING
WG_ARMED = 1092         # ARMED without a GO
WG_CLOSING = 54         # a closed room's slot is kept
WG_SEATGAP = 9          # one SEAT a member in this many
WG_MINUTE = 1092
WG_LONG = 240           # minutes: a PLAYING room nobody is heard from
WG_SPARE = 30           # minutes: ... when its slot is wanted
WG_STALL = 36           # the most that passes between two looks at the clock
WG_RENUMBER = 91        # a relayed player quiet this long may have a new port
WG_ROOMS = 8            # os8088's server; the Python one has 16

SEEK, MAKE, JOIN, STAY, START, LEAVE, GOT = range(1, 8)
HERE, LIST, SEAT, NO, GO, RUN = range(16, 22)
LENGTH = {SEEK: 64, MAKE: 64, JOIN: 64, STAY: 16, START: 16, LEAVE: 16, GOT: 16,
          HERE: 32, LIST: 64, SEAT: 64, NO: 16, GO: 28, RUN: 16}
TO_SERVER = frozenset(range(1, 8))
TO_CLIENT = frozenset(range(16, 22))

NONE, CLOSING = -1, 3                   # a slot's own; never on the wire
OPEN, STARTING, PLAYING = 0, 1, 2
M_EMPTY, M_HERE, M_READY, M_PLAYING = range(4)

R_NOROOM, R_FULL, R_STARTED, R_REVISION, R_SLOTS, R_CLOSEDSHOP, R_MAKERLEFT, \
    R_TOOFEW, R_NOTREADY, R_NOFILE, R_NOANSWER, R_SILENT, R_RESTART, R_STOPPED, \
    R_FAR, R_NOTMAKER, R_NOGAME = range(1, 18)
R_MAX = 17
R_NOREPLY = 0x80                        # the client's own: nobody answered
REASONS = {
    1: 'no such room', 2: 'the room is full', 3: 'already started',
    4: 'another revision of the game', 5: 'no room for another room',
    6: 'this server takes no rooms', 7: 'the maker left', 8: 'too few players',
    9: 'someone is not ready', 10: 'a machine could not write its start file',
    11: 'a machine did not answer', 12: 'you were silent too long',
    13: 'the server restarted', 14: 'the server stopped',
    15: 'players too far apart for this game', 16: 'only the maker starts',
    17: 'the game is not on that machine', R_NOREPLY: 'no answer'}

# id: package, name, most players
GAMES = {1: ('WIREBALL', 'WireBall', 2), 2: ('WIREFLET', 'WireFleet', 2),
         3: ('WIRERENA', 'WireArena', 4), 4: ('BYTEOPLY', 'Byteopoly', 2),
         5: ('DOMINO', 'Cuban Dominoes', 2)}


# --- bytes ------------------------------------------------------------------

def address(ip, port=WG_PORT):
    return bytes(int(x) for x in ip.split('.')) + struct.pack('<H', port)


def unaddress(a):
    return '.'.join(str(b) for b in a[:4]), a[4] | a[5] << 8


LOCAL = bytes(6)                        # the server's own player (155.1)
BROADCAST = address('255.255.255.255')


def text(s, n):
    """A field to send, or one that came: n bytes, each 20h-7Eh."""
    if isinstance(s, str):
        s = s.encode('ascii', 'replace')
    return bytes(b if 0x20 <= b <= 0x7E else 0x3F for b in s[:n].ljust(n))


def age(now, then):
    return (now - then) & 0xFFFF


class Clock:
    """A machine's tick count as its rooms have it: between two looks at the
    real one at most WG_STALL pass. A machine that was held up (a program loading,
    a bracket, a laptop asleep) heard nobody, which is not their silence."""

    def __init__(self, real=0):
        self.was, self.now = real, 0

    def __call__(self, real):
        real &= 0xFFFF
        self.now = self.now + min(age(real, self.was), WG_STALL) & 0xFFFF
        self.was = real
        return self.now


def newer(a, b):
    """gen a is newer than gen b: the difference, a signed byte, above 0."""
    return 0 < (a - b & 0xFF) < 0x80


def head(kind, sid, w):
    return struct.pack('<BBBBHH', MAGIC, 0x47, VERSION, kind, sid, w)


def make(kind, sid, w, body=b''):
    return (head(kind, sid, w) + body).ljust(LENGTH[kind], b'\0')


def d_seek(page=0, unicast=False):
    return make(SEEK, 0, page | (0x100 if unicast else 0))


def d_make(sid, key, nick, game, rev, name, seats):
    return make(MAKE, sid, game | rev << 8,
                key + text(nick, 8) + text(name, 12) + bytes([seats]))


def d_join(sid, rid, key, nick, game, rev):
    return make(JOIN, sid, rid, key + text(nick, 8) + bytes([game, rev]))


def d_stay(sid, rid, key, ready, gen):
    return make(STAY, sid, rid, key + bytes([1 if ready else 0, gen]))


def d_start(sid, rid, key, gen):
    return make(START, sid, rid, key + bytes([gen]))


def d_leave(sid, rid, key):
    return make(LEAVE, sid, rid, key)


def d_got(sid, rid, key, result, tag):
    return make(GOT, sid, rid, key + struct.pack('<BBH', result, 0, tag))


def d_here(sid, mask, name, rooms, most, flags, pages):
    return make(HERE, sid, mask, text(name, 12) + bytes([rooms, most, flags, pages]))


def list_record(rid, game, rev, taken, seats, state, name, nick):
    return (struct.pack('<HBBBBBB', rid, game, rev, taken, seats, state, 0)
            + text(name, 12) + text(nick, 8))


def d_list(sid, mask, records):
    return make(LIST, sid, mask, b''.join(records))


def d_seat(sid, rid, state, game, seats, seat, name, members, gen, reason, key):
    """members: up to four of (nick, member state)."""
    four = b''.join(text(n, 8) + bytes([s]) if s else bytes(9) for n, s in members)
    return make(SEAT, sid, rid, bytes([state, game, seats, seat]) + text(name, 12)
                + four.ljust(36, b'\0') + bytes([gen, reason]) + key[:2])


def d_no(sid, w, key, reason, what):
    return make(NO, sid, w, key + bytes([reason, what]))


def d_go(sid, rid, key, tag, seat, players, game, listen, relayed, addr, gen):
    return make(GO, sid, rid, key + struct.pack('<HBBBB', tag, seat, players, game,
                (1 if listen else 0) | (2 if relayed else 0)) + addr + bytes([gen]))


def d_run(sid, rid, key, tag):
    return make(RUN, sid, rid, key + struct.pack('<H', tag))


# --- 155.6: a datagram is hostile until this has passed it ------------------

class Bad(Exception):
    """Dropped and counted."""


class OtherVersion(Bad):
    """... and the status line says a newer WireGames is about."""


class Msg:
    """A checked datagram. kind, sid, w (the +6 word) and the type's fields."""


def envelope(data, kinds):
    """The checks that need no field: all of them but the sid's."""
    if not 8 <= len(data) <= DGRAM_MAX:
        raise Bad('length')
    if data[0] != MAGIC or data[1] != 0x47:
        raise Bad('not ours')
    if data[2] != VERSION:
        raise OtherVersion('version')
    if data[3] not in kinds:
        raise Bad('type')
    if len(data) != LENGTH[data[3]]:
        raise Bad('length of its type')
    m = Msg()
    m.kind = data[3]
    m.sid, m.w = struct.unpack_from('<HH', data, 4)
    if m.kind not in (SEEK, HERE, LIST):
        m.key = data[8:12]
    return m


def _need(ok, what):
    if not ok:
        raise Bad(what)


def _seats(game, seats):
    return 2 <= seats <= (GAMES[game][2] if game in GAMES else 4)


def _rid(rid, slots):
    return (rid & 15) < slots and rid >> 4


def fields(m, data, slots=16):
    """Each field against its bound, before anything is indexed by it."""
    k = m.kind
    if k in (JOIN, STAY, START, LEAVE, GOT, SEAT, GO, RUN):
        _need(_rid(m.w, slots), 'rid')
    if k == SEEK:
        m.page, m.unicast = data[6], data[7] & 1
    elif k == MAKE:
        m.game, m.rev = data[6], data[7]
        m.nick, m.name, m.seats = text(data[12:20], 8), text(data[20:32], 12), data[32]
        # (a game it does not know is refused and not dropped)
        _need(m.game not in GAMES or _seats(m.game, m.seats), 'seats')
    elif k == JOIN:
        m.nick, m.game, m.rev = text(data[12:20], 8), data[20], data[21]
        _need(m.game in GAMES, 'game')
    elif k == STAY:
        m.ready, m.gen = data[12] & 1, data[13]
    elif k == START:
        m.gen = data[12]
    elif k == GOT:
        m.result, m.tag = data[12], data[14] | data[15] << 8
        _need(m.result <= R_MAX, 'reason')
    elif k == HERE:
        _need(m.sid, 'sid 0')
        m.name = text(data[8:20], 12)
        m.rooms, m.most, m.flags, m.pages = data[20:24]
        _need(m.pages <= 8, 'pages')
    elif k == LIST:
        _need(m.sid, 'sid 0')
        m.records = []
        for at in (8, 36):
            rid, game, rev, taken, seats, state = struct.unpack_from('<HBBBBB', data, at)
            if not rid:
                continue
            _need(_rid(rid, slots), 'rid')
            _need(_seats(game, seats) and taken <= seats and state <= PLAYING, 'record')
            m.records.append((rid, game, rev, taken, seats, state,
                              text(data[at + 8:at + 20], 12), text(data[at + 20:at + 28], 8)))
    elif k == SEAT:
        m.state, m.game, m.seats, m.seat = data[8:12]
        _need(m.state <= PLAYING and m.game in GAMES and _seats(m.game, m.seats)
              and m.seat < m.seats, 'seat')
        m.name = text(data[12:24], 12)
        m.members = [(text(data[at:at + 8], 8), data[at + 8]) for at in range(24, 60, 9)]
        _need(all(s <= M_PLAYING for _, s in m.members), 'member state')
        m.gen, m.reason, m.key2 = data[60], data[61], data[62:64]
        _need(m.reason <= R_MAX, 'reason')
    elif k == NO:
        m.reason, m.what = data[12], data[13]
        _need(1 <= m.reason <= R_MAX, 'reason')
    elif k == GO:
        m.tag, m.seat, m.players, m.game, m.flags = struct.unpack_from('<HBBBB', data, 12)
        m.addr, m.gen = data[18:24], data[24]
        _need(m.tag, 'tag 0')
        _need(m.game in GAMES and _seats(m.game, m.players) and m.seat < m.players, 'seat')
    elif k == RUN:
        m.tag = data[12] | data[13] << 8
    return m


# --- the ticket (155.7, 155.8) ----------------------------------------------

def ticket(seat, players, tag, addr):
    return 'G1%d%d' % (seat, players) + (struct.pack('<H', tag) + addr).hex().upper()


def parse_ticket(s):
    """(seat, players, tag, address), or None: an ordinary launch."""
    if len(s) != 20 or s[:2] != 'G1' or s[2] not in '0123' or s[3] not in '234' \
            or s[2] >= s[3] or any(c not in '0123456789ABCDEF' for c in s[4:]):
        return None
    b = bytes.fromhex(s[4:])
    if s[3] == '2' and not any(b[2:6]):
        return None                     # two players, and nobody to link to
    return int(s[2]), int(s[3]), b[0] | b[1] << 8, b[2:]


def ident(tag, seat, rnd):
    """mt_ident's DX:AX: the lower goes first, and that is seat 0."""
    return tag << 16 | seat << 14 | rnd & 0x3FFF


# --- the server (155.2, 155.4) ----------------------------------------------

class Member:
    def __init__(self):
        self.clear()

    def clear(self):
        self.state = M_EMPTY
        self.key, self.addr, self.nick = bytes(4), LOCAL, b' ' * 8
        self.via = LOCAL                # relay: where his game is. addr is what
                                        # came with his key, and stays his
        self.heard = 0                  # tick
        self.got = False                # its GOT 0 for this start
        self.owes = {}                  # NO: (reason, type); GO, RUN, SEAT: True
        self.seat_at = None             # the tick of its last SEAT
        self.passed = deque()           # relay: the ticks of the last second's


class Room:
    def __init__(self, slot):
        self.slot = slot
        self.members = [Member() for _ in range(4)]
        self.clear()

    def clear(self):
        self.state = NONE
        self.rid = self.game = self.rev = self.seats = 0
        self.gen = self.reason = self.tag = 0
        self.name = b' ' * 12
        self.at = self.go_at = self.run_at = 0
        self.runs = 0                   # rounds of RUN to come, the local one last
        self.idle = 0                   # minutes nobody was heard, PLAYING
        self.relayed = False
        for m in self.members:
            m.clear()

    def live(self):
        return self.state in (OPEN, STARTING, PLAYING)

    def taken(self):
        return [m for m in self.members if m.state]


class Server:
    """slots, takes (MAKE accepted from others), relay None/'auto'/'always'/'never'
    (None: an os8088 server, which cannot). sends: most answers a tick, and up
    to half of them to strangers. waiting: most answers strangers are owed."""

    def __init__(self, sid, name, send, slots=WG_ROOMS, takes=True, relay=None,
                 sends=2, waiting=4, log=None):
        self.sid = sid or 1
        self.name, self.send, self.takes = text(name, 12), send, takes
        self.relay_mode, self.sends = relay, sends
        self.log = log or (lambda s: None)
        self.rooms = [Room(i) for i in range(slots)]
        self.strangers = deque()        # (address, NO datagram, or a page number)
        self.waiting = waiting
        self.turn = self.tries = 0      # whose turn it is, and its failures
        self.beat_at, self.beat_page, self.seek = None, 0, False
        self.minute_at = None
        self.bad = self.dropped = self.relayed = 0
        self.other_version = False

    # -- what is so
    def on(self):
        return self.takes or any(r.state != NONE for r in self.rooms)

    def live_rooms(self):
        return [r for r in self.rooms if r.live()]

    def mask(self):
        return sum(1 << r.slot for r in self.live_rooms())

    def pages(self):
        return (len(self.live_rooms()) + 1) // 2

    def page(self, p):
        """LIST page p from 1. 0, or one past the last: HERE."""
        live = self.live_rooms()
        if not 1 <= p <= self.pages():
            return d_here(self.sid, self.mask(), self.name, len(live), len(self.rooms),
                          (1 if self.takes else 0)
                          | (2 if self.relay_mode in ('auto', 'always') else 0), self.pages())
        return d_list(self.sid, self.mask(), [
            list_record(r.rid, r.game, r.rev, len(r.taken()), r.seats, r.state,
                        r.name, r.members[0].nick) for r in live[2 * p - 2:2 * p]])

    def near(self, a, b):
        if a.addr == LOCAL or b.addr == LOCAL:
            return True
        here = struct.pack('<H', WG_PORT)
        return (a.addr[:4] != b.addr[:4] and a.addr[:3] == b.addr[:3]
                and a.addr[4:] == here and b.addr[4:] == here)

    def seat_of(self, src, key):
        """Any room that holds this address under this key."""
        for r in self.rooms:
            for m in r.members:
                if m.state and m.addr == src and m.key == key:
                    return r, m
        return None, None

    # -- what happens to a room
    def empty(self, r, m):
        self.log('%s leaves %s' % (m.nick.decode().rstrip(), r.name.decode().rstrip()))
        m.clear()

    def close(self, r, reason, tick):
        self.log('room %s closed: %s' % (r.name.decode().rstrip(), REASONS[reason]))
        r.state, r.reason, r.at = CLOSING, reason, tick
        for m in r.members:
            m.owes = {NO: (reason, 0)} if m.state else {}

    def reopen(self, r, reason, tick):
        was = r.state
        r.state, r.reason, r.gen, r.runs = OPEN, reason, r.gen + 1 & 0xFF, 0
        for m in r.taken():
            m.state, m.got = M_HERE, False
            m.owes = {SEAT: True}
            if was == PLAYING:          # (silence was not absence till now)
                m.heard = tick

    def leave(self, r, m, tick):
        """LEAVE, or a seat given up by asking for another."""
        self.empty(r, m)
        if r.state == CLOSING:
            return
        if m is r.members[0]:
            self.close(r, R_MAKERLEFT, tick)
        elif r.state == STARTING:
            self.reopen(r, R_TOOFEW, tick)
        else:
            self.all_back(r, tick)

    def all_back(self, r, tick):
        if r.state == PLAYING and all(m.state == M_HERE for m in r.taken()):
            self.reopen(r, 0, tick)

    def heard(self, r, m, tick):
        m.heard, r.idle = tick, 0

    def go_round(self, r, tick):
        r.go_at = tick
        for m in r.taken():
            m.owes[GO] = True

    def run_round(self, r, tick):
        r.run_at, r.runs = tick, r.runs - 1
        for m in r.taken():
            if (m.addr == LOCAL) == (r.runs == 0):
                m.owes[RUN] = True

    # -- a datagram in
    def take(self, src, data, tick, rnd, card=True):
        """card: it came off the network, where nobody may be the local player."""
        if (card and not src[0]) or src[0] >= 224 or not self.on() and src != LOCAL:
            self.dropped += 1
            return
        try:
            m = envelope(data, TO_SERVER)
            if m.kind != SEEK and m.sid != self.sid:
                if m.kind != LEAVE:
                    self.answer(src, d_no(m.sid, m.w, m.key, R_RESTART, 0))
                raise Bad('sid')
            fields(m, data, len(self.rooms))
        except Bad as e:
            self.bad += 1
            self.other_version |= isinstance(e, OtherVersion)
            return
        if m.kind == SEEK:
            if m.unicast:
                self.answer(src, m.page)
            else:
                self.seek = True
        elif m.kind in (MAKE, JOIN):
            self.ask(src, m, tick, rnd)
        else:
            self.word(src, m, tick, rnd)

    def answer(self, src, what):
        """To one who is not a member."""
        if len(self.strangers) < self.waiting:
            self.strangers.append((src, what))
        else:
            self.dropped += 1

    def refuse(self, src, m, reason):
        self.answer(src, d_no(self.sid, m.w, m.key, reason, m.kind))

    def ask(self, src, m, tick, rnd):
        r, who = self.seat_of(src, m.key)
        if r:                           # asked again: what it has
            if r.state == CLOSING:
                who.owes[NO] = (r.reason, 0)
            else:
                self.heard(r, who, tick)
                if r.state != STARTING:
                    who.owes[SEAT] = True
            return
        for r in self.live_rooms():     # its LEAVE was lost
            for who in r.taken():
                if who.addr == src and r.live():
                    self.leave(r, who, tick)
        if m.kind == MAKE:
            if not self.takes and src != LOCAL:
                return self.refuse(src, m, R_CLOSEDSHOP)
            if m.game not in GAMES:
                return self.refuse(src, m, R_REVISION)
            r = self.free_slot()
            if not r:
                return self.refuse(src, m, R_SLOTS)
            r.clear()
            r.rid = (rnd & 0xFFF0 or 0x10) | r.slot
            r.state, r.gen = OPEN, 1
            r.game, r.rev, r.seats, r.name = m.game, m.rev, m.seats, m.name
            who = r.members[0]
        else:
            r = self.rooms[m.w & 15]
            if r.rid != m.w or not r.live():
                return self.refuse(src, m, R_NOROOM)
            if r.state != OPEN:
                return self.refuse(src, m, R_STARTED)
            if len(r.taken()) >= r.seats:
                return self.refuse(src, m, R_FULL)
            if (r.game, r.rev) != (m.game, m.rev):
                return self.refuse(src, m, R_REVISION)
            who = next(x for x in r.members if not x.state)
        who.clear()
        who.state, who.key, who.addr, who.nick = M_HERE, m.key, src, m.nick
        who.via = src
        who.owes[SEAT] = True
        self.heard(r, who, tick)
        self.log('%s (%s:%d) %s %s, %s' % ((m.nick.decode().rstrip(),) + unaddress(src) + (
            'makes' if m.kind == MAKE else 'joins', r.name.decode().rstrip(), GAMES[r.game][1])))

    def free_slot(self):
        for r in self.rooms:
            if r.state == NONE:
                return r
        old = [r for r in self.rooms if r.state == PLAYING and r.idle >= WG_SPARE]
        return max(old, key=lambda r: (r.idle, -r.slot)) if old else None

    def word(self, src, m, tick, rnd):
        """STAY, START, LEAVE or GOT."""
        r = self.rooms[m.w & 15]
        there = r.rid == m.w and r.state != NONE
        who = next((x for x in r.members if x.state and src in (x.addr, x.via)
                    and x.key == m.key), None) if there else None
        if who is None:
            if m.kind != LEAVE:
                self.answer(src, d_no(self.sid, m.w, m.key,
                                      R_SILENT if there and r.live() else R_NOROOM, 0))
            return
        who.addr = who.via = src        # (with his key: this is he)
        if m.kind == LEAVE:
            return self.leave(r, who, tick)
        if r.state == CLOSING:
            who.owes[NO] = (r.reason, 0)
            return
        if m.kind == STAY:
            self.heard(r, who, tick)
            if r.state == STARTING:
                return                  # (GO is its answer: a SEAT would carry the new gen)
            who.owes[SEAT] = True
            if m.gen == r.gen:
                if r.state == OPEN:
                    who.state = M_READY if m.ready else M_HERE
                else:
                    who.state = M_HERE
                    self.all_back(r, tick)
        elif m.kind == START:
            if m.gen != r.gen or r.state == STARTING:
                return
            self.heard(r, who, tick)
            if r.state == OPEN:
                self.start(r, who, tick, rnd)
            elif who is r.members[0] and who.state == M_HERE:
                for x in r.taken():
                    if x.state != M_HERE:
                        self.empty(r, x)
                self.reopen(r, 0, tick)
        elif r.state == OPEN:           # GOT, and the start is off: its SEAT was lost
            self.heard(r, who, tick)
            who.owes[SEAT] = True
        elif m.tag == r.tag:
            self.heard(r, who, tick)
            if r.state == PLAYING:
                if who.addr != LOCAL or not r.runs:
                    who.owes[RUN] = True
            elif m.result:
                self.reopen(r, m.result, tick)
            else:
                who.got = True
                if all(x.got for x in r.taken()):
                    self.play(r, tick)

    def start(self, r, who, tick, rnd):
        there = r.taken()
        pairs = [(a, b) for i, a in enumerate(there) for b in there[i + 1:]]
        near = all(self.near(a, b) for a, b in pairs)
        relayed = len(there) == 2 and (self.relay_mode == 'always'
                                       or self.relay_mode == 'auto' and not near)
        direct = near or len(there) == 2 and self.relay_mode == 'never'
        why = (R_NOTMAKER if who is not r.members[0] else
               R_TOOFEW if len(there) < 2 else
               R_NOTREADY if any(x.state != M_READY for x in there[1:]) else
               R_FAR if not (relayed or direct) else 0)
        if why:
            who.owes[NO] = (why, START)
            return
        r.state, r.at, r.reason, r.relayed = STARTING, tick, 0, relayed
        r.tag, r.gen = rnd or 1, r.gen + 1 & 0xFF
        for x in there:
            x.got, x.owes = False, {}
        self.go_round(r, tick)
        self.log('room %s starts%s' % (r.name.decode().rstrip(), ', relayed' if relayed else ''))

    def play(self, r, tick):
        r.state, r.idle, r.runs = PLAYING, 0, 7
        for x in r.taken():
            x.state = M_PLAYING
            x.owes = {}
        self.run_round(r, tick)

    # -- a tick
    def tick(self, tick):
        if self.minute_at is None:
            self.minute_at = tick
        while age(tick, self.minute_at) >= WG_MINUTE:
            self.minute_at = self.minute_at + WG_MINUTE & 0xFFFF
            for r in self.rooms:
                r.idle = min(r.idle + 1, WG_LONG)
        for r in self.rooms:
            self.room_tick(r, tick)
        if not self.on():
            self.strangers.clear()
            return
        gap = WG_BEAT if self.beat_at is None else age(tick, self.beat_at)
        if gap >= WG_BEAT or self.seek and gap >= 4:
            if self.beat_page > self.pages():
                self.beat_page = 0
            if self.send(BROADCAST, self.page(self.beat_page)):
                self.beat_at, self.seek = tick, False
                self.beat_page += 1
        self.pay(tick)

    def room_tick(self, r, tick):
        if r.state == OPEN:
            for m in r.taken():
                if age(tick, m.heard) >= WG_GONE:
                    if m is r.members[0]:
                        return self.close(r, R_MAKERLEFT, tick)
                    self.empty(r, m)
        elif r.state == STARTING:
            if age(tick, r.at) >= WG_GOMAX:
                self.reopen(r, R_NOANSWER, tick)
            elif age(tick, r.go_at) >= 9:
                self.go_round(r, tick)
        elif r.state == PLAYING:
            if r.runs and age(tick, r.run_at) >= 3:
                self.run_round(r, tick)
            if r.idle >= WG_LONG:
                self.log('room %s forgotten' % r.name.decode().rstrip())
                r.clear()
        elif r.state == CLOSING and age(tick, r.at) >= WG_CLOSING:
            r.clear()

    def owed(self, pos, tick):
        """(address, datagram, what clears it) for a place in the turn, or None."""
        if pos == 4 * len(self.rooms):
            if not self.strangers:
                return None
            src, what = self.strangers[0]
            return src, what if isinstance(what, bytes) else self.page(what), None
        r = self.rooms[pos >> 2]
        m = r.members[pos & 3]
        for kind in (NO, GO, RUN, SEAT):
            if kind in m.owes and not (kind == SEAT and m.seat_at is not None
                                       and age(tick, m.seat_at) < WG_SEATGAP):
                return m.addr, self.build(r, m, kind), (m, kind)
        return None

    def build(self, r, m, kind):
        if kind == NO:
            return d_no(self.sid, r.rid, m.key, *m.owes[NO])
        if kind == RUN:
            return d_run(self.sid, r.rid, m.key, r.tag)
        if kind == SEAT:
            return d_seat(self.sid, r.rid, r.state, r.game, r.seats, r.members.index(m),
                          r.name, [(x.nick, x.state) for x in r.members], r.gen, r.reason, m.key)
        there = r.taken()
        seat, listen, to = there.index(m), False, LOCAL
        if not r.relayed:
            if seat:
                to = there[0].addr
            elif len(there) == 2:
                to = there[1].addr
            else:
                listen = True
        return d_go(self.sid, r.rid, m.key, r.tag, seat, len(there), r.game,
                    listen, r.relayed, to, r.gen)

    def pay(self, tick):
        """At most `sends` answers, in turn. The one whose turn it is keeps it
        through two more ticks when a send to it fails, and then it passes on."""
        places = 4 * len(self.rooms) + 1
        pos, left = self.turn, self.sends
        for _ in range(places):
            what = self.owed(pos, tick)
            mine = pos == self.turn
            after = (pos + 1) % places
            if what is None:
                if mine:
                    self.turn, self.tries = after, 0
            else:
                addr, data, slot = what
                ok = self.send(addr, data)
                left -= 1
                more = self.sends // 2 - 1
                while slot is None and ok and more > 0 and left and len(self.strangers) > 1:
                    self.strangers.popleft()
                    addr, data, _ = self.owed(pos, tick)
                    ok = self.send(addr, data)
                    left, more = left - 1, more - 1
                if ok:
                    if slot is None:
                        self.strangers.popleft()
                    else:
                        del slot[0].owes[slot[1]]
                        if slot[1] == SEAT:
                            slot[0].seat_at = tick
                    if mine:
                        self.turn, self.tries = after, 0
                elif mine:
                    self.tries += 1
                    if self.tries == 3:
                        self.turn, self.tries = after, 0
                        if slot is None:
                            self.strangers.popleft()    # (it will ask again)
                if not left:
                    return
            pos = after

    # -- the relay (155.2): the Python server's alone
    def relay(self, src, data, tick):
        """A datagram that is no lobby's. True: passed to the other player."""
        if not 3 <= len(data) <= DGRAM_MAX or data[0] == MAGIC:
            return False
        playing = [r for r in self.rooms if r.state == PLAYING]
        at = [(r, m) for r in playing for m in r.taken() if src in (m.addr, m.via)]
        # (his own address before one that was only taken for his)
        at.sort(key=lambda x: x[1].addr != src)
        if not at:
            # a router may have renumbered his mapping. Or this is somebody else
            # in his house: not while he himself is heard
            at = [(r, m) for r in playing for m in r.taken() if m.addr[:4] == src[:4]]
            if len(at) != 1 or age(tick, at[0][1].heard) < WG_RENUMBER:
                return False
        r, m = at[0]
        if not r.relayed:
            return False
        m.via = src
        while m.passed and age(tick, m.passed[0]) >= 19:
            m.passed.popleft()
        if len(m.passed) >= 40:
            return False
        other = next((x for x in r.taken() if x is not m), None)
        if other is None:
            return False
        m.passed.append(tick)
        self.heard(r, m, tick)
        self.relayed += 1
        self.send(other.via, data)
        return True

    # -- stopping
    def stop_round(self, keep=None):
        """NO 14 to every member of every room but `keep`. Called three times,
        and then stop()."""
        for r in self.live_rooms():
            if r is not keep:
                for m in r.taken():
                    self.send(m.addr, d_no(self.sid, r.rid, m.key, R_STOPPED, 0))

    def stop(self, keep=None):
        for r in self.rooms:
            if r is not keep:
                r.clear()
        self.strangers.clear()


# --- the client (155.5) -----------------------------------------------------

BROWSE, ASKING, ROOM, ARMED, AWAY = range(5)


class Row:
    """A room in the list: one LIST record of one server."""
    def __init__(self, server, rec):
        self.server = server
        self.set(rec)

    def set(self, rec):
        (self.rid, self.game, self.rev, self.taken, self.seats, self.state,
         self.name, self.maker) = rec

    def joinable(self, rev=1):
        """0, or the reason the row is greyed."""
        return (R_REVISION if self.game not in GAMES or self.rev != rev else
                R_STARTED if self.state != OPEN else
                R_FULL if self.taken >= self.seats else 0)


class Known:
    """A server heard."""
    def __init__(self, addr, sid, tick):
        self.addr, self.sid, self.heard = addr, sid, tick
        self.name, self.flags, self.pages, self.mask = b' ' * 12, 0, 0, 0


class Repeat:
    """A datagram sent each so often. A send that fails is tried on each of the
    next two ticks, and then waits its time."""
    def __init__(self):
        self.next, self.fails, self.sent = None, 0, 0

    def now(self, tick):
        self.next, self.fails, self.sent = tick, 0, 0

    def off(self):
        self.next = None

    def due(self, tick):
        return self.next is not None and age(tick, self.next) < 0x8000

    def did(self, ok, tick, period):
        if ok or self.fails == 2:
            self.fails, self.next = 0, tick + period & 0xFFFF
            self.sent += 1
        else:
            self.fails, self.next = self.fails + 1, tick + 1 & 0xFFFF


class Client:
    """arm(ticket) writes the start file and answers 0 or a reason. local is
    (LOCAL, sid) on a machine with a server half of its own. Going AWAY is the
    caller's sign to release the port and open the link."""

    SERVERS, ROWS = 4, 16

    def __init__(self, nick, send, arm=lambda t: 0, local=None):
        self.nick, self.send, self.arm, self.local = text(nick, 8), send, arm, local
        self.state, self.reason = BROWSE, 0
        self.servers, self.rows = [], []
        self.typed, self.page, self.again = None, 0, True
        self.seek, self.main, self.starting = Repeat(), Repeat(), Repeat()
        self.leaving = None             # [address, datagram, times to come]
        self.server, self.sid, self.key, self.rid = LOCAL, 0, bytes(4), 0
        self.ask = None                 # (MAKE or JOIN, its fields)
        self.ready, self.gen, self.heard = False, 0, 0
        self.patient = False            # back from AWAY: waits without limit
        self.seat = None                # the newest SEAT
        self.tag, self.peer, self.result, self.got = 0, None, 0, False
        self.ticket = None
        self.bad = self.lost = 0
        self.other_version = False

    # -- what the player does
    def refresh(self):
        self.again = True

    def connect(self, addr):
        """Connect to Address. None: the local network."""
        self.typed = addr
        self.refresh()

    def known(self, addr):
        return next((s for s in self.servers if s.addr == addr), None)

    def make(self, game, rev, name, seats, key, tick):
        """Create. Where: the typed server, else one heard, else here."""
        where = self.known(self.typed) if self.typed else \
            next((s for s in self.servers if s.flags & 1), None)
        if where:
            to = where.addr, where.sid
        elif self.typed or not self.local:
            self.reason = R_NOREPLY
            return
        else:
            to = self.local
        self.begin(to, (MAKE, game, rev, name, seats), 0, key, tick)

    def join(self, row, key, tick):
        self.begin((row.server.addr, row.server.sid), (JOIN, row.game, row.rev), row.rid, key, tick)

    def begin(self, to, ask, rid, key, tick):
        self.server, self.sid = to
        self.ask, self.rid, self.key = ask, rid, key
        self.state, self.reason, self.seat = ASKING, 0, None
        self.main.now(tick)

    def set_ready(self, on, tick):
        if self.state == ROOM:
            self.ready = on
            self.main.now(tick)

    def start(self, tick):
        """Start, and Reopen Room."""
        if self.state == ROOM:
            self.starting.now(tick)

    def leave(self, reason=0):
        """To BROWSE. LEAVE goes on the next three ticks."""
        if self.state in (ROOM, ARMED, AWAY):   # (AWAY: once the port is back)
            self.leaving = [self.server, d_leave(self.sid, self.rid, self.key), 3]
        self.browse(reason)

    def close(self):
        """The window closes: LEAVE three times in a row."""
        self.leave()
        while self.leaving:
            self.leave_once()

    def back(self, tick):
        """Back to the Room, the port bound again."""
        if self.state == AWAY:
            self.state, self.ready, self.patient, self.heard = ROOM, False, True, tick
            self.reason = 0
            self.main.now(tick)
            self.starting.off()

    # -- within
    def browse(self, reason=0):
        self.state, self.reason, self.ask, self.seat = BROWSE, reason, None, None
        self.ready = self.patient = False
        self.again = True               # look about at the next tick
        self.main.off()
        self.starting.off()

    def leave_once(self):
        self.send(self.leaving[0], self.leaving[1])
        self.leaving[2] -= 1
        if not self.leaving[2]:
            self.leaving = None

    def asked_in_vain(self, reason, tick):
        """A MAKE that a server only heard of would not take is made here."""
        if self.ask[0] == MAKE and self.local and self.server not in (self.typed, self.local[0]) \
                and reason in (R_NOREPLY, R_SLOTS, R_CLOSEDSHOP):
            self.begin(self.local, self.ask, 0, self.key, tick)
        else:
            self.browse(reason)

    # -- a datagram in
    def take(self, src, data, tick, card=True):
        """card: as Server.take. The ring carries no game's frame."""
        if self.state == AWAY:
            return
        if src[0] >= 224 or not src[0] and (card or data[:1] != bytes([MAGIC])):
            self.bad += 1
            return
        if (self.state == ARMED and self.got and self.peer == src
                and 3 <= len(data) <= DGRAM_MAX and data[0] != MAGIC):
            return self.launch()        # the other machine is in the game already
        try:
            m = fields(envelope(data, TO_CLIENT), data)
        except Bad as e:
            self.bad += 1
            self.other_version |= isinstance(e, OtherVersion)
            return
        if m.kind in (HERE, LIST):
            if (m.kind == HERE and src == self.server and m.sid != self.sid
                    and self.state in (ASKING, ROOM, ARMED)):
                self.browse(R_RESTART)
            return self.list(src, m, tick)
        if self.state == BROWSE or src != self.server or m.sid != self.sid:
            return
        if m.kind == SEAT:
            if m.key2 == self.key[:2] and (m.w == self.rid
                                           or self.state == ASKING and self.ask[0] == MAKE):
                self.seated(m, tick)
            return
        if m.key != self.key:
            return
        if m.kind == NO:
            if self.state == ASKING:
                if m.what in (0, self.ask[0]) and (m.w == self.rid or self.ask[0] == MAKE):
                    self.asked_in_vain(m.reason, tick)
            elif m.w == self.rid:
                if not m.what:
                    self.browse(m.reason)
                elif m.what == START and self.state == ROOM and self.starting.next is not None:
                    self.heard, self.reason = tick, m.reason
                    self.starting.off()
        elif m.w != self.rid or self.state not in (ROOM, ARMED):
            return
        elif m.kind == GO:
            self.go(src, m, tick)
        elif self.state == ARMED and m.tag == self.tag and not self.result:
            self.launch()

    def seated(self, m, tick):
        if self.state == ASKING:
            self.state, self.rid, self.gen = ROOM, m.w, m.gen
            self.ready, self.patient, self.reason = False, False, 0
            self.starting.off()
            self.main.now(tick + WG_BEAT & 0xFFFF)
        elif m.state == STARTING or newer(self.gen, m.gen):
            return
        elif newer(m.gen, self.gen):
            if m.state != OPEN:
                return
            self.gen, self.ready, self.reason = m.gen, False, m.reason
            self.starting.off()
            if self.state == ARMED:
                self.state = ROOM
                self.main.now(tick + WG_BEAT & 0xFFFF)
        elif self.state == ARMED:
            return
        self.seat, self.heard, self.patient = m, tick, False

    def go(self, src, m, tick):
        if self.seat and m.game != self.seat.game:
            return
        if newer(m.gen, self.gen):
            self.state, self.gen, self.tag = ARMED, m.gen, m.tag
            self.starting.off()
            listen = m.flags & 1
            at = m.addr if any(m.addr) or listen else src
            self.peer = None if listen else at
            self.ticket, self.got = ticket(m.seat, m.players, m.tag, at), False
            self.result = self.arm(self.ticket)
            self.main.now(tick)
        elif self.state != ARMED or m.tag != self.tag:
            return
        self.heard, self.patient = tick, False

    def launch(self):
        self.state, self.reason = AWAY, 0
        self.main.off()

    def list(self, src, m, tick):
        s = self.known(src)
        if s and s.sid != m.sid:        # it restarted: nothing it said holds
            self.rows = [r for r in self.rows if r.server is not s]
            s.__init__(src, m.sid, tick)
        if not s:
            if len(self.servers) == self.SERVERS:
                self.lost += 1
                return
            s = Known(src, m.sid, tick)
            self.servers.append(s)
        s.heard, s.mask = tick, m.w
        self.rows = [r for r in self.rows if r.server is not s or s.mask >> (r.rid & 15) & 1]
        if m.kind == HERE:
            s.name, s.flags, s.pages = m.name, m.flags, m.pages
            return
        for rec in m.records:
            if not s.mask >> (rec[0] & 15) & 1:
                continue
            row = next((r for r in self.rows if r.server is s
                        and r.rid & 15 == rec[0] & 15), None)
            if row:
                row.set(rec)
            elif len(self.rows) < self.ROWS:
                self.rows.append(Row(s, rec))
            else:
                self.lost += 1

    # -- a tick
    def tick(self, tick):
        if self.state == AWAY:
            return
        gone = [s for s in self.servers if age(tick, s.heard) >= WG_GONE]
        if gone:
            self.servers = [s for s in self.servers if s not in gone]
            self.rows = [r for r in self.rows if r.server not in gone]
        if self.leaving:
            self.leave_once()
        if self.state == BROWSE:
            self.look(tick)
        elif self.state == ASKING:
            if self.main.due(tick):
                if self.main.sent == 5:
                    self.asked_in_vain(R_NOREPLY, tick)
                else:
                    self.main.did(self.send(self.server, self.question()), tick, WG_BEAT)
        elif self.state == ROOM:
            if not self.patient and age(tick, self.heard) >= WG_GONE:
                return self.browse(R_NOREPLY)
            if self.main.due(tick):
                self.main.did(self.send(self.server, d_stay(
                    self.sid, self.rid, self.key, self.ready, self.gen)), tick, WG_BEAT)
            if self.starting.due(tick):
                self.starting.did(self.send(self.server, d_start(
                    self.sid, self.rid, self.key, self.gen)), tick, WG_BEAT)
        elif self.state == ARMED:
            if age(tick, self.heard) >= WG_ARMED:
                return self.browse(R_NOREPLY)
            if self.main.due(tick):
                ok = self.send(self.server, d_got(self.sid, self.rid, self.key,
                                                  self.result, self.tag))
                self.main.did(ok, tick, 9)
                self.got |= ok and not self.result

    def question(self):
        if self.ask[0] == MAKE:
            _, game, rev, name, seats = self.ask
            return d_make(self.sid, self.key, self.nick, game, rev, name, seats)
        return d_join(self.sid, self.rid, self.key, self.nick, *self.ask[1:])

    def look(self, tick):
        if self.again:
            self.again, self.page = False, 0
            self.seek.now(tick)
        if self.typed:
            if self.seek.due(tick):
                s = self.known(self.typed)
                if self.page > (s.pages if s else 0):
                    self.page = 0
                ok = self.send(self.typed, d_seek(self.page, True))
                self.seek.did(ok, tick, WG_BEAT)
                if ok:
                    self.page += 1
        elif self.seek.due(tick):
            if self.servers and self.seek.sent:
                self.seek.next = tick + WG_SEEK & 0xFFFF
            else:
                self.seek.did(self.send(BROADCAST, d_seek()), tick, WG_SEEK)
