"""Volt Rally's original 24-bar OPL2 scores. Each character is a sixteenth.

The lead uses scale degrees 0..f, with _ for a tie and . for a rest.
Rhythm parts use chord tones 0..4 (root, third, fifth, octave, ninth).
The intro, verse, chorus, breakdown, solo and last chorus share patterns.
"""
from pathlib import Path
import sys

TOM, RIM = 52, 66
PITCHES = 100
MINOR = (0, 2, 3, 5, 7, 8, 10)
DORIAN = (0, 2, 3, 5, 7, 9, 10)
MIXO = (0, 2, 4, 5, 7, 9, 10)
MAJOR = (0, 2, 4, 5, 7, 9, 11)

# Title, BPM, tonic (MIDI), mode, chord roots, verse/chorus/solo.
SONGS = [
    ('Redline Pier', 150, 40, MINOR, '005605362650', [
        '4___ __.4 6_7_ ____', '___6 4___ 2_1_ 0___',
        '2___ .3__ ___2 1_0_', '1___ ____ ..2_ 3_4_',
        '7___ ____ 9___ 8_7_', '6___ ____ __4_ 2_4_',
        '5___ 4_3_ ____ .2__', '1___ ____ 3_2_ 1___',
        '9_8_ 7_.. 7_9_ b___', '___a 9_7_ 6___ 4_6_',
        '7___ 5_4_ 3___ ..5_', '4___ 3_2_ 1_0_ ____']),
    ('Fault Line', 156, 38, MINOR, '060355460263', [
        '0_.0 4___ .3_2 ___0', '__.. 1_2_ 1___ ____',
        '0_0. 4___ .6_7 ____', '3___ 4_3_ 2___ 3___',
        'a___ ____ .9_7 ____', '___5 7___ 9___ a___',
        'b___ ___a 9_7_ 6___', '____ .4_6 7___ ____',
        '4_7_ 8_7_ 4___ 0_4_', '9___ .8_7 __4_ 7_9_',
        'b___ __9_ 6_4_ 2___', '3_5_ 4_3_ ____ ..1_']),
    ('Over The Pines', 137, 43, MAJOR, '034055340431', [
        '2___ ___1 0___ .4__', '___3 2___ 1___ 0___',
        '1___ ____ 4___ 6___', '7___ ____ ____ .4__',
        '9___ ____ 7_8_ 9___', 'b___ __9_ 7___ ____',
        'a___ ____ 9_7_ 5___', '6___ ____ 4___ .6__',
        '7___ 4_2_ 4___ 7_9_', '8___ ___7 6_4_ 1_4_',
        '5___ ____ .4_3 2___', '3_5_ 8___ ____ 7_6_']),
    ('Night Circuit', 146, 37, DORIAN, '036303266340', [
        '.4__ __6_ 7___ __.4', '__5_ __.3 2___ 3___',
        '.4__ __6_ 8___ __.6', '7___ ____ 5___ 3___',
        '7___ __.9 ____ 8_7_', '5___ __.7 ____ 5_4_',
        '6___ __.8 ____ 7_6_', '4___ __.2 ___1 0___',
        'b___ 8_6_ .8_6 ___4', '5_7_ a___ .9_7 ___5',
        '4___ 7___ .9_8 ___6', '7___ ____ .6_4 2___']),
    ('Slipstream', 148, 42, MINOR, '052605632654', [
        '4___ .4_6 7___ ____', '_5__ 4_3_ 2___ ..3_',
        '4___ .4_7 9___ ____', '_8__ 7_6_ 4___ 6___',
        '9___ ____ 8_7_ 4___', '5___ ____ 7___ .9__',
        '8___ 6___ ____ 4___', '3___ ____ 2___ 3___',
        'b___ ___9 7_9_ b___', 'd___ ___b 8_6_ 4___',
        '5_4_ 3___ 2_3_ 5___', '4___ 2_1_ ____ 1_2_']),
    ('Freight Train', 132, 35, MINOR, '003065036250', [
        '0___ ____ .2_3 4___', '____ ____ .3_2 0___',
        '3___ .3__ 5_4_ 3___', '2___ ____ .1__ 0___',
        '6___ ____ ____ 4_6_', '7___ ____ 5___ 3___',
        '4___ ____ 7___ 9___', 'a___ 9_7_ 5___ ____',
        '8_6_ 4_6_ ____ 4___', '4_7_ 9_7_ ____ 4___',
        '5_7_ a_9_ 7___ 5___', '4___ ____ .3_2 0___']),
    ('Storm Chase', 154, 39, MIXO, '063603460623', [
        '4_.4 __2_ 0___ __.2', '1_.1 __0_ 6___ 4___',
        '5_.5 __3_ 2_0_ 3___', '1___ ____ 4___ 6___',
        '7___ 9___ a___ ____', '___7 5___ 3___ 2___',
        '8___ 9___ b___ ____', '___8 6___ 4___ 6___',
        'b___ .9_7 4___ 7_9_', '8___ .6_4 1___ 4_6_',
        '9___ 7_4_ 2_4_ 7___', '5___ 3_2_ 0___ ____']),
]

# Palm-muted guitar, picked bass, kick and upper chord rhythm.
GROOVES = [
    ('0__0 .02_ 0___ 0.2_', '0.0. 0.3_ 0.0. 0.3_', 'x... ..x. x..x ....', '1_2_ 3_2_ 1_2_ 4_3_'),
    ('0.00 2__0 0.00 2_0.', '0_00 0_2_ 0_00 0_2_', 'x..x ..x. x.x. ..x.', '1___ __2_ 3___ 2_1_'),
    ('0___ __2_ 0___ .2__', '0_0. 2_3. 0_0. 2_3.', 'x... ...x x.x. ....', '1__2 __3_ 1__2 __3_'),
    ('0___ __2_ __0_ 2___', '0.3. 0.3. 0.3. 0.3.', 'x... x... x... x...', '1_32 1_32 1_32 1_32'),
    ('0_0. 2__0 .0_0 2__0', '0.0_ 3.0_ 0.0_ 2.0_', 'x... ..x. x..x ..x.', '1__2 3_2_ 1__2 3_2_'),
    ('0__0 .0__ 0__0 .2__', '0__0 .3_0 0__0 .3_0', 'x..x .... x..x ....', '1___ __2_ 1___ __3_'),
    ('0.0_ 0_2_ 0.0_ 2_0_', '0_0. 0_2. 0_0. 3_2.', 'x.x. ..x. x..x ....', '1_23 __1_ 1_23 __1_'),
]


# The opening synth line holds over the shorter guitar strokes.
RIFFS = [
    '2___ __3_ ____ 2_0_',
    '2_2_ 3___ __2_ 0___',
    '1___ ____ 2___ 3___',
    '2___ 0_2_ 3___ 4_3_',
    '3___ __2_ __0_ 2___',
    '0___ .1__ 2___ .3__',
    '2_3_ __2_ 1___ 2___',
]


def compile_score():
    patterns, songs = {}, []

    def pattern(line, notes):
        cells = [notes[c] if c in notes else {'.': 0, '_': 1}[c]
                 for c in line.replace(' ', '')]
        assert len(cells) == 16 and max(cells) < PITCHES, line
        return patterns.setdefault(tuple(cells), len(patterns))

    for index, (title, bpm, tonic, scale, roots, tune) in enumerate(SONGS):
        def degree(n):
            return scale[n % 7] + 12 * (n // 7)

        melody = {f'{i:x}': tonic + 24 + degree(i) for i in range(16)}
        guitar, bass, kick, keys = GROOVES[index]
        bars = []
        for section, start in enumerate((0, 0, 4, 0, 8, 4)):
            for measure in range(4):
                n = start + measure
                root = int(roots[n])
                base = tonic + degree(root) - (12 if root >= 5 else 0)
                assert 24 <= base and base + 26 < PITCHES
                chord = {str(i): 2 + degree(root + d) - degree(root)
                         for i, d in enumerate((0, 2, 4, 7, 8))}
                rhythm, low, pedal, upper = guitar, bass, kick, keys
                drums = '.... t_r. .... t_r.'
                lead = pattern(tune[n], melody)
                if section == 0:
                    # Chord offsets 2..31 transpose with the bass. Raise
                    # the lead one octave and keep the guitar underneath.
                    lead = pattern(RIFFS[index], {k: v + 12 for k, v in chord.items()})
                    if measure == 0:
                        upper = '1___ ____ 2___ 1___'
                        pedal = 'x... .... x.x. ....'
                        drums = '.... t... ..r. t.rt'
                if section in (2, 5):
                    rhythm = '0___ ____ 0__0 2___'
                    upper = '1___ 3_2_ 1___ 4_3_'
                if section == 3 and measure < 2:
                    lead = pattern('.... .... .... ....', {})
                    rhythm = '0___ ____ ..2_ 0___'
                    upper = '1_23 4_32 1_23 4_32'
                    pedal = 'x... .... ..x. ....'
                if section == 4:
                    upper = '1___ 2___ 3___ 2___'
                if measure == 3:
                    drums = ('..r. t.r. t..r t.rt' if section % 2
                             else '..r. t.r. ..rt t.r.')
                bars.append((base - 2, lead, pattern(rhythm, chord), pattern(low, chord),
                             pattern(pedal, {'x': 37}), pattern(drums, {'t': TOM, 'r': RIM}),
                             pattern(upper, chord)))
        songs.append((title, bpm, bars))
    assert len(patterns) <= 256 and len(songs) == len(GROOVES) == len(RIFFS) == 7
    yield f'SCORE_TOM equ {TOM}'
    yield f'SCORE_RIM equ {RIM}'
    yield 'score_hz dw ' + ','.join(str(round(440 * 2**((n-69)/12))) for n in range(PITCHES))
    yield 'score_songs dw ' + ','.join(f'song{i}' for i in range(7))
    for i, (title, bpm, bars) in enumerate(songs):
        yield f'song{i}: db {bpm} ; {title}'
        for row in bars:
            yield '    db ' + ','.join(map(str, row))
    yield 'score_patterns:'
    for cells in patterns:
        yield '    db ' + ','.join(map(str, cells))


if __name__ == '__main__':
    Path(sys.argv[1]).write_text('\n'.join(compile_score()) + '\n')
