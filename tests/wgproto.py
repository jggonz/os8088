#!/usr/bin/env python3
"""WireGames' datagrams, rooms and relay on the host (SPEC.md 155).

    wgproto.py              all of it
    wgproto.py NAME...      some: vectors formats tickets rooms turn client stalled
                            network relay hostile process

Everything but `process` runs on a made-up clock with no socket. `process`
runs tools/wiregames_server.py itself, on 127.0.0.1 and with no broadcast.
"""
import os
from pathlib import Path
import random
import re
import select
import signal
import socket
import subprocess
import sys
import time
from collections import deque

ROOT = Path(__file__).resolve().parents[1]
# (tools/ first: this file has the name of the module it tests)
sys.path[:0] = [os.environ.get('OS88_WG_TOOLS', str(ROOT / 'tools'))]
import wgproto as wg                                            # noqa: E402
from wgproto import OPEN, STARTING, PLAYING, CLOSING            # noqa: E402

A, B, C, D = (wg.address('10.7.0.%d' % n) for n in (20, 21, 22, 23))
KA, KB, KC, KD = b'JKEY', bytes.fromhex('11223344'), b'CKEY', b'DKEY'
SID, RID, TAG = 0xBEEF, 0x5A30, 0xC0DE


def eq(got, want, what):
    if got != want:
        raise AssertionError('%s: got %r, wanted %r' % (what, got, want))


def ok(cond, what):
    if not cond:
        raise AssertionError(what)


class Rig:
    """A server, its clock, and what it sent: [(address, datagram)]."""

    def __init__(self, **kw):
        self.out, self.t, self.dead = [], 0, set()
        self.tried = []
        kw.setdefault('name', 'DEN PC')
        self.s = wg.Server(SID, send=self.send, **kw)

    def send(self, addr, data):
        self.tried.append((self.t, addr, data))
        if addr in self.dead:
            return False
        self.out.append((addr, data))
        return True

    def put(self, src, data, rnd=RID, card=True):
        self.s.take(src, data, self.t & 0xFFFF, rnd, card)

    def run(self, n=1):
        """n ticks. What was sent in them but for the beacon."""
        self.out = []
        for _ in range(n):
            self.t += 1
            self.s.tick(self.t & 0xFFFF)
        return [x for x in self.out if x[0] != wg.BROADCAST]

    def kinds(self, n=1, to=None):
        return [d[3] for a, d in self.run(n) if to in (None, a)]

    # the usual room
    def room(self, game=2, seats=2, others=((B, KB, 'ANA'),), ready=True):
        self.put(A, wg.d_make(SID, KA, 'JORGE', game, 1, 'FLEET', seats))
        for a, k, n in others:
            self.put(a, wg.d_join(SID, RID, k, n, game, 1))
        if ready:
            for a, k, n in others:
                self.put(a, wg.d_stay(SID, RID, k, True, 1))
        self.run(10)
        return self.s.rooms[0]

    def started(self, **kw):
        r = self.room(**kw)
        self.put(A, wg.d_start(SID, RID, KA, r.gen), TAG)
        eq(r.state, STARTING, 'START')
        return r

    def playing(self, **kw):
        r = self.started(**kw)
        for m in r.taken():
            self.put(m.addr, wg.d_got(SID, RID, m.key, 0, TAG))
        eq(r.state, PLAYING, 'every GOT')
        return r


def no_of(d):
    return d[12], d[13]


# --- bytes ------------------------------------------------------------------

def spec_vectors():
    """The worked start of 155.3, out of SPEC.md itself."""
    body = (ROOT / 'SPEC.md').read_text()
    body = body[body.index('**One start, byte for byte.**'):]
    block = body.split('```')[1]
    out, name = {}, None
    for line in block.strip().splitlines():
        m = re.match(r'([A-Z]{2,5})\s+(.*)', line)
        if m and not re.fullmatch(r'[0-9A-F]{2}', m[1]):
            name, line = m[1], m[2]
            out[name] = b''
        elif line.startswith("ANA's ticket"):
            out['ticket'] = line.split()[-1]
            continue
        line = re.sub(r'\((\d+) of 00\)', lambda m: '00 ' * int(m[1]), line)
        line = line.replace('..', '')
        out[name] += bytes.fromhex(line)
    for k in out:
        if k != 'ticket':
            out[k] = out[k].ljust(wg.LENGTH[getattr(wg, k)], b'\0')
    return out


def vectors():
    v = spec_vectors()
    eq(sorted(v), sorted(('HERE', 'JOIN', 'SEAT', 'STAY', 'GO', 'GOT', 'RUN', 'ticket')), 'vectors')
    rig = Rig(slots=8)
    rig.put(A, wg.d_make(SID, KA, 'JORGE', 2, 1, 'FLEET', 2))
    rig.run(1)
    here = [d for a, d in rig.out if a == wg.BROADCAST]
    eq(here, [v['HERE']], 'HERE')
    sent = []
    ana = wg.Client('ANA', lambda a, d: sent.append((a, d)) or True)
    ana.take(A, v['HERE'], 0)
    eq((ana.servers[0].name, ana.servers[0].flags), (b'DEN PC      ', 1), 'HERE read')
    page = wg.d_list(SID, 1, [wg.list_record(RID, 2, 1, 1, 2, 0, 'FLEET', 'JORGE')])
    ana.take(A, page, 0)
    ana.join(ana.rows[0], KB, 0)
    ana.tick(0)
    eq(sent.pop(), (A, v['JOIN']), 'JOIN')
    rig.put(B, v['JOIN'])
    eq(rig.run(1), [(B, v['SEAT'])], 'SEAT')
    ana.take(A, v['SEAT'], 1)
    eq(ana.state, wg.ROOM, 'SEAT read')
    ana.set_ready(True, 2)
    ana.tick(2)
    eq(sent.pop(), (A, v['STAY']), 'STAY')
    rig.put(B, v['STAY'])
    rig.put(A, wg.d_start(SID, RID, KA, 1), TAG)
    eq([d for a, d in rig.run(2) if a == B], [v['GO']], 'GO')
    ana.take(A, v['GO'], 3)
    eq(ana.ticket, v['ticket'], 'the ticket')
    ana.tick(3)
    eq(sent.pop(), (A, v['GOT']), 'GOT')
    rig.put(B, v['GOT'])
    rig.put(A, wg.d_got(SID, RID, KA, 0, TAG))
    eq([d for a, d in rig.run(2) if a == B], [v['RUN']], 'RUN')
    ana.take(A, v['RUN'], 4)
    eq(ana.state, wg.AWAY, 'RUN read')


def formats():
    """Every type: its length, and each field where 155.3's tables have it."""
    K = b'\x91\x92\x93\x94'
    addr = bytes([1, 2, 3, 4, 5, 6])
    h = bytes.fromhex('B74701')

    def is_(d, kind, n, sid, w, at):
        eq((len(d), d[:3], d[3], d[4:6], d[6:8]), (n, h, kind, sid, w), 'type %d header' % kind)
        seen = bytearray(d[8:])
        for off, want in at.items():
            eq(d[off:off + len(want)], want, 'type %d +%d' % (kind, off))
            seen[off - 8:off - 8 + len(want)] = bytes(len(want))
        ok(not any(seen), 'type %d: a byte the tables do not have' % kind)

    s, r = b'\x34\x12', b'\x78\x56'
    is_(wg.d_seek(3, True), 1, 64, b'\0\0', b'\x03\x01', {})
    is_(wg.d_make(0x1234, K, 'NICK', 3, 7, 'A ROOM', 4), 2, 64, s, b'\x03\x07',
        {8: K, 12: b'NICK    ', 20: b'A ROOM      ', 32: b'\x04'})
    is_(wg.d_join(0x1234, 0x5678, K, 'NICKNAMED', 3, 7), 3, 64, s, r,
        {8: K, 12: b'NICKNAME', 20: b'\x03\x07'})
    is_(wg.d_stay(0x1234, 0x5678, K, True, 9), 4, 16, s, r, {8: K, 12: b'\x01\x09'})
    is_(wg.d_start(0x1234, 0x5678, K, 9), 5, 16, s, r, {8: K, 12: b'\x09'})
    is_(wg.d_leave(0x1234, 0x5678, K), 6, 16, s, r, {8: K})
    is_(wg.d_got(0x1234, 0x5678, K, 10, 0xBBAA), 7, 16, s, r, {8: K, 12: b'\x0a\0\xaa\xbb'})
    is_(wg.d_here(0x1234, 0x5678, 'A SERVER', 5, 16, 3, 3), 16, 32, s, r,
        {8: b'A SERVER    ', 20: b'\x05\x10\x03\x03'})
    rec = [wg.list_record(0x5678, 3, 7, 2, 4, 1, 'A ROOM', 'NICK'),
           wg.list_record(0x5679, 1, 1, 1, 2, 0, 'B', 'N')]
    is_(wg.d_list(0x1234, 0x5678, rec), 17, 64, s, r,
        {8: r + b'\x03\x07\x02\x04\x01\0A ROOM      NICK    ',
         36: b'\x79\x56\x01\x01\x01\x02\0\0B           N       '})
    is_(wg.d_seat(0x1234, 0x5678, 2, 3, 4, 1, 'A ROOM',
                  [('N0', 1), ('N1', 3), ('', 0), ('N3', 2)], 8, 11, K), 18, 64, s, r,
        {8: b'\x02\x03\x04\x01A ROOM      N0      \x01N1      \x03' + bytes(9)
            + b'N3      \x02\x08\x0b', 62: K[:2]})
    is_(wg.d_no(0x1234, 0x5678, K, 15, 5), 19, 16, s, r, {8: K, 12: b'\x0f\x05'})
    is_(wg.d_go(0x1234, 0x5678, K, 0xBBAA, 1, 2, 3, True, True, addr, 9), 20, 28, s, r,
        {8: K, 12: b'\xaa\xbb\x01\x02\x03\x03' + addr + b'\x09'})
    is_(wg.d_run(0x1234, 0x5678, K, 0xBBAA), 21, 16, s, r, {8: K, 12: b'\xaa\xbb'})
    eq(wg.text('A\x07\xffZ', 5), b'A??Z ', 'text')
    eq(wg.newer(1, 255), True, 'gen wraps')
    eq((wg.newer(4, 4), wg.newer(3, 4)), (False, False), 'an old gen')


def tickets():
    for seat, n in ((0, 2), (1, 2), (0, 3), (3, 4)):
        t = wg.ticket(seat, n, TAG, A)
        eq(len(t), 20, 'ticket length')
        eq(wg.parse_ticket(t), (seat, n, TAG, A), t)
    eq(wg.parse_ticket(wg.ticket(0, 4, TAG, bytes(6))), (0, 4, TAG, bytes(6)), 'listen')
    good = wg.ticket(1, 2, TAG, A)
    for bad in ('', good[:-1], good + '0', 'H' + good[1:], 'G2' + good[2:], good.lower(),
                'G122' + good[4:], 'G115' + good[4:], 'G101' + good[4:], good[:5] + ':' + good[6:],
                wg.ticket(0, 2, TAG, bytes(6))):
        eq(wg.parse_ticket(bad), None, 'a bad ticket %r' % bad)
    ok(wg.ident(TAG, 0, 0xFFFF) < wg.ident(TAG, 1, 0), 'seat 0 goes first')


# --- 155.4's table ----------------------------------------------------------

def rooms():
    # none | MAKE
    rig = Rig()
    rig.put(A, wg.d_make(SID, KA, 'J', 9, 1, 'X', 2))
    eq([no_of(d) for _, d in rig.run()], [(4, 2)], 'MAKE of an unknown game')
    rig.put(A, wg.d_make(SID, KA, 'J', 2, 1, 'X', 3))
    eq((rig.run(), rig.s.bad), ([], 1), 'three seats at a game for two')
    rig = Rig(takes=False)
    rig.put(A, wg.d_make(SID, KA, 'J', 2, 1, 'X', 2))
    rig.put(A, wg.d_seek(0, True))
    rig.t += 40
    eq(rig.run(), [], 'a server that is off says nothing')
    eq(rig.out, [], '... nor beacons')
    rig.put(wg.LOCAL, wg.d_make(SID, KA, 'J', 2, 1, 'X', 2))
    eq(rig.s.rooms[0].state, wg.NONE, 'the local player cannot come off the card')
    rig.put(wg.LOCAL, wg.d_make(SID, KA, 'J', 2, 1, 'X', 2), card=False)
    eq(rig.s.rooms[0].state, OPEN, 'a room of one\'s own')
    rig.put(A, wg.d_make(SID, KB, 'J', 2, 1, 'X', 2))
    eq([no_of(d) for a, d in rig.run() if a == A], [(6, 2)], 'and no others')
    rig = Rig(slots=2)
    for n in range(3):
        rig.put(wg.address('10.7.0.%d' % (50 + n)), wg.d_make(SID, KA, 'J', 2, 1, 'X', 2))
    eq([d[3] for _, d in rig.run(3)].count(wg.NO), 1, 'no free slot')
    eq([r.rid for r in rig.s.rooms], [RID, RID + 1], 'the slot is in the rid')
    rig = Rig()
    rig.put(A, wg.d_make(SID, KA, 'J', 2, 1, 'X', 2), rnd=0x000F)
    eq(rig.s.rooms[0].rid, 0x10, 'random bits all 0')

    # OPEN and JOIN
    rig = Rig()
    r = rig.room(ready=False)
    for what, d, why in (('no such rid', wg.d_join(SID, RID + 0x100, KC, 'C', 2, 1), 1),
                         ('full', wg.d_join(SID, RID, KC, 'C', 2, 1), 2)):
        rig.put(C, d)
        eq([no_of(d) for a, d in rig.run() if a == C], [(why, 3)], what)
    bad = rig.s.bad
    rig.put(C, wg.d_join(SID, RID | 9, KC, 'C', 2, 1))
    eq((rig.run(), rig.s.bad), ([], bad + 1), 'slot 9 of an eight-room server')
    rig.put(B, wg.d_leave(SID, RID, KB))
    for d in (wg.d_join(SID, RID, KC, 'C', 1, 1), wg.d_join(SID, RID, KC, 'C', 2, 2)):
        rig.put(C, d)
        eq([no_of(d) for a, d in rig.run() if a == C], [(4, 3)], 'another game or revision')
    rig.put(C, wg.d_join(SID, RID, KC, 'C', 2, 1))
    eq(r.members[1].nick, b'C       ', 'the seat left is filled')

    # asked again, and from a seat under another key
    rig = Rig()
    r = rig.room()
    rig.put(B, wg.d_join(SID, RID, KB, 'ANA', 2, 1))
    eq(rig.kinds(9, B), [wg.SEAT], 'JOIN again: the seat it has')
    eq(len(r.taken()), 2, '... and no other')
    rig.put(B, wg.d_join(SID, RID, KC, 'ANA', 2, 1))
    eq((len(r.taken()), r.members[1].key), (2, KC), 'a new key: the old seat left first')
    rig.put(A, wg.d_make(SID, KD, 'JORGE', 1, 1, 'OTHER', 2), rnd=0x7770)
    eq((r.state, rig.s.rooms[1].state), (CLOSING, OPEN), 'the maker makes another')
    eq([no_of(d) for a, d in rig.run(1) if a == B], [(7, 0)], 'and his guest is told')

    # STAY
    rig = Rig()
    r = rig.room(ready=False)
    rig.put(B, wg.d_stay(SID, RID, KB, True, 0))
    eq(r.members[1].state, wg.M_HERE, 'Ready of another gen')
    eq(rig.kinds(9, B), [wg.SEAT], '... is still heard')
    rig.put(B, wg.d_stay(SID, RID, KB, True, 1))
    eq(r.members[1].state, wg.M_READY, 'Ready')
    eq(rig.kinds(1, B), [wg.SEAT], 'its SEAT')
    for _ in range(4):
        rig.put(B, wg.d_stay(SID, RID, KB, True, 1))
        rig.run(0)
    eq(rig.kinds(8, B), [], 'one SEAT in 9 ticks')
    eq(rig.kinds(1, B), [wg.SEAT], '... and then it')
    for src, key in ((C, KB), (B, KC)):
        rig.put(src, wg.d_stay(SID, RID, key, True, 1))
        eq([(a, no_of(d)) for a, d in rig.run()], [(src, (12, 0))], 'half a member')
    rig.put(C, wg.d_stay(SID, RID + 0x10, KC, True, 1))
    eq([no_of(d) for _, d in rig.run()], [(1, 0)], 'a room that is gone')
    rig.put(C, wg.d_leave(SID, RID, KC))
    eq(rig.run(), [], 'LEAVE of no member')
    for d in (wg.d_stay(0x1111, RID, KB, True, 1), wg.d_join(0x1111, 0x4321, KC, 'C', 2, 1)):
        rig.put(C, d)
        eq(rig.run(), [(C, wg.d_no(0x1111, d[6] | d[7] << 8, d[8:12], 13, 0))], 'a wrong sid')
    rig.put(C, wg.d_leave(0x1111, RID, KC))
    eq(rig.run(), [], 'a LEAVE of a wrong sid')

    # silence, and leaving
    rig = Rig()
    r = rig.room()
    for _ in range(26):
        rig.put(A, wg.d_stay(SID, RID, KA, False, 1))
        rig.run(10)
    eq(len(r.taken()), 2, 'silent under 273 ticks')
    rig.run(10)
    eq(len(r.taken()), 1, 'silent 273 ticks')
    rig.run(270)
    eq(r.state, CLOSING, 'the maker silent')
    rig = Rig()
    r = rig.room()
    rig.put(A, wg.d_leave(SID, RID, KA))
    eq((r.state, rig.s.mask()), (CLOSING, 0), 'the maker leaves')
    eq([no_of(d) for a, d in rig.run(3) if a == B], [(7, 0)], 'NO 7, once')
    rig.put(B, wg.d_stay(SID, RID, KB, True, 1))
    eq([no_of(d) for a, d in rig.run(1) if a == B], [(7, 0)], '... and for a STAY')
    rig.put(C, wg.d_join(SID, RID, KC, 'C', 2, 1))
    eq([no_of(d) for a, d in rig.run(1) if a == C], [(1, 3)], 'JOIN of a closing room')
    rig.run(54)
    eq(r.state, wg.NONE, 'the slot is free after 54 ticks')

    # START
    rig = Rig()
    r = rig.room(others=())
    rig.put(A, wg.d_start(SID, RID, KA, 1), TAG)
    eq([no_of(d) for _, d in rig.run()], [(8, 5)], 'START alone')
    rig.put(B, wg.d_join(SID, RID, KB, 'ANA', 2, 1))
    rig.put(A, wg.d_start(SID, RID, KA, 1), TAG)
    eq([no_of(d) for a, d in rig.run() if a == A], [(9, 5)], 'START, one not ready')
    rig.put(B, wg.d_stay(SID, RID, KB, True, 1))
    rig.put(B, wg.d_start(SID, RID, KB, 1), TAG)
    eq([no_of(d) for a, d in rig.run() if a == B], [(16, 5)], 'START of a guest')
    rig.put(A, wg.d_start(SID, RID, KA, 0), TAG)
    eq(r.state, OPEN, 'START of an old gen')
    rig.put(B, wg.d_stay(SID, RID, KB, True, 1))
    rig.put(A, wg.d_start(SID, RID, KA, 1), TAG)
    eq((r.state, r.gen, r.tag), (STARTING, 2, TAG), 'START')
    sent = rig.run(1)
    eq(sorted((a, d[3]) for a, d in sent), [(A, wg.GO), (B, wg.GO)], 'GO at once')
    eq(rig.kinds(7), [], 'not before 9 ticks')
    rig.put(B, wg.d_got(SID, RID, KB, 0, TAG))
    eq(sorted(rig.kinds(1)), [wg.GO, wg.GO], 'GO to those who answered too')
    rig.put(B, wg.d_stay(SID, RID, KB, True, 1))
    ok(wg.SEAT not in rig.kinds(8), 'no SEAT carries the gen of a start')
    rig.put(A, wg.d_got(SID, RID, KA, 0, TAG ^ 1))
    eq(r.state, STARTING, 'GOT with another tag')
    rig.put(C, wg.d_join(SID, RID, KC, 'C', 2, 1))
    eq([no_of(d) for a, d in rig.run(2) if a == C], [(3, 3)], 'JOIN of a starting room')
    rig.put(A, wg.d_got(SID, RID, KA, 0, TAG))
    eq(r.state, PLAYING, 'the last GOT')
    eq([d[3] for a, d in rig.run(40) if a == B], [wg.RUN] * 6, 'six RUNs')
    rig.put(B, wg.d_got(SID, RID, KB, 0, TAG))
    eq(rig.kinds(1, B), [wg.RUN], 'RUN again')

    # a start that fails
    for what, d, why in (('GOT 10', wg.d_got(SID, RID, KB, 10, TAG), 10),
                         ('LEAVE', wg.d_leave(SID, RID, KB), 8)):
        rig = Rig()
        r = rig.started()
        rig.put(B, d)
        eq((r.state, r.gen, r.reason), (OPEN, 3, why), what)
        eq([(d[8], d[60], d[61]) for a, d in rig.run(12) if a == A and d[3] == wg.SEAT],
           [(0, 3, why)], what + ': its SEAT')
        ok(all(m.state == wg.M_HERE for m in r.taken()), 'nobody ready')
        rig.put(A, wg.d_got(SID, RID, KA, 0, TAG))
        eq((rig.kinds(10, A), r.state), ([wg.SEAT], OPEN), 'GOT after it: the SEAT again')
    rig = Rig()
    r = rig.started()
    rig.put(A, wg.d_leave(SID, RID, KA))
    eq(r.state, CLOSING, 'the maker leaves a start')
    rig = Rig()
    r = rig.started()
    for _ in range(36):
        rig.put(A, wg.d_got(SID, RID, KA, 0, TAG))
        rig.run(10)
    eq(r.state, STARTING, '360 ticks')
    rig.run(4)
    eq((r.state, r.reason), (OPEN, 11), '364 ticks')

    # PLAYING, and back from it
    rig = Rig()
    r = rig.playing()
    rig.run(400)
    eq((r.state, len(r.taken())), (PLAYING, 2), 'silence is not absence')
    rig.put(B, wg.d_stay(SID, RID, KB, False, 1))
    eq(r.members[1].state, wg.M_PLAYING, 'a STAY of an older gen is not back')
    rig.put(B, wg.d_stay(SID, RID, KB, False, 2))
    eq((r.state, r.members[1].state), (PLAYING, wg.M_HERE), 'one is back')
    rig.put(B, wg.d_start(SID, RID, KB, 2))
    rig.put(A, wg.d_start(SID, RID, KA, 2))
    eq(r.state, PLAYING, 'START of a guest, or of a maker not back')
    rig.put(A, wg.d_stay(SID, RID, KA, False, 2))
    eq((r.state, r.gen, r.reason), (OPEN, 3, 0), 'all are back')
    rig.run(2)
    eq(len(r.taken()), 2, 'and were heard')
    rig = Rig()
    r = rig.playing()
    rig.put(A, wg.d_stay(SID, RID, KA, False, 2))
    rig.put(A, wg.d_start(SID, RID, KA, 2))
    eq((r.state, len(r.taken())), (OPEN, 1), 'the maker opens it without the other')
    rig.put(B, wg.d_stay(SID, RID, KB, False, 2))
    eq([no_of(d) for a, d in rig.run(2) if a == B], [(12, 0)], 'who is out')
    rig = Rig()
    r = rig.playing()
    rig.put(A, wg.d_stay(SID, RID, KA, False, 2))
    rig.put(B, wg.d_leave(SID, RID, KB))
    eq((r.state, len(r.taken())), (OPEN, 1), 'back, and the other left')

    # the long clock
    rig = Rig(slots=1)
    r = rig.playing()
    rig.run(29 * 1092)
    rig.put(C, wg.d_make(SID, KC, 'C', 1, 1, 'Y', 2))
    eq(r.name, b'FLEET       ', 'a slot wanted at 29 minutes')
    rig.run(2 * 1092)
    rig.put(C, wg.d_make(SID, KC, 'C', 1, 1, 'Y', 2), rnd=0x4440)
    eq((r.name, r.rid), (b'Y           ', 0x4440), '... and past 30')
    rig = Rig()
    r = rig.playing()
    for hour in range(1, 240):
        rig.run(1092)
    eq(r.state, PLAYING, '239 minutes')
    rig.run(1093)
    eq(r.state, wg.NONE, '240 minutes')

    # the local player, and stopping
    rig = Rig(takes=False)
    rig.put(wg.LOCAL, wg.d_make(SID, KA, 'JORGE', 2, 1, 'FLEET', 2), card=False)
    far = wg.address('82.1.2.3', 40000)
    rig.put(far, wg.d_join(SID, RID, KB, 'ANA', 2, 1))
    rig.put(far, wg.d_stay(SID, RID, KB, True, 1))
    rig.put(wg.LOCAL, wg.d_start(SID, RID, KA, 1), TAG, card=False)
    go = {a: d for a, d in rig.run(1)}
    eq((go[wg.LOCAL][18:24], go[far][18:24], go[far][17]), (far, bytes(6), 0),
       'GO names the serving machine by its own source')
    rig.put(far, wg.d_got(SID, RID, KB, 0, TAG))
    rig.put(wg.LOCAL, wg.d_got(SID, RID, KA, 0, TAG), card=False)
    order = []
    for _ in range(30):
        rig.put(wg.LOCAL, wg.d_got(SID, RID, KA, 0, TAG), card=False)
        order += [a for a, d in rig.run(1) if d[3] == wg.RUN]
    eq(order[:7], [far] * 6 + [wg.LOCAL], 'the local player launches last')
    rig = Rig()
    r = rig.started()
    rig.put(C, wg.d_make(SID, KC, 'C', 1, 1, 'Y', 2))
    rig.run(12)
    rig.out = []
    for _ in range(3):
        rig.s.stop_round(keep=r)
    eq([(a, no_of(d)) for a, d in rig.out], [(C, (14, 0))] * 3, 'a server that stops')
    rig.s.stop(keep=r)
    eq([x.state for x in rig.s.rooms[:2]], [STARTING, wg.NONE], '... but for the one starting')

    # the beacon
    rig = Rig()
    for n in range(5):
        rig.put(wg.address('10.7.0.%d' % (50 + n)), wg.d_make(SID, KA, 'J', 2, 1, 'R%d' % n, 2))
    seen = []
    for _ in range(18 * 8):
        rig.run(1)
        seen += [(rig.t, d) for a, d in rig.out if a == wg.BROADCAST]
    eq([d[3] for _, d in seen], [16, 17, 17, 17, 16, 17, 17, 17], 'HERE, then each page')
    eq({b[0] - a[0] for a, b in zip(seen, seen[1:])}, {18}, 'each 18 ticks')
    eq([d[8 + 28 * i + 8:][:2] for _, d in seen[1:4] for i in (0, 1)],
       [b'R0', b'R1', b'R2', b'R3', b'R4', b'\0\0'], 'two rooms a page')
    rig.run(5)
    rig.put(C, wg.d_seek())
    rig.run(1)
    eq(len(rig.out), 1, 'SEEK brings the beacon on')
    rig.put(C, wg.d_seek())
    rig.run(3)
    eq(rig.out, [], 'not twice in 4 ticks')
    rig.run(1)
    eq(len(rig.out), 1, '... and then')
    for page, kind in ((0, 16), (1, 17), (3, 17), (4, 16), (255, 16)):
        rig.put(C, wg.d_seek(page, True))
        eq([d[3] for a, d in rig.run(1) if a == C], [kind], 'page %d by unicast' % page)


def turn():
    """Owed answers, and machines that do not answer ARP."""
    names = [wg.address('10.7.1.%d' % n) for n in range(1, 9)]

    def full():
        rig = Rig()
        for i, a in enumerate(names):
            if i % 2:
                rig.put(a, wg.d_join(SID, 0x5550 + i // 2, KB, 'G', 2, 1))
            else:
                rig.put(a, wg.d_make(SID, KA, 'M', 2, 1, 'R', 2), rnd=0x5550)
        rig.run(20)
        rig.tried = []
        return rig

    def stay(rig, i, a):
        rig.put(a, wg.d_stay(SID, 0x5550 + i // 2, KB if i % 2 else KA, False, 1))

    rig = full()
    rig.dead = set(names[:2])
    got = {a: 0 for a in names}
    for t in range(360):
        for i, a in enumerate(names):
            if t % 18 == i:
                stay(rig, i, a)
        for a, d in rig.run(1):
            got[a] += d[3] == wg.SEAT
    for a in names[2:]:
        ok(got[a] >= 18, 'two dead machines starve the others: %r' % got)
    ticks = [t for t, a, _ in rig.tried if a != wg.BROADCAST]
    eq(max(ticks.count(t) for t in set(ticks)) <= 2, True, 'two sends a tick')

    # a four-entry ARP table: the first send to a stranger to it fails, and
    # its answer is in the table at the next tick, pushing out the oldest
    rig = full()
    table, asked = [], []
    real = rig.send

    def card(a, d):
        if a != wg.BROADCAST and a not in table:
            asked.append(a)
            rig.tried.append((rig.t, a, d))
            return False
        return real(a, d)
    rig.s.send = card
    got = {a: 0 for a in names}
    for t in range(360):
        for i, a in enumerate(names):
            if t % 18 == 0:
                stay(rig, i, a)
        for a, d in rig.run(1):
            got[a] += d[3] == wg.SEAT
        for a in asked:
            if a not in table and a != names[0]:
                table.append(a)
        del table[:-4], asked[:]
    for a in names[1:]:
        ok(got[a] >= 10, 'eight members and four ARP entries: %r' % got)

    # a stranger who never answers ARP does not keep the strangers' place
    rig = full()
    rig.dead = {C}
    rig.put(C, wg.d_seek(0, True))
    rig.run(4)
    rig.put(D, wg.d_seek(0, True))
    eq(rig.kinds(2, D), [wg.HERE], 'the next stranger is answered')
    # four who ask in the same tick, for ever, are all answered: one a tick
    many = [wg.address('10.7.3.%d' % n) for n in range(6)]
    for a in many:
        rig.put(a, wg.d_seek(0, True))
    eq([a for a, _ in rig.run(1)], many[:1], 'one a tick')
    eq([a for a, _ in rig.run(9)], many[1:4], 'four wait')
    rig = Rig(slots=16, sends=8, waiting=32)
    for a in many:
        rig.put(a, wg.d_seek(0, True))
    eq([len(rig.run(1)) for _ in range(3)], [4, 2, 0], 'the Python server, four a tick')


# --- the client, and both together ------------------------------------------

def client():
    out = []
    t = 0
    up = [True]

    def new(**kw):
        del out[:]
        return wg.Client('ANA', lambda a, d: out.append((a, d)) or up[0], **kw)

    def go(c, n):
        nonlocal t
        del out[:]
        for _ in range(n):
            t += 1
            c.tick(t & 0xFFFF)
        return [d[3] for _, d in out]
    here = wg.d_here(SID, 1, 'DEN PC', 1, 8, 1, 1)
    row = wg.d_list(SID, 1, [wg.list_record(RID, 2, 1, 1, 2, 0, 'FLEET', 'JORGE')])

    def seat(gen=1, reason=0, state=0, key=KB):
        return wg.d_seat(SID, RID, state, 2, 2, 1, 'FLEET', [('JORGE', 1), ('ANA', 1)],
                         gen, reason, key)

    def goes(gen=2, tag=TAG, to=A, flags=(False, False)):
        return wg.d_go(SID, RID, KB, tag, 1, 2, 2, *flags, to, gen)

    c = new()
    eq(go(c, 200), [wg.SEEK] * 3, 'SEEK each 91 ticks')
    eq(out[0], (wg.BROADCAST, wg.d_seek()), 'by broadcast')
    c.take(A, here, t)
    eq(go(c, 200), [], 'not once a server is heard')
    go(c, 80)
    eq(c.servers, [], 'a server silent 273 ticks')
    c.connect(A)
    eq([d[6] for _, d in (go(c, 60), out)[1]], [0, 0, 0, 0], 'the typed server, page 0')
    c.take(A, wg.d_here(SID, 7, 'X', 3, 8, 1, 2), t)
    eq([d[6] for _, d in (go(c, 90), out)[1]], [1, 2, 0, 1, 2], 'then its pages')

    # lists
    c = new()
    c.take(A, here, t)
    c.take(A, row, t)
    eq([(r.rid, r.joinable()) for r in c.rows], [(RID, 0)], 'a row')
    for _ in range(3):
        go(c, 200)
        c.take(A, here, t)
    eq(len(c.rows), 1, 'refreshed by any mask that has it')
    c.take(A, wg.d_list(SID, 1, [wg.list_record(RID + 0x100, 9, 1, 1, 4, 0, 'NEW', 'X')]), t)
    eq([(r.rid, r.joinable()) for r in c.rows], [(RID + 0x100, 4)], 'its slot used again')
    c.take(A, wg.d_here(SID, 0, 'X', 0, 8, 1, 0), t)
    eq(c.rows, [], 'its bit clear')
    for i in range(6):
        s = wg.address('10.7.2.%d' % i)
        for p in range(4):
            c.take(s, wg.d_list(SID, 0xFF, [wg.list_record(0x550 + 2 * p + k, 1, 1, 1, 2, 0,
                                                          'N', 'M') for k in (0, 1)]), t)
    eq((len(c.servers), len(c.rows)), (4, 16), 'four servers, sixteen rooms')
    ok(c.lost and c.servers[0].addr == A, 'what does not fit is counted, and nobody pushed out')

    def joined():
        c = new()
        c.take(A, here, t)
        c.take(A, row, t)
        c.join(c.rows[0], KB, t)
        return c

    # ASKING
    c = joined()
    eq(go(c, 90), [wg.JOIN] * 5, 'five times')
    go(c, 2)
    eq((c.state, c.reason), (wg.BROWSE, wg.R_NOREPLY), 'no answer')
    c = joined()
    c.take(A, seat(key=KA), t)
    c.take(B, seat(), t)
    c.take(A, wg.d_no(SID, RID, KA, 2, 3), t)
    eq(c.state, wg.ASKING, 'a SEAT of another key or address')
    c.take(A, wg.d_no(SID, RID, KB, 2, 3), t)
    eq((c.state, c.reason), (wg.BROWSE, 2), 'NO')
    up[0] = False
    c = joined()
    go(c, 3)
    eq(len(out), 3, 'a send that fails: the next two ticks too')
    eq(go(c, 15), [], '... and then it waits')
    up[0] = True

    # Create: on a server heard, and else here
    c = new(local=(wg.LOCAL, 0x77))
    c.make(2, 1, 'R', 2, KB, t)
    go(c, 1)
    eq((out[0][0], out[0][1][4]), (wg.LOCAL, 0x77), 'nobody heard: here')
    for answer in (5, 6, None):
        c = new(local=(wg.LOCAL, 0x77))
        c.take(A, here, t)
        c.make(2, 1, 'R', 2, KB, t)
        go(c, 1)
        eq(out[0][0], A, 'on the server heard')
        if answer:
            c.take(A, wg.d_no(SID, 0x0102, KB, answer, 2), t)
        else:
            go(c, 91)
        go(c, 1)
        eq((c.state, c.server), (wg.ASKING, wg.LOCAL), 'NO %s: here instead' % answer)
    c = new(local=(wg.LOCAL, 0x77))
    c.connect(A)
    c.take(A, here, t)
    c.make(2, 1, 'R', 2, KB, t)
    c.take(A, wg.d_no(SID, 0x0102, KB, 5, 2), t)
    eq((c.state, c.reason), (wg.BROWSE, 5), 'a typed server\'s failure is said')

    # ROOM
    def in_room(**kw):
        c = joined()
        for k, v in kw.items():
            setattr(c, k, v)
        c.take(A, seat(), t)
        eq(c.state, wg.ROOM, 'SEAT')
        return c
    c = in_room()
    eq(go(c, 37), [wg.STAY] * 2, 'STAY each 18 ticks')
    c.set_ready(True, t)
    eq((go(c, 2), out[0][1][12:14]), ([wg.STAY], b'\x01\x01'), 'Ready at once')
    c.take(A, seat(gen=0), t)
    eq(c.gen, 1, 'an older SEAT')
    c.take(A, seat(gen=3, reason=11), t)
    eq((c.gen, c.ready, c.reason), (3, False, 11), 'a newer one clears Ready')
    c.start(t)
    eq(go(c, 18).count(wg.START), 1, 'START')
    c.take(A, wg.d_no(SID, RID, KB, 9, 5), t)
    eq((c.state, c.reason, go(c, 40).count(wg.START)), (wg.ROOM, 9, 0), 'NO for it')
    go(c, 273)
    eq((c.state, c.reason), (wg.BROWSE, wg.R_NOREPLY), '273 ticks without an answer')
    c = in_room()
    c.take(A, wg.d_here(SID ^ 1, 0, 'X', 0, 8, 1, 0), t)
    eq((c.state, c.reason), (wg.BROWSE, 13), 'the server restarted')
    c = in_room()
    c.leave()
    eq(c.state, wg.BROWSE, 'Leave')
    eq([(a, d[3]) for a, d in (go(c, 9), out)[1] if d[3] == wg.LEAVE], [(A, wg.LEAVE)] * 3,
       'LEAVE three times')
    c = in_room()
    del out[:]
    c.close()
    eq([d[3] for _, d in out], [wg.LEAVE] * 3, 'the window closes')

    # ARMED
    tickets_ = []
    c = in_room(arm=lambda s: tickets_.append(s) or 0)
    c.take(A, goes(gen=1), t)
    eq(c.state, wg.ROOM, 'GO of no newer gen')
    c.take(A, goes(), t)
    c.take(A, goes(), t)
    eq((c.state, tickets_), (wg.ARMED, [wg.ticket(1, 2, TAG, A)]), 'the start file, once')
    c.take(A, b'\x57' * 30, t)
    eq(c.state, wg.ARMED, 'the peer\'s frame before our GOT')
    eq(go(c, 19), [wg.GOT] * 3, 'GOT each 9 ticks')
    c.take(A, wg.d_run(SID, RID, KB, TAG ^ 1), t)
    c.take(B, b'\x57' * 30, t)
    c.take(A, b'\x57' * 2, t)
    eq(c.state, wg.ARMED, 'another tag, another address, two bytes')
    c.take(A, b'\x57' * 30, t)
    eq(c.state, wg.AWAY, 'the peer\'s frame is a RUN')
    eq(go(c, 50), [], 'AWAY says nothing')
    t += 40000
    c.back(t & 0xFFFF)
    ok(go(c, 400) == [wg.STAY] * 23 and c.state == wg.ROOM, 'back: it waits without limit')
    c.take(A, seat(gen=2, state=2), t & 0xFFFF)
    eq((c.state, c.seat.state), (wg.ROOM, PLAYING), 'the room is still playing')
    for what, d, why in (('a failed start', seat(gen=3, reason=10), 10),):
        c = in_room()
        c.take(A, goes(), t & 0xFFFF)
        c.take(A, d, t & 0xFFFF)
        eq((c.state, c.reason), (wg.ROOM, why), what)
    c = in_room(arm=lambda s: 10)
    c.take(A, goes(), t & 0xFFFF)
    go(c, 1)
    eq(out[0][1][12], 10, 'a start file that cannot be written')
    c.take(A, b'\x57' * 30, t & 0xFFFF)
    c.take(A, wg.d_run(SID, RID, KB, TAG), t & 0xFFFF)
    eq(c.state, wg.ARMED, '... launches nothing')
    c = in_room()
    c.take(C, goes(), t & 0xFFFF)
    eq(c.state, wg.ROOM, 'GO from another address')
    c.take(A, goes(to=bytes(6), flags=(False, True)), t & 0xFFFF)
    eq(c.ticket, wg.ticket(1, 2, TAG, A), 'zeros: where GO came from')
    go(c, 1091)
    eq(c.state, wg.ARMED, '1,091 ticks')
    go(c, 1)
    eq((c.state, c.reason), (wg.BROWSE, wg.R_NOREPLY), '1,092 ticks without a GO')
    c = in_room()
    c.take(A, wg.d_go(SID, RID, KB, TAG, 0, 2, 2, True, False, bytes(6), 2), t & 0xFFFF)
    eq((c.peer, c.ticket[8:]), (None, '0' * 12), 'listen')


def stalled():
    """A machine that keeps a room is held up for 15 seconds and more."""
    c = wg.Clock(65530)
    eq([c(x) for x in (65530, 2, 38, 75, 400, 400, 300)], [0, 8, 44, 80, 116, 116, 152],
       'at most 36 between two looks, across the wrap and an hour')
    for gap in (280, 30000):
        ring, out = deque(), []
        s = wg.Server(SID, 'PC', lambda a, d: (ring.append((1, d)) if a == wg.LOCAL
                                               else out.append((a, d))) or True, takes=True)
        me = wg.Client('ME', lambda a, d: (ring.append((0, d)) if a == wg.LOCAL
                                           else out.append((a, d))) or True, local=(wg.LOCAL, SID))
        clock, real = wg.Clock(), 0

        def tick(n, guest=None):
            # the core's order (wg_service): the card, the ring, the server, the client, the ring
            nonlocal real
            for _ in range(n):
                real += 1
                t = clock(real)
                if guest:
                    s.take(B, guest, t, RID)
                for turn in (1, 0):
                    while ring:
                        mine, d = ring.popleft()
                        if mine:
                            me.take(wg.LOCAL, d, t, False)
                        else:
                            s.take(wg.LOCAL, d, t, RID, False)
                    if turn:
                        s.tick(t)
                        me.tick(t)
        tick(1)
        me.make(2, 1, 'ROOM', 2, KA, clock(real))
        tick(30)
        tick(1, wg.d_join(SID, RID, KB, 'ANA', 2, 1))
        tick(100, wg.d_stay(SID, RID, KB, True, 1))
        eq((me.state, len(s.rooms[0].taken())), (wg.ROOM, 2), 'the room')
        real += gap
        tick(30, wg.d_stay(SID, RID, KB, True, 1))
        eq((s.rooms[0].state, me.state, len(s.rooms[0].taken())), (OPEN, wg.ROOM, 2),
           'held up for %d ticks, nobody was silent' % gap)
        tick(300, wg.d_stay(SID, RID, KB, True, 1))
        tick(290)
        eq(len(s.rooms[0].taken()), 1, '... and one who then is, goes')


class Lan:
    """Machines and a server on one wire that loses, doubles and reorders."""

    def __init__(self, rnd, loss, server, **kw):
        self.r, self.loss, self.t = rnd, loss, 0
        self.at, self.air = {}, []
        self.home = server
        self.s = wg.Server(SID, 'PC', self.sender(server), **kw)

    def sender(self, me):
        def send(to, data):
            for _ in range(self.r.choice((1, 1, 1, 2))):
                if self.r.random() >= self.loss:
                    self.air.append((self.t + self.r.randrange(3), me, to, data))
            return True
        return send

    def add(self, addr, nick):
        c = self.at[addr] = wg.Client(nick, self.sender(addr))
        c.drawn = lambda: bytes(self.r.randrange(256) for _ in range(4))
        return c

    def step(self, n=1):
        for _ in range(n):
            self.t += 1
            now = [x for x in self.air if x[0] < self.t]
            self.air = [x for x in self.air if x[0] >= self.t]
            self.r.shuffle(now)
            for _, me, to, data in now:
                if to in (self.home, wg.BROADCAST) and me != self.home:
                    if data[0] == wg.MAGIC:
                        self.s.take(me, data, self.t & 0xFFFF, self.r.randrange(65536))
                    else:
                        self.s.relay(me, data, self.t & 0xFFFF)
                for a, c in self.at.items():
                    if a != me and to in (a, wg.BROADCAST):
                        c.take(me, data, self.t & 0xFFFF)
            self.s.tick(self.t & 0xFFFF)
            for c in self.at.values():
                c.tick(self.t & 0xFFFF)

    def until(self, what, cond, most=3000):
        for _ in range(most):
            if cond():
                return
            self.step()
        raise AssertionError('%s: never, %r' % (what, [
            (c.state, c.reason) for c in self.at.values()]))


def network():
    """Two to four machines from nothing to a match and back, a fifth of it lost."""
    for seed in range(60):
        rnd = random.Random(seed)
        n = rnd.choice((2, 2, 3, 4))
        game = 3 if n > 2 else 2
        lan = Lan(rnd, 0.2, wg.address('10.7.0.1'), slots=8)
        who = [lan.add(wg.address('10.7.0.%d' % (20 + i)), 'P%d' % i) for i in range(n)]
        lan.t = rnd.randrange(65536)
        lan.until('the server is seen', lambda: all(c.servers for c in who))
        who[0].make(game, 1, 'ROOM', n, who[0].drawn(), lan.t & 0xFFFF)
        lan.until('the room is made', lambda: who[0].state == wg.ROOM)
        for c in who[1:]:
            lan.until('the room is seen', lambda: c.rows)
            while c.state != wg.ROOM:
                if c.state == wg.BROWSE:
                    c.join(c.rows[0], c.drawn(), lan.t & 0xFFFF)
                lan.step()
        for match in range(2):
            def launched():
                return all(c.state == wg.AWAY for c in who)
            tries = 0
            while not launched():
                tries += 1
                ok(tries < 4000, 'seed %d: never launched' % seed)
                for c in who[1:]:
                    if c.state == wg.ROOM and not c.ready and not c.patient:
                        c.set_ready(True, lan.t & 0xFFFF)
                if who[0].state == wg.ROOM and who[0].starting.next is None:
                    who[0].start(lan.t & 0xFFFF)
                lan.step()
            t = [wg.parse_ticket(c.ticket) for c in who]
            eq([x[0] for x in t], list(range(n)), 'seats')
            eq(len({x[1:3] for x in t}), 1, 'one tag, one number')
            first = wg.address('10.7.0.20')
            eq([x[3] for x in t[1:]], [first] * (n - 1), 'all link to seat 0')
            eq(t[0][3], wg.address('10.7.0.21') if n == 2 else bytes(6), 'seat 0')
            lan.step(600)
            for c in who:
                c.back(lan.t & 0xFFFF)
            lan.until('all are back', lambda: lan.s.live_rooms()[0].state == OPEN
                      and all(c.seat and c.seat.state == OPEN for c in who))
        who[0].leave()
        lan.until('the maker has left', lambda: all(c.state == wg.BROWSE for c in who))
        lan.until('the room is gone', lambda: not any(c.rows for c in who))


# --- the relay --------------------------------------------------------------

def relay():
    home = wg.address('82.9.9.9', 40001), wg.address('82.9.9.9', 40002)
    cases = [  # two addresses, and how --relay auto, always, never and os8088 start them
        ((A, B), ('direct', 'relayed', 'direct', 'direct')),
        (home, ('relayed', 'relayed', 'direct', 15)),
        ((A, wg.address('10.7.1.21')), ('relayed', 'relayed', 'direct', 15)),
        ((A, wg.address('10.7.0.21', 40000)), ('relayed', 'relayed', 'direct', 15))]

    def begin(mode, addrs, game=2, seats=2):
        rig = Rig(relay=mode, slots=16)
        rig.put(addrs[0], wg.d_make(SID, KA, 'A', game, 1, 'R', seats))
        for a, k in zip(addrs[1:], (KB, KC, KD)):
            rig.put(a, wg.d_join(SID, RID, k, 'B', game, 1))
            rig.put(a, wg.d_stay(SID, RID, k, True, 1))
        rig.run(20)
        rig.put(addrs[0], wg.d_start(SID, RID, KA, 1), TAG)
        rig.out = rig.run(4)
        return rig
    for addrs, want in cases:
        for mode, w in zip(('auto', 'always', 'never', None), want):
            rig = begin(mode, addrs)
            got = {a: d for a, d in rig.out if d[3] in (wg.GO, wg.NO)}
            if w == 15:
                eq(no_of(got[addrs[0]]), (15, 5), 'too far apart')
                continue
            eq([got[a][17] for a in addrs], [2 if w == 'relayed' else 0] * 2, (mode, w))
            eq([got[a][18:24] for a in addrs],
               [bytes(6)] * 2 if w == 'relayed' else [addrs[1], addrs[0]], (mode, w))
    for mode in ('auto', 'always', 'never', None):
        rig = begin(mode, (A, B, home[0]), 3, 4)
        eq([no_of(d) for a, d in rig.out if d[3] == wg.NO], [(15, 5)], 'three, and one far')
        rig = begin(mode, (A, B, C), 3, 4)
        go = {a: d for a, d in rig.out if d[3] == wg.GO}
        eq([(go[a][14], go[a][15], go[a][17], go[a][18:24]) for a in (A, B, C)],
           [(0, 3, 1, bytes(6)), (1, 3, 0, A), (2, 3, 0, A)], 'three, near')

    def match(addrs=home):
        rig = begin('auto', addrs)
        rig.s.relay(addrs[0], b'early', rig.t)
        rig.out = []
        for a, k in zip(addrs, (KA, KB)):
            rig.put(a, wg.d_got(SID, RID, k, 0, TAG))
        eq(rig.s.rooms[0].state, PLAYING, 'the relayed match')
        rig.run(40)
        return rig

    def passed(rig, src, data=b'\x57' * 30):
        rig.out = []
        rig.s.relay(src, data, rig.t & 0xFFFF)
        return rig.out
    frame = b'\x57' * 30
    rig = match()
    eq(passed(rig, home[0]), [(home[1], frame)], 'one way')
    eq(passed(rig, home[1]), [(home[0], frame)], 'the other')
    for bad in (b'', b'ab', b'x' * 65, wg.d_seek(), b'\xb7' + b'x' * 20):
        eq(passed(rig, home[0], bad), [], 'not a game\'s: %d bytes' % len(bad))
    for good in (b'abc', b'x' * 64):
        eq(passed(rig, home[0], good), [(home[1], good)], '%d bytes' % len(good))
    eq(passed(rig, wg.address('82.9.9.9', 40003)), [], 'a new port that either could have')
    eq(passed(rig, wg.address('82.9.9.8', 40001)), [], 'an address nobody has')
    # the rate
    rig = match()
    n = 0
    for _ in range(182):
        rig.run(1)
        for _ in range(10):
            n += len(passed(rig, home[0]))
    ok(380 <= n <= 400, 'at most 40 a second: %d in ten' % n)
    eq(len(passed(rig, home[1])), 1, 'each way has its own')
    # a renumbered port
    two = (wg.address('82.9.9.9', 40001), wg.address('93.1.1.1', 50001))
    rig = match(two)
    moved = wg.address('93.1.1.1', 50777)
    eq(passed(rig, two[1]), [(two[0], frame)], 'heard from his own port')
    rig.run(90)
    eq(passed(rig, moved), [], 'a new port while he is heard from the old')
    rig.run(1)
    eq(passed(rig, moved), [(two[0], frame)], 'its new port is taken')
    eq(passed(rig, two[0]), [(moved, frame)], '... and answered')
    eq(passed(rig, wg.address('93.1.1.2', 50001)), [], '... no other machine\'s')
    rig.put(moved, wg.d_stay(SID, RID, KB, False, 2))
    eq([(m.addr, m.state) for m in rig.s.rooms[0].members[:2]], [(two[0], 3), (moved, 1)],
       '... and he comes back to the room from it')
    # somebody else in his house, whose own game never stops sending
    rig = match(two)
    other = wg.address('82.9.9.9', 40002)
    eq(passed(rig, other), [], 'another port beside one that is heard')
    rig.run(100)                        # (his game is a long time loading)
    passed(rig, other)
    eq(passed(rig, two[0]), [(two[1], frame)], 'his own port is his again at once')
    eq(passed(rig, other), [], '... and the other\'s is nobody\'s')
    eq(passed(rig, two[1]), [(two[0], frame)], '... and he is answered')
    rig.run(100)
    passed(rig, other)
    rig.put(two[0], wg.d_stay(SID, RID, KA, False, 2))
    eq(rig.s.rooms[0].members[0].state, 1, '... and he has his seat to come back to')
    eq(passed(rig, two[1]), [(two[0], frame)], '... where he was')
    # a match longer than the long clock lives on what it passes
    rig = match(two)
    for _ in range(250):
        rig.run(1092)
        eq(len(passed(rig, two[1])), 1, 'after %d minutes' % (rig.t // 1092))
    # a direct room passes nothing
    rig = Rig(relay='auto')
    rig.playing()
    eq(passed(rig, B), [], 'a direct room')
    eq(passed(rig, wg.address('10.7.0.21', 4000)), [], '... nor from a new port')
    eq(rig.s.rooms[0].members[1].addr, B, '... which is not recorded')


# --- hostile ----------------------------------------------------------------

def hostile(count=100000):
    rnd = random.Random(155)
    rig = Rig(slots=16, relay='auto', sends=8, waiting=32)
    srcs = [wg.address('10.7.0.%d' % n) for n in range(1, 12)] + [
        wg.address('82.9.9.9', 40000 + n) for n in range(4)] + [
        wg.address('0.0.0.0', 9), wg.address('255.255.255.255'), wg.address('224.0.0.1')]
    keys = [KA, KB, KC]
    took = dict.fromkeys(range(1, 8), 0)
    states = set()

    def build():
        r = rnd.choice(rig.s.rooms)
        rid = r.rid if rnd.random() < .9 else rnd.randrange(65536)
        m = rnd.choice(r.taken() or [None])
        src, key = (m.addr, m.key) if m and rnd.random() < .8 else (rnd.choice(srcs),
                                                                   rnd.choice(keys))
        sid = SID if rnd.random() < .97 else rnd.randrange(65536)
        gen = r.gen if rnd.random() < .9 else rnd.randrange(256)
        k = rnd.choice((1, 2, 3, 3, 4, 4, 4, 5, 5, 6, 7, 7, 7, 7))
        game = r.game if r.game and rnd.random() < .9 else rnd.randrange(256)
        if k in (2, 3):
            src, key = rnd.choice(srcs), rnd.choice(keys)
        return src, {
            1: lambda: wg.d_seek(rnd.randrange(12), rnd.random() < .5),
            2: lambda: wg.d_make(sid, key, 'N', rnd.randrange(7), 1, 'R', rnd.randrange(2, 5)),
            3: lambda: wg.d_join(sid, rid, key, 'N', game, 1),
            4: lambda: wg.d_stay(sid, rid, key, rnd.random() < .9, gen),
            5: lambda: wg.d_start(sid, rid, key, gen),
            6: lambda: wg.d_leave(sid, rid, key),
            7: lambda: wg.d_got(sid, rid, key, 0 if rnd.random() < .9 else rnd.randrange(256),
                                r.tag)}[k]()
    for n in range(count):
        src, d = build()
        how = rnd.random()
        if how < .5:                    # damaged, cut, stretched, or noise
            b = bytearray(d)
            for _ in range(rnd.randrange(1, 5)):
                b[rnd.randrange(len(b))] = rnd.randrange(256)
            if how < .15:
                b = b[:rnd.randrange(len(b) + 1)]
            elif how < .2:
                b += bytes(rnd.randrange(1, 80))
            elif how < .25:
                b = bytearray(rnd.randbytes(rnd.randrange(0, 90)))
            d = bytes(b)
        known = {m.addr for r in rig.s.rooms for m in r.members if m.state}
        bad = rig.s.bad, rig.s.dropped
        if d[:1] and d[0] != wg.MAGIC:
            rig.out = []
            rig.s.relay(src, d, rig.t & 0xFFFF)
            ok(all(x == d and a != src for a, x in rig.out), 'the relay changed a datagram')
        owing = len(rig.s.strangers)
        rig.put(src, d, rnd.randrange(65536))
        if (rig.s.bad, rig.s.dropped) == bad:
            took[d[3]] += 1
        if len(rig.s.strangers) > owing:
            a, what = rig.s.strangers[-1]
            reply = what if isinstance(what, bytes) else rig.s.page(what)
            ok(a == src and len(reply) <= len(d), 'a stranger is sent more than he sent')
        if n % 3 == 0:
            for a, x in rig.run(1 if rnd.random() < .97 else rnd.randrange(1, 30)):
                ok(a[0] and a[0] < 224, 'an answer to nobody')
                eq(len(x), wg.LENGTH.get(x[3]), 'what it sends')
                wg.fields(wg.envelope(x, wg.TO_CLIENT), x)
        for r in rig.s.rooms:
            states.add(r.state)
            if r.live():
                ok(r.members[0].state and r.game in wg.GAMES, 'a room without its maker')
                ok(2 <= r.seats <= wg.GAMES[r.game][2] and len(r.taken()) <= r.seats, 'seats')
                ok(r.rid & 15 == r.slot and r.rid >> 4, 'rid')
                ok(all(0x20 <= c <= 0x7E for c in r.name), 'a name')
        held = [m.addr for r in rig.s.live_rooms() for m in r.taken()]
        eq(len(held), len(set(held)), 'one seat an address')
    ok(all(took.values()), 'a type that never got through: %r' % took)
    ok({OPEN, STARTING, PLAYING, CLOSING, wg.NONE} <= states, 'a state never reached')
    ok(rig.s.bad > count // 5, 'the damage was not damage')

    # the client, against the same noise
    for seed in range(20):
        c = wg.Client('ANA', lambda a, d: len(d) in (16, 64) or ok(False, 'sent'))
        rnd = random.Random(seed)
        for n in range(1500):
            t = n // 2
            if c.state == wg.BROWSE and c.rows:
                c.join(rnd.choice(c.rows), KB, t)
            if c.state == wg.AWAY:
                c.back(t)
            rid = c.rid or RID
            d = bytearray(rnd.choice((
                wg.d_here(SID, 1, 'X', 1, 8, 1, 1),
                wg.d_list(SID, 1, [wg.list_record(RID, 2, 1, 1, 2, 0, 'F', 'J')]),
                wg.d_seat(SID, rid, 0, 2, 2, 1, 'F', [('J', 1), ('A', 1)], c.gen or 1, 0, KB),
                wg.d_no(SID, rid, KB, 9, 5), wg.d_run(SID, rid, KB, c.tag),
                wg.d_go(SID, rid, KB, 7, 1, 2, 2, False, False, A, c.gen + 1 & 255))))
            if rnd.random() < .5:
                for _ in range(rnd.randrange(1, 4)):
                    d[rnd.randrange(len(d))] = rnd.randrange(256)
            c.take(A, bytes(d[:rnd.choice((len(d),) * 9 + (rnd.randrange(65),))]), t)
            c.tick(t)
            ok(len(c.rows) <= 16 and len(c.servers) <= 4, 'the lists')
            ok(c.ticket is None or wg.parse_ticket(c.ticket), 'a ticket no game would read')


# --- the program itself -----------------------------------------------------

def process():
    def udp():
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind(('127.0.0.1', 0))
        s.setblocking(False)
        return s
    srv = subprocess.Popen(
        [sys.executable, str(Path(wg.__file__).with_name('wiregames_server.py')), '--bind',
         '127.0.0.1', '--port', '0', '--no-beacon', '--name', 'TEST'],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    socks = []
    try:
        line = srv.stdout.readline()
        m = re.search(r'"TEST" at 127\.0\.0\.1 port (\d+), relay auto', line)
        ok(m, 'the first line: %r' % line)
        home = wg.address('127.0.0.1', int(m[1]))
        began = time.monotonic()
        cs = []
        for n in ('JORGE', 'ANA'):
            s = udp()
            socks.append(s)
            c = wg.Client(n, lambda a, d, s=s: s.sendto(d, wg.unaddress(a)) > 0)
            c.connect(home)
            cs.append(c)
        games = [[], []]

        def until(what, cond):
            end = time.monotonic() + 15     # host: a real server process, no guest
            while not cond():
                ok(time.monotonic() < end, 'the process: %s' % what)    # host: as above
                select.select(socks, [], [], 0.02)
                t = int((time.monotonic() - began) * wg.TICK_HZ) & 0xFFFF
                for s, c, g in zip(socks, cs, games):
                    try:
                        while True:
                            d, a = s.recvfrom(2048)
                            if c.state == wg.AWAY:
                                g.append((wg.address(*a), d))
                            else:
                                c.take(wg.address(*a), d, t)
                    except BlockingIOError:
                        pass
                    c.tick(t)
            return int((time.monotonic() - began) * wg.TICK_HZ) & 0xFFFF
        a, b = cs
        t = until('HERE', lambda: a.servers and b.servers)
        a.make(2, 1, 'FLEET', 2, KA, t)
        until('the room', lambda: a.state == wg.ROOM)
        t = until('the list', lambda: b.rows)
        eq(b.rows[0].name, b'FLEET       ', 'its name')
        b.join(b.rows[0], KB, t)
        t = until('the seat', lambda: b.state == wg.ROOM)
        b.set_ready(True, t)
        t = until('ready', lambda: a.seat and a.seat.members[1][1] == wg.M_READY)
        a.start(t)
        until('the launch', lambda: a.state == wg.AWAY and b.state == wg.AWAY)
        for c, seat in ((a, 0), (b, 1)):
            x = wg.parse_ticket(c.ticket)
            eq((x[0], x[3]), (seat, home), 'one machine, two ports: relayed')
        frame = bytes(range(64))
        socks[0].sendto(frame, wg.unaddress(home))
        until('a frame passed', lambda: (home, frame) in games[1])
        srv.send_signal(signal.SIGTERM)
        until('NO 14', lambda: any(d[3] == wg.NO and no_of(d) == (14, 0) for _, d in games[0]))
        eq(srv.wait(10), 0, 'its exit')
        ok('1 game datagrams passed' in srv.stdout.read(), 'its last line')
    finally:
        if srv.poll() is None:
            srv.kill()
            srv.wait()
        srv.stdout.close()
        for s in socks:
            s.close()


ALL = (vectors, formats, tickets, rooms, turn, client, stalled, network, relay, hostile, process)


def main():
    want = sys.argv[1:]
    if set(want) - {f.__name__ for f in ALL}:
        sys.exit(__doc__)
    failed = 0
    for f in ALL:
        if want and f.__name__ not in want:
            continue
        t = time.monotonic()
        try:
            f()
            print('ok    %-8s %5.1f s' % (f.__name__, time.monotonic() - t), flush=True)
        except AssertionError as e:
            failed += 1
            print('FAIL  %-8s %s' % (f.__name__, e), flush=True)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
