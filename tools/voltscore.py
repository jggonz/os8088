"""Compile Volt Rally's original 24-bar OPL2 arrangements to shared patterns.

Each group of four characters spans a beat. A dot rests, _ ties, and
0..f are scale degrees, starting on the tonic. Bass and keys instead
use chord tones 0, 1, 2, 3, 4 (root, third, fifth, octave, ninth).
The two drum lanes share no voices with the engine or race cues.
"""
from pathlib import Path
import sys

MAJOR = (0, 2, 4, 5, 7, 9, 11)
MINOR = (0, 2, 3, 5, 7, 8, 10)
DORIAN = (0, 2, 3, 5, 7, 9, 10)
MIXO = (0, 2, 4, 5, 7, 9, 10)

# Title, BPM, tonic (MIDI), mode, 12 bass roots, 12 bars of melody.
# The last four bars are the high answer to the opening eight.
SONGS = [
    ('Breakwater', 144, 62, MIXO, '063006346340', [
        '4_67 __.4 2_1_ 0__.', '3__. 1_3_ 6___ .3.1',
        '5_7_ .5.3 2_3_ 5_6_', '7___ __.. 4.2. 1_0_',
        '4_67 __.9 7_6_ 4__.', '6__. 8_6_ 3__1 __..',
        '3_5_ 7_9_ a__9 __7_', '8___ 6___ 4_.4 6_8_',
        'a___ 8_6_ .8__ 6_3_', '5_7_ __a_ c__a __..',
        'b_.8 .6_. 4_6_ 8_b_', '9___ 7___ .4.2 1_0_']),
    ('Switchback', 158, 64, MINOR, '005365405630', [
        '0.04 .0.3 0.02 .1..', '0.04 .0.6 7__6 4_3_',
        '5__2 .5.7 9_7_ 5_2_', '3..0 3..5 7___ 4_3_',
        '6.63 .6.1 6.63 .4..', '5_2_ .0.2 5_7_ 9__7',
        '8__. 4.46 .8.6 4__1', '0___ ..2. 3.4. 6.7.',
        '9___ .7.5 7_9_ c_9_', 'a..8 a..8 6_8_ a_8_',
        '7_53 .5.7 a_7_ 5_3_', '4___ 2_1_ 0_.. 0.01']),
    ('Timberline', 132, 67, MAJOR, '034052340534', [
        '2__4 7__4 5__4 2_1_', '0___ 3__5 7___ __..',
        '1__4 6__8 9__8 6_4_', '7___ ____ 4__2 1__0',
        '2__5 7__9 c___ 9_7_', '6___ 4__2 4___ ..2_',
        '3__5 7__a 9__7 5_3_', '4___ 1___ 6__4 1__6',
        '7___ 9__b 9___ 7_4_', '5__7 9__c e___ c_9_',
        'a___ 7__5 3__5 7__a', 'b___ 8___ 6___ 4___']),
    ('Ultraviolet', 150, 61, DORIAN, '026302463160', [
        '.7.4 .2_4 __.6 .7..', '.9.6 .4_6 __.7 .9..',
        'a_.8 .6.. 8_.6 .3..', '5__7 __.a .7.5 .3..',
        '.7.9 .b_9 __.7 .4..', '.6.9 .b_d __.b .9..',
        '8_.6 .4.. 6_.4 .2..', '3__6 __.8 .6.3 .1..',
        'a_7_ __.c a_7_ __.5', '8_5_ __.b 8_5_ __.3',
        '6_8_ .a.8 6_.3 1_3_', '4___ __.2 .4.6 .7..']),
    ('Wake Rider', 140, 65, MAJOR, '045334105340', [
        '7_.4 2__1 2_.4 7__9', '8___ 6_4_ .1_4 __..',
        '5_.7 9__c 9_.7 5__2', '3__5 __7_ a___ .7.5',
        'a_.7 5__3 5_.7 a__c', 'b___ 8_6_ .4_6 __..',
        '8__5 3_1_ .3_5 __8_', '7___ ..4. 2_1_ 0___',
        'c__9 7_5_ .7_9 __c_', 'a__7 5_3_ .5_7 __a_',
        'b_8_ .6.4 6_8_ b_d_', 'e___ 9___ 7_.. .4.6']),
    ('Last Freight', 126, 60, MINOR, '005330465640', [
        '0___ .2.4 __.. 3__2', '.... .1.2 4__6 __4_',
        '5___ .2.0 __.. 2__5', '3___ ____ ..0. 2.3.',
        '7___ .5.3 __.. 5__3', '.... .2.4 6__7 __4_',
        '1___ 4_6_ 8___ 4__1', '3___ ____ .6.8 .6.3',
        '9___ __.7 5___ 2_5_', '8___ __.6 3___ 6_8_',
        'b___ 8___ 6_4_ 3_1_', '2___ ____ 0___ ....']),
    ('Flash Flood', 154, 62, DORIAN, '030630460360', [
        '0.2. 3__0 .4.3 2__0', '3.5. 7__5 .3.0 3_5_',
        '4.2. 0__2 .4.6 7__4', '3___ 1_3_ 6_8_ 6_3_',
        '5.7. a__7 .5.3 0__3', '4.6. 7__6 .4.2 0_2_',
        '1.4. 6__8 .6.4 1__4', '6___ .3.1 3.6. 8.6.',
        '7__9 .b.9 7__4 .2.4', 'a__c .e.c a__7 .5.7',
        '8__a .d.a 8__6 .3.1', '2_4_ 7_4_ 0___ ..0.']),
]

# Keys, bass, kick, and a metallic snare with shorter high ticks.
GROOVES = [
    ('..1. ..2. .3.. 2.1.', '0_.. 0.3. 0_.2 .3.2', 'x... ..x. x... .x..', '..h. s.h. ..h. s.hh'),
    ('0.2. 3.2. 1.2. 3.2.', '0.00 .0.2 0.00 .3.2', 'x..x ..x. x.x. ..x.', '..h. s.h. h.h. s.h.'),
    ('1__2 3__2 4__3 2__1', '0__. .2.. 3__. .2..', 'x... ...x x... ..x.', '...h s..h ..h. s..h'),
    ('..30 .2.1 ..30 .4.2', '..0_ ..3_ ..0_ ..2_', 'x... x... x... x...', '..h. s.h. ..hh s.h.'),
    ('.1.2 .3.. .4.3 .2..', '0_.2 ..3_ .0.2 3_..', 'x... ..x. .x.. ..x.', '..h. s..h ..h. s.h.'),
    ('0__2 __1_ .3__ 2_..', '0___ ..0. .2_0 __3.', 'x... ...x ..x. .x..', '.h.h s... .h.h s.hh'),
    ('2.13 .2.1 3.12 .3.2', '0..3 .0.2 0..3 .2.0', 'x..x ..x. x..x .x..', '..h. s.h. .h.h s..h'),
]


def compile_score():
    patterns, songs = {}, []

    def pattern(line, notes):
        cells = [notes[c] if c in notes else {'.': 0, '_': 1}[c]
                 for c in line.replace(' ', '')]
        assert len(cells) == 16, line
        return patterns.setdefault(tuple(cells), len(patterns))

    for index, (title, bpm, tonic, scale, roots, tune) in enumerate(SONGS):
        def degree(n):
            return scale[n % 7] + 12 * (n // 7)

        melody = {f'{i:x}': tonic + degree(i) for i in range(16)}
        keys, bass, kick, snare = GROOVES[index]
        bars = []
        # Verse, answer, instrumental break, chorus, reprise, closing fill.
        for section, start in enumerate((0, 4, 0, 8, 4, 8)):
            for beat in range(4):
                n = start + beat
                root = int(roots[n])
                chord = {str(i): 2 + degree(root + d) - degree(root)
                         for i, d in enumerate((0, 2, 4, 7, 8))}
                lead = tune[n]
                arp = keys
                drums = snare
                if section == 2:
                    lead = '.... .... .... ....' if beat < 2 else tune[n]
                    arp = '0.12 3.42 1.23 4.32'
                if section in (3, 5):
                    arp = '1.23 2.13 4.32 1.23'
                if beat == 3:
                    drums = '..h. s.h. s..s shss' if section % 2 else '..h. s.h. ..hs s.h.'
                bars.append((tonic - 24 + degree(root) - 2,
                             pattern(lead, melody), pattern(arp, chord), pattern(bass, chord),
                             pattern(kick, {'x': 35}), pattern(drums, {'s': 49, 'h': 88})))
        songs.append((title, bpm, bars))
    assert len(patterns) <= 256 and len(songs) == len(GROOVES) == 7
    yield 'score_hz dw ' + ','.join(str(round(440 * 2**((n-69)/12))) for n in range(100))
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
