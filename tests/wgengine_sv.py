#!/usr/bin/env python3
"""WireGames' server half beside its model, on the host (SPEC.md 155.4, 155.12).

    wgengine_sv.py [--seed N] [--steps N]     scripted rooms, then the fuzz
    wgengine_sv.py --red                      broken copies, each of which must fail

apps/wiregames/wgserv.inc calls nothing of the OS, so it is assembled here with
wgproto.inc and wgwire.inc alone and run under Unicorn. tools/wgproto.py's Server
is given the same datagrams, ticks, random words and failing sends. After every
call the two must have sent the same bytes to the same addresses in the same
order, and hold the same rooms, turn, strangers and beacon. SS is another segment,
AX and CX come back spoiled from a send, and a write outside the file's own bss
and the stack fails.
"""
import argparse
from pathlib import Path
import random
import re
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools')]
import wgproto as wg                                            # noqa: E402
import unicorn as U                                             # noqa: E402
import unicorn.x86_const as X                                   # noqa: E402

HOST = '''
    cpu 8086
    org 0
    [map symbols %s]
%%include "wgproto.inc"
    nop                         ; (no entry at 0)
wg_svsend:
    ret
%%include "wgwire.inc"
%%include "wgserv.inc"
os88_image_end:
host_bss    equ WGB
host_dw:    dw WGB
'''
SEG, STACK, SP0 = 0x2000, 0x8000, 0xFF00
DGRAM, FROM, BACK = 0xE000, 0xE100, 0xFFF0
AX, BX, CX, DX, SI, DI, BP = (getattr(X, 'UC_X86_REG_' + r)
                              for r in ('AX', 'BX', 'CX', 'DX', 'SI', 'DI', 'BP'))
OWES = ((1, wg.NO), (2, wg.GO), (4, wg.RUN), (8, wg.SEAT))


class Wrong(AssertionError):
    pass


def ok(cond, what):
    if not cond:
        raise Wrong(what)


class Model(wg.Server):
    """155.6 drops a source whose FIRST byte is 0; the model only 0.0.0.0."""

    def take(self, src, data, tick, rnd, card=True):
        if card and not src[0]:
            self.dropped += 1
            return
        super().take(src, data, tick, rnd, card)


class Half:
    """wgserv.inc, assembled and running."""

    def __init__(self, source=None):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            if source is not None:
                (tmp / 'wgserv.inc').write_text(source)
            (tmp / 'host.asm').write_text(HOST % (tmp / 'map'))
            made = subprocess.run(['nasm', '-f', 'bin', '-w+error', '-I', '%s/' % tmp, '-I',
                            '%s/apps/wiregames/' % ROOT, '-o', str(tmp / 'bin'),
                            str(tmp / 'host.asm')], stderr=subprocess.PIPE, text=True)
            if made.returncode:
                sys.exit('wgengine_sv: wgserv.inc does not assemble\n' + made.stderr[:1500])
            self.image = (tmp / 'bin').read_bytes()
            self.sym = {m[2]: int(m[1], 16) for m in re.finditer(
                r'^ *[0-9A-F]+ +([0-9A-F]+) +(\S+)$', (tmp / 'map').read_text(), re.M)}
        # (an equate is not in the map: the file's own text has the offsets)
        text = (source or (ROOT / 'apps/wiregames/wgserv.inc').read_text())
        proto = (ROOT / 'apps/wiregames/wgproto.inc').read_text()
        self.at, where = {}, len(self.image) - 2
        names = {}
        for m in re.finditer(r'^(\w+)\s+equ\s+([^;\n]+)', proto + text, re.M):
            try:
                names[m[1]] = eval(m[2], {}, names)
            except (NameError, SyntaxError):
                pass
        for m in re.finditer(r'^    WGV (\w+), ([^;\n]+)', text, re.M):
            self.at[m[1]] = where
            where += eval(m[2], {}, names)
        self.bss = (len(self.image) - 2, where)
        ok(where - self.bss[0] == struct.unpack('<H', self.image[-2:])[0], 'the bss is misread')
        self.n = names
        self.low = SP0
        self.replies, self.sent, self.stray = [], [], None
        u = self.u = U.Uc(U.UC_ARCH_X86, U.UC_MODE_16)
        u.mem_map(0, 0x100000)
        u.mem_write(SEG << 4, self.image[:-2])
        send = (SEG << 4) + self.sym['wg_svsend']
        u.hook_add(U.UC_HOOK_CODE, self._send, None, send, send)
        base = SEG << 4
        for a, b in ((0, base + self.bss[0] - 1), (base + self.bss[1], (STACK << 4) + 0x7FFF),
                     ((STACK << 4) + SP0, 0xFFFFF)):
            u.hook_add(U.UC_HOOK_MEM_WRITE, self._stray, None, a, b)

    def _stray(self, u, kind, at, size, value, _):
        if self.stray is None:
            self.stray = '%05X written from %04X' % (at, u.reg_read(X.UC_X86_REG_IP))

    def _send(self, u, at, size, _):
        cx = u.reg_read(CX)
        self.low = min(self.low, u.reg_read(X.UC_X86_REG_SP))
        self.sent.append((self.read(u.reg_read(DI), 6), self.read(u.reg_read(SI), cx)))
        good = self.replies() if callable(self.replies) else \
            self.replies.pop(0) if self.replies else True
        flags = u.reg_read(X.UC_X86_REG_EFLAGS)
        u.reg_write(X.UC_X86_REG_EFLAGS, flags & ~1 if good else flags | 1)
        u.reg_write(AX, 0xDEAD)
        u.reg_write(CX, 0xFEED)

    def read(self, at, n):
        return bytes(self.u.mem_read((SEG << 4) + at, n))

    def write(self, at, b):
        self.u.mem_write((SEG << 4) + at, bytes(b))

    def byte(self, name):
        return self.read(self.at[name], 1)[0]

    def word(self, name):
        return struct.unpack('<H', self.read(self.at[name], 2))[0]

    def call(self, name, replies=(), **regs):
        u = self.u
        # replies: does each send succeed? A list of answers, or what to ask
        self.replies, self.sent, self.stray = replies, [], None
        for r in (X.UC_X86_REG_CS, X.UC_X86_REG_DS, X.UC_X86_REG_ES):
            u.reg_write(r, SEG)
        u.reg_write(X.UC_X86_REG_SS, STACK)
        u.reg_write(X.UC_X86_REG_SP, SP0 - 2)
        u.mem_write((STACK << 4) + SP0 - 2, struct.pack('<H', BACK))
        u.reg_write(X.UC_X86_REG_EFLAGS, 2)
        for r, k in ((AX, 'ax'), (BX, 'bx'), (CX, 'cx'), (DX, 'dx'), (SI, 'si'), (DI, 'di'),
                     (BP, 'bp')):
            u.reg_write(r, regs.get(k, 0x5AA5))
        try:
            u.emu_start((SEG << 4) + self.sym[name], (SEG << 4) + BACK, count=200000)
        except U.UcError as e:
            raise Wrong('%s: %s' % (name, e))
        ok(u.reg_read(X.UC_X86_REG_IP) == BACK and u.reg_read(X.UC_X86_REG_SP) == SP0,
           name + ' did not return')
        ok(self.stray is None, '%s: %s' % (name, self.stray))
        ok(u.reg_read(BP) == 0x5AA5 and u.reg_read(X.UC_X86_REG_DS) == SEG
           and u.reg_read(X.UC_X86_REG_ES) == SEG and not u.reg_read(X.UC_X86_REG_EFLAGS) & 0x400,
           name + ' spoils BP, a segment or DF')
        return u.reg_read(AX)

    # its tables, in the shape of `shape` below
    def rooms(self):
        n, out = self.n, []
        size, msize = n['RM_SIZE'], n['MB_SIZE']
        blob = self.read(self.at['sv_rooms'], size * wg.WG_ROOMS)
        for at in range(0, len(blob), size):
            b = blob[at:at + size]
            rid, state, reason, game, rev, seats, gen = struct.unpack_from('<HBBBBBB', b)
            if not rid:
                out.append(None)
                continue
            tag, since, rnd = struct.unpack_from('<HHH', b, n['RM_TAG'])
            runs, idle = b[n['RM_RUNS']], b[n['RM_IDLE']]
            members = []
            for i in range(4):
                m = b[n['RM_MEMB'] + i * msize:][:msize]
                if not m[8]:
                    ok(not any(m), 'an empty seat that is not zeros')
                    members.append(None)
                    continue
                owes = m[9]
                heard, seat_at = struct.unpack_from('<HH', m, n['MB_HEARD'])
                members.append((m[:8], m[8], m[10:14], m[14:20], heard,
                                seat_at if owes & n['OW_TIMED'] else None, bool(owes & n['OW_GOT']),
                                owes & 15, tuple(m[24:26]) if owes & 1 else None))
            out.append(self.keep(rid, state, reason, game, rev, seats, gen, tag, b[8:20], since,
                                 rnd, runs, idle, members))
        return out

    @staticmethod
    def keep(rid, state, reason, game, rev, seats, gen, tag, name, since, rnd, runs, idle, members):
        """What means something in this state."""
        return (rid, state, reason, game, rev, seats, gen, tag, name,
                since if state in (wg.STARTING, wg.CLOSING) else None,
                rnd if state == wg.STARTING or state == wg.PLAYING and runs else None,
                runs, idle, members)


class Pair:
    """The model and the half, told the same and compared."""

    def __init__(self, sid=0xBEEF, takes=True, name='DEN PC', source=None, half=None):
        self.half = half or Half(source)
        self.half.write(self.half.bss[0], bytes(self.half.bss[1] - self.half.bss[0]))
        self.log, self.dead, self.fails = [], set(), lambda: False
        self.s = Model(sid, name, self._send, takes=takes)
        self.half.write(self.half.at['sv_takes'], [takes])
        self.half.write(self.half.at['sv_name'], wg.text(name, 12))
        self.half.call('sv_init', ax=sid)
        self.t, self.noise = 0, random.Random(1)
        self.kinds, self.whys = {}, set()
        self.same('sv_init')

    def _send(self, addr, data):
        good = addr not in self.dead and not self.fails()
        self.log.append((addr, data, good))
        return good

    def takes(self, on):
        self.s.takes = on
        self.half.write(self.half.at['sv_takes'], [on])

    def put(self, src, data, rnd=0x5A30, card=True):
        self.log = []
        self.s.take(src, data, self.t, rnd, card)
        h = self.half
        h.write(DGRAM, data + self.noise.randbytes(80 - len(data)))
        h.write(FROM, src)
        h.call('sv_take', [g for _, _, g in self.log], ax=rnd, bx=FROM, cx=len(data),
               dx=self.t, si=DGRAM, di=int(card))
        self.same('sv_take %s from %s' % (data.hex(), src.hex()))

    def tick(self, n=1, step=1):
        out = []
        for _ in range(n):
            self.t = self.t + step & 0xFFFF
            self.log = []
            self.s.tick(self.t)
            self.half.call('sv_tick', [g for _, _, g in self.log], dx=self.t)
            self.same('sv_tick %d' % self.t)
            out += [(a, d) for a, d, g in self.log if g and a != wg.BROADCAST]
        return out

    def other(self, name, keep=None):
        """sv_stopround, sv_stop, sv_resume, sv_others. keep: a slot."""
        room = None if keep is None else self.s.rooms[keep]
        self.log = []
        want = None
        if name == 'sv_stopround':
            self.s.stop_round(room)
        elif name == 'sv_stop':
            self.s.stop(room)
        elif name == 'sv_resume':
            self.s.resume(self.t)
        else:
            want = sum(r is not room for r in self.s.live_rooms())
        al = 0xFF if keep is None else keep
        got = self.half.call(name, [g for _, _, g in self.log], ax=0x7700 | al, dx=self.t)
        ok(want is None or got == want, '%s: %r, not %r' % (name, got, want))
        self.same('%s, keep %r' % (name, keep))

    def same(self, what):
        h, s = self.half, self.s
        want = [(a, d) for a, d, _ in self.log]
        for _, d in want:
            self.kinds[d[3]] = self.kinds.get(d[3], 0) + 1
            if d[3] == wg.NO:
                self.whys.add((d[12], d[13]))
        if h.sent != want:
            raise Wrong('%s\n  sent   %s\n  wanted %s' % (what, *(
                ' / '.join('%s:%s' % (a.hex(), d.hex()) for a, d in x) for x in (h.sent, want))))
        mine = h.rooms()
        for i, r in enumerate(s.rooms):
            room = None if r.state == wg.NONE else h.keep(
                r.rid, r.state, r.reason, r.game, r.rev, r.seats, r.gen, r.tag, r.name, r.at,
                r.go_at if r.state == wg.STARTING else r.run_at, r.runs, r.idle,
                [None if not m.state else (
                    m.nick, m.state, m.key, m.addr, m.heard, m.seat_at, m.got,
                    sum(b for b, k in OWES if k in m.owes), m.owes.get(wg.NO))
                 for m in r.members])
            if mine[i] != room:
                raise Wrong('%s: room %d\n  is     %r\n  wanted %r' % (what, i, mine[i], room))
        n = h.byte('sv_sn')
        blob = h.read(h.at['sv_strs'], 16 * min(n, 4))
        line = []
        for at in range(0, len(blob), 16):
            e = blob[at:at + 16]
            sid, w = struct.unpack_from('<HH', e, 8)
            line.append((e[:6], wg.d_no(sid, w, e[12:16], e[6], e[7]) if e[6] else e[7]))
        got = (n, line, h.word('sv_sid'), h.byte('sv_turn'), h.byte('sv_tries'),
               h.byte('sv_page1'), bool(h.byte('sv_seek')),
               h.word('sv_beatat') if h.byte('sv_beaten') else None,
               h.word('sv_minat') if h.byte('sv_ran') else None,
               h.word('sv_bad'), bool(h.byte('sv_other')))
        want = (len(s.strangers), list(s.strangers), s.sid, s.turn, s.tries, s.beat_page, s.seek,
                s.beat_at, s.minute_at, (s.bad + s.dropped) & 0xFFFF, s.other_version)
        if got != want:
            raise Wrong('%s: strangers, sid, turn, tries, page, seek, beat, minute, bad, other\n'
                        '  is     %r\n  wanted %r' % (what, got, want))


# --- rooms by hand: what the fuzz reaches seldom ------------------------------

A, B, C, D = (wg.address('10.7.0.%d' % n) for n in (20, 21, 22, 23))
KA, KB, KC, KD = b'JKEY', bytes.fromhex('11223344'), b'CKEY', b'DKEY'
SID, RID, TAG = 0xBEEF, 0x5A30, 0xC0DE


def start(p, who, game=2, tag=TAG, rid=RID):
    """A room of `who`, [(address, key)], up to PLAYING."""
    for i, (a, k) in enumerate(who):
        card = a != wg.LOCAL
        if i:
            p.put(a, wg.d_join(SID, rid, k, 'P%d' % i, game, 1), card=card)
            p.put(a, wg.d_stay(SID, rid, k, True, 1), card=card)
        else:
            p.put(a, wg.d_make(SID, k, 'JORGE', game, 1, 'FLEET', max(2, len(who))), rid, card)
    p.tick(12)
    a, k = who[0]
    p.put(a, wg.d_start(SID, rid, k, 1), tag, a != wg.LOCAL)


def got(p, who, tag=TAG, rid=RID):
    for a, k in who:
        p.put(a, wg.d_got(SID, rid, k, 0, tag), card=a != wg.LOCAL)


def scripted(half):
    def pair(**kw):
        return Pair(half=half, **kw)

    # two across a LAN, a long match, back one by one, and the seats after it
    two, four = [(A, KA), (B, KB)], [(A, KA), (B, KB), (C, KC), (D, KD)]
    p = pair()
    start(p, two)
    go = p.tick(2)
    ok([d[3] for _, d in go] == [wg.GO] * 2 and go[0][1][18:24] == B and go[1][1][18:24] == A,
       'GO names the other machine')
    got(p, two[:1])
    sent = p.tick(9)
    ok([a for a, d in sent if d[3] == wg.GO].count(A) == 1, 'GO to one who has answered')
    got(p, two[1:])
    sent = p.tick(30)
    ok([d[3] for _, d in sent].count(wg.RUN) == 12, 'six rounds of RUN')
    p.tick(3, 1092 * 9)
    for a, k in two:
        p.put(a, wg.d_stay(SID, RID, k, False, 2))
        p.tick(3)
    ok(p.s.rooms[0].state == wg.OPEN and p.s.rooms[0].gen == 3, 'open once all are back')

    # the local player's own room, off for everybody else; his RUN is the last
    me = [(wg.LOCAL, KA), (B, KB)]
    p = pair(takes=False)
    p.put(B, wg.d_seek(0, True))
    p.put(B, wg.d_make(SID, KB, 'ANA', 2, 1, 'NO', 2))
    ok(not p.tick(3), 'a server that is off answers')
    start(p, me)
    p.tick(3)
    got(p, me)
    got(p, me[:1])
    runs = [a for a, d in p.tick(30) if d[3] == wg.RUN]
    ok(runs == [B] * 6 + [wg.LOCAL], 'the local player launches last')
    p.put(C, wg.d_make(SID, KC, 'EVE', 2, 1, 'NO', 2))
    ok([d[12] for _, d in p.tick(2)] == [wg.R_CLOSEDSHOP], 'it takes no rooms')
    for _ in range(3):
        p.other('sv_stopround', 0)
    p.other('sv_stop', 0)
    p.tick(2, 30000)
    p.other('sv_resume')
    p.other('sv_others')
    p.other('sv_others', 0)
    p.put(wg.LOCAL, wg.d_stay(SID, RID, KA, False, 2), card=False)
    p.tick(3)
    p.put(wg.LOCAL, wg.d_start(SID, RID, KA, 2), 1, card=False)
    p.tick(3)
    ok(p.s.rooms[0].state == wg.OPEN and len(p.s.rooms[0].taken()) == 1, 'reopened by its maker')

    # four, one seat left empty in the middle: no hole in GO's numbers
    p = pair()
    start(p, four, 3)
    p.put(C, wg.d_got(SID, RID, KC, wg.R_NOFILE, TAG))
    p.tick(20)
    p.put(D, wg.d_got(SID, RID, KD, 0, TAG))
    ok([d[61] for a, d in p.tick(10) if a == D] == [wg.R_NOFILE], 'the SEAT that was lost')
    p.put(B, wg.d_leave(SID, RID, KB))
    for a, k in (four[2], four[3]):
        p.put(a, wg.d_stay(SID, RID, k, True, 3))
    p.put(A, wg.d_start(SID, RID, KA, 3), 0)
    seats = [(d[14], d[15], d[17]) for _, d in p.tick(3) if d[3] == wg.GO]
    ok(seats == [(0, 3, 1), (1, 3, 0), (2, 3, 0)], 'GO numbers the seats taken: %r' % seats)
    for _ in range(37):
        p.put(A, wg.d_got(SID, RID, KA, 0, 1))      # (a tag of 0 is sent as 1)
        p.tick(10)
    ok(p.s.rooms[0].state == wg.OPEN and p.s.rooms[0].reason == wg.R_NOANSWER, 'nobody answered')
    p.tick(280)
    ok(p.s.rooms[0].state == wg.CLOSING, 'its maker fell silent')
    p.tick(60)
    ok(p.s.rooms[0].state == wg.NONE, 'the slot is free')

    # eight playing: a ninth takes the one unheard for longest, 30 minutes on
    p = pair()
    for n in range(8):
        who = [(wg.address('10.7.%d.1' % n), KA), (wg.address('10.7.%d.2' % n), KB)]
        start(p, who, rid=RID + n, tag=TAG + n)
        got(p, who, TAG + n, RID + n)
        p.tick(25)
        p.tick(1, 1092 * (1 + n % 3))
    p.put(C, wg.d_make(SID, KC, 'EVE', 2, 1, 'NINE', 2), 0xFFFF)
    ok([d[12] for _, d in p.tick(3) if d[3] == wg.NO] == [wg.R_SLOTS], 'no slot yet')
    for n in (0, 1, 2):
        p.put(wg.address('10.7.%d.1' % n), wg.d_got(SID, RID + n, KA, 0, TAG + n))
    p.tick(1, 1092 * 26)
    p.put(C, wg.d_make(SID, KC, 'EVE', 2, 1, 'NINE', 2), 0xFFFF)
    ok(p.s.rooms[3].name[:4] == b'NINE', 'the longest unheard goes')
    p.tick(9, 1092 * 27)
    ok(not p.s.mask(), 'after four hours nobody is playing')

    # players who are not near, each way round
    for far in (wg.address('10.7.0.20', 40000), wg.address('10.7.0.21', 40000),
                wg.address('10.7.1.21'), wg.address('10.8.0.21'), wg.address('11.7.0.21')):
        p = pair()
        start(p, [(A, KA), (far, KB)])
        ok(p.s.rooms[0].state == wg.OPEN and [d[12] for _, d in p.tick(3) if d[3] == wg.NO]
           == [wg.R_FAR], 'too far apart')
    p = pair()
    start(p, [(wg.LOCAL, KA), (wg.address('82.1.2.3', 40000), KB)])
    ok(p.s.rooms[0].state == wg.STARTING, 'the local player is near to everyone')

    # sends that fail: the turn, a card that refuses all, and a beacon
    p = pair()
    start(p, four, 3)
    p.dead = {A, C}
    p.put(wg.address('10.9.9.9'), wg.d_seek(0, True))
    p.dead.add(wg.address('10.9.9.9'))
    p.tick(60)
    p.dead.add(wg.BROADCAST)
    p.tick(40)
    p.fails = lambda: True
    p.tick(40)
    p.fails, p.dead = (lambda: False), set()
    p.tick(40)


# --- the fuzz -------------------------------------------------------------------

def fuzz(half, seed, steps):
    rnd = random.Random(seed)
    p = Pair(sid=SID if seed % 4 else 0, takes=seed % 5 != 4, half=half)
    sid = p.s.sid
    srcs = [wg.address('10.7.0.%d' % n) for n in range(1, 14)] + [
        wg.address('10.7.1.5'), wg.address('82.9.9.9', 40000), wg.address('0.4.4.4'),
        wg.address('0.0.0.0', 9), wg.BROADCAST, wg.address('224.0.0.1'), wg.LOCAL, wg.LOCAL]
    keys = [KA, KB]
    flaky = rnd.choice((0, 0, .05, .3, .6))
    p.fails = lambda: rnd.random() < flaky
    along = rnd.choice((.2, .5, .8))
    wild = seed % 3 == 0                # half of them damaged, or nearly none
    states, took = set(), {}

    def onward(r):
        """What takes the room a step nearer a match, and back from it."""
        there, k = r.taken(), rnd.choice(keys)
        if r.state == wg.STARTING:
            m = rnd.choice([m for m in there if not m.got] or there)
            return m.addr, wg.d_got(sid, r.rid, m.key, 0, r.tag)
        if r.state == wg.PLAYING:
            m = rnd.choice(there)
            if rnd.random() < .7:
                return m.addr, wg.d_got(sid, r.rid, m.key, 0, r.tag)
            return m.addr, wg.d_stay(sid, r.rid, m.key, False, r.gen)
        if r.state == wg.OPEN:
            idle = [m for m in there[1:] if m.state != wg.M_READY]
            if len(there) < 2 or not idle and len(there) < r.seats and rnd.random() < .5:
                return rnd.choice(srcs[:13]), wg.d_join(sid, r.rid, k, 'IN', r.game, r.rev)
            if idle:
                return idle[0].addr, wg.d_stay(sid, r.rid, idle[0].key, True, r.gen)
            return there[0].addr, wg.d_start(sid, r.rid, there[0].key, r.gen)
        game = rnd.choice((2, 3, 3))
        return rnd.choice(srcs), wg.d_make(sid, k, 'ON', game, 1, 'ONWARD', 2 * (game - 1))

    def build():
        r = rnd.choice(p.s.rooms[:rnd.choice((2, 8))])
        if rnd.random() < along:
            return onward(r)
        rid = r.rid if rnd.random() < .95 else rnd.randrange(65536)
        m = rnd.choice(r.taken() or [None])
        src, key = (m.addr, m.key) if m and rnd.random() < .93 else (rnd.choice(srcs),
                                                                    rnd.choice(keys))
        s = sid if rnd.random() < .98 else rnd.randrange(65536)
        gen = r.gen if rnd.random() < .93 else rnd.randrange(256)
        k = rnd.choice({wg.OPEN: (1, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 6, 7),
                        wg.STARTING: (1, 2, 3, 4, 5, 6, 7, 7, 7, 7, 7, 7, 7, 7),
                        wg.PLAYING: (1, 2, 3, 4, 4, 5, 6, 7, 7)}.get(
                            r.state, (1, 2, 2, 2, 2, 3, 4, 5, 6, 7)))
        game = r.game if r.game and rnd.random() < .95 else rnd.randrange(256)
        if k in (2, 3) and rnd.random() < .9:
            src, key = rnd.choice(srcs), rnd.choice(keys)
        if k == 5 and r.taken() and rnd.random() < .8:
            src, key = r.members[0].addr, r.members[0].key
        nick = bytes(rnd.choice(b'AZ az~\x7f\x1f\xff') for _ in range(20))
        d = {1: lambda: wg.d_seek(rnd.randrange(12), rnd.random() < .5),
             2: lambda: wg.d_make(s, key, 'N', rnd.choice((1, 2, 3, 3, 3, 4, 5, 6, 0)),
                                  rnd.choice((1, 1, 1, 2)), 'R', rnd.choice((2, 2, 3, 4, 4, 5, 1))),
             3: lambda: wg.d_join(s, rid, key, 'N', game, 1),
             4: lambda: wg.d_stay(s, rid, key, rnd.random() < .9, gen),
             5: lambda: wg.d_start(s, rid, key, gen),
             6: lambda: wg.d_leave(s, rid, key),
             7: lambda: wg.d_got(s, rid, key, 0 if rnd.random() < .93 else rnd.randrange(24),
                                 r.tag if rnd.random() < .95 else rnd.randrange(65536))}[k]()
        if k in (2, 3):
            d = bytearray(d)
            d[12:20] = nick[:8]
            if k == 2:
                d[20:32] = nick[8:]
        return src, bytes(d)

    for n in range(steps):
        src, d = build()
        how = rnd.random() if wild else rnd.random() * 12
        if how < .5:                    # damaged, cut, stretched, or noise
            b = bytearray(d)
            for _ in range(rnd.randrange(1, 4)):
                b[rnd.randrange(len(b))] = rnd.randrange(256)
            if how < .1:
                b = b[:rnd.randrange(len(b) + 1)]
            elif how < .15:
                b += bytes(rnd.randrange(1, 9))
            elif how < .2:
                b = bytearray(rnd.randbytes(rnd.randrange(0, 72)))
            d = bytes(b)
        bad = p.s.bad + p.s.dropped
        # (the core never says "off the card" of a datagram from the ring, nor
        # the other way about)
        p.put(src, d, rnd.choice((rnd.randrange(65536), rnd.randrange(16))),
              src != wg.LOCAL or rnd.random() < .1)
        if p.s.bad + p.s.dropped == bad:
            took[d[3]] = took.get(d[3], 0) + 1
        states |= {r.state for r in p.s.rooms}
        if n % 3 == 0:
            how = rnd.random()
            if how < .97:
                p.tick()
            elif how < .999:
                p.tick(1, rnd.choice((2, 5, 9, 17, 60, 280, 370, 1092)))
            else:
                p.tick(1, rnd.randrange(65536))
        how = rnd.random()
        if how < .0005:
            p.takes(not p.s.takes)
        elif how < .001:
            p.other('sv_resume')
        elif how < .002:
            p.other('sv_stopround', rnd.choice((None, rnd.randrange(8))))
        elif how < .0022:
            p.other('sv_stop', rnd.choice((None, rnd.randrange(8))))
        elif how < .004:
            p.other('sv_others', rnd.choice((None, rnd.randrange(8))))
    return states, took, p


def everything(half, seed, steps):
    scripted(half)
    states, took, whys, kinds = set(), {}, set(), {}
    runs = 12
    for n in range(seed, seed + runs):
        try:
            s, t, p = fuzz(half, n, steps // runs)
        except Wrong as e:
            raise Wrong('seed %d: %s' % (n, e))
        states |= s
        whys |= p.whys
        for into, new in ((took, t), (kinds, p.kinds)):
            for k, v in new.items():
                into[k] = into.get(k, 0) + v
    return states, took, whys, kinds


# --- broken copies: what is replaced, and by what. Each must fail. (The two
# tests/wgserve.py --red borrows keep the file's length, so its map still holds)
RED = {
    'the slot bound in sv_take': ('    call pr_rid\n    jc sv_drop\n', '    call pr_rid\n'),
    'the owed bit cleared on a failed send': (
        '    jc .failed\n    not al\n    and [di+MB_OWES], al\n',
        '    nop\n    nop\n    not al\n    and [di+MB_OWES], al\n'),
    'GO only to those who have not answered': (
        '.one:\n    or byte [di+MB_OWES], OW_GO\n',
        '.one:\n    test byte [di+MB_OWES], OW_GOT\n    jnz sv_ret\n'
        '    or byte [di+MB_OWES], OW_GO\n'),
    'the turn never passes a dead member': (
        '    cmp byte [sv_tries], SV_TRIES\n    jb .took\n',
        '    cmp byte [sv_tries], SV_TRIES\n    jmp short .took\n'),
    'a fifth stranger kept': ('    cmp byte [sv_sn], SV_WAIT\n    jae sv_drop\n', ''),
    'a STAY answered with a SEAT while starting': (
        '    cmp ah, RS_START            ; GO is its answer: a SEAT would carry the new\n'
        '    je .ret ', '    cmp ah, 99\n    je .ret '),
    'the local player not last': ('    cmp byte [di+MB_ADDR], 0\n    je .local\n', ''),
    'one port of a pair not looked at': ('    jne .far\n    cmp ax, [di+MB_ADDR+4]\n    je .ret\n',
                                         '    je .ret\n'),
    'the seat of a lost LEAVE kept': ('    je .lost\n', ''),
    'the key not looked at': ('    cmp ax, [di+MB_KEY+2]\n    je .ret ', '    jmp short .ret '),
}


def red(seed, steps):
    text = (ROOT / 'apps/wiregames/wgserv.inc').read_text()
    missed = []
    for name, (old, new) in RED.items():
        ok(text.count(old) == 1, '--red: "%s" matches %d places' % (name, text.count(old)))
        try:
            everything(Half(text.replace(old, new)), seed, steps)
        except Wrong as e:
            print('fails, as it must: %s\n    %s' % (name, str(e).splitlines()[0][:110]))
        else:
            missed.append(name)
            print('NOT SEEN: ' + name)
    return missed


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--seed', type=int, default=155)
    ap.add_argument('--steps', type=int, default=60000)
    ap.add_argument('--red', action='store_true')
    a = ap.parse_args()
    if a.red:
        sys.exit(bool(red(a.seed, a.steps)))
    half = Half()
    try:
        states, took, whys, kinds = everything(half, a.seed, a.steps)
    except Wrong as e:
        sys.exit('wgengine_sv: ' + str(e))
    print('wgengine_sv: %d datagrams, the same %d answers by both' % (
        a.steps, sum(kinds.values())))
    print('  taken by type %r\n  sent by type %r\n  refusals (reason, type) %r\n'
          '  at most %d bytes of stack at a send' % (
              dict(sorted(took.items())), dict(sorted(kinds.items())), sorted(whys),
              SP0 - half.low))
    try:
        ok({wg.NONE, wg.OPEN, wg.STARTING, wg.PLAYING, wg.CLOSING} <= states, 'a state not reached')
        ok(set(took) >= set(range(1, 8)), 'a type that never got through')
        ok(set(kinds) == set(range(16, 22)), 'an answer never sent')
        ok({r for r, _ in whys} >= {1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 13, 14, 15, 16},
           'a refusal never made')
    except Wrong as e:
        sys.exit('wgengine_sv: ' + str(e))


if __name__ == '__main__':
    main()
