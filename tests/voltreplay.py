"""Optional Volt Rally VGA gameplay captures with sound from the guest.

python3 tests/volt.py voltmega --videos
Requires QEMU's adlib device and ffmpeg with libx264. No guest writes.
"""
from array import array
import subprocess

import os88qemu as Q

NAMES = ('dock-run', 'ridge-cut', 'pine-pass', 'neon-bay',
         'ferry-point-gt', 'afterhours-v8', 'washout-rally')
FPS = 30
RATE = 44100


def record(machine, directory, build, order, selected, courses):
    output = build / 'volt-video'
    output.mkdir(exist_ok=True)
    wav = directory / 'race.wav'
    m = machine(directory, 0, app='voltmega', filename='VOLTMEGA.O88',
                disk=str(build / 'volt.img'),
                extra=('-audiodev', f'wav,id=game,path={wav}',
                       '-device', 'adlib,audiodev=game',
                       '-device', 'sb16,audiodev=game,iobase=0x220,irq=7,dma=1'))
    try:
        assert Q.acted(m, lambda: m.value('window', 2), secs=20, what='launch')
        m.press('ret')
        for level in order:
            def ready():
                return selected(level, m.value('course'),
                                m.readseg(m.seg, m.sy['course_title'], 14))

            assert Q.acted(m, ready, secs=20, what=NAMES[level])
            Q.pace(m, .4)
            if not courses or level in courses:
                movie(m, wav, output, level)
                m.press('esc')
                assert Q.acted(m, lambda: not m.value('phase') and m.value('audio_fm'),
                               what='title music')
            if level != order[-1]:
                m.press('tab')
        m.press('esc')
        assert Q.acted(m, lambda: not m.value('canvas', 2) and not m.value('audio_fm'),
                       what='desktop and release voices')
    finally:
        m.cleanup()


def movie(m, wav, output, level):
    # Timestamp the scanout against the same 44.1 kHz stereo stream it
    # accompanies. The header isn't final until QEMU exits, so use raw PCM.
    name = NAMES[level]
    assert m.value('audio_fm') and m.value('audio_song') == level
    assert m.capture().size == (640, 400)
    # Show different cars on each circuit even in a partial recording.
    moves = (level - m.value('model')) % 8 or 8
    menu = [(3, 'ret')] + [(4 + i * 8 / moves, 'right') for i in range(moves)]
    menu += [(13, 'esc'), (14, 'd')]
    raw = wav.with_name(name + '.s16')
    video = wav.with_name(name + '.mp4')
    print(name, m.value('audio_tempo', 2), 'BPM', flush=True)
    enc = subprocess.Popen([
        'ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
        '-s', '640x400', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-pix_fmt',
        'yuv420p', '-crf', '18', '-preset', 'veryfast', '-threads', '2', video],
        stdin=subprocess.PIPE)
    def samples():
        return max(0, wav.stat().st_size - 44) // 4

    def position():
        # A bar contains sixteen sixteenths and occupies seven bytes.
        bars = (m.value('audio_bar', 2) - m.value('audio_first', 2)) // 7
        return bars * 16 + m.value('audio_cell')

    first = position()
    base = samples()
    written = 0
    fire = paused = False
    resume = end = None
    previous = None
    cursor = None
    try:
        while end is None or written < end:
            # Menus and pause have no simulation steps. The WAV clock
            # advances on every screen, including before the first race.
            assert Q.acted(m, lambda: (samples()-base)*FPS >= (written+1)*RATE,
                           what='new audio frame', poll=.003)
            now = written / FPS
            assert now < 150, (name, 'race did not finish')
            if menu and now >= menu[0][0]:
                _, key = menu.pop(0)
                if key == 'd':
                    assert m.value('model') == level
                    # Under heavy host load the guest can fall behind the
                    # WAV clock. Check the actual score advance before launch.
                    played = (position() - first) % (24 * 16)
                    expected = (samples() - base) / RATE * 128 * 4 / 60
                    print(name, 'sixteenths', played, 'expected', round(expected, 1))
                    assert abs(played - expected) <= 2, (name, 'capture tempo', played, expected)
                m.press(key)
            phase = m.value('phase')
            steps = m.value('steps', 2)
            if phase == 1 and not paused and steps >= 160:
                m.press('p')
                assert m.value('phase') == 2
                paused = True
                resume = now + 4
                phase = 2
            elif phase == 2 and now >= resume:
                m.press('p')
                assert m.value('phase') == 1
                phase = 1
            if phase != previous:
                # The game publishes phase before it reclaims the FM channels.
                assert Q.acted(m, lambda: m.value('audio_fm'), what='FM switch')
                print(name, f'{now:.2f}s', 'phase', phase, 'steps', steps, flush=True)
                if phase == 1:
                    cursor = m.value('audio_bar', 2), m.value('audio_cell')
                if phase == 3:
                    assert paused and m.value('lap') == 3
                    end = written + 6 * FPS
                previous = phase
            if phase == 1:
                position = m.value('audio_bar', 2), m.value('audio_cell')
                if m.value('phase') == 1:
                    assert cursor == position, (name, cursor, position)
                    if steps > 5:
                        assert m.value('pcm_ring', 2), (name, 'sampled engine dropped')
            # Fire short bursts without taking over the demonstration driver.
            down = phase == 1 and 18 <= steps % 109 < 22
            if down != fire:
                m.key_state('spc', down)
                fire = down
            frame = m.capture()
            target = (samples() - base) * FPS // RATE
            if end is not None:
                target = min(target, end)
            pixels = frame.tobytes()
            for _ in range(target - written):
                enc.stdin.write(pixels)
            written = target
    finally:
        if fire:
            m.key_state('spc', False)
        enc.stdin.close()
        assert enc.wait() == 0
    seconds = written / FPS
    size = written * RATE // FPS * 4
    with wav.open('rb') as f:
        f.seek(44 + 4 * base)
        data = f.read(size)
    peak = max(map(abs, array('h', data)))
    print(name, written, 'frames captured, peak', peak, 'steps', m.value('steps', 2),
          'ammo', m.value('ammo'), flush=True)
    assert 500 < peak < 32767, (name, peak)
    assert len(data) == size, (name, 'short WAV', len(data))
    raw.write_bytes(data)
    dest = output / (name + '.mp4')
    subprocess.run([
        'ffmpeg', '-loglevel', 'error', '-y', '-i', video, '-f', 's16le', '-ar',
        str(RATE), '-ac', '2', '-i', raw, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k',
        '-af', f'volume={27000/peak},afade=t=out:st={seconds - 1}:d=1',
        '-movflags', '+faststart', dest], check=True)
    print(dest, dest.stat().st_size, 'bytes', flush=True)


def check_pcm(machine, directory, build):
    """Exercise real SB16 DMA with short, distinguishable test recordings."""
    import sys
    from pathlib import Path
    disk = directory / 'music.img'
    wav = directory / 'pcm.wav'
    files = [build / 'voltmega.o88']
    for screen, period in [('title', 64), ('garage', 32)]:
        file = directory / (screen + '.pcm')
        cycle = bytes([80] * (period // 2) + [176] * (period // 2))
        file.write_bytes(cycle * (40960 // period))
        files.append(file)
    subprocess.run([sys.executable, Path(__file__).resolve().parents[1] / 'tools/os88disk.py',
                    '--size', '1440', '-o', disk, *files], check=True)
    m = machine(directory, 0, app='voltmega', filename='VOLTMEGA.O88', disk=str(disk),
                extra=('-audiodev', f'wav,id=pcm,path={wav}',
                       '-device', 'adlib,audiodev=speaker',
                       '-device', 'sb16,audiodev=pcm,iobase=0x220,irq=7,dma=1'))

    def playing(phase):
        return (m.value('phase') == phase and m.value('pcm_ring', 2)
                and not m.value('audio_fm'))

    def stopped():
        return not m.value('pcm_ring', 2)

    def racing():
        return (m.value('phase') == 1 and m.value('pcm_ring', 2)
                and m.value('audio_fm'))

    def engine_rms():
        # The WAV contains only SB16 output. Wait past the queued audio,
        # then measure just the last 1/8 s of this pedal position.
        start = wav.stat().st_size
        assert Q.acted(m, lambda: wav.stat().st_size >= start + 4 * RATE // 3,
                       what='new engine audio')
        with wav.open('rb') as f:
            f.seek(-4 * (RATE // 8), 2)
            data = array('h', f.read())[::2]
        # QEMU's unsigned 8-bit silence can have a small DC offset.
        mean = sum(data) / len(data)
        return round((sum((x-mean)**2 for x in data) / len(data)) ** .5)

    def hear(phase, key, period):
        assert Q.acted(m, lambda: playing(phase), what='start recording')
        handle = m.value('pcm_handle')
        m.press(key)
        # Both test files last 1.84 s. Sample the card after a full loop
        # and a counter wrap, beyond the initial 32 KiB DMA allocation.
        start = wav.stat().st_size
        assert Q.acted(m, lambda: wav.stat().st_size >= start + 4 * RATE * 3,
                       secs=10, what='loop recording')
        assert playing(phase) and m.value('pcm_handle') == handle
        with wav.open('rb') as f:
            f.seek(-4 * (RATE // 2), 2)
            data = array('h', f.read())[::2]
        rises = sum(a < 0 <= b for a, b in zip(data, data[1:]))
        print('screen', phase, 'measured', rises * 2, 'Hz')
        assert abs(2 * rises - 22222 / period) < 6, (phase, rises)

    try:
        assert Q.acted(m, lambda: m.value('window', 2), secs=20, what='launch')
        m.press('ret')
        hear(0, 'tab', 64)
        m.press('ret')
        hear(4, 'right', 32)
        m.press('s')
        assert playing(4) and not m.value('audio_effects')
        m.press('m')
        assert stopped() and not m.value('audio_fm')
        m.press('s')
        m.press('m')
        assert Q.acted(m, lambda: playing(4), what='unmute garage')
        m.press('ret')
        assert Q.acted(m, racing, what='garage to race')
        assert engine_rms() < 60, 'engine at rest'
        m.key_state('up', True)
        assert Q.acted(m, lambda: m.value('vr_speed') >= 36, what='second gear')
        power = engine_rms()
        m.key_state('up', False)
        coast = engine_rms()
        print('SB16 engine RMS under power', power, 'coasting', coast)
        assert power > 2 * coast > 200, 'engine did not unload'
        m.press('s')
        assert stopped() and not m.value('audio_fm')
        m.press('s')
        assert Q.acted(m, racing, what='effects unmute')
        m.press('p')
        assert stopped() and m.value('phase') == 2 and m.value('audio_fm')
        m.press('esc')
        assert Q.acted(m, lambda: playing(0), what='title after pause')
        m.press('d')
        assert Q.acted(m, racing, what='title to demo') and m.value('demo')
        # Exercise a complete 16-bit counter wrap, including the signed boundary.
        assert Q.acted(m, lambda: m.value('steps', 2) >= 125,
                       secs=12, what='DMA counter wrap')
        assert racing() and engine_rms() > 500, 'demo lost the sampled engine'
        m.press('esc')
        assert Q.acted(m, lambda: playing(0), what='title after demo')
        m.press('esc')
        assert Q.acted(m, lambda: stopped() and not m.value('canvas', 2),
                       what='release ring and canvas')
    finally:
        m.cleanup()
