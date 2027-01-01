#!/usr/bin/env python3
"""Prism (§152.2). Run the assembled program's 8086 drawing code against
synthetic pages. The kernel and video card are outside this test."""
from pathlib import Path
import sys

import unicorn as U
from unicorn import x86_const as X

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests' / 'unit')]
import harness as h
import os88build
import os88sym

BUILD = (ROOT / os88build.at('build/prism.bin')).parent
WIDTH, HEIGHT = 256, 144
STRIDE = WIDTH // 8
PLANE = STRIDE * HEIGHT
PAGE = PLANE * 4
GROUPS = ('pr_solids', 'pr_rays', 'pr_curves', 'pr_effects', 'pr_fractals')
STILLS = ('pr_rays', 'pr_fractals')
REGS = (X.UC_X86_REG_AX, X.UC_X86_REG_BX, X.UC_X86_REG_CX, X.UC_X86_REG_DX,
        X.UC_X86_REG_SI, X.UC_X86_REG_DI, X.UC_X86_REG_BP)


class Studio:
    """Map the program and a separate stack. An accidental OS call faults."""
    BASE, STACK = 0x20000, 0x10000

    def __init__(self, height, mono):
        labels, _, equates = os88sym._parse_map(BUILD / 'prism.map')
        self.sym = equates | labels
        binary = (BUILD / 'prism.bin').read_bytes()
        h.eq(len(binary), self.sym['os88_image_end'], 'program/map pairing')
        self.u = U.Uc(U.UC_ARCH_X86, U.UC_MODE_16)
        self.u.mem_map(self.BASE, 65536)
        self.u.mem_map(self.STACK, 4096)
        self.u.mem_write(self.BASE, binary)
        for reg in (X.UC_X86_REG_CS, X.UC_X86_REG_DS, X.UC_X86_REG_ES):
            self.u.reg_write(reg, self.BASE >> 4)
        self.u.reg_write(X.UC_X86_REG_SS, self.STACK >> 4)
        self.back = self.word('pr_back')
        self.front = self.word('pr_front')
        self.height, self.mono = height, mono
        self.put('pr_height', height, 2)
        self.put('pr_mono', int(mono))
        self.call('pr_map')

    def word(self, name, index=0):
        addr = self.BASE + self.sym[name] + 2 * index
        return int.from_bytes(self.u.mem_read(addr, 2), 'little')

    def put(self, name, value, size=1):
        self.u.mem_write(self.BASE + self.sym[name], value.to_bytes(size, 'little'))

    def call(self, name, *coords):
        u = self.u
        values = tuple(c & 0xffff for c in coords) + (0x4321,) * (len(REGS) - len(coords))
        for reg, value in zip(REGS, values):
            u.reg_write(reg, value)
        u.reg_write(X.UC_X86_REG_SP, 4094)
        u.mem_write(self.STACK + 4094, b'\xfe\xff')
        u.emu_start(self.BASE + self.sym[name], self.BASE + 0xfffe, count=8_000_000)
        if u.reg_read(X.UC_X86_REG_IP) != 0xfffe:
            raise AssertionError(f'{name} did not return, IP={u.reg_read(X.UC_X86_REG_IP):04x}')
        h.eq(u.reg_read(X.UC_X86_REG_SP), 4096, name + ' stack balance')
        for reg in (X.UC_X86_REG_DS, X.UC_X86_REG_ES):
            h.eq(u.reg_read(reg), self.BASE >> 4, f'{name} segment register {reg}')
        h.check(not u.reg_read(X.UC_X86_REG_EFLAGS) & 0x400, name + ' DF clear')
        if coords:
            h.eq(tuple(u.reg_read(r) for r in REGS), values, name + ' drawing registers')

    def page(self):
        return bytes(self.u.mem_read(self.BASE + self.back, PAGE))

    def seed(self, byte):
        self.u.mem_write(self.BASE + self.back, bytes([byte]) * PAGE)

    def y(self, logical):
        return logical * self.height // HEIGHT


def line(x, y, x1, y1):
    """Interpolate on the longer axis. Exact half steps stay on the
    starting side, traversed left to right whatever the input order."""
    if x > x1:
        x, y, x1, y1 = x1, y1, x, y
    n = max(x1 - x, abs(y1 - y), 1)
    for i in range(n + 1):
        dx = ((x1 - x) * i + (n - 1) // 2) // n
        dy = (abs(y1 - y) * i + (n - 1) // 2) // n
        yield x + dx, y + (dy if y1 >= y else -dy)


def raster(s):
    # A different colour every column and row, with all neighbouring bits
    # initially live in some planes. Replacement has to clear old bits too.
    s.seed(0xa5)
    want = bytearray(s.page())

    def paint(op, ink, *coords):
        s.put('pr_ink', ink)
        s.call(op, *coords)
        x, y = coords[:2]
        if op == 'pr_line':
            points = line(x, s.y(y), coords[2], s.y(coords[3]))
        else:
            end = coords[2] if op == 'pr_span' else x
            points = ((i, s.y(y)) for i in range(max(x, 0), min(end, 255) + 1)
                      if 0 <= y < HEIGHT)
        for col, row in points:
            # In mono, points and lines are solid. Probe the alternating
            # checker of CCYAN as well as the solid spans in black and white.
            value = ink
            if s.mono:
                value = (col + row + 1) % 2 if op == 'pr_span' and ink == 3 else int(ink != 0)
            for plane in range(1 if s.mono else 4):
                at = plane * PLANE + STRIDE * row + col // 8
                bit = 0x80 >> (col % 8)
                if value & (1 << plane):
                    want[at] |= bit
                else:
                    want[at] &= ~bit
        h.eq(s.page(), bytes(want), f'{op}{coords} ink {ink} at {s.height} rows')

    for x, y in ((0, 0), (255, 143), (256, 0), (-1, 143), (3, 144), (7, -1)):
        paint('pr_dot', 7, x, y)
    for i in range(16):
        paint('pr_dot', i, i + 2, 23)
        ink = (0, 15, 3)[i % 3] if s.mono else i
        paint('pr_span', ink, i, 32 + 3 * i, 250 - i)
    for start, stop in ((-30, 14), (-64, -1), (16, 15), (6, 6), (1, 5),
                        (7, 8), (245, 300), (256, 282), (-32768, 32767)):
        paint('pr_span', 3, start, 143, stop)
    paint('pr_span', 0, 0, -1, 255)
    paint('pr_span', 0, 0, 144, 255)
    for x, y in ((0, 0), (0, 143), (255, 0), (255, 143), (126, 0),
                 (114, 143), (133, 143), (166, 72), (128, 72), (128, 0)):
        paint('pr_line', 10, x, y, 128, 72)
        paint('pr_line', 0, 128, 72, x, y)


def draw(s, group, item, tick, cpu, row=0):
    s.put('pr_kind', GROUPS.index(group))
    s.put('pr_progressive', int(group in STILLS))
    s.put('pr_item', item)
    s.put('pr_cpu', cpu)
    s.put('pr_tick', tick, 2)
    s.put('pr_phase', (tick * 3) & 255)
    s.put('pr_row', row)
    s.put('pr_rows', 2 << min(cpu, s.sym['CPU_386']))
    s.call(group)
    return s.page()


def motion(s, group, item, cpu, tick):
    s.seed(0)
    page = draw(s, group, item, tick, cpu)
    if group == 'pr_solids' and item == 5:
        # The last sample of the Torus Knot takes angle 256. A word
        # shift instead of a byte shift reads past the sine table here.
        for axis in ('ps_x', 'ps_y', 'ps_z'):
            points = s.u.mem_read(s.BASE + s.sym[axis], 65)
            h.eq(points[64], points[0], f'Torus Knot closure on {axis} at tick {tick}')
    if s.mono:
        end = s.height * STRIDE
        h.eq(page[end:], bytes(PAGE - end), f'{group}[{item}] mono spill at tick {tick}')
    return page


def still(s, group, item, cpu):
    # Render twice with complementary initial bits. The results must match
    # everywhere the worker will publish. A missed span leaks the previous
    # scene's bits, even if this study looks right on a cleared canvas.
    rows = 2 << min(cpu, s.sym['CPU_386'])
    planes = range(1 if s.mono else 4)
    frames = []
    for seed in (0, 255):
        s.seed(seed)
        previous = s.page()
        for tick, row in enumerate(range(0, HEIGHT, rows)):
            page = draw(s, group, item, tick, cpu, row)
            outside = bytearray(page)
            for p in planes:
                start = PLANE * p + STRIDE * s.y(row)
                stop = PLANE * p + STRIDE * (s.y(row + rows - 1) + 1)
                outside[start:stop] = previous[start:stop]
            h.eq(bytes(outside), previous, f'{group}[{item}] band {row}+{rows} spill')
            previous = page
        frames.append(page[:STRIDE * s.height] if s.mono else page)
    h.eq(*frames, f'{group}[{item}] stale bits at {s.height} rows, tier {cpu}')
    return frames[0]


def gallery(s):
    first = {}
    xt = s.sym['CPU_8086']
    h.eq(s.sym['PR_GROUPS'], len(GROUPS), 'collection count')
    h.eq(s.sym['PR_COUNT'], 6, 'studies per collection')
    modes = bytes(s.u.mem_read(s.BASE + s.sym['pr_modes'], len(GROUPS)))
    h.eq(modes, bytes(g in STILLS for g in GROUPS), 'progressive collection flags')
    for idx, group in enumerate(GROUPS):
        h.eq(s.word('pr_draws', idx), s.sym[group], f'collection {idx} callback')
        for item in range(6):
            name = f'{group}[{item}] at {s.height} rows'
            if group in STILLS:
                frame = still(s, group, item, xt)
            else:
                frame = motion(s, group, item, xt, 0)
                other = motion(s, group, item, xt, 13)
                h.check(frame != other, name + ' unchanged after 13 steps')
                h.eq(motion(s, group, item, xt, 0), frame, name + ' restart')
            h.check(any(frame), name + ' has no lit pixels')
            h.check(frame not in first, f'{name} duplicates {first.get(frame)}')
            first[frame] = name


def detail(s):
    # Vortex grows longitudinal ribs at both boundaries. The ray tracer
    # halves the vertical and then the horizontal sample pitch.
    high = s.sym['CPU_386']
    for name, render in (
            ('Vortex', lambda cpu: motion(s, 'pr_curves', 3, cpu, 0)),
            ('ray tracing', lambda cpu: still(s, 'pr_rays', 0, cpu))):
        frames = [render(cpu) for cpu in (s.sym['CPU_8086'], s.sym['CPU_286'], high)]
        h.eq(len(set(frames)), 3, name + ' different detail for XT, AT and 386')
        h.eq(render(high + 1), frames[-1], name + ' keeps 386 detail on later CPUs')


def main():
    for height, mono in ((144, False), (60, True)):
        s = Studio(height, mono)
        guard = b'\xa5' * PAGE
        s.u.mem_write(s.BASE + s.front, guard)
        end = s.BASE + s.back + PAGE
        tail = b'\x55' * (65536 - s.back - PAGE)
        s.u.mem_write(end, tail)
        raster(s)
        gallery(s)
        if not mono:
            detail(s)
        h.eq(bytes(s.u.mem_read(s.BASE + s.front, PAGE)), guard, 'published picture intact')
        h.eq(bytes(s.u.mem_read(end, len(tail))), tail, 'no writes beyond the back page')
    h.done('prismhost')


if __name__ == '__main__':
    main()
