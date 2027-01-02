#!/usr/bin/env python3
"""WireGames' client half against the Python model (SPEC.md 155.5, 155.12).

    python3 tests/wgengine_cl.py                # the row: 60,000 steps
    python3 tests/wgengine_cl.py --steps N --seed S
    python3 tests/wgengine_cl.py --red          # the failing cases (below)

Host only: apps/wiregames/wgclient.inc and wgwire.inc are assembled alone with
the core's hooks stood in for, and run under Unicorn beside tools/wgproto.py's
Client. Both get the same datagrams, ticks, presses and failed sends. After
every step these must agree: each datagram sent and to whom, the state and its
reason, the seat, the rooms and servers listed, the ticket, the gen, what was
dropped. And of the 8086 alone:

  * it writes its own bss, [wg_dirty], the stack and the datagram given to it,
    and nothing else; BP, SP, DS, ES and DF come back;
  * what the window shows has changed only if [wg_dirty] says so, and a
    datagram that changes nothing leaves it 0 (the unchanged beacon that costs
    no drawing);
  * every instruction of wgclient.inc has run by the end.

The model writes its start file at once. Here it is written some ticks later
(155.12's cl_armq), so Model below puts the GOT off in the same way, and drops
a source 155.6 refuses, which the model leaves to its caller.

THE FAILING CASES. `--red` assembles one broken copy at a time and wants each
one caught: a third retry after a failed send; an older SEAT taken; a RUN
believed before the start file is written; a rid's slot not checked in a LIST;
an unchanged row redrawn; a server out of the order of hearing.
"""
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools')]
import wgproto as wg                                            # noqa: E402

try:
    import unicorn as U
    import unicorn.x86_const as X
except ImportError:
    print('wgengine_cl: cannot run - unicorn is not installed')
    sys.exit(2)

SHIM = r'''
    cpu 8086
    bits 16
    org 0
%include "wgproto.inc"
    dw os88_image_end, cl_first, cl_last
NAMES
    dw 0
; the core's hooks: port 10h is the harness, its answer the CF
wg_clsend:
    in al, 0x10
    shr al, 1
    mov ax, 0xDEAD
    mov cx, 0xBEEF
    ret
wg_bcast:   db 255, 255, 255, 255
            dw WG_PORT
wg_nick:    db 'ANA     ', 0
    align 2, db 0
sv_sid:     dw 0x77
wg_dirty:   db 0
%include "wgwire.inc"
cl_first:
%include "wgclient.inc"
cl_last:
    align 16, db 0
os88_image_end:
    dw WGB
'''
ENTRIES = ('cl_init cl_take cl_tick cl_make cl_join cl_setready cl_start cl_leave '
           'cl_close cl_refresh cl_connect cl_armed cl_back').split()
FIELDS = ('cl_state cl_reason cl_ready cl_patient cl_starting cl_armq cl_other '
          'cl_typedon cl_typed cl_server cl_ssid cl_rid cl_seat cl_ticket cl_nrows '
          'cl_rows cl_srv cl_bad cl_lost cl_gen cl_order').split()
SEG, STK, TOP, BUF = 0x1000, 0x3000, 0x0F00, 0xE000
BASE = SEG << 4
LIST, ROOM, STAT = 1, 2, 4              # WGD_*
ROWS, ROWN, SRVS, SRVN = 16, 28, 4, 26
LOCAL_SID = 0x77


class Broken(Exception):
    pass


class Engine:
    """wgclient.inc, assembled and callable."""

    def __init__(self, edit=None):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            if edit:
                src = (ROOT / 'apps/wiregames/wgclient.inc').read_text()
                if src.count(edit[0]) != 1:
                    sys.exit('wgengine_cl: wgclient.inc has moved, and --red '
                             'with it: %r' % edit[0])
                (d / 'wgclient.inc').write_text(src.replace(*edit))
            names = ENTRIES + FIELDS + ['wg_dirty', 'cl_tick.states', 'cl_take.types']
            (d / 'shim.asm').write_text(SHIM.replace(
                'NAMES', '\n'.join('    dw ' + n for n in names)))
            subprocess.run(['nasm', '-f', 'bin', '-w+error', '-I', str(d) + '/', '-I',
                            str(ROOT / 'apps/wiregames') + '/', '-o',
                            str(d / 'shim.bin'), str(d / 'shim.asm')], check=True)
            image = (d / 'shim.bin').read_bytes()
        self.end, self.first, self.last = struct.unpack_from('<3H', image)
        self.at = dict(zip(names, struct.unpack_from('<%dH' % len(names), image, 6)))
        self.bss = struct.unpack_from('<H', image, self.end)[0]
        u = self.u = U.Uc(U.UC_ARCH_X86, U.UC_MODE_16)
        u.mem_map(0, 0x100000)
        u.mem_write(0, b'\xCC' * 0x100000)
        u.mem_write(BASE, image)
        u.mem_write(BASE + self.end, bytes(self.bss))
        self.ran, self.wild, self.sent, self.answers = set(), [], [], []
        self.okay = [(BASE + self.end, BASE + self.end + self.bss),
                     (STK << 4, (STK << 4) + TOP),
                     (BASE + self.at['wg_dirty'], BASE + self.at['wg_dirty'] + 1),
                     (BASE + BUF, BASE + BUF + 64)]
        u.hook_add(U.UC_HOOK_INSN, self._send, aux1=X.UC_X86_INS_IN)
        u.hook_add(U.UC_HOOK_MEM_WRITE, self._write)
        u.hook_add(U.UC_HOOK_BLOCK, lambda u, a, n, _: self.ran.add((a - BASE, n)))

    def _write(self, u, access, at, size, value, _):
        if not any(a <= at and at + size <= b for a, b in self.okay):
            self.wild.append((hex(at - BASE), size))

    def _send(self, u, port, size, _):
        to = u.reg_read(X.UC_X86_REG_DI)
        data, n = u.reg_read(X.UC_X86_REG_SI), u.reg_read(X.UC_X86_REG_CX)
        if n > 64:
            self.wild.append(('a send of', n))
            n = 64
        self.sent.append((bytes(u.mem_read(BASE + to, 6)),
                          bytes(u.mem_read(BASE + data, n))))
        ok = self.answers[len(self.sent) - 1] if len(self.sent) <= len(self.answers) else True
        return 0 if ok else 1

    def call(self, name, rnd, **regs):
        """One entry. Registers nobody promised hold noise."""
        u = self.u
        self.sent, self.wild = [], []
        for r in ('AX', 'BX', 'CX', 'DX', 'SI', 'DI', 'BP'):
            u.reg_write(getattr(X, 'UC_X86_REG_' + r),
                        regs.get(r.lower(), rnd.getrandbits(16)))
        bp = u.reg_read(X.UC_X86_REG_BP)
        for r, v in (('CS', SEG), ('DS', SEG), ('ES', SEG), ('SS', STK),
                     ('SP', TOP - 2), ('EFLAGS', 0x202)):
            u.reg_write(getattr(X, 'UC_X86_REG_' + r), v)
        u.mem_write((STK << 4) + TOP - 2, b'\xF0\xFF')
        u.emu_start(BASE + self.at[name], BASE + 0xFFF0, count=200000)
        now = [u.reg_read(getattr(X, 'UC_X86_REG_' + r))
               for r in ('IP', 'SP', 'BP', 'DS', 'ES')]
        if now != [0xFFF0, TOP, bp, SEG, SEG] or u.reg_read(X.UC_X86_REG_EFLAGS) & 0x400:
            raise Broken('%s came back with IP SP BP DS ES = %s' % (
                name, [hex(v) for v in now]))
        if self.wild:
            raise Broken('%s wrote %r' % (name, self.wild[:4]))

    def put(self, name, data):
        self.u.mem_write(BASE + self.at[name], data)

    def read(self):
        """The fields, as Model.view has them."""
        b = bytes(self.u.mem_read(BASE + self.end, self.bss))

        def f(name, n=1):
            a = self.at[name] - self.end
            return b[a:a + n]

        def w(name):
            return int.from_bytes(f(name, 2), 'little')
        v = {n: f('cl_' + n)[0] for n in ('state', 'reason', 'ready', 'patient',
                                          'starting', 'armq', 'other')}
        v['typed'] = f('cl_typed', 6) if f('cl_typedon')[0] else None
        if v['state'] != wg.BROWSE:
            v['server'] = f('cl_server', 6), w('cl_ssid')
        if v['state'] >= wg.ROOM:
            v['rid'], v['gen'] = w('cl_rid'), f('cl_gen')[0]
        seat = f('cl_seat', 64)
        v['seat'] = vars(wg.fields(wg.envelope(seat, wg.TO_CLIENT), seat)) if seat[3] else None
        if v['state'] == wg.ARMED:
            v['ticket'] = f('cl_ticket', 21)
        raw, order = f('cl_srv', SRVS * SRVN), f('cl_order', SRVS)
        srv = [struct.unpack_from('<6sHHH12sBB', raw, i * SRVN) for i in range(SRVS)]
        v['servers'] = [srv[i] for i in sorted(range(SRVS), key=lambda i: order[i])
                        if srv[i][1]]
        raw, n = f('cl_rows', ROWS * ROWN), w('cl_nrows')
        if n > ROWS:
            raise Broken('%d rows' % n)
        v['rows'] = []
        for i in range(n):
            r = struct.unpack_from('<H6B12s8s', raw, i * ROWN)
            if r[6] >= SRVS:
                raise Broken('a row of server %d' % r[6])
            v['rows'].append((srv[r[6]][0],) + r[:6] + r[7:])
        v['bad'], v['lost'] = w('cl_bad'), w('cl_lost')
        return v

    def dirty(self):
        a = self.at['wg_dirty']
        d = self.u.mem_read(BASE + a, 1)[0]
        self.u.mem_write(BASE + a, b'\0')
        return d

    def missed(self):
        """Addresses in wgclient.inc's code that no run reached."""
        seen = set()
        for a, n in self.ran:
            seen.update(range(a, a + n))
        for name, n in (('cl_tick.states', 8), ('cl_take.types', 12)):
            seen.update(range(self.at[name], self.at[name] + n))    # (data)
        return [a for a in range(self.first, self.last) if a not in seen]


class Model(wg.Client):
    """The model with its start file written later, and 155.6's source check."""
    UNKNOWN = 0xFF

    def __init__(self, send):
        super().__init__('ANA', send, arm=self.later, local=(wg.LOCAL, LOCAL_SID))
        self.pending = False

    def later(self, ticket):
        self.pending = True
        return self.UNKNOWN

    def go(self, src, m, tick):
        was, self.pending = self.pending, False
        super().go(src, m, tick)
        if self.pending:
            self.main.off()
        self.pending |= was

    def armed(self, result, tick):
        if self.pending:
            self.pending, self.result = False, result
            self.main.now(tick)

    def browse(self, reason=0):
        self.pending = False
        super().browse(reason)

    def seated(self, m, tick):
        super().seated(m, tick)
        self.pending &= self.state == wg.ARMED

    def leave(self, reason=0):
        if self.state != wg.AWAY:
            super().leave(reason)

    def take(self, src, data, tick, card=True):
        if self.state == wg.AWAY:
            return
        # (and the ring carries no game's frame)
        if src[0] >= 224 or not src[0] and (card or data[:1] != b'\xB7'):
            self.bad += 1
            return
        super().take(src, data, tick)

    def view(self):
        v = dict(state=self.state, reason=self.reason, ready=int(self.ready),
                 patient=int(self.patient), starting=int(self.starting.next is not None),
                 armq=int(self.pending), other=int(self.other_version), typed=self.typed)
        if self.state != wg.BROWSE:
            v['server'] = self.server, self.sid
        if self.state >= wg.ROOM:
            v['rid'], v['gen'] = self.rid, self.gen
        v['seat'] = vars(self.seat) if self.seat else None
        if self.state == wg.ARMED:
            v['ticket'] = self.ticket.encode() + b'\0'
        v['servers'] = [(s.addr, s.sid, s.heard, s.mask, s.name, s.flags, s.pages)
                        for s in self.servers]
        v['rows'] = [(r.server.addr, r.rid, r.game, r.rev, r.taken, r.seats, r.state,
                      r.name, r.maker) for r in self.rows]
        v['bad'], v['lost'] = self.bad & 0xFFFF, self.lost & 0xFFFF
        return v


def shown(v):
    """What the window makes of it, by the WGD_* bit that must announce it."""
    return {LIST: (v['rows'], [s[:2] + s[4:5] for s in v['servers']]),
            ROOM: (v['state'], v['seat']),
            STAT: [v[k] for k in ('state', 'reason', 'ready', 'patient', 'starting',
                                  'other')] + [len(v['rows'])]}


# --- the steps ---------------------------------------------------------------
HOMES = [wg.address('10.7.0.%d' % i) for i in range(1, 8)]
NAMES = ['DEN PC', 'KITCHEN', 'LONG NAME 12', 'a\x07b\xff']


class Run:
    def __init__(self, seed, edit=None):
        self.r = random.Random(seed)
        self.e = Engine(edit)
        self.answers, self.out = [], []
        self.m = Model(self.send)
        self.t = self.r.getrandbits(16)
        self.sids = {h: self.r.randrange(1, 65536) for h in HOMES}
        self.sids[wg.LOCAL] = LOCAL_SID
        self.was = self.m.view()
        self.n = 0
        self.seen = {}
        self.link = 0                   # out of 100: how many sends fail
        self.step('cl_init', lambda: None, dx=self.t)

    def send(self, to, data):
        self.out.append((bytes(to), data))
        return self.answers[len(self.out) - 1]

    def step(self, name, model, **regs):
        self.n += 1
        self.answers = [self.r.randrange(100) >= self.link for _ in range(8)]
        self.e.answers, self.out = self.answers, []
        self.e.call(name, self.r, **regs)
        before = self.m.state
        model()
        mine, want = self.e.read(), self.m.view()
        if self.e.sent != self.out:
            raise Broken('%s sent %s, the model %s' % (name, show(self.e.sent), show(self.out)))
        for k in want:
            if mine.get(k) != want[k]:
                raise Broken('%s: %s is %r, the model\'s %r' % (name, k, mine.get(k), want[k]))
        d = self.e.dirty()
        a, b = shown(self.was), shown(want)
        for bit in (LIST, ROOM, STAT):
            if a[bit] != b[bit] and not d & bit:
                raise Broken('%s: changed, and [wg_dirty] = %d without %d' % (name, d, bit))
        self.drew = d
        self.was = want
        if before != self.m.state:
            k = before, self.m.state
            self.seen[k] = self.seen.get(k, 0) + 1

    # --- what may happen ---
    def tick(self):
        r = self.r
        self.t = self.t + r.choice((1,) * 30 + (2, 9, 18, 60)) & 0xFFFF
        if not r.randrange(900):
            self.t = self.t + r.choice((91, 272, 273, 1091, 1092, 20000)) & 0xFFFF
        self.step('cl_tick', lambda: self.m.tick(self.t), dx=self.t)

    def key(self):
        k = self.r.randbytes(4)
        b, c = struct.unpack('<HH', k)
        return k, dict(bx=b, cx=c, dx=self.t)

    def hand(self):
        """The player, and the core's answers."""
        r, m = self.r, self.m
        what = r.randrange(40)
        if m.state == wg.BROWSE and m.rows and what < 24:
            i = r.randrange(len(m.rows))
            k, regs = self.key()
            self.step('cl_join', lambda: m.join(m.rows[i], k, self.t),
                      ax=i | r.getrandbits(8) << 8, **regs)
        elif m.state == wg.BROWSE and what < 32:
            game, name = r.randint(1, 5), wg.text(r.choice(NAMES), 12)
            seats = r.randint(2, wg.GAMES[game][2])
            k, regs = self.key()
            self.e.u.mem_write(BASE + BUF, name)
            self.step('cl_make', lambda: m.make(game, 1, name, seats, k, self.t),
                      ax=game | seats << 8, si=BUF, **regs)
        elif what < 4:
            self.step('cl_leave', m.leave)
        elif what == 4:
            self.step('cl_close', m.close)
        elif what == 5:
            self.step('cl_refresh', m.refresh)
        elif what < 9:
            to = r.choice(HOMES[:3] + [None, None])
            if to:
                self.e.u.mem_write(BASE + BUF, to)
            self.step('cl_connect', lambda: m.connect(to), si=BUF if to else 0)
        elif what < 20:
            self.step('cl_start', lambda: m.start(self.t), dx=self.t)
        elif what < 32:
            on = r.getrandbits(1)
            self.step('cl_setready', lambda: m.set_ready(bool(on), self.t),
                      ax=on | r.getrandbits(8) << 8, dx=self.t)
        else:
            self.step('cl_back', lambda: m.back(self.t), dx=self.t)

    def armed(self):
        a = self.r.choice((0, 0, 0, 0, wg.R_NOFILE, wg.R_NOGAME))
        self.step('cl_armed', lambda: self.m.armed(a, self.t),
                  ax=a | self.r.getrandbits(8) << 8, dx=self.t)

    def word(self):
        """A datagram: mostly what our server would say next, mostly whole."""
        r, m = self.r, self.m
        near = r.randrange(100) < 92
        pick = (lambda true, other: true if r.randrange(100) < 96 else other)
        src = m.server if near and m.state != wg.BROWSE else r.choice(
            HOMES[:r.choice((2, 7))] + [wg.LOCAL])
        if src not in self.sids:
            src = HOMES[0]
        sid = pick(m.sid if src == m.server and m.state else self.sids[src], r.getrandbits(16))
        if not r.randrange(300):
            self.sids[src] = r.randrange(1, 65536)
        rid = pick(m.rid if m.state >= wg.ROOM else m.rid or 0x5A30,
                   r.choice((0x5A30 + r.randrange(0, 256, 17), r.randrange(16))))
        key = pick(m.key, r.randbytes(4))
        gen = m.gen + r.choice((0, 0, 0, 0, 1, 1, 2, -1, 127, 128, 129)) & 0xFF
        game = pick(m.seat.game if m.seat else r.randint(1, 5), r.randint(0, 7))
        most = wg.GAMES[game][2] if game in wg.GAMES else 4
        seats = pick(r.randint(2, most), r.randrange(7))
        reason = pick(r.randrange(18), r.getrandbits(8))
        tag = pick(m.tag or 0xC0DE, r.choice((0, r.getrandbits(16))))
        kind = r.choice({wg.BROWSE: 'HHLLLLLNSGRX', wg.ASKING: 'HLSSSSSNNGR',
                         wg.ROOM: 'HLSSSSSSNGGGR', wg.ARMED: 'HLSSNGGRRXXX',
                         wg.AWAY: 'HSRX'}[m.state])
        if kind == 'H':
            d = wg.d_here(sid, r.choice((0xFFFF, 0xFF, 1, r.getrandbits(16))),
                          r.choice(NAMES), r.randrange(9), 8, r.getrandbits(2),
                          pick(r.randrange(5), r.getrandbits(8)))
        elif kind == 'L':
            recs = [wg.list_record(
                pick(r.choice((0x5A30, 0x0110, 0xFFF0)) + r.randrange(16),
                     r.choice((0, r.randrange(16)))),
                pick(r.randint(1, 5), r.getrandbits(8)), r.choice((1, 1, 1, 2)),
                pick(r.randint(1, 2), r.randrange(6)), pick(2, r.randrange(6)),
                pick(r.randrange(3), r.getrandbits(8)), r.choice(NAMES),
                r.choice(NAMES)) for _ in (0, 1)]
            d = wg.d_list(sid, r.choice((0xFFFF, 0xFFFF, 0xFFFF, r.getrandbits(16))), recs)
        elif kind == 'S':
            d = wg.d_seat(sid, rid, r.choice((0, 0, 0, 1, 2, pick(0, 3))), game, seats,
                          pick(r.randrange(seats or 1), r.randrange(6)), r.choice(NAMES),
                          [(r.choice(NAMES), pick(r.randrange(4), r.getrandbits(8)))
                           for _ in range(4)], gen, reason, key)
        elif kind == 'N':
            d = wg.d_no(sid, rid, key, reason, r.choice((0, 2, 3, 3, 5, 5, 5, r.randrange(8))))
        elif kind == 'G':
            d = wg.d_go(sid, rid, key, tag, pick(r.randrange(seats or 1), r.randrange(6)),
                        seats, game, r.randrange(4) == 0, r.getrandbits(1),
                        r.choice((bytes(6), HOMES[0], HOMES[5], r.randbytes(6))), gen)
        elif kind == 'R':
            d = wg.d_run(sid, rid, key, tag)
        else:                           # a game's frame
            d = bytes([pick(0x57, 0xB7)]) + r.randbytes(r.choice((1, 2, 3, 27, 62, 63, 64)))
            src = pick(m.peer or src, src)
        if not r.randrange(12):         # damaged
            d = bytearray(d)
            how = r.randrange(4)
            if how == 0:
                d = d[:r.randrange(len(d) + 1)]
            elif how == 1:
                d += r.randbytes(r.randrange(70 - min(len(d), 69)))
            else:
                for _ in range(how):
                    d[r.randrange(min(len(d), 8) if r.getrandbits(1) else len(d))] = \
                        r.getrandbits(8)
            d = bytes(d)
        card = 0 if src == wg.LOCAL and r.randrange(20) else 1
        if not r.randrange(200):
            src = bytes([r.choice((0, 223, 224, 255))]) + r.randbytes(5)
        for again in range(r.choice((1, 1, 1, 2))):
            self.drew = 0
            self.datagram(src, d, card)
            # the same again changes nothing. (Two records for one slot do)
            if again and self.drew and len(d) > 3 and d[2] == wg.VERSION and \
                    not (kind == 'L' and (d[8] ^ d[36]) & 15 == 0):
                raise Broken('the same %s twice: [wg_dirty] = %d' % (kind, self.drew))

    def datagram(self, src, d, card=1):
        # noise behind it, so that what is read past its end shows; its source
        # is where the core has it
        self.e.u.mem_write(BASE + BUF, (d + self.r.randbytes(80))[:80])
        self.e.u.mem_write(BASE + BUF + 0x100, src)
        # (the core hands over none of a type below 16 that is a lobby's)
        if len(d) >= 4 and d[0] == wg.MAGIC and d[3] < 16 and self.r.randrange(4):
            return
        self.step('cl_take', lambda: self.m.take(src, d, self.t, bool(card)), si=BUF,
                  cx=len(d), bx=BUF + 0x100, dx=self.t, di=card)

    def script(self):
        """What chance takes too long over: 260 SEEKs to nobody, and a MAKE
        on a server heard that answers nothing, which ends up here; and a typed
        server that refuses one."""
        m = self.m
        for _ in range(260 * 91):
            self.t = self.t + 1 & 0xFFFF
            self.step('cl_tick', lambda: m.tick(self.t), dx=self.t)
        self.datagram(HOMES[0], wg.d_here(self.sids[HOMES[0]], 1, 'DEN PC', 1, 8, 1, 1))
        self.room()
        for _ in range(200):
            self.t = self.t + 1 & 0xFFFF
            self.step('cl_tick', lambda: m.tick(self.t), dx=self.t)
        assert (m.state, m.reason) == (wg.BROWSE, wg.R_NOREPLY)
        # a typed server's refusal is said
        self.e.u.mem_write(BASE + BUF, HOMES[1])
        self.step('cl_connect', lambda: m.connect(HOMES[1]), si=BUF)
        sid = self.sids[HOMES[1]]
        self.datagram(HOMES[1], wg.d_here(sid, 1, 'DEN PC', 1, 8, 1, 1))
        k = self.room()
        self.datagram(HOMES[1], wg.d_no(sid, 0x0103, k, 5, 2))
        assert (m.state, m.reason) == (wg.BROWSE, 5)
        self.step('cl_connect', lambda: m.connect(None), si=0)

    def room(self):
        """Create, pressed. Its key."""
        k, regs = self.key()
        self.e.u.mem_write(BASE + BUF, b'ROOM'.ljust(12))
        self.step('cl_make', lambda: self.m.make(3, 1, 'ROOM', 4, k, self.t),
                  ax=0x403, si=BUF, **regs)
        return k

    def go(self, steps):
        r = self.r
        while self.n < steps:
            if not r.randrange(400):
                self.link = r.choice((0, 0, 20, 60, 100))
            what = r.randrange(100)
            if what < 45:
                self.tick()
            elif what < 52:
                self.hand()
            elif what < 60 and self.m.pending:
                self.armed()
            elif what == 99:            # an answer nobody waits for
                self.armed()
            else:
                self.word()


def show(sent):
    return ['%s %s' % (wg.unaddress(a), d.hex()) for a, d in sent] or 'nothing'


RED = [
    ('a third retry after a failed send',
     ('    cmp byte [bx+RP_FAILS], 2\n', '    cmp byte [bx+RP_FAILS], 3\n')),
    ('an older SEAT taken',
     ('    ja .out\n    cmp byte [si+SEAT_STATE], RS_OPEN\n',
      '    cmp byte [si+SEAT_STATE], RS_OPEN\n')),
    ('a RUN believed before the start file is written',
     ('    cmp byte [cl_result], 0     ; (nor while the file is not written)\n'
      '    jne .out\n', '')),
    ('a LIST\'s rid not checked', ('    call cl_rid16\n    jc .not\n', '')),
    ('an unchanged row redrawn',
     ('    pop cx\n    je .out\n    rep movsb\n', '    pop cx\n    rep movsb\n')),
    ('servers out of the order of hearing',
     ('    mov byte [di], WG_SRVS - 1\n', '    mov byte [di], 0\n')),
]


def one(seed, steps, edit=None):
    """(the Run, None), or what went wrong."""
    run = Run(seed, edit)
    try:
        run.script()
        run.go(steps + run.n)
    except (Broken, U.UcError, wg.Bad) as e:
        return run, 'seed %d, step %d: %s' % (seed, run.n, e)
    return run, None


def main():
    def arg(name, default):
        return int(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default
    seed, steps = arg('--seed', 155), arg('--steps', 60000)
    if '--red' in sys.argv:
        bad = 0
        for what, edit in RED:
            _, why = one(seed, steps, edit)
            print('  %s %s: %s' % ('ok  ' if why else 'FAIL', what, (why or 'not caught')[:150]))
            bad += not why
        sys.exit(1 if bad else 0)
    run, why = one(seed, steps)
    if why:
        print('wgengine_cl: FAIL - ' + why)
        sys.exit(1)
    missed = run.e.missed()
    moves = ' '.join('%d>%d:%d' % (*k, v) for k, v in sorted(run.seen.items()))
    print('  %d steps, %d bytes of code, %d of bss; the states\' moves %s' % (
        run.n, run.e.last - run.e.first, run.e.bss, moves))
    if missed:
        print('wgengine_cl: FAIL - %d bytes never ran: %s' % (
            len(missed), ' '.join(hex(a) for a in missed[:40])))
        sys.exit(1)
    print('wgengine_cl: ok - the client half does what the model does')


if __name__ == '__main__':
    main()
