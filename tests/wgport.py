#!/usr/bin/env python3
"""One UDP port, two programs (SPEC.md 72.24, 155.9): who holds it, who may
let it go, and what apps/os88udp.inc says when it cannot.

    python3 tests/wgport.py              # the row
    python3 tests/wgport.py --red        # the failing case (below)
    python3 tests/wgport.py --fixture    # host only: assemble the two
                                         # programs and their disk, no guest

**QEMU, BY THE CLOSED LIST** (docs/TESTING.md): the subject is ETHER.DRV and
MartyPC has no network card. One guest, the shipped system disk in A:, QEMU's
ne2k_isa on a `-netdev socket` whose other end is this file, which answers
nothing - no DHCP, no ARP - and puts broadcast datagrams on the wire.

THE TWO PROGRAMS are one source (SRC below), assembled here with the letter A
or B, and each is apps/os88udp.inc and a one-byte mailbox: the test writes a
command, the program's next timer tick runs it and stores AX and CF. So what
is under test is the shipped include and the shipped driver, called from two
instances, and not a model of either.

The legs, in order:
  1. A opens with no address on the machine: NETE_NOLINK, yet the port is
     HELD, the driver attached by that one call, and no socket pool claimed;
  2. A closes what it held without an address: the port is free;
  3. an address (poked: DHCP is b4wake's subject): A is up;
  4. B opens the same port: NETE_BUSY. Its release does nothing, CF = 0;
  5. A still hears a broadcast, B does not, and a two-byte datagram is dropped;
  6. the card busy (eth_busy poked, as if another task were inside): A's close
     answers CF = 1 and A still holds; asked again with the card free, it lets go;
  7. B has the port now, and A is the one told NETE_BUSY; B closes;
  8. A takes the wire raw: B's bind is NETE_BUSY. A gives it back: B binds.

THE FAILING CASE. `--red` makes the driver believe the port is B's just before
leg 4 (eth_uslot poked), which is what a bind without the owner check amounts
to: B's open then succeeds and its release lets A's port go, and legs 4 and 5
go red. Reasoned, not poked: leg 6 goes red when ud_close clears UD_HELD
before it has looked at the answer, leg 2 when it looks at UD_ON, and leg 8
without the raw check in eth_v_udp.

NOT YET RUN: written with the carrier (docs/plans/WIREGAMES-PLAN.md W1.2) and
checked on the host only; its first run is the plan's final soak.
"""
import os
import re
import socket
import struct
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]

PORT = 30155                            # os88match.inc's MT_PORT
NOLINK, BUSY = 1, 2                     # netpkg.inc's NETE_*
NETV_RAW, NETV_UDP, NETV_UDPTX = 15, 18, 19
OPEN, CLOSE, VERB = 1, 2, 3             # the mailbox's commands
ETH_ROW, DRVR_SZ, DRVR_SEG = 2, 16, 2   # drv_tab row 2 (tests/ethernet.py)
ADDR = bytes([10, 7, 0, 15])
fails = []

SRC = r"""
%include "os88api.inc"
%include "netpkg.inc"
    OS88_HEADER WHO, wg_entry, 0, OS88_HIGH | OS88_HIGHMEM
UD_PORT     equ 30155

wg_entry:
    push si
    mov si, wg_tpl
    call OSAPI_WM_CREATE
    jc .out
    mov ax, 2
    call OSAPI_WM_TIMER         ; (kern_big and kern_mega)
    clc
.out:
    pop si
    ret

wg_paint:
    ret

; the window's timer: one command out of the mailbox, then what came
wg_timer:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov bx, si
    mov ax, 2
    call OSAPI_WM_TIMER
    mov cl, [wg_cmd]
    or cl, cl
    jz .poll
    xor ax, ax
    cmp cl, 2
    jb .open
    je .close
    mov bh, DRVC_NET            ; 3: a verb of the driver's, as it stands
    mov bl, [wg_verb]
    mov al, [wg_al]
    mov cx, [wg_cx]
    mov di, ud_blk+UD_BCAST     ; (NETV_UDPTX's address; the others': see do)
    cmp bl, NETV_UDPTX
    je .door
    xor di, di
.door:
    call OSAPI_DRV_CALL
    jmp .said
.open:
    call ud_open
    jmp .said
.close:
    call ud_close
.said:
    mov [wg_ax], ax
    mov al, 0
    adc al, 0
    mov [wg_cf], al
    mov byte [wg_cmd], 0        ; LAST: the answer is whole
.poll:
    mov cx, 8
    call ud_poll
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

ud_take:
    inc word [wg_took]
    mov [wg_len], cl
    mov al, [si]
    mov [wg_first], al
    ret

wg_tpl:
    dw WINX, WINY, 120, 50
    dw wg_ttl, wg_cls
    OS88_CLASS wg_cls, 0, PAINT, wg_paint, ONTIMER, wg_timer
wg_ttl:     db WHO, 0
wg_who:     db 'WGP', WHO       ; which of the two this region is
%include "os88udp.inc"

    OS88_BSS 12 + UD_SIZE
    OS88_IMAGE_END
wg_cmd      equ os88_image_end + 0
wg_verb     equ os88_image_end + 1
wg_al       equ os88_image_end + 2
wg_cf       equ os88_image_end + 3
wg_cx       equ os88_image_end + 4
wg_ax       equ os88_image_end + 6
wg_took     equ os88_image_end + 8
wg_len      equ os88_image_end + 10
wg_first    equ os88_image_end + 11
ud_blk      equ os88_image_end + 12
"""


def check(ok, what):
    print('  %s %s' % ('ok  ' if ok else 'FAIL', what), flush=True)
    if not ok:
        fails.append(what)
    return ok


def fixture(d):
    """The two programs and a 360 KB disk with both, in directory d: the
    disk's path, and the symbols (the letter moves no offset: checked)"""
    maps, pkgs = [], []
    for who, y in (('A', 30), ('B', 100)):
        asm, out = d / ('wgp%s.asm' % who), d / ('wgp%s.bin' % who)
        mp, pkg = d / ('wgp%s.map' % who), d / ('WGP%s.O88' % who)
        asm.write_text("%%define WHO '%s'\n%%define WINX 480\n"
                       "%%define WINY %d\n" % (who, y) + SRC +
                       '\n[map all %s]\n' % mp)
        subprocess.run(['nasm', '-f', 'bin', '-w+error', '-I', 'apps/', '-I',
                        'drivers/net/', '-o', str(out), str(asm)],
                       check=True, cwd=ROOT)
        subprocess.run([sys.executable, 'tools/os88pkg.py', str(out), '-o',
                        str(pkg)], check=True, cwd=ROOT, capture_output=True)
        pkgs.append(str(pkg))
        sy = {}
        for line in mp.read_text().splitlines():
            m = re.match(r'^\s+([0-9A-Fa-f]+)\s+([0-9A-Fa-f]+)\s+(\S+)\s*$',
                         line) or re.match(r'^\s*([0-9A-Fa-f]+)()\s+'
                                           r'((?:wg_|ud_)\S+)\s*$', line)
            if m:
                sy[m.group(3)] = int(m.group(1), 16)
        maps.append(sy)
    if maps[0] != maps[1]:
        sys.exit('wgport: the two programs are not laid out alike')
    for name in ('os88_image_end', 'wg_who', 'wg_cmd', 'ud_blk'):
        if name not in maps[0]:
            sys.exit('wgport: no %s in the map' % name)
    img = d / 'wgport.img'
    subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '360',
                    '-o', str(img)] + pkgs, check=True, cwd=ROOT,
                   capture_output=True)
    return img, maps[0]


class Wire:
    """The card's other end: one QEMU stream socket (a 4-byte big-endian
    length, then the frame). What the guest sends is read and dropped"""

    def __init__(self):
        self.srv = socket.socket()
        self.srv.bind(('127.0.0.1', 0))
        self.srv.listen(1)
        self.port = self.srv.getsockname()[1]
        self.sk = None
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        try:
            self.sk, _ = self.srv.accept()
            while self.sk.recv(65536):
                pass
        except OSError:
            pass

    def datagram(self, data, port=PORT):
        """a broadcast datagram from 10.7.0.99:30155"""
        udp = struct.pack('!HHHH', PORT, port, 8 + len(data), 0) + data
        ip = bytearray(struct.pack('!BBHHHBBH4s4s', 0x45, 0, 20 + len(udp),
                                   0, 0, 64, 17, 0, bytes([10, 7, 0, 99]),
                                   b'\xff' * 4))
        t = sum(struct.unpack('!10H', bytes(ip)))
        while t >> 16:
            t = (t & 0xFFFF) + (t >> 16)
        ip[10:12] = struct.pack('!H', ~t & 0xFFFF)
        fr = (b'\xff' * 6 + b'\x02\0\0\0\0\x09' + b'\x08\0' + bytes(ip) + udp)
        fr += bytes(max(0, 60 - len(fr)))
        self.sk.sendall(len(fr).to_bytes(4, 'big') + fr)

    def close(self):
        for s in (self.sk, self.srv):
            if s:
                s.close()


def run(d, red):
    import dispapps
    import dispcp
    import ethernet
    import os88qemu as Q
    import wireball as W

    img, sy = fixture(d)
    esy = ethernet.ether_syms()
    wire = Wire()
    _map = dispapps._map
    dispapps._map = lambda app, defines=(): (sy if app == 'wgport'
                                             else _map(app, defines))
    m = W.Machine(d, 0, app='wgport', filename='WGPA.O88', disk=str(img),
                  prefix='', extra=(
                      '-netdev', 'socket,id=n0,connect=127.0.0.1:%d'
                      % wire.port, '-device',
                      'ne2k_isa,netdev=n0,iobase=0x300,irq=5,'
                      'mac=52:54:00:12:34:60'))
    try:
        # B off the same Disk window, which the first launch left open
        wx, wy = dispcp.win_rect(m, W.S, dispcp.win_list(m, W.S)[0])[:2]
        m.mo.click(wx + 150, wy + 150)  # (A is in front: a press raises it only)
        W.settle(m)
        dispcp.open_named(m, m.mo, W.S, W.settle, wx, wy, 'WGPB.O88')
        segs = {}

        def find():
            for i in range(8):
                p = dispapps.pkg_seg(m, i)
                if p is None:
                    break
                tag = m.readseg(p[1], sy['wg_who'], 4)
                if tag[:3] == b'WGP':
                    segs[chr(tag[3])] = int(p[1])
            return len(segs) == 2
        if not Q.acted(m, find, secs=10, what='both programs open'):
            sys.exit('wgport: the two programs did not both open: %s' % segs)

        def put(seg, values):
            """[(offset, value, bytes)...] written with the guest stopped"""
            m.seg = seg
            for i, (off, _, _) in enumerate(values):
                m.sy['wgp_poke%d' % i] = off
            m.put([('wgp_poke%d' % i, v, n)
                   for i, (_, v, n) in enumerate(values)])

        def word(seg, off, n=2):
            return int.from_bytes(m.readseg(seg, off, n), 'little')

        def do(who, cmd, verb=0, al=0, cx=0, secs=10):
            """a command in who's mailbox: (CF, AX) once it is answered"""
            s = segs[who]
            put(s, [(sy['wg_verb'], verb, 1), (sy['wg_al'], al, 1),
                    (sy['wg_cx'], cx, 2), (sy['wg_cmd'], cmd, 1)])
            if not Q.acted(m, lambda: word(s, sy['wg_cmd'], 1) == 0,
                           secs=secs, what="%s's answer" % who):
                sys.exit('wgport: %s never answered command %d' % (who, cmd))
            return word(s, sy['wg_cf'], 1), word(s, sy['wg_ax'])

        def retry(who, cmd, **kw):
            """...asked again while the OTHER program's poll is what made the
            card busy, which is no answer about the port"""
            for _ in range(5):
                r = do(who, cmd, **kw)
                if r != (1, BUSY):
                    break
            return r

        def state(who):
            return tuple(m.readseg(segs[who], sy['ud_blk'] + 6, 2))

        def eseg():
            return word(0, W.S('drv_tab') + ETH_ROW * DRVR_SZ + DRVR_SEG)

        def drv(name, n=2):
            return word(eseg(), esy[name], n)

        # 1, 2: no address
        r = do('A', OPEN, secs=60)      # (attaches, and waits 6 s for DHCP)
        check(r == (1, NOLINK), 'A opens with no address: NETE_NOLINK %r'
              % (r,))
        check(state('A') == (0, 1) and drv('eth_uport') == PORT,
              '...and holds the port: UD_ON, UD_HELD %r, eth_uport %d'
              % (state('A'), drv('eth_uport')))
        check(drv('sk_seg') == 0, '...with no socket pool claimed')
        r = retry('A', CLOSE)
        check(r[0] == 0 and state('A') == (0, 0) and drv('eth_uport') == 0,
              'A lets go a port held without an address')
        # 3
        put(eseg(), [(esy['eth_ip'], int.from_bytes(ADDR, 'little'), 4)])
        r = retry('A', OPEN)
        check(r[0] == 0 and state('A') == (1, 1), 'an address: A is up %r'
              % (r,))
        check(m.readseg(segs['A'], sy['ud_blk'], 6) ==
              ADDR + struct.pack('<H', PORT), '...at 10.7.0.15:30155')
        # 4
        owner = drv('eth_uslot', 1)
        if red:                         # the owner check, taken out
            mask = drv('eth_users')
            other = [i for i in range(16) if mask >> i & 1 and i != owner]
            if not other:               # (B has asked nothing yet)
                do('B', VERB, verb=NETV_UDP, al=0)
                mask = drv('eth_users')
                other = [i for i in range(16) if mask >> i & 1 and i != owner]
            put(eseg(), [(esy['eth_uslot'], other[0], 1)])
        r = do('B', OPEN)
        check(r == (1, BUSY) and state('B') == (0, 0),
              'B opens the same port: NETE_BUSY %r' % (r,))
        r = retry('B', VERB, verb=NETV_UDP, al=0)
        check(r[0] == 0 and drv('eth_uport') == PORT
              and drv('eth_uslot', 1) == owner,
              "B's release does nothing, and is no error %r" % (r,))
        put(segs['B'], [(sy['ud_blk'] + 8, 0xFFFF, 2), (sy['ud_blk'] + 10, 0xFFFF, 2),
                        (sy['ud_blk'] + 12, PORT, 2)])  # (UD_BCAST: needs no ARP,
        r = retry('B', VERB, verb=NETV_UDPTX, cx=5)     # so only the owner check refuses)
        check(r == (1, NOLINK), "B cannot send from A's port %r" % (r,))
        # 5
        t = {w: word(segs[w], sy['wg_took']) for w in 'AB'}
        wire.datagram(b'xy')
        wire.datagram(b'hello')
        Q.acted(m, lambda: word(segs['A'], sy['wg_took']) != t['A'], secs=5,
                what="A's datagram")
        Q.pace(m, .5)
        got = {w: word(segs[w], sy['wg_took']) - t[w] for w in 'AB'}
        check(got == {'A': 1, 'B': 0}, 'A hears the five bytes, nobody the '
              'two: %r' % (got,))
        check(m.readseg(segs['A'], sy['wg_len'], 2) == b'\x05h',
              '...whole')
        # 6
        for _ in range(8):              # (a poke inside a verb is undone by
            put(eseg(), [(esy['eth_busy'], 1, 1)])  # that verb's own end)
            Q.pace(m, .3)
            if drv('eth_busy', 1) == 1:
                break
        r = do('A', CLOSE)
        check(r == (1, BUSY) and state('A')[1] == 1 and
              drv('eth_uport') == PORT,
              'A closes on a busy card: refused, still held %r' % (r,))
        put(eseg(), [(esy['eth_busy'], 0, 1)])
        r = retry('A', CLOSE)
        check(r[0] == 0 and state('A') == (0, 0) and drv('eth_uport') == 0,
              '...and asked again it lets go %r' % (r,))
        # 7
        r = retry('B', OPEN)
        check(r[0] == 0 and state('B') == (1, 1), 'B has it now %r' % (r,))
        r = do('A', OPEN)
        check(r == (1, BUSY), '...and A is told NETE_BUSY %r' % (r,))
        r = retry('B', CLOSE)
        check(r[0] == 0 and drv('eth_uport') == 0, 'B lets go')
        # 8
        r = retry('A', VERB, verb=NETV_RAW, al=1)
        check(r[0] == 0 and drv('eth_raw', 1) == 1, 'A takes the wire raw')
        r = do('B', OPEN)
        check(r == (1, BUSY) and state('B') == (0, 0) and
              drv('eth_uport') == 0, 'B binds under it: NETE_BUSY %r' % (r,))
        r = retry('A', VERB, verb=NETV_RAW, al=0)
        check(r[0] == 0 and drv('eth_raw', 1) == 0, 'A gives the wire back')
        r = retry('B', OPEN)
        check(r[0] == 0 and state('B') == (1, 1), '...and B binds %r' % (r,))
    finally:
        m.cleanup()
        wire.close()


def main():
    os.chdir(ROOT)
    with tempfile.TemporaryDirectory() as d:
        if '--fixture' in sys.argv:
            img, sy = fixture(Path(d))
            print('wgport: %s, %d bytes, the image ends at %#x'
                  % (img.name, img.stat().st_size, sy['os88_image_end']))
            return
        run(Path(d), '--red' in sys.argv)
    if fails:
        print('wgport: FAIL - %d:' % len(fails))
        for f in fails:
            print('  ' + f)
        sys.exit(1)
    print('wgport: ok - one port, one owner')


if __name__ == '__main__':
    main()
