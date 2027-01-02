#!/usr/bin/env python3
"""wgmega - WireGames in protected mode, where a fault is a fault (SPEC.md 155).

    make mega wiregames && python3 tests/wgmega.py [--keep DIR]

wglanmega and wgfleetmega are QEMU, which accepts selectors a 286 does not
(docs/BOCHS.md). This is one machine under Bochs, kern_mega, with an NE2000 on
Bochs's slirp, and the other player is this script: its datagrams come in
through a forwarded UDP port and the answers go back the same way.

  1. The lobby opens, attaches ETHER.DRV and has an address by DHCP.
  2. Create..., Create: a room on this machine. The script JOINs, is seen in a
     seat, and is ready.
  3. Start: the script gets its GO and answers GOT, then RUN. The link is
     written and WireFleet opens by it, with seat 0's ticket for the script's
     address, and binds the port. A damaged frame does no harm.
  4. WireFleet closed, Back to the Room: the room is open again.

And over all of it no `kern_mega FAULT` or `CLOSED` line (a package's #GP).

THE FAILING CASE is `--red`: wl_go without its `push es`/`pop es`
(SPEC.md 11), so the lobby goes on with the kernel's segment in ES.
"""
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
os.environ['OS88_BUILD'] = str(ROOT / 'build/megak')
os.chdir(ROOT)


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


work = tempfile.mkdtemp(prefix='wgmega-')
PORT = free_port()
Path(work, 'slirp').write_text('# slirp config\nhostfwd = udp::%d-:30155\n' % PORT)
os.environ['OS88_BOCHS_SLIRP'] = str(Path(work, 'slirp'))
import dispcp                                                   # noqa: E402
import os88bochs                                                # noqa: E402
import os88sym                                                  # noqa: E402
import wgproto as wg                                            # noqa: E402
import wgroom as G                                              # noqa: E402

ETHER_BIT = 0x10                        # kernel/driver.inc drv_cfgbit
MT_ON = int(re.search(r'^MT_ON\s+equ\s+(\w+)', Path('apps/os88match.inc').read_text(), re.M)[1], 0)
KEY = b'\x51\x52\x53\x54'
fails = []


def check(ok, what):
    print('  %s %s' % ('ok  ' if ok else 'FAIL', what), flush=True)
    if not ok:
        fails.append(what)
    return ok


def disk(red):
    pkg, sy = 'build/wiregame.o88', os88sym._parse_map('build/wiregame.map')[0]
    if red:
        import wglan as L
        pkg = L.lobby(Path(work), [('wglaunch.inc', '        ; the caller draws next: 155.7)\n    pop es\n',
                                    '        ; (broken)\n    add sp, 2\n')])
        sy = dict(L.MAP)
    Path(work, 'WIREGAME.CFG').write_bytes(b'nick PEDRO\r\nroom FLEET NIGHT\r\ngame 2\r\n')
    img = str(Path(work, 'b.img'))
    subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '1440', '-o', img, pkg,
                    'build/wireflet.o88', 'SYSTEM/APPDATA:' + str(Path(work, 'WIREGAME.CFG'))],
                   check=True, capture_output=True)
    return img, sy


class Ana:
    """The other player, on the host."""

    def __init__(self):
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.s.bind(('127.0.0.1', 0))
        self.s.settimeout(.2)
        self.got = []

    def say(self, d):
        self.s.sendto(d, ('127.0.0.1', PORT))

    def hear(self):
        try:
            while True:
                self.got.append(self.s.recv(256))
        except OSError:
            pass
        return self.got

    def newest(self, kind):
        for d in reversed(self.hear()):
            try:
                m = wg.envelope(d, wg.TO_CLIENT)
            except wg.Bad:
                continue
            if m.kind == kind:
                return wg.fields(m, d)


def play(red):
    img, sy = disk(red)
    fsy = os88sym._parse_map('build/wireflet.map')[0]
    out = tempfile.mkdtemp(prefix='wgmega-box-')
    disp = None if os.environ.get('OS88_BOCHS_DISPLAY') else os88bochs.take_display()
    box = os88bochs.Box(out, [], bimg=img, btype='1_44', display=disp, ne2k=True,
                        cfg=ETHER_BIT)
    ana = Ana()

    def mem(name, n, off=0):
        return box.pkg_read('WireGames', sy[name] + off, n)

    def byte(name):
        return mem(name, 1)[0]

    def buttons():
        n = mem('ui_btrec', 8)[6]
        was, rects, d = mem('ui_bwas', 4 * n), mem('ui_brect', 8 * n), {}
        for i in range(n):
            p, flags = struct.unpack_from('<HH', was, 4 * i)
            r = struct.unpack_from('<4H', rects, 8 * i)
            label = box.pkg_read('WireGames', p, 20).split(b'\0')[0].decode('latin-1')
            d[label] = (not flags & 1, (r[0] + r[2]) // 2, (r[1] + r[3]) // 2)
        return d

    def act(label):
        box.until(lambda: buttons().get(label, (0,))[0], label + ' can act', secs=40)
        box.click(*buttons()[label][1:], what=label)

    try:
        box.up()
        box.capture()
        # 1
        box.dbl(591, 105, "B:'s Disk window")
        box.dbl(150, 159, 'WIREGAME.O88')
        box.until(lambda: box.pkg_base('WireGames') is not None, 'the lobby', secs=40)
        box.until(lambda: byte('wg_net') == G.equ('NW_UP'), 'an address', secs=90)
        check(mem('ud_blk', 4) == bytes([10, 0, 2, 15]), 'up at %r, the region at %06Xh'
              % (list(mem('ud_blk', 4)), box.pkg_base('WireGames')))
        # 2
        act('Create...')
        act('Create')
        box.until(lambda: byte('cl_state') == wg.ROOM, 'a room made', secs=60)
        d = mem('cl_seat', 64)
        m = wg.fields(wg.envelope(d, wg.TO_CLIENT), d)
        sid, rid = m.sid, m.w

        def joined():
            ana.say(wg.d_join(sid, rid, KEY, 'ANA', 2, 1))
            return ana.newest(wg.SEAT)
        box.until(joined, 'ANA has a seat', secs=40, poll=.5)
        check(ana.newest(wg.SEAT).seat == 1, 'ANA sits in seat 1')

        def ready():
            s = ana.newest(wg.SEAT)
            ana.say(wg.d_stay(sid, rid, KEY, True, s.gen))
            return buttons().get('Start', (0,))[0]
        box.until(ready, 'Start can act', secs=40, poll=.5)
        # 3
        act('Start')

        def go():
            g = ana.newest(wg.GO)
            if g:
                ana.say(wg.d_got(sid, rid, KEY, 0, g.tag))
            return g and ana.newest(wg.RUN)
        box.until(go, 'GO and RUN', secs=60, poll=.3)
        box.until(lambda: box.pkg_base('WireFleet') is not None, 'WireFleet opens', secs=90)
        box.until(lambda: box.pkg_read('WireFleet', fsy['mt_blk'] + MT_ON, 1) == b'\2',
                  'WireFleet has the port', secs=60)
        box.shot(str(Path(out, 'game.png')))
        check(True, 'WireFleet opened by the link and holds the port')
        t = wg.parse_ticket(mem('cl_ticket', 20).decode())
        me = wg.address('127.0.0.1', ana.s.getsockname()[1])    # (as slirp shows us)
        check(t and t[:2] == (0, 2) and t[3] == me,
              'its ticket: %r' % (t,))
        ana.say(b'WF\1' + bytes(61))    # (the right length, a bad CRC)
        time.sleep(1)
        # 4: the front window's close box
        raw = box.read('wm_wins', dispcp.MAX_WIN * dispcp.WIN_SIZE)
        w16 = lambda b, i: b[i] | b[i + 1] << 8                 # noqa: E731
        ws = [raw[i:i + dispcp.WIN_SIZE] for i in range(0, len(raw), dispcp.WIN_SIZE)]
        big = max((w for w in ws if w16(w, dispcp.W_FLAGS) & 3 == 3),
                  key=lambda w: w16(w, dispcp.W_W) * w16(w, dispcp.W_H))
        box.click(w16(big, dispcp.W_X) + 14, w16(big, dispcp.W_Y) + 9, 'the close box')
        box.until(lambda: box.pkg_base('WireFleet') is None, 'WireFleet closes', secs=40)
        act('Back to the Room')
        box.until(lambda: byte('cl_state') == wg.ROOM and byte('wg_net') == G.equ('NW_UP'),
                  'back in the room', secs=60)
        check(True, 'the game closed, and the room is open again')
    finally:
        bad = box.faults()
        for b in bad[:4]:
            print('      ' + b)
        check(not bad, 'no kern_mega FAULT or CLOSED line')
        try:
            box.shot(str(Path(out, 'last.png')))
        except Exception:               # noqa: BLE001
            pass
        box.stop()
        if '--keep' in sys.argv:
            shutil.copytree(out, sys.argv[sys.argv.index('--keep') + 1], dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns('*.img', '*.fifo'))
        shutil.rmtree(out, ignore_errors=True)


def main():
    red, t0 = '--red' in sys.argv, time.time()
    try:
        play(red)
    except (RuntimeError, AssertionError) as e:
        check(False, str(e))
    shutil.rmtree(work, ignore_errors=True)
    print('wgmega: %.0f s under Bochs' % (time.time() - t0))
    if red:
        print('wgmega: %s' % ('ok - caught' if fails else 'FAIL - not caught'))
        sys.exit(0 if fails else 1)
    if fails:
        sys.exit('wgmega: FAIL - %d: %s' % (len(fails), '; '.join(fails)))
    print('wgmega: ok')


if __name__ == '__main__':
    main()
