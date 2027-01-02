#!/usr/bin/env python3
"""A datagram that comes late, at the two games a wrong turn hurt (SPEC.md 155.8).

    python3 tests/wglate.py
    python3 tests/wglate.py --red       # each check's broken copy must fail

Host only: WireFleet and WireArena assembled as the Makefile does, and the code
that takes the number run under Unicorn on frames written here.

  * WireFleet (114.12): a SYNC of turns ago is no other history in a room, and
    still is on a cable, or when it is all that is heard.
  * WireArena (128.7): the damage word and the bots' counters, each amount
    charged once whatever order the SNAPs come in.
"""
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:
    import unicorn as U
    import unicorn.x86_const as X
except ImportError:
    print('wglate: cannot run - unicorn is not installed')
    sys.exit(2)

SEG, STK, STOP = 0x1000, 0x3000, 0xFFF0
FLEET = 'wirefleet', 'wirefleet.asm', 'wflink.inc'
ARENA = 'wirearena', 'wirearena.asm', 'walink.inc'


class Game:
    def __init__(self, game, edit=None):
        folder, main, link = game
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            if edit:
                src = (ROOT / 'apps' / folder / link).read_text()
                if src.count(edit[0]) != 1:
                    sys.exit('wglate: %s has moved, and --red with it: %r' % (link, edit[0]))
                (d / link).write_text(src.replace(*edit))
                (d / folder).mkdir()
                (d / folder / link).write_text(src.replace(*edit))
            (d / 'm.asm').write_text('[map symbols %s]\n%%include "%s"\n' % (d / 'm.map', main))
            inc = [str(d) + '/', 'apps/%s/' % folder, 'apps/', 'drivers/net/', 'build/']
            subprocess.run(['nasm', '-f', 'bin', '-w+error', '-o', str(d / 'm.bin')] +
                           [x for i in inc for x in ('-I', i)] + [str(d / 'm.asm')],
                           check=True, cwd=ROOT)
            self.sy = {}
            for line in (d / 'm.map').read_text().splitlines():
                f = line.split()
                if len(f) in (2, 3) and all(re.fullmatch('[0-9A-F]+', x) for x in f[:-1]):
                    self.sy[f[-1]] = int(f[0], 16)
            image = (d / 'm.bin').read_bytes()
        u = self.u = U.Uc(U.UC_ARCH_X86, U.UC_MODE_16)
        u.mem_map(0, 0x100000)
        u.mem_write(SEG << 4, image)
        self.hits = []

    def put(self, name, data, at=0):
        self.u.mem_write((SEG << 4) + self.sy.get(name, name) + at, bytes(data))

    def word(self, name, n, at=0):
        self.put(name, struct.pack('<H', n & 0xFFFF), at)

    def byte(self, name):
        return self.u.mem_read((SEG << 4) + self.sy[name], 1)[0]

    def stub(self, name):
        """This routine only notes its AX and returns."""
        def hook(u, *_):
            sp = u.reg_read(X.UC_X86_REG_SP)
            self.hits.append(u.reg_read(X.UC_X86_REG_AX))
            u.reg_write(X.UC_X86_REG_IP,
                        struct.unpack('<H', u.mem_read((STK << 4) + sp, 2))[0])
            u.reg_write(X.UC_X86_REG_SP, sp + 2)
            u.reg_write(X.UC_X86_REG_EFLAGS, 2)         # (ZF = 0: wa_lkabsent's "here")
        at = (SEG << 4) + self.sy[name]
        self.u.hook_add(U.UC_HOOK_CODE, hook, begin=at, end=at)

    def call(self, name, si=0):
        u = self.u
        for r, v in ((X.UC_X86_REG_CS, SEG), (X.UC_X86_REG_DS, SEG), (X.UC_X86_REG_ES, SEG),
                     (X.UC_X86_REG_SS, STK), (X.UC_X86_REG_SP, 0xF000), (X.UC_X86_REG_SI, si)):
            u.reg_write(r, v)
        u.mem_write((STK << 4) + 0xF000, struct.pack('<H', STOP))
        u.emu_start((SEG << 4) + self.sy[name], (SEG << 4) + STOP, count=200000)
        if u.reg_read(X.UC_X86_REG_IP) != STOP:
            raise RuntimeError('%s did not return' % name)


def fleet(edit=None):
    g, bad = Game(FLEET, edit), []
    g.stub('wf_touch')
    for room in (0, 2):
        for up in (1, 0):
            for turn, d, same in ((9, 0, 1), (9, 0, 0), (9, -1, 0), (9, 1, 0), (9, -2, 0),
                                  (9, -9, 0), (9, 2, 0), (9, 300, 0), (400, -300, 0)):
                g.put('mt_blk', [room], MT_ON)
                g.put('wf_connected', [up])
                g.put('wf_conflict', [0])
                g.put('wf_peerready', [1])
                g.put('wf_chatpending', [0])
                g.word('wf_turn', turn)
                g.word('wf_peerturn', turn)
                g.word('wf_hash', 0x1234)
                g.put('wf_rxbuf', bytes(64))
                g.word('wf_rxbuf', turn + d, 16)
                g.put('wf_rxbuf', [1], 18)
                g.word('wf_rxbuf', 0x1234 if same else 0x4321, 59)
                g.hits.clear()
                # (one turn to either side, the shot is on its way: no history yet)
                other = not same if d == 0 else abs(d) > 1
                late = d < -1 and room and up
                if not up and not other:
                    continue            # (the link restored: a sound and a line)
                g.call('wf_sync_take')
                got = g.byte('wf_conflict'), len(g.hits)
                want = (0, 0) if late else (1, 0) if other else (0, 1)
                if got != want:
                    bad.append('WireFleet, %s, link %s, turn %+d: conflict %d, heard %d' % (
                        'room' if room else 'cable', 'up' if up else 'quiet', d, *got))
    return bad


def arena(edit=None):
    g, bad = Game(ARENA, edit), []
    for n in ('wa_phurt', 'wa_hurt', 'wa_slotfig', 'wa_lkabsent'):
        g.stub(n)
    FR = 0xFE00                         # (past the image and its bss)
    for start, words, want in ((0, (20, 40, 20, 40, 60), 60), (100, (160, 130, 160), 60),
                               (65500, (65530, 10, 65530, 10, 30), 66),
                               (5, (5, 5), 0), (0, (30, 30, 0, 30), 30)):
        g.word('wa_lkdin', start)
        g.put('wa_pdead', [0])
        g.hits.clear()
        for w in words:
            g.word(FR, w, 10)
            g.call('wa_lksnapin.acked', FR)
        if sum(g.hits) != want:
            bad.append('WireArena, damage %r after %d: %d charged, %d dealt' % (
                words, start, sum(g.hits), want))
    for start, counts, want in ((0, (20, 40, 20, 40), 40), (240, (250, 4, 250, 4, 9), 25)):
        g.put('wa_lkbdin', [start, 0])
        g.put('wa_lknp', [2])
        g.put('wa_lkrf', [0])
        total = 0
        for n in counts:
            g.hits.clear()
            g.put(FR, [n, 0], 13)
            g.call('wa_lkbhits', FR)
            total += g.hits[-1] & 255 if g.hits else 0      # (wa_hurt's, the last)
        if total != want:
            bad.append('WireArena, a bot\'s counter %r after %d: %d charged, %d dealt' % (
                counts, start, total, want))
    return bad


MT_ON = int(re.search(r'^MT_ON\s+equ (\d+)', (ROOT / 'apps/os88match.inc').read_text(), re.M)[1])
RED = [
    ('a late SYNC is a conflict', fleet, ('    ja .apart\n', '    ja .conflict\n')),
    ('the cable\'s rule gone', fleet, ('.apart:\n    cmp byte [mt_blk+MT_ON], 0\n    je .conflict\n',
                                       '.apart:\n')),
    ('a late damage word kept', arena, ('    jae .out                    ; network', '    nop         ; network')),
    ('a late bot counter kept', arena, ('    jae .n\n    mov [wa_lkbdin+bx], ah\n',
                                        '    mov [wa_lkbdin+bx], ah\n')),
]


def main():
    if '--red' in sys.argv:
        missed = 0
        for name, run, edit in RED:
            bad = run(edit)
            missed += not bad
            print('%s %s: %s' % ('ok  ' if bad else 'MISS', name, bad[:1] or 'nothing failed'))
        sys.exit(1 if missed else 0)
    bad = fleet() + arena()
    for b in bad:
        print('  FAIL', b)
    print('wglate: %s' % ('FAIL - %d' % len(bad) if bad else
                          'ok - late datagrams do no harm in WireFleet and WireArena'))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
