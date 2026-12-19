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

    def capture(seconds, source=wav):
        m.pause()
        try:
            start = source.stat().st_size
            advance(seconds)
            with source.open('rb') as f:
                f.seek(start)
                pcm = array.array('h', f.read())
            assert len(pcm) >= 20000 * seconds, f'short capture from {source}'
            return max(map(abs, pcm))
        finally:
            m.go()

    def cursor():
        return val('audio_bar', 2), val('audio_cell'), val('audio_beat', 2)

    def allocated(start, end):
        ids = owners()
        return (ids[:start] == free[:start] and ids[end:] == free[end:]
                and ids[start] != 255 and len(set(ids[start:end])) == 1)

    def music(phase):
        return val('phase') == phase and allocated(0, 6) and any(keyed()[:5])

    def driving():
        return val('phase') == 1 and allocated(4, 8) and val('steps', 2) >= 3

    def streaming():
        return m.read(chip('sbl_str_act'), 1)[0]

    def engine():
        return val('pcm_ring', 2) and streaming()

    def under():
        return int.from_bytes(m.read(chip('sbl_under'), 2), 'little')

    dsp = wav.with_name('volt.sound_blaster.wav')
    package = (BUILD / 'voltcga.bin').read_bytes()
    assert m.read(chip('sbl_up'), 1) == b'\x01'
    free = bytes([255]) * 8
    assert owners() == free
    press('Enter', lambda: music(0))
    heard = set()
    for level in ORDER:
        if level != ORDER[0]:
            press('Tab', lambda: selected(level, val('course'),
                                          m.readseg(seg, offsets['course_title'], 14))
                  and val('audio_song') == level and music(0))
        assert val('audio_song') == level
        assert val('audio_tempo', 2) == 128, (level, 'screen tempo')
        m.pause()
        lead, voices = [], set()
        for _ in range(54):
            advance(1/18)
            lead.append(m.read(chip('opl_b0'), 1)[0])
            voices.update(i for i, on in enumerate(keyed()) if on)
        assert voices == set(range(6)), (level, 'title instruments', voices)
        heard.add(tuple(lead))
        m.go()
        if level == 4:
            assert capture(.5) > 500, 'silent title'
            before = cursor()
            press('Enter', lambda: music(4))
            press('ArrowRight', lambda: val('model') == 1)
            assert music(4) and cursor() != before, 'garage music'
            press('KeyS', lambda: not val('audio_effects'))
            assert music(4), 'effects toggle silenced the score'
            press('KeyS', lambda: val('audio_effects'))
            press('KeyM', lambda: not val('audio_music') and owners() == free)
            M.guest_sleep(m, .5)
            assert capture(.4) < 60, 'garage mute still audible'
            press('KeyM', lambda: music(4))
            # Force a single-cycle DSP for this drive. A refused DMA open
            # must free the temporary ring and leave both FM voices usable.
            assert m.read(chip('sbl_auto'), 1) == b'\x01'
            m.write(chip('sbl_auto'), b'\x00')
            press('Enter', driving)
            assert not val('pcm_ring', 2)
            # On Ferry Point a rival bumps the stationary car at step 13.
            # Sample the quiet grid once that contact sound has decayed.
            parked = cursor()
            M.until(m, lambda _: val('steps', 2) >= 22, 'rivals past grid', guest=4)
            assert not val('vr_speed') and not any(keyed()[4:6]), 'idling at rest'
            assert capture(.4) < 60 and cursor() == parked, 'music leaked onto the grid'
            # Drive the first straight before the ramp. Lifting removes
            # the exhaust, then braking adds rubber on the road channel.
            m.pause()
            try:
                m.key('ArrowUp', up=False)
                advance(1.75)
                assert val('vr_speed') >= 56 and all(keyed()[4:6]), 'under power'
                m.key('ArrowUp', down=False)
                advance(.2)
                assert keyed()[4:6] == [True, False], 'coasting'
                m.key('ArrowDown', up=False)
                advance(.2)
                assert keyed()[6] and not keyed()[5], 'braking'
                m.key('ArrowDown', down=False)
            finally:
                m.go()
            press('Escape', lambda: music(0))
            m.write(chip('sbl_auto'), b'\x01')

        press('KeyD', driving)
        assert engine(), 'demo did not open DMA'
        # Rendering has already overwritten the original samples on CGA.
        # Check both ends of the load blend against the selected car on disk.
        ring = val('pcm_ring', 2)
        start = offsets['engine_samples'] + val('model') * 512
        for page in ('ENG_COAST', 'ENG_POWER'):
            assert m.readseg(ring, offsets[page]*256, 256) == package[start:start+256], page
            start += 256
        initial_under = under()
        m.pause()
        frozen = cursor()
        start = m.status()['cycles']
        frames, steps = val('frames', 2), val('steps', 2)
        effects = set()
        for _ in range(54):
            advance(1/18)
            effects.update(i for i, on in enumerate(keyed()) if on)
        elapsed = (m.status()['cycles'] - start) / M.GUEST_HZ
        frames, steps = val('frames', 2) - frames, val('steps', 2) - steps
        print('course', level, 'BPM', val('audio_tempo', 2), 'frames', frames,
              'steps', steps, f'in {elapsed:.3f}s', 'race voices', sorted(effects), flush=True)
        assert 17 < steps / elapsed < 19 and frames > 20
        assert effects <= {6, 7} and frozen == cursor(), 'FM doubled the engine'
        assert engine() and val('engine_step', 2) and under() == initial_under, (
            level, 'engine dropout', under() - initial_under)
        m.go()
        if level == 4:
            press('Space', lambda: val('ammo') < 5)
            press('KeyM', lambda: not val('audio_music'))
            assert driving() and engine() and capture(.5, dsp) > 500
            press('KeyS', lambda: not val('audio_effects') and owners() == free)
            assert not val('pcm_ring', 2) and not streaming()
            press('KeyM', lambda: val('audio_music'))
            M.guest_sleep(m, .5)
            assert capture(.4) < 60 and cursor() == frozen, 'race must have no music'
            press('KeyS', lambda: driving() and engine())
            press('KeyP', lambda: music(2))
            assert not val('pcm_ring', 2)
            stopped = val('steps', 2)
            assert capture(.7) > 500 and not any(keyed()[6:])
            assert cursor() != frozen and stopped == val('steps', 2)
            press('KeyP', driving)
            frozen = cursor()
            assert capture(.5, dsp) > 500 and frozen == cursor(), 'resume plays effects only'
        press('Escape', lambda: music(0))
    assert len(heard) == len(ORDER), 'duplicate melody traces'

    # A busy race channel must unwind even a partially loaded engine.
    m.write(chip('opl_own') + 6, b'\xfe')
    press('KeyD', lambda: val('phase') == 1 and val('steps', 2) > 8)
    assert not val('audio_fm') and owners() == free[:6] + b'\xfe\xff'
    assert val('audio_tone'), 'no fallback effect'
    press('Escape', lambda: val('phase') == 0 and val('audio_fm') and not val('audio_tone'))
    assert owners()[6:] == b'\xfe\xff'
    m.write(chip('opl_own') + 6, b'\xff')
    press('KeyD', driving)
    M.until(m, lambda _: music(3), 'results music', guest=170)
    assert not val('pcm_ring', 2)
    assert capture(.7) > 500, 'silent result'
    press('KeyR', driving)
    assert not any(keyed()[:6]), 'retry must start quietly'
    press('Escape', lambda: music(0))
    press('Escape', lambda: m.read(m.sym('fsx_task'), 1) == b'\xff')
    assert owners() == free and not any(keyed()), 'stuck channels'
    assert not val('pcm_ring', 2) and not streaming()


if __name__ == '__main__':
    driver = os88drvsym.symbols('sound.bin')
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['MARTYPC_WAV'] = str(Path(tmp) / 'volt')
        with os88ui.boot(str(BUILD / 'os8088-360.img'), apps=str(BUILD / 'volt360.img'),
                         machine='os8088_5150_sb_gla', quick=True) as ui:
            run(ui, Path(tmp) / 'volt.adlib_music_synthesizer.wav', driver)
