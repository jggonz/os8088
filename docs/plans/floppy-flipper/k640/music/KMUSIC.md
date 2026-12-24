# 640K: the music and the sounds

"Turnkey", one tune in four fittings, five program tunes, a boot theme, an
attract loop, nine stings and 83 effects, for the AdLib and the PC speaker.

It plays in the game (FLIPPER-SPEC 88), where the guest's sequencer is held to this model
voice for voice. **A real AdLib and a real PC speaker have not played it.** It was
written on paper, played by `tools/ffmusic.py`'s model of the game's sequencer
and measured from host renders (the AdLib is DOSBox's OPL2 core, `pyopl`; the
speaker is the PIT's square wave).

## Listen

`preview/`, mono MP3, 1.4 MB in all, rendered at the VGA game's 35 frames a
second. Each file has one gain, so what gets louder inside it really does.

| file (`-adlib`, `-speaker`) | what |
|---|---|
| `turnkey-build` | **the idea of the table**, 64 s: fitting 0 from the start, 1 at 0:17.6, 2 at 0:31.6, 3 at 0:45.7, the tune never stopping |
| `programs` | the start of each, in fitting 3: DEBUG 0:00, MEMTEST 0:08, BENCHMARK 0:16, RECALC 0:28, SCREEN SAVER 0:36, BOOT 0:45, attract 0:57 |
| `stings` | card 0:00, card full 0:02, 640K OK 0:05, halt 0:09, disk 0:11, extra ball 0:12, parity check 0:16, drain 0:18, game over 0:21 |
| `halt` | HLT inside the tune: it hangs at 0:03 on a C, and goes on 1.6 s later |
| `effects` | every effect in the bank's order (launch 0:05.6, slots 0:08.8, card 0:11.8, capacitors 0:13, processor 0:22-0:25.8, disk 0:27, bug 0:30.7, turbo 0:31.3, tilt 0:35.8), then all 24 chips from 0:37.7 |

`python3 kmusic.py wav -o DIR` writes every song whole.

## The tune

C major, 137 BPM. **98.4 s before it repeats**, after a two-bar intro.

**The hook is a key turned**: up a sixth, and three steps back down.

    C    G4 E5.   D5 C5  E5 G5 E5  -
    Am   A5.  G5  E5     -
    F    A4 F5.   E5 D5  C5 D5 F5  -        the hook a step higher
    G    G5.  F5  D5     -                  its answer a step lower

| | bars | what | chords |
|---|---|---|---|
| A | 8 | the hook, and home to C5 | C Am F G, C Am F-G C |
| A' | 8 | its second half turns the key again higher: E5 C6. B5 G5 | C Am F G, C F Dm-G C |
| B | 8 | **the lift**: two steps up and a long note, rising bar by bar - A4 C5 F5. / B4 D5 G5. / E5 G5 B5. / C6. - to E6, the tune's highest note | F G Em Am F G C C7 |
| B' | 8 | the same, but home through A flat and B flat: C6. Bb5 Ab5 Eb5 / D6. C6 Bb5 F5 / E6 | F G Em Am Ab Bb C G |
| A | 8 | | |
| C | 8 | the works: broken chords in threes across the bar | Am F C G Am F Dm G |
| A' | 8 | and round | |

## The four fittings

The lead's phrases are written once; a fitting changes what plays them and
what is round them.

| | AdLib | PC speaker |
|---|---|---|
| 0 | one hollow square, no envelope, no accompaniment. C in 8ths, not 16ths | the same notes, plain. 3 tones a second, a fifth of the time silent |
| 1 | a clean saw lead, a bass on root and octave, chords as 8th-note harp arpeggios | every long note becomes its chord, falling in three; the bass answers in the rests |
| 2 | kick, snare, hats, a fill every eighth bar | kick and snare blips, only where a note begins, so no note is cut |
| 3 | a brighter, struck lead with runs in its rests, slapped bass, whole chords (off the beat in A and C, held in B), 16th hats and toms | every note struck from the octave above, long notes as chords over two octaves, the rests run in 16ths |

Measured over A A' B B':

| fitting | AdLib loudness | under the lead: bass / chords / drums | speaker: tones a second |
|---|---|---|---|
| 0 | -21.9 LUFS | | 2.9 |
| 1 | -19.0 | -4.8 / -7.2 dB | 9.8 |
| 2 | -18.1 | -4.8 / -7.2 / -5.6 | 10.8 |
| 3 | -17.8 | -1.3 / -4.7 / -3.9 | 13.9 |

Each step is louder and wider in spectrum. The last step is a small one in
level (0.3 dB): the reward is in the arrangement, not the volume. The speaker
has one level always. Event Horizon's song measures bass -4.2, chords -15.8,
drums -6.5 on the same scale.

## The switch: what the engine needs

Three small additions to `ffsnd.inc`, all modelled in `kmusic.py`. A bank and a
song without them behave as now, so Event Horizon does not change.

**1. `[fs_fit]`, a byte 0 to 3: the SOUND card's level. The engine writes it;
nothing else is called.** It is read in one place, where a pattern's phrases
are loaded (`fs_pattern`), so the change falls on the next bar line - at most
1.76 s away - and the tune's bar, tempo and clock are untouched. Because it is
not a cut, it is right in every state: set during a program's tune or a sting,
it is what the held tune comes back in. A new game sets it to 0.

- *A fitted song* (header flag bit 2, value 4) has four order tables one after
  the other, each `olen` rows: `fs_pattern` adds `fit * olen * 4` to the
  order's offset.
- *Any other song* keeps the channels the fitting allows (lead only at 0, no
  drums at 1): the rest are pointed at nothing.
- *The instrument* of a key is the fitting's: lead `+0`, `+8` or always the
  beep; bass and chords one named instrument each. So the programs, the
  stings and BOOT also grow with the SOUND card, and no cut or sting ever
  loads a patch on the AdLib.

The table is 16 bytes in the bank part after its header (version byte 3), four
a fitting: lead, bass, chord, channel mask (bits 0-3 = lead, bass, chord,
drums). Lead byte: bit 7 set, that instrument; else added to instruments 0-8.
A sketch of the three pieces assembled to **about 100 bytes**, once a bar and
once a key; it has not been fitted into the module.

**2. `fs_hang`, for HLT**: DX = sub-ticks (54.6 a second: 91 for the 1.67 s
clip). The song's clock stops, the lead is held at the pitch it has (struck
again if it was between notes), the bass holds if it was down, drums ring out,
effects still play. On the speaker it is one tone of that length. Then the
song goes on from the same sub-tick. A few dozen bytes, not written. **Until
it exists, use the sting `shalt`**: the hook's second note stutters and sticks,
and the tune resumes at its next bar.

**3. A family of effects** in `sfx.map`: `chip0+` is `chip0`'s number plus the
event's argument, `slot0+7` its low three bits only. Bits 7 and 6 of the packed
priority. Without it the engine can add the argument itself.

**How the songs are asked for** (`sfx.map`'s last column, over FLIPPER-SPEC 28's
song by state):

- `CARD(SOUND)`: effect `card`, `[fs_fit]` up, **no sting** - the tune changing
  is the answer. Other cards: `scard`, or `sfull` for CARDFULL.
- `DISK`: sting `sdisk`; then a cut to `kdebug` + n - 1 at the bar, held;
  `fs_back` at PROGEND. `BOOT`: `kboot`.
- The head steps and the disk's spin are the clip's to call (`headstep`,
  `diskspin`), as `busstep` and `bugstep` are the engine's.

### Checked

384 switches: all 12 ordered pairs, asked for in 8 different bars (the loop's
wrap among them), at 35 and 25 frames a second, on both devices.

- Every note before the bar is the old fitting's and every note from the bar
  on is the new one's, to the sub-tick: **0 wrong**.
- **Speaker: exact from the first frame of the bar.**
- **AdLib: the new patches go out at the module's 8 registers a frame.** The
  lead's first note is up to 92 ms after the bar at 25 frames a second; the
  worst full change (to fitting 3) takes 1.3 s until all voices match, and
  loses at most 7 notes on the way (chords, drums, a bass note) - never one of
  the lead's. Any other change settles within 0.6 s. 1 to 2 keeps its patches.
  It happens three times a game.

## The other songs

| song | bytes | loop | what it is |
|---|---|---|---|
| `kdebug` | 527 | 14.1 s | A minor on tiptoe: the lead creeps down by semitones and stops, the bass steps where it stops |
| `kmemtest` | 630 | 14.1 s | one little bar said on C, D, E, F, G, A, B flat: the count going up; two beeps for OK |
| `kbench` | 745 | 11.7 s | 164 BPM, and the notes double every bar: quarters, 8ths, 16ths, a run |
| `krecalc` | 532 | 14.1 s | three numbers and the answer, 3 + 3 + 2 across the beat, over C A7 Dm G |
| `ksaver` | 469 | 28.1 s | half time: high notes drifting down through long plucked chords, one bright F sharp |
| `kboot` | 778 | 23.4 s | the hook in triumph, 164 BPM; Ab and Bb home to a high E and G |
| `kattract` | 441 | 16.4 s | the hook without the hurry, harp and half-note bass |
| stings | 1,474 | 1.5-6.2 s | `scard` 1.5, `sfull` 2.9, `s640` 2.9 (two octaves counted up, OK OK), `shalt` 1.8, `sdisk` 1.5 (the hook upside down), `sextra` 2.9, `sparity` 1.8 (B against F), `sdrain` 2.3, `sover` 6.2 |

## The effects

Built by Event Horizon's rules (`../../music/MUSIC.md`), in C. Priorities:
1 keys, bus steps, the bug's feet; 2 nudge, fan, drive head; 3 capacitors,
slings, chips, lanes; 4 a journey's start; 5 a shot made; 6 cards, 640K, bug,
switch, extra ball, overheat; 7 drain, tilt, HLT, boot.

- **A part earned** is two quick notes up, **a slot short of parts** two low ones down
  (added 2026-12-23, after `preview/` was rendered). A part comes on the step of what
  earned it, so the engine must keep its effect until the effect slot is idle.
- **The flippers are keys**: a clack down, a lighter one up.
- **Each row of chips is an octave of C major, do to do.** The bottom row is the
  low one, so a wall knocked down from below climbs three octaves.
- **The processor's steps are C5 E5 G5 C6 and a trill on G6** for NOP ADD MUL
  JMP HLT; the five slots are C D E G A, each with its octave.
- The capacitors are C, E and G jumping a fifth; the outlane and the tilt are
  the tritone B-F. BOOT is a PC's one short beep.
- `launch` is 1.3 s, the length of the ride: on the AdLib a chord climbing
  faster and faster, on the speaker a rising warble, the bits themselves.

## Sizes

| | bytes |
|---|---|
| the bank (30 instruments, 83 effects) | 3,414 |
| Turnkey, four fittings (928 of it the order tables) | 3,973 |
| six program and boot tunes, attract | 4,122 |
| nine stings | 1,474 |
| the event map | 138 |
| **total, before compression** | **13,121** |

Event Horizon carries 8,114. Its room is 13,440, so this fits with 319 to
spare, less up to 15 bytes of rounding a song. If more is wanted: the chips' 24
records are 336 bytes and would be one record and a scale with a small change
to `fs_sfx`; without `fs_hang`'s stand-in, 111 more.

## Cost (an estimate)

Event Horizon's four songs were measured on the emulated 5150
(`../../music/MUSIC.md`). A line through those four - a fixed part, plus so
much for each thing sent and each note keyed - gives them back within 3%, and
reads for this table, at 35 calls a second:

| | speaker: clocks a frame | AdLib: clocks a frame |
|---|---|---|
| Turnkey 0 | 2,850, 2.1% of the machine | 3,180, 2.3% |
| Turnkey 1 | 3,610, 2.6% | 5,240, 3.8% |
| Turnkey 2 | 4,030, 3.0% | 6,340, 4.7% |
| Turnkey 3 | 4,670, 3.4% | 7,610, 5.6% |
| the dearest cut-in, `kbench` | 4,870, 3.6% | 7,980, 5.9% |
| *Gravity Well, measured* | *4,577, 3.4%* | *7,953, 5.8%* |

The worst frame should be Gravity Well's too (about 17,600 and 28,000 to
30,000 clocks): counted on the model, both songs key at most 6 notes in a frame
on the AdLib and 3 on the speaker, and send at most 8 registers. The switch's
own instructions are not in the estimate.

## What is weak

- **No ears.** Whether the hook is hummable, whether fitting 0 charms or grates
  after three minutes, whether fitting 3 feels like a prize: listening
  questions. Fitting 0 is the one to judge first, because every game starts in
  it and a player who never fits SOUND hears nothing else.
- **Fitting 3 on the speaker is busy** (14 tones a second). If the struck octave
  tires, take `12 12` out of the `x` macros in `bank.bmb`.
- **Fitting 2 is the smallest step on the speaker**: the drums are 5% of the time.
- **Section C is close to an exercise**: broken chords, no melody.
- **A, A' and A again**: the hook's bar comes round six times a loop.
- `check` still lists: at 25 frames a second one chord note in some bars of
  Turnkey, `kbench` and `s640` sounds 3 frames late (`s640` at 35 as well).
  No note is lost in any loop.
- At 25 frames a second a one-frame speaker blip is missed at one phase in
  twelve, as Event Horizon's are.
- Loudness of the effects against fitting 0 was not balanced: they are set for
  a full band, and fitting 0 is 4 dB under it.
- A sting restarts the bar: the tune resumes at its NEXT bar, so a run of cards
  walks it forward. As in Event Horizon.

## The files, and running it

`turnkey.bmu` and the other `.bmu` (a song each), `bank.bmb`, `sfx.map`, all in
`ffmusic.py`'s formats with three marked additions: `fitting` lines in the
bank; `fittings 4` and four-part `order` lines in `turnkey.bmu`; `NAME+` in the
map. `kmusic.py` imports `ffmusic.py`, unedited, and adds those; `kmlab.py` is
its measurements. Nothing in `tools/` or `apps/` was changed.

    python3 kmusic.py --selfcheck    # packed == source at every fitting; the map against ../ksim.py
    python3 kmusic.py check -v       # ffmusic's analysis, every song at every fitting
    python3 kmusic.py switch         # the 384 switches
    python3 kmusic.py measure        # pitch, loudness, balance (pyopl, numpy, ffmpeg)
    python3 kmusic.py cost           # the estimate above
    python3 kmusic.py emit -o DIR    # the parts, for an engine with the three additions

To move it into `ffmusic.py`: `load_bank`, `load_song`, `build_snd`,
`build_song` and `KSeq` are the whole difference.
