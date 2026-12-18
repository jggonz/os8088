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
            press('Enter', driving)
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

        press('KeyD', driving)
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
        assert {4, 5} <= effects <= {4, 5, 6, 7} and frozen == cursor()
        m.go()
        if level == 4:
            press('Space', lambda: val('ammo') < 5)
            press('KeyM', lambda: not val('audio_music'))
            assert driving() and all(keyed()[4:6]) and capture(.5) > 100
            press('KeyS', lambda: not val('audio_effects') and owners() == free)
            press('KeyM', lambda: val('audio_music'))
            M.guest_sleep(m, .5)
            assert capture(.4) < 60 and cursor() == frozen, 'race must have no music'
            press('KeyS', lambda: driving() and all(keyed()[4:6]))
            press('KeyP', lambda: music(2))
            stopped = val('steps', 2)
            assert capture(.7) > 500 and not any(keyed()[6:])
            assert cursor() != frozen and stopped == val('steps', 2)
            press('KeyP', driving)
            frozen = cursor()
            assert capture(.5) > 100 and frozen == cursor(), 'resume plays effects only'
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
    assert capture(.7) > 500, 'silent result'
    press('KeyR', driving)
    assert not any(keyed()[:6]), 'retry must start quietly'
    press('Escape', lambda: music(0))
    press('Escape', lambda: m.read(m.sym('fsx_task'), 1) == b'\xff')
    assert owners() == free and not any(keyed()), 'stuck channels'


if __name__ == '__main__':
    driver = os88drvsym.symbols('sound.bin')
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['MARTYPC_WAV'] = str(Path(tmp) / 'volt')
        with os88ui.boot(str(BUILD / 'os8088-360.img'), apps=str(BUILD / 'volt360.img'),
                         machine='os8088_5150_sb_gla', quick=True) as ui:
            run(ui, Path(tmp) / 'volt.adlib_music_synthesizer.wav', driver)
