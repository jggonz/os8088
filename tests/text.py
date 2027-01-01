#!/usr/bin/env python3
"""teXT, the writing program (SPEC.md 153).

    text.py --fuzz [FACE...]   the package's own 8086 code on the host, a few
                               hundred random edits and moves a display. After
                               each one the text, its counts and the undo log
                               must agree with a Python model, and the GLASS -
                               scrolled, patched and blinked into its state -
                               must equal a fresh paint to the pixel
    text.py --play MACHINE [--small]
                               the guest: type, wrap, select, undo, save, close
                               and read the file back
"""
import os
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
# (a deliberately broken package is tested from a folder of its own)
BUILD = Path(os.environ.get('OS88_TEXT_BUILD', ROOT / 'build'))


def symbols():
    out = {}
    for line in (BUILD / 'text.map').read_text().splitlines():
        m = re.match(r'\s*([0-9A-F]+)\s+(?:([0-9A-F]+)\s+)?(\S+)\s*$', line)
        if m:
            out[m[3]] = int(m[2] or m[1], 16)
    return out


def cells():
    """OSAPI names by far offset, and by door index."""
    far, door = {}, {}
    for line in (ROOT / 'apps/os88api.inc').read_text().splitlines():
        m = re.match(r'%x?define OSAPI_(\w+)\s+(?:KERNEL_SEG:|__OSAPI_RARE )(0x\w+)', line)
        if m:
            (door if 'RARE' in line else far)[int(m[2], 16)] = m[1]
    return far, door


# name: screen w, h, depth, has a timer, and the content box
FACES = {
    'vga': (640, 480, 4, 1, (24, 40, 592, 384)),
    'ega': (640, 350, 4, 1, (24, 40, 592, 262)),
    'vesa': (1024, 768, 8, 1, (24, 40, 728, 600)),
    'mcga': (640, 480, 1, 1, (24, 40, 592, 384)),
    'herc': (720, 348, 1, 1, (24, 40, 640, 270)),
    'cga': (640, 200, 1, 0, (0, 34, 640, 160)),
}
TEXT = ('The page is white, the letters are black, and nothing else asks to be '
        'looked at. ')


class Editor:
    SEG, STACK, KERNEL, WIN = 0x2000, 0x1000, 0x60, 0x1234

    def __init__(self, face, seed):
        import numpy as np
        import unicorn as U
        import unicorn.x86_const as X
        self.np, self.X = np, X
        self.w, self.h, self.depth, timer, self.box = FACES[face]
        self.fb = np.full((self.h, self.w), 15, np.uint8)
        self.rng = random.Random(seed)
        self.sym, (self.far, self.door) = symbols(), cells()
        self.pending, self.ticks, self.heap, self.refused = 0, 0, {}, 0
        self.scrolls = self.cells = 0
        u = self.u = U.Uc(U.UC_ARCH_X86, U.UC_MODE_16)
        u.mem_map(0, 0x100000)
        u.mem_write(self.SEG << 4, (BUILD / 'text.bin').read_bytes())
        u.mem_write(self.KERNEL << 4, b'\xcb' * 0x2000)
        u.mem_write((self.SEG << 4) + 0xFFF0, b'\xf4')
        u.hook_add(U.UC_HOOK_CODE, self._far, None, self.KERNEL << 4,
                   (self.KERNEL << 4) + 0x1FFF)
        u.hook_add(U.UC_HOOK_INTR, self._int)
        self.call('tx_entry')
        assert not self.cf, 'the entry proc refused'
        assert self.byte('t_timer') == 1
        self.poke('t_timer', timer)
        self.call('tx_paint')

    # --- registers and memory
    def r(self, name):
        return self.u.reg_read(getattr(self.X, 'UC_X86_REG_' + name))

    def set(self, name, v):
        self.u.reg_write(getattr(self.X, 'UC_X86_REG_' + name), v & 0xFFFF)

    @property
    def cf(self):
        return self.r('EFLAGS') & 1

    def setcf(self, v):
        self.u.reg_write(self.X.UC_X86_REG_EFLAGS, self.r('EFLAGS') & ~1 | v)

    def at(self, name):
        return (self.SEG << 4) + (self.sym[name] if isinstance(name, str) else name)

    def byte(self, name):
        return self.u.mem_read(self.at(name), 1)[0]

    def word(self, name):
        return int.from_bytes(self.u.mem_read(self.at(name), 2), 'little')

    def words(self, name, n):
        d = self.u.mem_read(self.at(name), n * 2)
        return [d[i] | d[i + 1] << 8 for i in range(0, n * 2, 2)]

    def poke(self, name, v, n=1):
        self.u.mem_write(self.at(name), v.to_bytes(n, 'little'))

    def call(self, name, **regs):
        for r in ('CS', 'DS'):
            self.set(r, self.SEG)
        self.set('ES', self.KERNEL)
        self.set('SS', self.STACK)
        self.set('SP', 0xF000)
        for k, v in regs.items():
            self.set(k.upper(), v)
        self.u.mem_write((self.STACK << 4) + 0xF000, b'\xf0\xff')
        self.err = None
        self.u.emu_start(self.at(name), (self.SEG << 4) + 0xFFF0, timeout=20_000_000)
        if self.err:
            raise self.err
        assert self.r('IP') == 0xFFF0 and self.r('SP') == 0xF002, name + ' did not return'

    # --- the OS
    def _far(self, u, addr, size, _):
        self._api(self.far.get(addr - (self.KERNEL << 4)))

    def _int(self, u, no, _):
        ip = self.r('IP')
        index = u.mem_read((self.SEG << 4) + ip, 1)[0]
        self.set('IP', ip + 1)
        self._api(self.door.get(index))

    def _api(self, name):
        try:
            self.setcf(0)
            f = getattr(self, 'os_' + name, None)
            if f:
                f()
            elif name not in ('MEM_MOVABLE', 'WM_PREFER', 'MENU_SET', 'WM_TIMER',
                              'WM_CLIP_SET', 'WM_CLIP_TEST', 'TOAST', 'WM_TITLE',
                              'MEM_REGION_MOVABLE', 'REGION_MOVABLE', 'GFX_LOCK',
                              'GFX_UNLOCK', 'VIDEO', 'REGION'):
                raise AssertionError('unmodelled call ' + str(name))
        except Exception as e:                  # out of the callback, then up
            self.err = e
            self.u.emu_stop()

    def os_WM_CREATE(self):
        self.set('BX', self.WIN)
        self.set('AX', 0xFF)

    def os_ARG_FILE(self):
        self.setcf(1)

    def os_WM_TOP(self):
        self.set('BX', self.WIN)

    def os_WM_CONTENT(self):
        self.set('AX', self.box[0])
        self.set('DX', self.box[1])

    def os_WM_GEOM(self):
        self.set('CX', self.box[2])
        self.set('DX', self.box[3])

    def os_WM_DISPLAY(self):
        self.set('AX', self.w)
        self.set('BX', self.h)
        self.set('DX', self.depth << 8)

    def os_EVQ_PENDING(self):
        self.set('AX', self.pending)

    def os_GET_TICKS(self):
        self.ticks += 100
        self.set('AX', self.ticks)

    def os_SET_COLOR(self):
        self.color = self.r('AX') & 15

    def os_MEM_P(self):
        want, verb = self.r('AX'), self.r('BX') & 0xFF
        grant = (want + 31) & ~31               # claims round to 512 bytes
        old = None
        if verb == self.sym['MEMP_REGROW']:
            old = self.r('DX')
            assert old in self.heap
        else:
            assert verb == self.sym['MEMP_CLAIM'], verb
        for base in range(0x3000, 0xF000 - grant, 32):
            if all(base + grant <= b or b + n <= base for b, n in self.heap.items()):
                break
        else:
            return self.setcf(1)
        if old is not None:                     # a regrow always MOVES here
            n = self.heap.pop(old)
            data = bytes(self.u.mem_read(old << 4, n << 4))
            self.u.mem_write(old << 4, b'\xee' * (n << 4))
            self.u.mem_write(base << 4, data)
        self.heap[base] = grant
        self.set('AX', grant)
        self.set('DX', base)

    def os_MEM_FREE(self):
        del self.heap[self.r('DX')]

    # --- the glass
    def rect(self):
        s = lambda v: v - 0x10000 if v & 0x8000 else v  # noqa: E731
        x1, y1, x2, y2 = (s(self.r(r)) for r in ('AX', 'BX', 'CX', 'DX'))
        bx, by, bw, bh = self.box
        assert bx <= x1 <= x2 < bx + bw and by <= y1 <= y2 < by + bh, (
            f'drew outside the window: {(x1, y1, x2, y2)} in {self.box}')
        return slice(y1, y2 + 1), slice(x1, x2 + 1)

    def os_GFX_FILL(self):
        self.fb[self.rect()] = self.color

    def os_GFX_XOR_FILL(self):
        self.fb[self.rect()] ^= 15

    def os_GFX_SCROLL(self):
        ys, xs = self.rect()
        assert xs.start % 8 == 0 and xs.stop % 8 == 0
        if self.rng.random() < .1:              # a clipped window refuses
            self.refused += 1
            return self.setcf(1)
        self.scrolls += 1
        dy = self.r('SI')
        dy -= (dy & 0x8000) * 2
        a = self.fb[ys, xs]
        assert dy and abs(dy) < len(a), dy
        if dy > 0:
            a[:-dy] = a[dy:].copy()
        else:
            a[-dy:] = a[:dy].copy()

    def bits(self, base, stride, w, h):
        np = self.np
        d = np.frombuffer(bytes(self.u.mem_read(base, stride * h)), np.uint8)
        return np.unpackbits(d.reshape(h, stride)[:, :w // 8], axis=1)

    def block(self):
        x, y, w, h = (self.r(r) for r in ('AX', 'BX', 'CX', 'DX'))
        bx, by, bw, bh = self.box
        assert x % 8 == 0 and w % 8 == 0 and w and h
        assert bx <= x and x + w <= bx + bw and by <= y and y + h <= by + bh, (
            f'blit outside the window: {(x, y, w, h)} in {self.box}')
        self.cells += w * h
        return self.at(self.r('SI')), self.r('BP'), w, h, (slice(y, y + h), slice(x, x + w))

    def os_GFX_BLIT1(self):
        assert self.depth == 1
        base, stride, w, h, at = self.block()
        self.fb[at] = self.bits(base, stride, w, h) * 15

    def os_GFX_BLITP(self):
        assert self.depth == 4
        base, stride, w, h, at = self.block()
        step = self.r('DI')
        assert step & 0x4000
        self.fb[at] = sum(self.bits(base + p * (step & 0x3FFF), stride, w, h) << p
                          for p in range(4))

    def os_GFX_BLIT4(self):
        base, stride, w, h, at = self.block()
        np = self.np
        d = np.frombuffer(bytes(self.u.mem_read(base, stride * h)), np.uint8)
        d = d.reshape(h, stride)[:, :w // 2]
        self.fb[at] = np.stack([d >> 4, d & 15], 2).reshape(h, w)

    # --- what the test does
    def key(self, ascii_, scan=0, shift=0):
        self.u.mem_write(0x417, bytes([shift * 2]))
        self.call('tx_onkey', ax=scan << 8 | ascii_, bx=self.WIN)

    def text(self):
        seg, gs, ge, cap = (self.word(n) for n in ('t_seg', 't_gs', 't_ge', 't_cap'))
        d = bytes(self.u.mem_read(seg << 4, cap))
        assert len(d[:gs] + d[ge:]) == self.word('t_len')
        return d[:gs] + d[ge:]

    def check(self, want):
        np = self.np
        got = self.text()
        assert got == want, 'the text is wrong'
        assert self.word('t_crs') == want.count(13), 'the newline count'
        assert self.word('t_words') == len(re.findall(rb'[^\0-\x20]+', want)), 'the word count'
        if self.byte('t_owed'):
            return
        self.call('tx_ontimer', bx=self.WIN)
        self.call('tx_kclear')
        rows = self.word('t_rows')
        lay = self.words('m_st', rows) + self.words('m_en', rows)
        glass = self.fb.copy()
        mem = bytes(self.u.mem_read(self.SEG << 4, 0xFFF0))
        x, y, w, h = self.box
        self.fb[y:y + h, x:x + w] = 15
        self.call('tx_paint')
        self.call('tx_kclear')
        assert lay == self.words('m_st', rows) + self.words('m_en', rows), 'the line breaks'
        top = self.word('t_top')
        self.call('tx_linest', si=top)
        assert self.r('SI') == top, 'the view starts inside a line'
        bad = np.argwhere(glass != self.fb)
        assert not len(bad), (f'{len(bad)} pixels differ from a fresh paint, '
                              f'y {bad[:, 0].min()}..{bad[:, 0].max()} '
                              f'x {bad[:, 1].min()}..{bad[:, 1].max()}')
        self.u.mem_write(self.SEG << 4, mem)
        self.fb = glass


KEYS = dict(left=0x4B, right=0x4D, up=0x48, down=0x50, home=0x47, end=0x4F, pgup=0x49,
            pgdn=0x51, wleft=0x73, wright=0x74, top=0x77, bottom=0x75)


def fuzz(face, steps, seed):
    e, rng = Editor(face, seed), random.Random(seed)
    want = b''
    past, log = [], []

    def span():
        a, b = e.word('t_cur'), e.word('t_anc')
        return min(a, b), max(a, b)

    def words(n):
        out = ''
        while len(out) < n:
            out += rng.choice(TEXT.split()) + rng.choice([' '] * 9 + ['\r', '\t', '  ', '. '])
        return out.encode()

    try:
        for i in range(steps):
            op = rng.choices(['type', 'bksp', 'del', 'key', 'paste', 'cut', 'undo', 'click',
                              'wheel', 'thumb', 'enter', 'wild'],
                             [30, 10, 6, 30, 6 if len(want) < 20000 else 1, 4, 6, 10, 5, 3, 6, 3])[0]
            lo, hi = span()
            log.append(op)
            if op in ('type', 'enter', 'wild'):
                s = (b'\r' if op == 'enter' else words(rng.randrange(1, 12)) if op == 'type'
                     else bytes(rng.choice([33, 87, 105, 160, 200, 255]) for _ in range(60)))
                for j, c in enumerate(s):
                    e.pending = rng.random() < .4 and j < len(s) - 1
                    lo, hi = span()
                    e.key(c)
                    want = want[:lo] + bytes([c]) + want[hi:]
                e.pending = 0
            elif op == 'bksp':
                for _ in range(rng.randrange(1, 9)):
                    lo, hi = span()
                    lo = max(lo - 1, 0) if lo == hi else lo
                    e.key(8)
                    want = want[:lo] + want[hi:]
            elif op == 'del':
                e.key(0, 0x53)
                want = want[:lo] + want[hi + (lo == hi):]
            elif op == 'key':
                log[-1] = k = rng.choice(list(KEYS))
                for _ in range(rng.randrange(1, 5)):
                    e.key(0, KEYS[k], shift=rng.random() < .25)
            elif op == 'click':
                x, y, w, h = e.box
                at = dict(cx=x + rng.randrange(w - 20), dx=y + rng.randrange(h), bx=e.WIN)
                e.call('tx_onclick', **at)
                for _ in range(rng.choice([0, 0, 3])):
                    e.call('tx_ondrag', bx=e.WIN, cx=x + rng.randrange(w),
                           dx=y + rng.randrange(-9, h + 9))
                e.call('tx_onup', **at)
            elif op == 'wheel':
                e.call('tx_onwheel', ax=rng.choice([1, 2, 5, -1, -2, -5]), bx=e.WIN)
            elif op == 'thumb':
                if e.word('b_h'):
                    at = dict(cx=e.word('b_x') + 1, bx=e.WIN)
                    e.call('tx_onclick', dx=e.word('t_y') + rng.randrange(e.word('b_track')), **at)
                    e.call('tx_onup', dx=e.word('t_y') + rng.randrange(e.word('b_track')), **at)
            elif op in ('paste', 'cut'):
                s = words(rng.choice([5, 90, 700, 3000])) if op == 'paste' else b''
                e.u.mem_write(0xF8000, s)
                e.poke('x_seg', 0xF800, 2)
                e.poke('e_sv', e.sym['x_seg'], 2)
                e.call('tx_repl', ax=lo, cx=hi - lo, dx=len(s), si=0)
                want = want[:lo] + s + want[hi:]
                e.call('tx_done')
            elif op == 'undo':                  # back a few, and forward again
                n, was = rng.randrange(1, 6), e.word('u_pos')
                for _ in range(n):
                    e.key(26)
                while e.word('u_pos') < was:
                    e.key(25)
                assert e.text() == want, 'undo and redo are not a round trip'
                if rng.random() < .5:
                    e.key(26)
                    want = e.text()
            e.check(want)
            past.append(want)
        # all the way back: nothing, by way of states that were really there
        e.key(0, KEYS['bottom'])
        grown, stood = e.word('u_cap'), e.word('u_pos')
        full = e.text()
        while e.word('u_pos'):
            e.key(26)
        e.check(e.text())
        if grown < 0xC000:
            assert e.text() == b'', 'undo did not reach the empty page'
        while e.word('u_pos') < stood:
            e.key(25)
        e.check(full)
    except AssertionError as x:
        print(f'{face} seed {seed} step {len(log)} {log[-4:]}: FAIL {x}')
        import numpy as np
        if os.environ.get('OS88_TEXT_DUMP'):
            from PIL import Image
            Image.fromarray((e.fb * 17).astype(np.uint8)).save(
                os.environ['OS88_TEXT_DUMP'] + f'/{face}-{seed}.png')
        return False
    print(f'{face} seed {seed}: {steps} steps, {len(want)} bytes, {e.scrolls} scrolls, '
          f'{e.refused} refused, undo log {grown} bytes: PASS')
    return True


def fuzz_all(faces):
    from concurrent.futures import ProcessPoolExecutor
    steps = int(os.environ.get('OS88_TEXT_STEPS', 250))
    seeds = [int(s) for s in os.environ.get('OS88_TEXT_SEEDS', '1 2').split()]
    with ProcessPoolExecutor(max(2, (os.cpu_count() or 4) // 2)) as pool:
        ok = [f.result() for f in [pool.submit(fuzz, face, steps, s)
                                   for s in seeds for face in faces or FACES]]
    sys.exit(not all(ok) and 'FAIL')


def play(machine, small=False):
    if small:
        os.environ.update(OS88_BUILD=str(ROOT / 'build/smallk'), OS88_DEFINES='KERN_SMALL')
    import dispapps
    import os88geom as geom
    import os88marty as M
    import os88ui
    sym = symbols()
    system = 'small360.img' if small else 'os8088-360.img'
    with os88ui.boot(str(ROOT / 'build' / system), apps=str(BUILD / 'text360.img'),
                     machine=machine, quick=True) as ui:
        m = ui.m

        def val(name, n=2):
            return int.from_bytes(m.readseg(dispapps.pkg_seg(m, 0)[1], sym[name], n), 'little')

        def until(what, cond, guest=20):
            M.until(m, lambda _: cond(), what, guest=guest)

        def body():
            """The document, read while the guest is held still."""
            m.pause()
            seg, gs, ge, cap = (val(n) for n in ('t_seg', 't_gs', 't_ge', 't_cap'))
            out = m.readseg(seg, 0, gs) + (m.readseg(seg, ge, cap - ge) if cap > ge else b'')
            m.run()
            return bytes(out)

        def ctrl(key, what, cond):
            m.ctrl(key)
            until(what, cond)

        ui.path('B:/TEXT.O88')
        ui.still()
        assert val('t_timer', 1) == (not small), 'the window timer'
        assert val('f_planes', 1) == (2 if 'vga' in machine and not small else 1), 'the face'

        line = 'The quick brown fox jumps over the lazy dog, and then it does it all again for us.'
        ui.type(line + '\nTwo.')
        want = line.encode() + b'\rTwo.'
        until('the typing', lambda: val('t_len') == len(want) and not val('t_owed', 1))
        assert body() == want, body()
        assert val('t_words') == 19 and val('t_crs') == 1
        rows = [m.readseg(dispapps.pkg_seg(m, 0)[1], sym['m_st'] + i, 2) for i in (0, 2, 4)]
        assert rows[2] != b'\xff\xff', 'the long line did not wrap'

        # cut, paste and undo, through the real clipboard
        ctrl('KeyA', 'select all', lambda: val('t_anc') == 0 and val('t_cur') == len(want))
        ctrl('KeyX', 'the cut', lambda: val('t_len') == 0)
        ctrl('KeyV', 'a paste', lambda: val('t_len') == len(want))
        ctrl('KeyV', 'another', lambda: val('t_len') == 2 * len(want))
        assert body() == want * 2
        ctrl('KeyZ', 'undo', lambda: val('t_len') == len(want))
        assert body() == want

        # a name, a save, and nothing left unsaved
        m.ctrl('KeyS')
        ui.chooser_save('NEW.TXT')
        until('the save', lambda: val('t_named', 1) == 1)
        assert val('u_pos') == val('u_save'), 'a saved document counts as changed'
        ui.still()
        assert 'NEW.TXT' in ui.titles(), ui.titles()

        # New, then the file back from the disk
        ctrl('KeyN', 'a new page', lambda: val('t_len') == 0 and not val('t_named', 1))
        m.ctrl('KeyO')
        ui.chooser_open('NEW.TXT')
        until('the file', lambda: val('t_len') == len(want))
        assert body() == want, 'the file came back different'

        # Ctrl-Z makes a changed page the saved one again; closing one that is
        # not asks first
        ui.type('!')
        until('a change', lambda: val('u_pos') != val('u_save'))
        ctrl('KeyZ', 'the undo', lambda: val('u_pos') == val('u_save'))
        ui.type('?')
        until('a change', lambda: val('u_pos') != val('u_save'))
        w = ui.window('NEW.TXT')
        ui.mo.click(*geom.close_xy(w.x, w.y, w.w, m, ui.sym), settle=0)
        until('the question', lambda: ui.titles().count('NEW.TXT') == 2)
        ui.still()
        ask = min((o for o in ui.windows() if o.title == 'NEW.TXT'), key=lambda o: o.w)
        ui.mo.click(ask.x + ask.w // 2, ask.y + 70, settle=0)       # Discard
        until('the close', lambda: 'NEW.TXT' not in ui.titles())
    print('PASS')


if __name__ == '__main__':
    if sys.argv[1:2] == ['--fuzz']:
        fuzz_all(sys.argv[2:])
    elif sys.argv[1:2] == ['--play'] and len(sys.argv) in (3, 4):
        play(sys.argv[2], sys.argv[3:] == ['--small'])
    else:
        sys.exit(__doc__)
