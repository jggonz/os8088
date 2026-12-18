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
    wav = directory / 'opl.wav'
    m = machine(directory, 0, app='voltmega', filename='VOLTMEGA.O88',
                disk=str(build / 'volt.img'),
                extra=('-audiodev', f'wav,id=fm,path={wav}',
                       '-device', 'adlib,audiodev=fm',
                       '-device', 'sb16,audiodev=speaker,iobase=0x220,irq=7,dma=1'))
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
                assert Q.acted(m, lambda: not m.value('phase') and not m.value('audio_fm'),
                               what='release voices')
            if level != order[-1]:
                m.press('tab')
        m.press('esc')
        assert Q.acted(m, lambda: not m.value('canvas', 2), what='desktop')
    finally:
        m.cleanup()


def movie(m, wav, output, level):
    # Timestamp the scanout against the same 44.1 kHz stereo stream it
    # accompanies. The header isn't final until QEMU exits, so use raw PCM.
    name = NAMES[level]
    title = m.capture()
    assert title.size == (640, 400), title.size
    m.key_state('d', True)
    assert Q.acted(m, lambda: m.value('audio_fm'), what='FM patch load', poll=.002)
    m.key_state('d', False)
    assert m.value('audio_song') == level
    base = max(0, wav.stat().st_size - 44) // 4
    bpm = m.value('audio_tempo', 2)
    seconds = round(24 * 4 * 60 / bpm) + 2
    raw = wav.with_name(name + '.s16')
    video = wav.with_name(name + '.mp4')
    print(name, bpm, 'BPM,', seconds, 'seconds', flush=True)
    enc = subprocess.Popen([
        'ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
        '-s', '640x400', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-pix_fmt',
        'yuv420p', '-crf', '18', '-preset', 'veryfast', '-threads', '2', video],
        stdin=subprocess.PIPE)
    written = shots = 0
    fire = False
    previous = m.value('quarters', 2)
    try:
        for _ in range(FPS):
            enc.stdin.write(title.tobytes())
        while written < seconds * FPS:
            assert Q.acted(m, lambda: (m.value('quarters', 2) - previous) % 65536 >= 2,
                           what='new frame', poll=.002)
            previous = m.value('quarters', 2)
            frame = m.capture()
            samples = (wav.stat().st_size - 44) // 4 - base
            # Count complete frames only. Rounding up could finish the
            # video before the last samples reached the WAV file.
            target = min(seconds * FPS, samples * FPS // RATE)
            assert m.value('steps', 2) < (seconds + 3) * 19, 'stalled audio'
            if shots == 0:
                frame.save(output / (name + '.png'))
            shots += 1
            if target > written:
                pixels = frame.tobytes()
                for _ in range(target - written):
                    enc.stdin.write(pixels)
                written = target
            # Fire short bursts without taking over the demonstration driver.
            down = written % (6 * FPS) in range(FPS, FPS + 7)
            if down != fire:
                m.key_state('spc', down)
                fire = down
    finally:
        if fire:
            m.key_state('spc', False)
        enc.stdin.close()
        assert enc.wait() == 0
    with wav.open('rb') as f:
        f.seek(44 + 4 * base)
        data = f.read(seconds * RATE * 4)
    peak = max(map(abs, array('h', data)))
    print(name, shots, 'frames captured, peak', peak, 'steps', m.value('steps', 2),
          'ammo', m.value('ammo'), flush=True)
    assert 500 < peak < 32767, (name, peak)
    assert len(data) == seconds * RATE * 4, (name, 'short WAV', len(data))
    raw.write_bytes(data)
    dest = output / (name + '.mp4')
    subprocess.run([
        'ffmpeg', '-loglevel', 'error', '-y', '-i', video, '-f', 's16le', '-ar',
        str(RATE), '-ac', '2', '-i', raw, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k',
        '-af', f'volume={27000/peak},afade=t=out:st={seconds - 1}:d=1,adelay=1000:all=1',
        '-movflags', '+faststart', dest], check=True)
    print(dest, dest.stat().st_size, 'bytes', flush=True)
