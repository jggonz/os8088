#!/usr/bin/env python3
"""WireGames finds a game and writes its start file (SPEC.md 155.7), host only.

    python3 tests/wglaunch.py           # the row
    python3 tests/wglaunch.py --red     # the failing cases (below)

The whole built package under Unicorn, with its file calls answered by a small
model of volumes and folders. wl_find, wl_arm, wl_go, wl_clean, wl_locate and
the chooser's completion are called as the core calls them:

  * the order of 155.7: the remembered place, then fixed volumes before
    removable ones, and on each the lobby's folder, the root, GAMES and the
    game's own; a drive with no disk in it is asked once;
  * every game's link names its path, kind and volume and carries the whole
    ticket, at the longest path that fits; a longer one is WLE_LONG;
  * no SYSTEM\\APPDATA puts the link beside the lobby, a disk that refuses it
    is WLE_NOFILE, and a folder past a word is never given to the starter;
  * the starter, run from the copy the lobby hands over, asks for that link by
    its extension and refuses;
  * after every call the lobby stands where it stood. A cancelled chooser moves
    it, and the next search or save brings it back.

And the lobby around it, on a network that answers as it is told:

  * its clock is tools/wgproto.py's Clock; a room kept here outlives 15 seconds
    in which another program held this machine (155.4);
  * *Back to the Room* with no port to be had: Leave is live, and a refusal can
    be asked again; the LEAVE goes when the port comes (155.5);
  * *Reopen Room* does not ask about the other rooms, and Start does (155.1).

What no model shows is the kernel's half: tests/wgroom.py is the guest.

THE FAILING CASES. `--red` holds twelve broken copies, each caught.
"""
import random
import re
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
    print('wglaunch: cannot run - unicorn is not installed')
    sys.exit(2)

SEG, STK, KRN, CPY, STOP = 0x1000, 0x3000, 0x0060, 0x4000, 0xFFF0
NOENT, PROT, WPROT, BIG, NODISK = 4, 8, 9, 10, 1
FILES = ['WIREBALL.O88', 'WIREFLET.O88', 'WIRERENA.O88', 'BYTEOPLY.O88', 'DOMINO.O88']
TICKET = 'G11274A3C0A8001775CB'
FIXED, FLOPPY = 1, 0


def equ(name):
    """A cell's index or address, out of the SDK."""
    text = (ROOT / 'apps/os88api.inc').read_text()
    m = re.search(r'^%%xdefine %s\s+__OSAPI_RARE (0x\w+)' % name, text, re.M)
    if m:
        return int(m.group(1), 16)
    return int(re.search(r'^%%define %s\s+KERNEL_SEG:(0x\w+)' % name, text, re.M).group(1), 16)


DOORS = {equ('OSAPI_' + n): n for n in
         'FILE_HERE FILE_GOTO_QM FILE_READ FILE_WRITE FILE_WRITE_AT FILE_DELETE '
         'FILE_PATH VOL_KIND PKG_START'.split()}
CELLS = {equ('OSAPI_' + n): n for n in 'FILE_FIND_SEQ FILE_DLG GET_TICKS DRV_CALL'.split()}


def build(edit=None):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        if edit:
            name, old, new = edit
            src = (ROOT / 'apps/wiregames' / name).read_text()
            if src.count(old) != 1:
                sys.exit('wglaunch: %s has moved, and --red with it: %r' % (name, old))
            (d / name).write_text(src.replace(old, new))
        (d / 'm.asm').write_text('[map symbols %s]\n%%include "wiregames.asm"\n' % (d / 'm.map'))
        subprocess.run(['nasm', '-f', 'bin', '-w+error', '-I', str(d) + '/', '-I', 'apps/',
                        '-I', 'apps/wiregames/', '-I', 'drivers/net/', '-o', str(d / 'm.bin'),
                        str(d / 'm.asm')], check=True, cwd=ROOT)
        sym = {}
        for line in (d / 'm.map').read_text().splitlines():
            f = line.split()
            if len(f) in (2, 3) and all(re.fullmatch('[0-9A-F]+', x) for x in f[:-1]):
                sym[f[-1]] = int(f[0], 16)
        return (d / 'm.bin').read_bytes(), sym


class Disk:
    """A volume: folders by path ('' the root), each {name: bytes}."""

    def __init__(self, kind, **folders):
        self.kind, self.there, self.wp, self.far = kind, True, False, set()
        self.at = {'': {}}
        for path, names in folders.items():
            self.put(path.replace('__', '\\'), names)

    def put(self, path, names=()):
        part = ''
        for p in path.split('\\') if path not in ('', 'ROOT') else ():
            part = (part + '\\' + p).strip('\\')
            self.at.setdefault(part, {})
        self.at['' if path == 'ROOT' else path].update({n: b'x' * 900 for n in names})
        return self


class Lobby:
    def __init__(self, built, vols, home):
        image, self.sy = built
        self.vols, self.here = vols, home
        self.ids = ['']                 # a folder's cluster is its place here
        self.asked, self.docs, self.dlg, self.out = [], [], None, 0
        self.draws = False
        self.t, self.net = 0, 'ok'
        u = self.u = U.Uc(U.UC_ARCH_X86, U.UC_MODE_16)
        u.mem_map(0, 0x100000)
        u.mem_write(SEG << 4, image)
        u.mem_write(KRN << 4, b'\xCB' * 0x1000)      # every other cell: retf
        u.hook_add(U.UC_HOOK_INTR, self.door)
        u.hook_add(U.UC_HOOK_CODE, self.cell, begin=KRN << 4, end=(KRN << 4) + 0xFFF)
        self.put('wg_win', struct.pack('<H', 0x50))

    # --- its memory and registers ---------------------------------------------
    def r(self, n, v=None):
        k = getattr(X, 'UC_X86_REG_' + n)
        if v is None:
            return self.u.reg_read(k)
        self.u.reg_write(k, v)

    def put(self, name, data, off=0):
        self.u.mem_write((SEG << 4) + self.sy[name] + off, data)

    def get(self, name, n=1, off=0):
        b = bytes(self.u.mem_read((SEG << 4) + self.sy[name] + off, n))
        return b[0] if n == 1 else b

    def text(self, seg, off):
        return bytes(self.u.mem_read((seg << 4) + off, 64)).split(b'\0')[0].decode('latin-1')

    def call(self, name, ax=0, si=0, di=0, es=SEG, cs=SEG, far=False):
        for n, v in (('CS', cs), ('DS', cs), ('ES', es), ('SS', STK), ('SP', 0xF00),
                     ('AX', ax), ('BX', 0xB0B0), ('CX', 0xC0C0), ('DX', 0xD0D0), ('SI', si),
                     ('DI', di), ('BP', 0xBEEF), ('EFLAGS', 2)):
            self.r(n, v)
        self.u.mem_write((STK << 4) + 0xF00, struct.pack('<H', STOP))
        at = name if isinstance(name, int) else self.sy[name]
        self.u.emu_start((cs << 4) + at, (cs << 4) + STOP, count=3000000)
        assert self.r('IP') == STOP and self.r('SP') == 0xF02, '%s did not return' % name
        assert (self.r('BP'), self.r('DS'), self.r('ES')) == (0xBEEF, cs, es), \
            '%s lost a register' % name
        return self.r('EFLAGS') & 1, self.r('AX') & 255

    def answer(self, ax=None, cf=None):
        if cf is None:
            cf = bool(ax)
        if ax is not None:
            self.r('AX', ax)
        self.r('EFLAGS', self.r('EFLAGS') & ~1 | cf)

    # --- the kernel ------------------------------------------------------------
    def num(self, path):
        if path not in self.ids:
            self.ids.append(path)
        return self.ids.index(path)

    def door(self, u, n, _):
        ip = self.r('IP')
        name = DOORS.get(u.mem_read((self.r('CS') << 4) + ip, 1)[0])
        self.r('IP', ip + 1)
        if name:
            getattr(self, 'do_' + name)()
        else:                       # (the window's: only the procs' check draws)
            assert self.draws, 'a door this model has not got'
            self.answer(None, 0)

    def cell(self, u, at, size, _):
        name = CELLS.get(at - (KRN << 4))
        if name:
            getattr(self, 'do_' + name)()

    def folder(self):
        vol, path = self.here
        d = self.vols.get(vol)
        return d.at.get(path) if d and d.there else None

    def do_FILE_HERE(self):
        vol, path = self.here
        far = path in self.vols[vol].far
        self.r('DX', 0xFFFF if far else self.num(path))
        self.r('BX', self.r('BX') & 0xFF00 | vol)

    def do_FILE_GOTO_QM(self):
        vol, dx = self.r('BX') & 255, self.r('DX')
        self.asked.append((vol, dx))
        d = self.vols.get(vol)
        self.out -= self.out > 0
        ok = not self.out and d and d.there and dx < len(self.ids) and self.ids[dx] in d.at
        for n in ('CX', 'SI', 'DI'):    # (a redirected volume's driver has them)
            self.r(n, 0xDDDD)
        if ok:
            self.here = (vol, self.ids[dx])
        self.answer(0 if ok else NODISK)

    def do_FILE_FIND_SEQ(self):
        vol, path = self.here
        d = self.vols[vol]
        sub = [p for p in d.at if p and p.rpartition('\\')[0] == path]
        rows = [(n, 1, 0) for n in d.at[path]] + [
            (p.rpartition('\\')[2], 2, 0xFFFF if p in d.far else self.num(p)) for p in sub]
        i = self.r('CX')
        if i >= len(rows):
            return self.answer(NOENT)
        n, kind, clus = rows[i]
        self.u.mem_write((self.r('ES') << 4) + self.r('DI'), struct.pack(
            '<13sBHHIH', n.encode(), 0, kind, clus, 900, 0))
        self.r('CX', i + 1)
        self.answer(0)

    def name(self):
        return self.text(self.r('DS'), self.r('SI'))

    def do_FILE_READ(self):
        f = self.folder()
        if f is None or self.name() not in f:
            return self.answer(NOENT)
        assert self.r('CX') == self.r('DX') == 0 and not self.r('BX') % 16
        self.r('DX', 1)
        self.answer(BIG)

    def write(self, old):
        f = self.folder()
        if f is None or (old and self.name() not in f):
            return self.answer(NOENT)
        if self.vols[self.here[0]].wp:
            return self.answer(WPROT)
        assert not self.r('BX') % 512, 'a buffer off a sector'
        f[self.name()] = bytes(self.u.mem_read((self.r('ES') << 4) + self.r('BX'), self.r('CX')))
        self.answer(0)

    def do_FILE_WRITE(self):
        self.write(False)

    def do_FILE_WRITE_AT(self):
        self.write(True)

    def do_FILE_DELETE(self):
        f = self.folder()
        self.answer(0 if f and f.pop(self.name(), None) is not None else NOENT)

    def do_FILE_PATH(self):
        p = ('\\' + self.here[1]).encode() + b'\0'
        if len(p) > self.r('CX'):
            return self.answer(BIG)
        self.u.mem_write((self.r('ES') << 4) + self.r('DI'), p)
        self.r('CX', len(p) - 1)
        self.answer(0, 0)

    def do_VOL_KIND(self):
        d = self.vols.get(self.r('AX') & 255)
        self.answer(d.kind if d else 0xEE, not d)

    def do_PKG_START(self):
        at = (self.r('ES') << 4) + self.r('DI')
        self.r('ES', KRN)               # (ldf_ld_pkg_start's `push ds / pop es`)
        if self.r('CX') | self.r('DX'):
            self.image = bytes(self.u.mem_read(at, self.r('CX')))
            return self.answer(4, 1)    # (run by `starter`, below)
        b = bytes(self.u.mem_read(at, 16))
        self.docs.append((self.name(), b[:13].split(b'\0')[0].decode(),
                          *struct.unpack_from('<HB', b, 13)))
        self.answer(0)

    def do_FILE_DLG(self):
        self.dlg = self.r('DI')
        self.answer(None, 0)

    def do_GET_TICKS(self):
        self.r('AX', self.t)

    def do_DRV_CALL(self):
        """ETHER.DRV: a card that hears nobody. net: ok, busy or broken."""
        verb = self.r('BX') & 255
        if verb == 18 and self.r('AX') & 255 and self.net != 'ok':
            return self.answer(2 if self.net == 'busy' else 5)
        if verb == 10:
            self.u.mem_write((self.r('ES') << 4) + self.r('DI'), bytes([10, 7, 0, 20]))
        self.answer(None if verb == 20 else 0, verb == 20)

    def ticks(self, n):
        for _ in range(n):
            self.t = self.t + 1 & 0xFFFF
            self.call('wg_ontimer', si=0x50, es=KRN)
            if self.get('wg_want') or self.get('cl_armq') or self.get('wg_cfgowed'):
                self.call('wg_onwake', si=0x50, es=KRN)

    # --- the lobby ---------------------------------------------------------------
    def find(self, game):
        del self.asked[:]
        self.put('wg_cfgowed', b'\0')
        cf, al = self.call('wl_find', game)
        return al if cf else 0

    def chosen(self, vol, path, name):
        """The chooser closed there: `name` None is a Cancel."""
        self.here = (vol, path)
        if name:
            self.u.mem_write((KRN << 4) + 0xF00, name.encode() + b'\0')
            self.call(self.dlg, 0, 0x50, 0xF00, es=KRN)

    def place(self, game):
        d = self.get('wl_dir', 24, 24 * (game - 1)).split(b'\0')[0].decode()
        return self.get('wl_vol', 1, game - 1) - 1, d

    def link(self, vol=0, path='SYSTEM\\APPDATA'):
        b = self.vols[vol].at[path].get('WIREGAME.LNK')
        if b is None:
            return None
        assert len(b) == 50 and b[:3] == b'LK\1' and b[4] == 1, b
        p, arg = (x.decode() for x in b[5:].split(b'\0')[:2])
        return b[3], p, arg

    def starter(self):
        """The image wl_go handed over, run in a segment of its own."""
        cf, al = self.call('wl_go')
        assert not cf and al == 4, 'wl_go'
        b = self.image
        magic, fmt, flags, base, entry, size, bss = struct.unpack_from('<2sBBHHHH', b)
        assert (magic, flags, base, size, bss) == (b'O8', 0, 0, len(b), 0), b[:16]
        assert b[12:16] == b'\xff\xd5\xcb\0' and 32 <= entry < size
        self.u.mem_write(CPY << 4, b)
        assert self.call(entry, es=KRN, cs=CPY)[0], 'the starter has to refuse'
        return self.docs.pop()


fails = []


def check(ok, what):
    if not ok:
        fails.append(what)
    return ok


def run(built):
    del fails[:]
    APP = 'SYSTEM__APPDATA'

    def lobby(vols, home=(0, '')):
        m = Lobby(built, vols, home)
        m.call('wg_names')
        return m

    # every game, in each of the four places
    for g, f in enumerate(FILES, 1):
        stem = f[:-4]
        for path in ('', 'GAMES', stem, 'PLAY'):
            m = lobby({0: Disk(FLOPPY, **{APP: ()}).put('PLAY').put(path or 'ROOT', [f])}, (0, 'PLAY'))
            full = (path + '\\' + f).strip('\\')
            check(m.find(g) == 0 and m.place(g) == (0, path) and m.get('wg_cfgowed') == 1,
                  '%s in %r: %r' % (f, path, m.place(g)))
            check(m.link() == (0, full, ''), '...its link %r' % (m.link(),))
            m.put('ui_msg', TICKET.encode() + b'\0')
            check(m.call('wl_arm', g, m.sy['ui_msg'])[1] == 0 and m.link() == (0, full, TICKET),
                  '...armed: %r' % (m.link(),))
            check(m.starter() == ('', 'WIREGAME.LNK', m.num('SYSTEM\\APPDATA'), 0), 'the starter')
            check(m.here == (0, 'PLAY'), 'it stands in %r' % (m.here,))
            m.call('wl_clean')
            check(m.link() is None and m.here == (0, 'PLAY'), 'the link deleted')
            check(m.find(g) == 0 and m.get('wg_cfgowed') == 0 and m.link(), 'remembered')

    # the order, and a drive with nothing in it
    ball = [FILES[0]]
    vols = {0: Disk(FLOPPY, ROOT=ball, **{APP: ()}), 1: Disk(FLOPPY, GAMES=ball),
            2: Disk(FIXED), 3: Disk(FIXED, WIREBALL=ball)}
    vols[1].there = False
    m = lobby(vols)
    check(m.find(1) == 0 and m.place(1) == (3, 'WIREBALL'), 'fixed first: %r' % (m.place(1),))
    m.put('wl_vol', bytes([2]))
    m.put('wl_dir', b'GAMES\0')
    check(m.find(1) == 0 and m.place(1)[0] == 3, 'the remembered drive is empty')
    vols[1].there = True
    m.put('wl_vol', bytes([2]))
    m.put('wl_dir', b'GAMES\0')
    check(m.find(1) == 0 and m.place(1) == (1, 'GAMES'), 'the remembered place first')
    del vols[3].at['WIREBALL'][FILES[0]], vols[0].at[''][FILES[0]]
    vols[1].there = False
    vols[0].at['SYSTEM\\APPDATA'].clear()
    m = lobby(vols)
    check(m.find(1) == 1, 'nowhere: WLE_NOGAME')
    check(sum(v == 1 for v, _ in m.asked) == 1, 'an empty drive asked once')
    check(m.here == (0, '') and m.link() is None, 'nothing written')

    # the length: 23 characters and no more
    for folder, want in (('ABCDEFGHIJ', 0), ('ABCDEFGH.IJ', 2), ('A\\BCDEFGHI', 0), ('A\\BCDEFGHIJ', 2)):
        m = lobby({0: Disk(FLOPPY, **{APP: ()}).put(folder, ball)}, (0, folder))
        check(m.find(1) == want, 'in %s: %d' % (folder, want))
        if not want:
            m.put('ui_msg', TICKET.encode() + b'\0')
            m.call('wl_arm', 1, m.sy['ui_msg'])
            check(m.link() == (0, folder + '\\' + FILES[0], TICKET), 'the longest path')

    # where the start file goes
    m = lobby({0: Disk(FLOPPY, PLAY=ball)}, (0, 'PLAY'))
    check(m.find(1) == 0 and m.link(0, 'PLAY'), 'beside the lobby')
    check(m.starter()[1:] == ('WIREGAME.LNK', m.num('PLAY'), 0), '...and so told')
    m.call('wl_clean')
    check(m.link(0, 'PLAY') is None, '...and deleted')
    m.vols[0].wp = True
    check(m.find(1) == 3 and m.place(1) == (0, 'PLAY'), 'a disk that cannot be written')
    # a folder past a word (FAT32): only a disk that is out for the search of
    # SYSTEM and back for the write leaves us standing in one
    m = lobby({0: Disk(FIXED, PLAY=ball)}, (0, 'PLAY'))
    m.vols[0].far = {'PLAY'}
    m.out = 3                           # (the next two are refused)
    check(m.call('wl_write')[0] == 1 and 'WIREGAME.LNK' in m.vols[0].at['PLAY'],
          'a folder past a word')

    # Locate...
    vols = {0: Disk(FLOPPY, **{APP: ()}), 1: Disk(FLOPPY, **{APP: (), 'A__B': ball,
                                                             'FOLDER__DEEPER': ball})}
    m = lobby(vols)
    m.call('wl_locate', 1)
    m.chosen(1, 'A\\B', FILES[0])
    check(m.place(1) == (1, 'A\\B') and m.get('wg_gst') == 1 and m.here == (0, ''),
          'located: %r, standing in %r' % (m.place(1), m.here))
    m.call('wl_locate', 2)
    m.chosen(1, 'A\\B', FILES[0])
    at = struct.unpack('<H', m.get('ui_notep', 2))[0]
    check(m.text(SEG, at) == 'That is not WireFleet.' and m.place(2)[0] == -1 and
          m.here == (0, ''), 'another file: %r' % m.text(SEG, at))
    m.call('wl_locate', 1)
    m.chosen(1, 'FOLDER\\DEEPER', FILES[0])
    at = struct.unpack('<H', m.get('ui_notep', 2))[0]
    check(m.text(SEG, at) == 'Move WireBall to a shorter folder.' and m.get('wg_gst') == 3,
          'too deep: %r' % m.text(SEG, at))
    m.call('wl_locate', 1)
    m.chosen(1, 'A', None)
    m.call('cf_save')
    check('WIREGAME.CFG' in vols[0].at['SYSTEM\\APPDATA'] and
          'WIREGAME.CFG' not in vols[1].at['SYSTEM\\APPDATA'] and m.here == (0, ''),
          'a cancelled chooser, and the settings on our own disk')
    # the window's procs owe the kernel SI, its window pointer (SPEC.md 11)
    for proc in ('wg_paint', 'wg_ontimer', 'wg_onwake', 'wg_onclose'):
        m = lobby({0: Disk(FLOPPY)})
        m.draws = True
        m.put('wg_dirty', b'\xff')        # (something to draw)
        m.call(proc, si=0x9E8F, es=KRN)
        check(m.r('SI') == 0x9E8F, '%s keeps SI: %04x' % (proc, m.r('SI')))
    network(lobby, APP, ball)
    return list(fails)


def network(lobby, APP, ball):
    # the clock: the model's, whatever passed
    m, r = lobby({0: Disk(FLOPPY)}), random.Random(155)
    clock, same = wg.Clock(), True
    for _ in range(400):
        m.t = m.t + r.choice((0, 1, 1, 2, 35, 36, 37, 280, 40000)) & 0xFFFF
        m.call('wg_tickin')
        same &= struct.unpack('<H', m.get('wg_now', 2))[0] == clock(m.t) == m.r('DX')
    check(same, 'the clock is the model\'s')

    def room(t=5000):
        m = lobby({0: Disk(FLOPPY, ROOT=ball, **{APP: ()})})
        m.draws, m.t = True, t
        m.call('ui_init')
        m.put('wg_want', b'\1')         # (wg_entry's two)
        m.call('wg_paint', si=0x50, es=KRN)
        m.ticks(25)
        m.call('wg_create', 1 | 2 << 8)
        m.ticks(25)
        return m
    AWAY, UP, GAME = 4, 5, 6
    m = room()
    check((m.get('cl_state'), m.get('wg_net')) == (wg.ROOM, UP), 'a room on our own machine')
    for gap in (280, 20000):
        m.t += gap
        m.ticks(40)
        check((m.get('cl_state'), m.get('cl_reason'), m.get('sv_rooms', 3)[2]) == (wg.ROOM, 0, 0),
              'a room outlives %d ticks without us: state %d, reason %d' % (
                  gap, m.get('cl_state'), m.get('cl_reason')))

    # Start asks about the other rooms, Reopen Room does not
    other = 0xA10 | 1
    size = m.sy['sv_out'] - m.sy['sv_rooms'] >> 3
    m.put('sv_rooms', struct.pack('<H', other), size)
    for state, asked in ((wg.OPEN, 1), (wg.PLAYING, 0)):
        m.put('cl_seat', bytes([state]), 8)
        m.put('cl_starting', b'\0')
        m.call('wg_start')
        check(m.get('cl_starting') != asked, '%s the other rooms' % (
            'Start asks about' if asked else 'Reopen Room leaves'))

    # back from a match, and no port
    def flags():
        m.call('ui_blive')
        return [not f & 1 for f in struct.unpack('<3H', m.get('ui_bflg', 6))]
    m = room()
    m.put('sv_rooms', bytes([wg.PLAYING]), 2)
    m.put('cl_state', bytes([AWAY]))
    m.put('wg_net', bytes([GAME]))
    m.put('ud_blk', b'\0\0', 6)
    check(flags() == [False, False, True], 'the game is on: Back to the Room alone %r' % flags())
    m.net = 'busy'
    m.call('wg_goback')
    m.ticks(20)
    check(m.get('cl_state') == AWAY and flags() == [False, True, False],
          'the port is busy: Leave %r' % flags())
    m.net = 'broken'
    m.ticks(20)
    check(m.get('cl_state') == AWAY and flags() == [False, True, True],
          'the port is refused: Leave, and Back again %r' % flags())
    m.call('ui_fire', 1)
    m.ticks(3)
    check(m.get('cl_state') == wg.BROWSE and m.get('sv_rooms', 3)[2] == wg.PLAYING,
          'left, and the server not told yet')
    m.net = 'ok'
    m.call('wg_refresh')
    m.ticks(3)
    check((m.get('wg_net'), m.get('cl_state'), m.get('sv_rooms', 3)[2]) ==
          (UP, wg.BROWSE, wg.CLOSING), 'the LEAVE goes when the port comes')


RED = [
    ("the kernel's ES kept after the starter", 'wl_go lost a register', 'wglaunch.inc',
     '    pop es\n    cmp al, LD_EABORT', '    pop ax\n    cmp al, LD_EABORT'),
    ('SI lost by the paint', 'wg_paint keeps SI', 'wiregames.asm',
     '    call ui_paint\n    pop es\n    pop si\n', '    call ui_paint\n    pop es\n    pop bx\n'),
    ('removable volumes first', 'fixed first', 'wglaunch.inc', '    mov cx, VK_FIXED << 8 ', '    mov cx, 0 '),
    ('a path of 24 taken', 'in ABCDEFGH.IJ', 'wglaunch.inc', 'WL_ROOM + 1\n    cmp ax, di', 'WL_ROOM + 2\n    cmp ax, di'),
    ('an empty drive asked each time', 'an empty drive asked', 'wglaunch.inc', '    jc .empty  ', '    nop  '),
    ('a far folder given to the starter', 'a folder past', 'wglaunch.inc', '    cmp dx, 0xFFFF  ', '    stc  '),
    ('the settings where the chooser was left', 'a cancelled chooser', 'wgcfg.inc', '    call wl_gohome  ', '    nop  '),
    ('the ticket left out', '...armed', 'wglaunch.inc', '    pop si\n    call cf_put\n    call wl_write',
     '    pop si\n    call wl_write'),
    ('the clock not held', 'a room outlives', 'wiregames.asm', '    jbe .add\n', '    jmp short .add\n'),
    ('a question before Reopen Room', 'Reopen Room', 'wiregames.asm', '    je wg_startnow\n', ''),
    ('a refused port not asked again', 'the port is refused', 'wgui.inc',
     '    jne .out\n.back:\n', '    jmp short .out\n.back:\n'),
    ('no Leave while the port is waited for', 'the port is busy', 'wgui.inc',
     '    mov word [ui_bflg+2], 0     ; for', '    nop     ; for'),
]


def main():
    if '--red' not in sys.argv:
        bad = run(build())
        for f in bad:
            print('  FAIL ' + f)
        if bad:
            sys.exit('wglaunch: FAIL - %d' % len(bad))
        return print('wglaunch: ok - five games found, and their start files right')
    missed = 0
    for what, where, *edit in RED:
        try:
            bad = run(build(edit))
        except AssertionError as e:
            bad = [str(e)]
        hit = [f for f in bad if f.startswith(where)]
        print('%s %s: %s' % ('ok  ' if hit else 'FAIL', what, hit[:1] or bad or 'not caught'))
        missed += not hit
    sys.exit(1 if missed else 0)


if __name__ == '__main__':
    main()
