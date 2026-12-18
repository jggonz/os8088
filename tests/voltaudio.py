"""Volt Rally §145.2 on a 4.77 MHz 5150 with Sound Blaster and OPL2."""
import array
import os
from pathlib import Path
import tempfile

from volt import BUILD, ORDER, selected, symbols
import dispapps
import os88drvsym
import os88marty as M
import os88ui


def run(ui, wav, driver):
    m = ui.m
    ui.path('B:/VOLTCGA.O88')
    ui.still()
    seg = dispapps.pkg_seg(m, 0)[1]
    offsets = symbols('voltcga')

    def val(name, size=1):
        return int.from_bytes(m.readseg(seg, offsets[name], size), 'little')

    def chip(name):
        base = int.from_bytes(m.read(m.sym('drv_fseg'), 2), 'little') << 4
        return base + driver[name]

    def owners():
        return m.read(chip('opl_own'), 8)

    def keyed():
        return [bool(b & 32) for b in m.read(chip('opl_b0'), 8)]

    def press(name, condition):
        M.keystroke(m, name)
        M.until(m, lambda _: condition(), name, guest=12)

    def advance(seconds):
        m.advance(cycles=round(seconds * M.GUEST_HZ))

    def capture(seconds):
        m.pause()
        try:
            start = wav.stat().st_size
            advance(seconds)
            with wav.open('rb') as f:
                f.seek(start)
                pcm = array.array('h', f.read())
            assert len(pcm) >= 20000 * seconds, 'short OPL capture'
            return max(map(abs, pcm))
        finally:
            m.go()

    assert m.read(chip('sbl_up'), 1) == b'\x01'
    free = bytes([255]) * 8
    assert owners() == free
    press('Enter', lambda: val('course_data', 2))
    heard = set()
    for level in ORDER:
        if level != ORDER[0]:
            press('Tab', lambda: selected(level, val('course'),
                                          m.readseg(seg, offsets['course_title'], 14)))
        press('KeyD', lambda: val('phase') == 1 and val('audio_fm') and val('steps', 2) >= 3)
        assert val('audio_song') == level, (level, val('audio_song'))
        assert len(set(owners())) == 1 and owners() != free
        m.pause()
        start = m.status()['cycles']
        frames, steps = val('frames', 2), val('steps', 2)
        lead = []
        effects = set()
        for _ in range(54):
            advance(1/18)
            lead.append(m.read(chip('opl_b0'), 1)[0])
            effects.update(i for i, on in enumerate(keyed()) if on)
        elapsed = (m.status()['cycles'] - start) / M.GUEST_HZ
        frames, steps = val('frames', 2) - frames, val('steps', 2) - steps
        print('course', level, 'BPM', val('audio_tempo', 2), 'frames', frames,
              'steps', steps, f'in {elapsed:.3f}s', 'voices', sorted(effects), flush=True)
        assert 17 < steps / elapsed < 19 and frames > 20
        assert set(range(6)) <= effects and 7 in effects, 'missing band, motor or jump'
        heard.add(tuple(lead))
        m.go()
        if level == 4:
            press('Space', lambda: val('ammo') < 5)
            # The launcher takes voice 7. Chords regain it on a new note.
            M.until(m, lambda _: not val('audio_signal', 2) and keyed()[7],
                    'chord after rocket', guest=3)
            press('KeyM', lambda: not val('audio_music'))
            assert not any(keyed()[:5]) and keyed()[5] and not keyed()[7]
            assert capture(.5) > 100, 'effects silent'
            press('KeyS', lambda: not val('audio_effects'))
            assert not any(keyed())
            M.guest_sleep(m, .5)
            assert capture(.4) < 60, 'mute still audible'
            press('KeyM', lambda: val('audio_music') and any(keyed()[:5]))
            M.until(m, lambda _: keyed()[7], 'upper chords without effects', guest=3)
            assert capture(.7) > 500 and not any(keyed()[5:7]), 'music alone'
            press('KeyS', lambda: val('audio_effects') and keyed()[5])
            press('KeyP', lambda: val('phase') == 2 and owners() == free)
            frozen = val('audio_beat', 2), val('audio_bar', 2), val('audio_cell')
            M.guest_sleep(m, .5)
            assert not any(keyed()) and capture(.4) < 60
            assert frozen == (val('audio_beat', 2), val('audio_bar', 2), val('audio_cell'))
            press('KeyP', lambda: val('phase') == 1 and val('audio_fm') and keyed()[5])
        press('Escape', lambda: val('phase') == 0 and owners() == free)
        assert not any(keyed())
    assert len(heard) == 7, 'duplicate melody traces'
    # One busy channel must unwind even a nearly complete claim.
    m.write(chip('opl_own') + 6, b'\xfe')
    press('KeyD', lambda: val('phase') == 1 and val('steps', 2) > 8)
    assert not val('audio_fm') and owners() == free[:6] + b'\xfe\xff'
    assert val('audio_tone'), 'no fallback effect'
    press('Escape', lambda: val('phase') == 0 and not val('audio_tone'))
    assert owners() == free[:6] + b'\xfe\xff'
    m.write(chip('opl_own') + 6, b'\xff')
    press('KeyD', lambda: val('audio_fm'))
    M.until(m, lambda _: val('phase') == 3 and owners() == free, 'finish cue ends', guest=170)
    assert not any(keyed())
    press('KeyR', lambda: val('phase') == 1 and val('audio_fm'))
    assert val('audio_bar', 2) == val('audio_first', 2)
    press('Escape', lambda: val('phase') == 0)
    press('Escape', lambda: m.read(m.sym('fsx_task'), 1) == b'\xff')
    assert owners() == free and not any(keyed()), 'stuck channels'


if __name__ == '__main__':
    driver = os88drvsym.symbols('sound.bin')
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['MARTYPC_WAV'] = str(Path(tmp) / 'volt')
        with os88ui.boot(str(BUILD / 'os8088-360.img'), apps=str(BUILD / 'volt360.img'),
                         machine='os8088_5150_sb_gla', quick=True) as ui:
            run(ui, Path(tmp) / 'volt.adlib_music_synthesizer.wav', driver)
