#!/usr/bin/env python3
"""Volt Rally captures and input smoke test. Run from the checkout after
make voltdisk build/os8088-360.img build/mega.img and make marty.
Pass one package stem, e.g. python3 tests/volt.py voltcga. Each package
shows a different course by default. Override with --course 0..6.
"""
import argparse
import os
import subprocess
from pathlib import Path
import sys
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import os88build
BUILD = (ROOT / os88build.at('build/volt.img')).parent


CAPTURES = BUILD


def symbols(package):
    import os88sym
    labels, _, constants = os88sym._parse_map(BUILD / (package + '.map'))
    return constants | labels


GOLD = (255, 255, 85)
WHITE = (255, 255, 255)
RACING = {(85, 255, 85), (255, 85, 85), GOLD}
PALETTES = [RACING | {bg} for bg in [(0, 0, 0), (85, 85, 85), (0, 0, 170)]]
PALETTES.append({(0, 0, 0), (85, 255, 255), (255, 85, 255), WHITE})


def save(image, name):
    image.save(CAPTURES / (name + '.png'))
    colors = image.getcolors(65536)
    assert colors and max(n for n, _ in colors) < image.width * image.height * .99, name
    if name == 'voltcga-garage':
        assert {rgb for _, rgb in colors} == {(0,0,0), GOLD}, 'two-tone garage'
    elif name.startswith('voltcga'):
        assert {rgb for _, rgb in colors} == PALETTES[0], 'default CGA palette'
    elif name.startswith('voltmega'):
        assert len(colors) > 4, 'VGA palette'
    else:
        assert len(colors) == 2, ('monochrome palette', colors[:12])
    print(name, image.size, len(colors), 'colors', flush=True)


# Every adapter exercises a different circuit in the default capture set.
COURSES = {'voltcga': 0, 'volt640': 1, 'voltherc': 2, 'voltmega': 4}


EXTERNAL = [b'FERRY POINT GT',b'AFTERHOURS V8 ',b'WASHOUT RALLY ']
ORDER = list(range(4,4+len(EXTERNAL))) + list(range(4))


def selected(level, index, title):
    return index == level if level < 4 else index == 4 and title == EXTERNAL[level-4]


def xt(package, course):
    import dispapps
    import os88marty as M
    import os88ui
    adapter = 'herc' if package == 'voltherc' else 'cga'
    with os88ui.boot(str(BUILD / 'os8088-360.img'), apps=str(BUILD / 'volt360.img'),
                     machine=f'os8088_5150_{adapter}_gla', quick=True) as ui:
        ui.path('B:/' + package.upper() + '.O88')
        ui.still()
        m = ui.m
        seg = dispapps.pkg_seg(m, 0)[1]
        offsets = symbols(package)

        def val(name, n=1):
            return int.from_bytes(m.readseg(seg, offsets[name], n), 'little')

        def screen():
            w, h, pixels = m.fbuf()
            return Image.frombytes('RGB', (w, h), pixels)

        def race_shot(label):
            # One simulation step spans several CRT scans. Find a complete
            # scan with the bright player visible near the projected centre.
            # In hires CGA, MartyPC can mark catch-up pixels bright red
            # (CGA_DEBUG2_COLOR). Do not publish a debug overlay.
            for _ in range(8):
                frame = screen()
                x = (val('sx', 2) - val('cam_x', 2)) * 2
                y = val('sy', 2) - val('cam_y', 2) - val('altitude')
                scale = 2 if adapter == 'herc' else 1
                car = frame.crop((x-21, (y-10)*scale, x+21, (y+10)*scale))
                bright = GOLD if package == 'voltcga' else WHITE
                driver = sum(n for n, rgb in car.getcolors() if rgb == bright)
                # The HUD and world must both have reached the scanout.
                hud = frame.crop((0,0,640,8*scale))
                status = sum(n for n, rgb in hud.getcolors() if rgb != (0, 0, 0))
                tag = hud.crop((0, 0, 64, 8*scale))
                tag_pixels = sum(n for n, rgb in tag.getcolors() if rgb == bright)
                if (driver >= 115 * scale and status > 470 * scale and tag_pixels >= 85 * scale
                        and (package != 'volt640' or frame.getcolors(2))):
                    save(frame, package + label)
                    return
                m.advance(cycles=round(M.GUEST_HZ / 60))
            raise AssertionError(f'player missing from {package}{label}')

        M.keystroke(m, 'Enter')
        M.until(m, lambda _: m.read(m.sym('fsx_task'), 1) != b'\xff',
                'fullscreen', guest=8)
        M.pace(m, 2)
        assert val('course')==4 and val('course_data',2), 'standalone course'
        save(screen(), package + '-title')
        if package == 'voltcga':
            assert val('road_banks', 4) >> 16
            M.keystroke(m, 'KeyF')
            M.until(m, lambda _: val('road_detail') == 1, 'full detail', guest=4)
            M.pace(m, 1)
        M.keystroke(m, 'Enter')
        M.until(m, lambda _: val('phase') == 4, 'garage', guest=4)
        M.pace(m, 1)
        M.keystroke(m, 'ArrowLeft')
        M.until(m, lambda _: val('model') == 7, 'wrap to G-Class', guest=3)
        M.pace(m, 1)
        save(screen(), package + '-garage')
        M.keystroke(m, 'ArrowRight')
        M.until(m, lambda _: not val('model'), 'back to Fiero', guest=3)
        M.keystroke(m, 'Enter')
        M.until(m, lambda _: val('phase') == 1 and val('frames', 2) >= 4,
                'race started', guest=8)
        m.pause()
        initial_x = val('sx', 2)
        m.key('ArrowUp', up=False)
        m.advance(cycles=round(M.GUEST_HZ / 3))
        m.key('Space', up=False)
        # Release on the first shot. Held fire repeats if an early hit
        # clears the rocket before the next simulation step.
        for _ in range(12):
            m.advance(cycles=round(M.GUEST_HZ / 36))
            if val('ammo') != 5:
                break
        m.key('Space', down=False)
        assert not val('audio_fm') and val('audio_tone'), 'speaker fallback'
        assert val('ammo') == 4, ('fire',val('ammo'),val('steps',2))
        assert val('sx', 2) > initial_x, ('accelerate',initial_x,val('sx',2))
        m.key('ArrowRight', up=False)
        m.advance(cycles=round(M.GUEST_HZ / 6))
        m.key('ArrowRight', down=False)
        assert val('heading') > 0, 'turn'
        m.key('ArrowUp', down=False)
        m.go()
        M.keystroke(m, 'KeyP')
        M.until(m, lambda _: val('phase') == 2, 'pause', guest=3)
        M.until(m, lambda _: not val('audio_tone'), 'silence speaker', guest=2)
        assert not m.inb(0x61) & 3, 'speaker gate still open'
        if package == 'voltcga':
            M.pace(m, 1)
            paused = screen()
            for choice in (1, 2, 3, 0):
                M.keystroke(m, 'KeyC')
                M.until(m, lambda _: val('palette_index') == choice, 'cycle colors', guest=3)
                M.pace(m, 1)
                colors = {rgb for _, rgb in screen().getcolors(256)}
                assert colors == PALETTES[choice], (choice, colors)
            assert screen().tobytes() == paused.tobytes(), 'color cycle changed paused scene'
        M.keystroke(m, 'KeyP')
        M.until(m, lambda _: val('phase') == 1, 'resume', guest=3)
        M.keystroke(m, 'Escape')
        M.until(m, lambda _: val('phase') == 0, 'title', guest=4)
        M.pace(m, 1)
        if package == 'voltcga':
            assert not val('road_fine')
            M.keystroke(m, 'KeyF')
            M.until(m, lambda _: not val('road_detail'), 'fine scrolling', guest=4)
            M.pace(m, 1)
        def on_course(n):
            return selected(n, val('course'), m.readseg(seg, offsets['course_title'],14))

        for selection in ORDER[1:ORDER.index(course)+1]:
            M.keystroke(m, 'Tab')
            M.until(m, lambda _: on_course(selection), 'select track', guest=8)
            M.pace(m, 1)
            assert val('audio_tone'), 'title redraw cancelled selection tone'
        if course >= 5:
            save(screen(), package + '-title')
        M.keystroke(m, 'KeyD')
        M.until(m, lambda _: val('phase') == 1 and val('steps', 2) >= 2,
                'demonstration', guest=12, poll=.01)
        assert on_course(course) and val('demo'), 'selected demo'
        if package == 'voltcga':
            assert val('road_fine')
        m.pause()
        x, y = val('cam_x', 2), val('cam_y', 2)
        counters = ('frames', 'steps')
        before = [val(n, 2) for n in counters]
        start = m.status()['cycles']
        jump = False
        landed = False
        # Follow the game clock closely enough to capture the apex even if
        # the host runs the guest faster than real time. Sample the scanout
        # a little later than the simulation to let the frame reach glass.
        for tick in range(1, 18 * 25 + 1):
            target = start + round(tick * M.GUEST_HZ / 18)
            remaining = target - m.status()['cycles']
            if remaining > 0:
                m.advance(cycles=remaining)
            if tick == 54:
                elapsed = (m.status()['cycles'] - start) / M.GUEST_HZ
                for name, initial in zip(counters, before):
                    delta = (val(name, 2) - initial) & 65535
                    assert delta > 0, name
                    print(package, name, delta, f'{delta / elapsed:.2f}/s', flush=True)
            height = val('altitude')
            if not jump and height >= 12:
                race_shot('-jump')
                jump = True
            if jump and not height:
                landed = True
            if (tick >= 54 and landed and abs(val('cam_x', 2) - x) >= 48
                    and abs(val('cam_y', 2) - y) >= 40):
                # Compare the same landmark on all displays.
                if course >= 5 and not 245 <= val('sy',2) <= 265:
                    continue
                if course == 6 and val('sx',2) > 300:
                    continue
                race_shot('')
                break
        else:
            raise AssertionError(f'demo did not scroll and jump: {jump=} {landed=} '
                                 f"camera {(x, y)} -> {(val('cam_x', 2), val('cam_y', 2))}")
        m.go()
        if package == 'voltcga':
            M.until(m, lambda _: val('phase') == 3, 'finish', guest=180)
            assert val('lap') == 3
            M.keystroke(m, 'Enter')
            M.until(m, lambda _: val('phase') == 4, 'next garage', guest=5)
            assert val('audio_tone'), 'missing next course tone'
            M.keystroke(m, 'Enter')
            M.until(m, lambda _: val('phase') == 1 and val('lap') == 1,
                    'advance after finish', guest=8)
            assert on_course(ORDER[(ORDER.index(course)+1)%len(ORDER)]), 'next level'
        M.keystroke(m, 'Escape')
        M.until(m, lambda _: val('phase') == 0, 'return from demonstration', guest=4)
        M.pace(m, 1)
        M.keystroke(m, 'Escape')
        M.until(m, lambda _: m.read(m.sym('fsx_task'), 1) == b'\xff',
                'desktop restored', guest=5)
        M.until(m, lambda _: not val('course_data',2), 'release course file', guest=3)
        if package == 'voltcga':
            M.until(m, lambda _: not val('road_banks', 4), 'release course banks', guest=3)


def mega(package, course, replay=False, addons=False, videos=None, pcm=False):
    # Use WireBall's QMP desktop driver and the selector decoder from walink.
    os.environ['OS88_BUILD'] = str(BUILD / 'megak')
    import wireball as W
    import os88sym
    import os88qemu as Q
    from pciether import MQemu
    os88sym.default_defines('KERN_BIG', 'KERN_MEGA')
    W.SYS_OVERRIDE = str(BUILD / 'mega.img')

    class Machine(W.Machine):
        _gdt = _ldt = None
        _tables, sel_base = MQemu._tables, MQemu.sel_base
        lin, readseg = MQemu.lin, MQemu.readseg

        def press(self, name):
            self.key_state(name, True)
            Q.pace(self, .1)
            self.key_state(name, False)
            Q.pace(self, .2)

        def capture(self):
            path = self.directory / 'screen.ppm'
            self.hmp(f'screendump "{path}"')
            with Image.open(path) as frame:
                return frame.convert('RGB')

        def shot(self, label):
            frame = self.capture()
            save(frame, package + label)
            if course == 4 and label == '-jump':
                # A displaced DAC upload can still yield 80 distinct colors.
                colors = frame.getcolors(256)
                assert any(n > 30000 and 88 <= r < g < b <= 125
                           for n, (r, g, b) in colors), 'slate asphalt'
                assert any(n > 7000 and r < 15 and 88 <= g < b <= 115
                           for n, (r, g, b) in colors), 'teal water'

        def record(self, name, end):
            # Sample at most every three quarter ticks. Preserve guest pacing
            # when a capture spans several updates. Shrink doubled VGA pixels.
            frames, times = [], []
            still = {5:110,6:240}.get(course)
            previous = self.value('quarters', 2)
            while self.value('steps', 2) < end:
                assert Q.acted(self, lambda: self.value('quarters', 2)-previous >= 3,
                               what='next sample', poll=.002)
                previous = self.value('quarters', 2)
                times.append(round(previous*100/72.826))
                full = self.capture()
                if still and self.value('steps',2) >= still:
                    save(full,package)
                    still = None
                frames.append(full.resize((320,200),Image.Resampling.NEAREST))
            delays = [max(1,b-a)*10 for a,b in zip(times, times[1:])] + [50]
            frames[0].save(CAPTURES / name, save_all=True, loop=0,
                           duration=delays, append_images=frames[1:])
            print(name, len(frames), 'QEMU captures',flush=True)

    def check_downloads(directory):
        # Exercise the same game binary first on its own and then beside
        # a bad gate, a broken stream, an invalid fork and two distinct add-ons.
        data = (BUILD / 'ferry.vrc').read_bytes()
        files = [BUILD / 'voltmega.o88']
        disk = directory / 'addons.img'
        for installed in (False, True):
            if installed:
                for name, offset, value in [('a',18,b'\xff\xff'),('b',100,b'\x02\0'),
                                            ('badfork',117,b'\xff'),('c',4,b'FIRST DOWNLOAD'),('d',4,b'SECOND CIRCUIT')]:
                    file = directory / (name+'.vrc')
                    file.write_bytes(data[:offset]+value+data[offset+len(value):])
                    files.append(file)
            subprocess.run([sys.executable, ROOT/'tools/os88disk.py', '--size','1440',
                            '-o',disk,*files],check=True)
            m = Machine(directory,0,app=package,filename='VOLTMEGA.O88',disk=str(disk))
            try:
                assert Q.acted(m,lambda: m.value('window',2),secs=20,what='launch')
                m.press('ret')
                if installed:
                    for title in (b'FIRST DOWNLOAD',b'SECOND CIRCUIT'):
                        assert Q.acted(m,lambda: m.readseg(m.seg,m.sy['course_title'],14)==title,
                                       secs=20,what=title.decode())
                        Q.pace(m,.3)
                        assert m.value('course')==4
                        m.press('tab')
                for level in range(4):
                    assert m.value('course')==level, level
                    m.press('tab')
                if installed:
                    assert Q.acted(m,lambda: m.readseg(m.seg,m.sy['course_title'],14)==b'FIRST DOWNLOAD',
                                   secs=20,what='rescan')
                else:
                    assert m.value('course')==0 and not m.value('course_data',2)
                m.press('d')
                assert Q.acted(m,lambda: m.value('steps',2)>12,what='drive')
                m.press('esc')
                m.press('esc')
                assert Q.acted(m,lambda: m.read(W.S('fsx_task'),1)==b'\xff',what='desktop')
                print('standalone and optional courses',installed,'ok',flush=True)
            finally:
                m.cleanup()

    def check_cga(directory):
        # kern_mega refuses to move a claim above 1MB. The course bank's
        # refusal must not read as a failed load (save_bank's carry).
        m = Machine(directory, 0, app=package, filename=package.upper()+'.O88',
                    disk=str(BUILD / 'volt.img'))
        try:
            assert Q.acted(m, lambda: m.value('window',2) != 0, secs=20,
                           what='CGA edition loads on kern_mega')
            bank = m.sel_base(m.value('bank_seg',2))
            assert bank >= 0x100000, ('bank not in the refusing arena', hex(bank))
            m.press('ret')
            assert Q.acted(m, lambda: m.value('course_data',2), secs=15, what='title')
            Q.pace(m,.25)
            m.press('d')
            assert Q.acted(m, lambda: m.value('phase') == 1 and m.value('steps',2) > 36,
                           secs=20, what='demonstration')
            assert m.value('frames',2), 'no frame presented'
            m.press('esc')
            m.press('esc')
            assert Q.acted(m, lambda: m.read(W.S('fsx_task'),1) == b'\xff', what='desktop')
            print(package, 'on kern_mega: bank at', hex(bank), 'ok', flush=True)
        finally:
            m.cleanup()

    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        W.dispapps._map = symbols
        if package != 'voltmega':
            return check_cga(Path(tmp))
        if pcm:
            import voltreplay
            return voltreplay.check_pcm(Machine, Path(tmp), BUILD)
        if videos is not None:
            import voltreplay
            return voltreplay.record(Machine, Path(tmp), BUILD, ORDER, selected, videos)
        if addons:
            return check_downloads(Path(tmp))
        m = Machine(Path(tmp), 0, app=package, filename='VOLTMEGA.O88',
                    disk=str(BUILD / 'volt.img'))
        try:
            assert Q.acted(m, lambda: m.value('window',2) != 0, secs=20,
                           what='artwork and launch window')
            m.press('ret')
            assert Q.acted(m, lambda: m.value('course_data',2) and m.value('ferry_seg',2)
                           and m.readseg(m.seg,m.sy['course_title'],14)==b'FERRY POINT GT',
                           secs=15,what='load standalone Ferry Point')
            Q.pace(m,.25)
            for name,count in [('cars_seg',2),('portrait_seg',1),('ferry_seg',8)]:
                raw = m.readseg(m.seg,m.sy[name],2*count)
                bases = [m.sel_base(int.from_bytes(raw[i:i+2],'little'))
                         for i in range(0,len(raw),2)]
                assert min(bases)>=0x100000, (name,bases)
                print(name, [hex(base) for base in bases],flush=True)
            m.shot('-title')
            m.press('ret')
            assert m.value('phase') == 4
            m.shot('-garage')
            colors = m.capture().getcolors(256)
            assert any(r>200 and g<90 and b<90 for _,(r,g,b) in colors), 'red Fiero paint'
            assert any(r<15 and g<20 and b<40 for _,(r,g,b) in colors), 'dark sky'
            if replay:
                cards = []
                for car in range(8):
                    assert m.value('model') == car
                    cards.append(m.capture())
                    m.press('right')
                cards[0].save(CAPTURES / 'garage.gif',save_all=True,loop=0,
                              duration=850,append_images=cards[1:])
            m.press('left')
            assert m.value('model') == 7
            m.press('ret')
            assert m.value('phase') == 1 and m.value('vr_max') == 82
            m.press('esc')
            m.press('ret')
            m.press('right')
            assert m.value('model') == 0
            m.press('esc')
            def on_course(n):
                return selected(n, m.value('course'), m.readseg(m.seg,m.sy['course_title'],14))

            for selection in ORDER[1:ORDER.index(course)+1]:
                m.press('tab')
                assert Q.acted(m,lambda: on_course(selection),secs=18,what='track selection')
                Q.pace(m,.25)
            if course >= 5:
                m.shot('-title')
                m.press('ret')
                for i in range(1 if course == 5 else 6):
                    m.press('right')
                assert m.value('model') == (1 if course == 5 else 6)
                m.shot('-garage')
                m.press('esc')
            m.press('d')
            assert Q.acted(m, lambda: m.value('phase') == 1, what='race')
            assert m.value('canvas',2), 'VGA staging allocation'
            if replay:
                if course >= 5:
                    assert m.value('scene_effect') == course-4
                if course == 6:
                    assert Q.acted(m,lambda: m.value('steps',2)>=142,
                                   secs=30,what='approach the split')
                    m.record('washout.gif', 294)
                elif course == 5:
                    m.record('night.gif', 157)
                else:
                    m.record('voltmega.gif', 125)
                    m.record('quay.gif', 250)
                return
            first = m.value('frames', 2), m.value('steps', 2)
            x, y = m.value('cam_x', 2), m.value('cam_y', 2)
            assert on_course(course) and m.value('demo'), 'selected demo'
            assert Q.acted(m, lambda: m.value('altitude') >= 12,
                           secs=25, what='ramp takeoff', poll=.01)
            m.shot('-jump')
            assert Q.acted(m, lambda: m.value('altitude') == 0
                           and abs(m.value('cam_x', 2) - x) >= 48
                           and abs(m.value('cam_y', 2) - y) >= 40,
                           secs=25, what='landing and camera movement')
            shown = m.value('frames', 2) - first[0]
            ticks = m.value('steps', 2) - first[1]
            print('VGA presentations', shown, 'physics steps', ticks)
            assert shown > 2*ticks > 0, 'VGA should present between physics ticks'
            m.shot('')
            m.press('esc')
            m.press('esc')
            assert Q.acted(m, lambda: m.read(W.S('fsx_task'), 1) == b'\xff',
                           what='desktop restored')
            assert Q.acted(m, lambda: not any(m.value(n,2) for n in
                           ('canvas','course_data','scene_base')), what='release race buffers')
        finally:
            m.cleanup()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', choices=('voltcga', 'volt640', 'voltherc', 'voltmega'))
    parser.add_argument('--course', type=int, choices=ORDER)
    parser.add_argument('--addons',action='store_true',help='VGA game alone and with multiple course files')
    parser.add_argument('--replay', action='store_true', help='record a VGA race to build/voltmega.gif')
    parser.add_argument('--mega', action='store_true', help='start a CGA edition on kern_mega')
    parser.add_argument('--pcm', action='store_true', help='check menu recordings and engine PCM on VGA')
    parser.add_argument('--videos', nargs='*', type=int, choices=ORDER,
                        help='record VGA races with Sound Blaster and OPL audio (default all seven)')
    args = parser.parse_args()
    level = COURSES[args.package] if args.course is None else args.course
    if level >= 5:
        CAPTURES = BUILD / ('night' if level==5 else 'washout')
        CAPTURES.mkdir(exist_ok=True)
    if args.mega and args.package not in ('voltcga', 'volt640'):
        parser.error('--mega needs voltcga or volt640')
    if args.mega:
        mega(args.package, level)
    elif args.package == 'voltmega':
        mega(args.package, level, args.replay, args.addons, args.videos, args.pcm)
    elif args.replay or args.addons or args.pcm or args.videos is not None:
        parser.error('--replay, --addons, --pcm and --videos need voltmega')
    else:
        xt(args.package, level)
