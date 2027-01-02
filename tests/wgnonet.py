#!/usr/bin/env python3
"""WireGames with nothing to play on (SPEC.md 155.10): the right line, the
buttons that cannot act greyed, and no disk read while it waits.

    python3 tests/wgnonet.py            # the row
    python3 tests/wgnonet.py --red      # the failing case (below)

QEMU, for tests/wgroom.py's reason. Two boots:

  1. NO CARD. The window paints first, says so, and then reads the driver once:
     *WireGames needs an Ethernet card.* Create... is greyed and Refresh is not.
     Five guest seconds pass with no transfer on either floppy. With the system
     disk taken out Refresh says *Put the system disk in and press Refresh.*,
     and again nothing more is read. With it back, the first line.
  2. A CARD AND NO DHCP. *Getting a network address...*, then *No network
     address. See Control Panel, Ethernet.* The port is asked for twice a
     second and neither floppy is read for it. Then the machine is given an
     address (poked into ETHER.DRV, which has stopped asking DHCP by then, as
     if typed into Control Panel): by itself Create... comes alive, and the
     status line looks for rooms.

THE FAILING CASE. `--red` builds the lobby with os88udp.inc's `mov ah, 1`
taken out of ud_open's refusal, so DRVE_* 1 and 2 come back as the numbers of
*no address yet* and *busy*. With the system disk out the lobby then asks
again twice a second, and says the network has no address: two checks of boot 1
go red.

NOT YET RUN (docs/plans/WIREGAMES-PLAN.md W1.3): its first run is the plan's
final soak.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import wgroom as G

ADDR = bytes([10, 7, 0, 20])
fails = []


def check(ok, what):
    print('  %s %s' % ('ok  ' if ok else 'FAIL', what), flush=True)
    if not ok:
        fails.append(what)


def red_disk(d):
    """A 360 KB disk with a lobby whose ud_open forgets what refused it."""
    src = (G.ROOT / 'apps/os88udp.inc').read_text()
    line = '    mov ah, 1                   ; (CF = 1 still)\n'
    if src.count(line) != 1:
        sys.exit('wgnonet: os88udp.inc has moved, and --red with it')
    (d / 'os88udp.inc').write_text(src.replace(line, '    mov ah, 0\n'))
    subprocess.run(['nasm', '-f', 'bin', '-w+error', '-I', str(d) + '/', '-I',
                    'apps/', '-I', 'apps/wiregames/', '-I', 'drivers/net/', '-o',
                    str(d / 'wiregame.bin'), 'apps/wiregames/wiregames.asm'],
                   check=True)
    subprocess.run([sys.executable, 'tools/os88pkg.py', str(d / 'wiregame.bin'),
                    '-o', str(d / 'WIREGAME.O88')], check=True, capture_output=True)
    img = d / 'red.img'
    subprocess.run([sys.executable, 'tools/os88disk.py', '--size', '360', '-o',
                    str(img), str(d / 'WIREGAME.O88'), '--folder',
                    'SYSTEM/APPDATA'], check=True, capture_output=True)
    return str(img)


def still(m, secs=5):
    """Transfers in `secs` guest seconds."""
    import os88qemu as Q
    Q.pace(m, 1)
    a = m.reads()
    Q.pace(m, secs)
    return m.reads() - a


def no_card(d, disk):
    card = 'WireGames needs an Ethernet card.'
    m = G.machine()(d, 0, None, disk)
    try:
        bad = G.equ('NW_BAD')
        m.until(lambda: m.byte('wg_net') == bad, 'the driver refused', 60)
        m.says(card)
        check(True, 'no card: %s' % card)
        b = m.buttons()
        check(not b['Create...'][0] and not b['Join'][0] and b['Refresh'][0],
              'only Refresh can act: %r' % {k: v[0] for k, v in b.items()})
        n = still(m)
        check(n == 0, 'five seconds and %d transfers' % n)
        image = [x['inserted']['file'] for x in m.qmp('query-block')
                 if x['device'] == 'floppy0'][0]
        m.qmp('eject', device='floppy0', force=True)
        m.press('Refresh')
        out = 'Put the system disk in and press Refresh.'
        try:
            m.says(out, 30)
        except AssertionError:
            pass
        check(m.status() == out, 'the system disk out: %r' % m.status())
        n = still(m)
        check(n == 0 and m.byte('wg_net') == bad,
              '...and it waits to be asked: %d transfers, net %d'
              % (n, m.byte('wg_net')))
        m.qmp('blockdev-change-medium', device='floppy0', filename=image,
              format='raw')
        if m.buttons()['Refresh'][0]:
            m.press('Refresh')
            try:
                m.says(card, 30)
            except AssertionError:
                pass
        check(m.status() == card, '...back in: %r' % m.status())
    finally:
        m.cleanup()


def no_address(d, disk):
    net = G.cable(1, dhcp=False)
    m = G.machine()(d, 0, net, disk)
    try:
        none = 'No network address. See Control Panel, Ethernet.'
        m.says(none, 90)
        check(True, 'no DHCP: %s' % none)
        check(not m.buttons()['Create...'][0], 'Create... is greyed')
        n = still(m)
        check(n == 0, 'asked for twice a second with %d transfers' % n)
        import ethernet
        import wireball as W
        from wgport import DRVR_SEG, DRVR_SZ, ETH_ROW
        seg = int.from_bytes(m.read(W.S('drv_tab') + ETH_ROW * DRVR_SZ +
                                    DRVR_SEG, 2), 'little')
        mine, m.seg = m.seg, seg
        m.sy['wg_ethip'] = ethernet.ether_syms()['eth_ip']
        m.put([('wg_ethip', int.from_bytes(ADDR, 'little'), 4)])
        m.seg = mine
        up = G.equ('NW_UP')
        m.until(lambda: m.byte('wg_net') == up, 'an address, late')
        m.until(lambda: m.buttons()['Create...'][0], 'Create... comes alive')
        check(m.mem('ud_blk', 4) == ADDR, 'up at %r by itself'
              % list(m.mem('ud_blk', 4)))
        check(m.status().startswith('Looking for rooms.'), m.status())
    finally:
        m.cleanup()
        net.close()


def main():
    os.chdir(G.ROOT)
    with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
        disk = red_disk(Path(d1)) if '--red' in sys.argv else G.DISK
        no_card(d1, disk)
        no_address(d2, disk)
    if fails:
        print('wgnonet: FAIL - %d:' % len(fails))
        for f in fails:
            print('  ' + f)
        sys.exit(1)
    print('wgnonet: ok - it says why, and waits quietly')


if __name__ == '__main__':
    main()
