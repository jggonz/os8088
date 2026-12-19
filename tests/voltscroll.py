#!/usr/bin/env python3
"""Compare incremental camera movement with freshly painted Volt Rally frames."""
from pathlib import Path
import sys

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
from unicorn.x86_const import UC_X86_REG_ES, UC_X86_REG_IP, UC_X86_REG_SP, UC_X86_REG_SS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import os88sym
import os88build


def check(package):
    build = (ROOT / os88build.at('build/voltcga.bin')).parent
    labels, _, constants = os88sym._parse_map(build / (package + '.map'))
    offsets = constants | labels
    cpu = Uc(UC_ARCH_X86, UC_MODE_16)
    cpu.mem_map(0, 0xd0000)
    cpu.mem_write(0, (build / (package + '.bin')).read_bytes())
    cpu.reg_write(UC_X86_REG_SS, 0x1000)
    cpu.reg_write(UC_X86_REG_ES, 0x2000)

    def run(proc):
        cpu.reg_write(UC_X86_REG_SP, 0xfffe)
        cpu.mem_write(0x1fffe, b'\xff\xff')
        cpu.emu_start(offsets[proc], 65535, count=1500000)
        assert cpu.reg_read(UC_X86_REG_IP) == 65535, proc
        assert not cpu.reg_read(UC_X86_REG_SP), proc

    def write(name, n, size=2):
        cpu.mem_write(offsets[name], n.to_bytes(size, 'little'))

    def word(name):
        return int.from_bytes(cpu.mem_read(offsets[name], 2), 'little')

    herc = package == 'voltherc'
    vga = package == 'voltmega'
    banks = 4 if herc else 2

    def draw():
        run('draw_view')
        start = 0x20000 + word('page_base')
        if vga:
            return cpu.mem_read(start, 64000)
        out = bytearray()
        for bank in range(banks):
            raw = cpu.mem_read(start + bank*8192, 8192)
            origin = word('origin')
            out.extend((raw+raw)[origin:origin+(7830 if herc else 8000)])
        return out

    if 'bank_seg' in offsets:
        # Entry saves the samples and, on CGA, the packed courses.
        write('bank_seg', 0x5000)
        cpu.mem_write(0x50000, bytes(cpu.mem_read(offsets['bank_start'], offsets['BANK_BYTES'])))
        cpu.mem_write(offsets['bank_start'], bytes(offsets['BANK_BYTES']))
    write('adapter', 1 if herc else 2, 1)
    write('course', 2, 1)
    write('controls', 32, 1)
    run('race_init')
    run('scroll_reset')
    # Exercise the full five-cell field, including its tail after takeoff.
    for slip, height, label in ((3, 0, b'DRIFT'), (0, 4, b'AIR  '), (0, 0, b'     ')):
        write('vr_slip', slip, 1)
        write('altitude', height, 1)
        run('draw_hud')
        assert cpu.mem_read(offsets['handling'], 5) == label
    if vga:
        # A four-quarter eastbound move crossing an 8-pixel tile edge.
        # Compare the clipped rows to the source map, independent of the
        # drawing code. Exercise both ends of the horizontal viewport.
        tiles = offsets['vp_tiles']
        grid = word('vr_map')
        for x, y, dx, dy in [(300, 210, 5, -4), (606, 414, 4, 3),
                             (162, 105, -5, -3), (322, 290, -6, 4)]:
            write('sx', x)
            write('sy', y)
            run('save_positions')
            write('sx', x + dx)
            write('sy', y + dy)
            for q in range(5):
                write('fraction', q)
                run('follow')
                left = max(0, min(448, x + dx*q//4 - 160))
                top = max(0, min(312, y + dy*q//4 - 104))
                assert (word('cam_x'), word('cam_y')) == (left, top)
                for row in (8, 9, 50, 117, 198, 199):
                    ty, line = divmod(top + row, 8)
                    ids = cpu.mem_read(grid + 96*ty, 96)
                    full = b''.join(cpu.mem_read(tiles + i*64 + line*8, 8) for i in ids)
                    assert cpu.mem_read(0x20000 + row*320, 320) == full[left:left+320]
        # With 0.75 pixels carried over, the first quarter of a
        # 5.5-pixel step already crosses two whole pixels.
        write('sx', 300)
        write('vr_fx', 192, 1)
        run('save_positions')
        write('sx', 306)
        write('vr_fx', 64, 1)
        write('fraction', 1)
        run('follow')
        assert word('cam_x') == 142
        print(package, 'quarter steps and clipped tile rows match the map')
        from voltpack import part
        from PIL import Image
        with Image.open(ROOT/'apps/volt/art/ferry.png') as im:
            master = im.tobytes()
        for i in range(8):
            band = master[i*49152:(i+1)*49152]
            segment = 0x3000+i*0x1000
            cpu.mem_write(segment*16, band)
            cpu.mem_write(offsets['ferry_seg']+i*2, segment.to_bytes(2,'little'))
        write('course',4,1)
        # Under power with a steady nose, only the slipping rear should mark.
        write('controls', 1, 1)
        write('vr_speed', 64, 1)
        write('vr_slip', 3, 1)
        run('tyre_sample')
        assert word('rubber_x') == word('sx') - 8 and word('rubber_y') == word('sy')
        run('draw_hud')
        assert cpu.mem_read(offsets['harbor_handling'], 5) == b'DRIFT'
        write('vr_slip', 0, 1)
        run('tyre_sample')
        assert cpu.mem_read(offsets['rubber_x'] + 2, 2) == bytes(2)
        write('fraction',4)
        for left in (0,199,448):
            for top in (0,55,56,57,183,184,311,312):
                write('sx',left+160)
                write('sy',top+104)
                run('follow')
                expected = b''.join(master[row*768+left:row*768+left+320]
                                    for row in range(top+8,top+200))
                assert cpu.mem_read(0x20a00,320*192) == expected, (left,top)
        for bank in range(2):
            segment = 0xb000+bank*0x1000
            cpu.mem_write(segment*16, part('cars'+str(bank)))
            cpu.mem_write(offsets['cars_seg']+bank*2, segment.to_bytes(2,'little'))
        write('obj_idx',0)
        write('cam_x',0)
        write('cam_y',0)
        write('render_x',160)
        write('render_y',100)
        from unicorn.x86_const import UC_X86_REG_SI
        for car in range(8):
            write('model',car,1)
            write('heading',0,1)
            cpu.reg_write(UC_X86_REG_SI,0)
            run('draw_model')
            # Compare every opaque pixel, including the custom stripes.
            frame = part('cars'+str(car//4))
            base = car%4*16*900
            for row in range(4,26):
                actual = cpu.mem_read(0x20000+(85+row)*320+145,30)
                for col,tone in enumerate(frame[base+row*30:base+row*30+30]):
                    if tone != 254:
                        assert actual[col] == tone, (car,row,col)
        # Angle-dependent lighting can only brighten the pavement. Check
        # each clipped run against the projected beam, including the HUD.
        from voltbeams import beam
        cpu.mem_write(offsets['render_x']+2, b'\0\x03'*3)
        write('scene_effect',1,1)
        road = bytes([169])*65536
        for angle in range(16):
            spans = list(beam(angle))
            write('heading',angle,1)
            for x,y in ((90,100),(10,12),(312,196)):
                cpu.mem_write(0x20000,road)
                write('render_x',x)
                write('render_y',y)
                run('night_lights')
                expected = bytearray(road)
                for i in range(0,len(spans)-4,4):
                    dx,dy,length,ink = spans[i:i+4]
                    row = y + (dy if dy<128 else dy-256)
                    left = x + (dx if dx<128 else dx-256)
                    if 8 <= row < 200:
                        for u in range(max(0,left),min(320,left+length)):
                            expected[row*320+u] = ink
                assert cpu.mem_read(0x20000,65536) == expected,(x,y,angle)
        print(package, 'harbor edges, both vehicle banks and all clipped night beams')
        return
    phases = set()
    # Cover the elevated sprite footprint, both scroll directions, the wrap
    # inside a tile, and car removal as opponents go off screen.
    for t in range(295):
        run('race_tick')
        if herc:
            write('page_base', (t & 1)*32768)
        got = draw()
        phases.add(word('cam_y') % 8)
        center = 180 if herc else 160
        assert word('sprite_camera') == min(768 - 2*center, max(0, word('sx') - center))
        assert abs(word('sprite_camera') - word('cam_x')) <= 4
        if t % 5 and not 38 <= t <= 54:
            continue
        cpu.mem_write(word('active'), b'\xff\xff')
        fresh = draw()
        if got != fresh:
            i = next(i for i, (a,b) in enumerate(zip(got, fresh)) if a != b)
            raise AssertionError((package,t,word('cam_x'),word('cam_y'),i,got[i],fresh[i]))
    assert phases == {0, 2, 4, 6}, phases
    if package == 'voltcga':
        # No claims above exercises the low-memory path. Now offer two
        # 48 KB banks and verify the permanent map after overlapping stamps.
        write('road_banks', 0x40003000, 4)
        write('fsi', 0x2000)
        run('race_init')
        run('scroll_reset')
        assert cpu.mem_read(offsets['road_fine'], 1) == b'\x01'
        # In fine mode a fixed HUD bypasses draw_hud until a field changes.
        # Hold position, lap, rockets and height constant across both edges.
        for slip, label in ((0, b'     '), (3, b'DRIFT'), (0, b'     ')):
            write('vr_slip', slip, 1)
            draw()
            assert cpu.mem_read(offsets['handling'], 5) == label, 'stale CGA HUD'
        base = cpu.mem_read(0x30000, 49152)
        shifted = cpu.mem_read(0x40000, 49151)
        assert shifted == bytes(((a << 4) & 255) | (b >> 4)
                                for a, b in zip(base, base[1:]))
        phases = set()
        for t in range(280):
            run('race_tick')
            draw()
            x, y = word('cam_x'), word('cam_y')
            phases.add(x % 8)
            assert not (y & 1) and x <= 448 and y <= 312
            assert cpu.mem_read(0x30000, 49152) == base
            assert cpu.mem_read(0x40000, 49151) == shifted
            # No car can occupy this first scanline if all cars are
            # near the start grid. Check nibble alignment in both phases.
            if t < 30:
                i = (y + 8)*96 + x//4
                row = shifted if x & 2 else base
                assert cpu.mem_read(0x20000 + 320, 80) == row[i:i+80]
        assert phases == {0, 2, 4, 6}
        # Isolate a car against black near the northwest map boundary.
        # Check every within-byte position and both scanline parities.
        # Comparing the whole playfield catches stale odd lines as well.
        from voltart import pixel
        run('race_init')
        cpu.mem_write(0x30000, bytes(49152))
        cpu.mem_write(0x40000, bytes(49152))
        cpu.mem_write(offsets['sx'] + 2, bytes(8))
        write('cam_x', 0)
        write('cam_y', 0)
        for angle in range(16):
            write('heading', angle, 1)
            dots = [(x, y) for y in range(-10, 10) for x in range(-10, 11)
                    if pixel(x, y, angle) in 'CWHR']
            for x in range(60, 64):
                for y in (60, 61):
                    write('sx', x)
                    write('sy', y)
                    frame = draw()
                    expected = bytearray(16000)
                    for dx, dy in dots:
                        row, col = y + dy, x + dx
                        address = (row & 1)*8000 + (row//2)*80 + col//4
                        expected[address] |= 192 >> (2*(col % 4))
                    for start in (0, 8000):
                        ground = slice(start + 320, start + 8000)
                        assert frame[ground] == expected[ground], (angle, x, y, start)
        print(package, 'pixel placement matches art at all 128 alignments')
        write('road_detail', 1, 1)
        run('scroll_reset')
        assert cpu.mem_read(offsets['road_fine'], 1) == b'\x00'
        print(package, 'both course buffers restored and all byte phases covered')
    print(package, 'incremental frames match fresh draws')


if __name__ == '__main__':
    for stem in ('voltcga', 'volt640', 'voltherc', 'voltmega'):
        check(stem)
