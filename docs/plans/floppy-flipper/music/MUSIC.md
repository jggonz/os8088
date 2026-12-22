# Event Horizon: four candidates for the table's music

The owner asked for four options for the table's music, on the AdLib and on
the PC speaker, upbeat and energetic, built on Bounce Bonanza's music system.
These are the four, with a listening sample of each on both devices and what
was measured about them.

**Nobody has heard them.** They were written on paper, checked against a
model of the sequencer, played by the real sequencer on an emulated 5150, and
measured from the audio that came out. Whether any of them is a good tune is
the one thing here only ears can tell, and it is the thing that matters.

## Listen

Each sample is the emulator's own output: MartyPC's AdLib and its PC speaker,
recorded while the game's sound module played the song at the VGA game's
frame rate (35 a second). One full pass (the intro and the loop), then five
seconds of the repeat, fading out.

| | song | AdLib | PC speaker |
|---|---|---|---|
| 1 | **Event Horizon** | [eh1-adlib.mp3](eh1-adlib.mp3) | [eh1-speaker.mp3](eh1-speaker.mp3) |
| 2 | **Slingshot** | [eh2-adlib.mp3](eh2-adlib.mp3) | [eh2-speaker.mp3](eh2-speaker.mp3) |
| 3 | **Gravity Well** | [eh3-adlib.mp3](eh3-adlib.mp3) | [eh3-speaker.mp3](eh3-speaker.mp3) |
| 4 | **Survey Station** | [eh4-adlib.mp3](eh4-adlib.mp3) | [eh4-speaker.mp3](eh4-speaker.mp3) |

Two more, for one decision (see *Timing*): Gravity Well with the sound module
called at every refresh instead of once a frame:
[eh3-adlib-70hz.mp3](eh3-adlib-70hz.mp3),
[eh3-speaker-70hz.mp3](eh3-speaker-70hz.mp3).

The speaker samples are the emulator's raw square wave, centred and halved in
level, with nothing standing in for a cone: a real 5150's speaker is duller
and quieter. The AdLib samples are scaled to one peak level and have DC
removed. All are MP3, mono, 80 kbit/s, 550 to 667 KB.

## The four

| | title | key | tempo | loop | one pass | song data |
|---|---|---|---|---|---|---|
| 1 | **Event Horizon** | D minor | 137 BPM | 32 bars, 56.2 s | 59.8 s | 1,389 bytes |
| 2 | **Slingshot** | E dorian | 117 BPM, swung 16ths | 28 bars, 57.4 s | 61.5 s | 1,045 bytes |
| 3 | **Gravity Well** | A minor | 164 BPM | 32 bars, 46.9 s | 49.8 s | 1,567 bytes |
| 4 | **Survey Station** | C major | 149 BPM, a light lilt | 32 bars, 51.6 s | 54.8 s | 1,286 bytes |

The instrument bank they share is 559 bytes (24 instruments), so all four
songs and the bank are 5,846 bytes before any compression; the game would
carry the bank and the one song chosen, about 2 KB.

1. **Event Horizon** - driving synth-pop. A syncopated hook on a saw lead (up
   a triad, a step back down: D F A, G F D) over pumping octave bass and a
   four-on-the-floor. Then a lift to F major with long soaring notes over
   half-time drums, the hook again with the chords pushing 3 + 3 + 2, and a
   breakdown: two-note pings over a bass riff, four bars of climbing 16ths
   and a snare roll back into the hook. Form: A B A' C.
2. **Slingshot** - funk. A swung slap-bass riff with popped octaves, a
   clavinet chank on the off-beats, and a hollow square lead that plays a
   ten-note lick and leaves the rest of the bar to the bass. The middle moves
   up to A with a tune that runs the whole bar; a four-bar break leaves the
   bass and drums alone. Form: A B A C.
3. **Gravity Well** - a fast minor-key chase. A galloping bass (an 8th and
   two 16ths), an organ that runs up each chord and turns, twice a bar; broad
   dotted notes for the lift to C; then broken chords in 16ths and a scale
   tearing up the harmonic minor. Form: A B A C.
4. **Survey Station** - bright and heroic. A brass fanfare in leaps (C up to
   G, up to the high C, held) over a marching bass and a harp struck twice a
   bar; a flowing middle with one borrowed note (F sharp, under a D major
   chord: the "wonder" colour); a drummed lap of honour and a fanfare back to
   the theme. Form: A A' B C.

They differ in key, tempo, lead instrument (saw, hollow square, organ, brass),
bass (synth, slap), accompaniment (poly-synth, clavinet, damped harp, harp)
and rhythm (straight, swung, galloped, marched). Each keeps one instrument on
each channel from start to finish, so the chip is never re-patched after the
first bar.

## How the music system is really used

The owner remembered Bonanza's system as three channels for music and a
fourth mostly for effects. It is close, but not that:

- **A song has four channels**: lead (one note), bass (one note), chord (up
  to three notes) and drums (one hit at a time). All four are music.
- **On the AdLib** those take seven of the chip's nine channels: lead on 0,
  bass on 1, the chord's notes on 2, 3 and 4, and the drums on 5 (kick, toms)
  or 6 (snare, hat) depending on the drum, so a hit never has to reload a
  patch. **Effects have one channel of their own, 7**, and one effect plays
  at a time, the higher priority winning. Channel 8 belongs to the OS.
- **On the PC speaker there is one voice.** The sequencer picks what it plays
  by a fixed rule: an effect if one is running; otherwise a drum's short
  blip; otherwise the lead; otherwise, where the song allows it, the bass in
  the lead's rests. The chord channel is never played there. So on the
  speaker an effect interrupts the music and the music resumes after it.

## What the speaker does to each song

The songs were written for the one-voice fold from the start: a lead line
that carries the tune alone, rests the bass can answer in, and drum blips
placed where a note begins so that no note is cut in half. Shares are of the
time, at 35 frames a second; every lead note is sounded on all four.

| | lead | bass | drum blips | silent | what you hear |
|---|---|---|---|---|---|
| 1 Event Horizon | 71% | 16% | 5% | 9% | The hook, whole. The last 8th of each bar is a rest the bass answers in. The lift's long notes become falling arpeggios of the chord under them (A, F, C for an A over F) and the drums stay off those. The breakdown is pings answered by the bass riff. |
| 2 Slingshot | 50% | 24% | 5% | 20% | A duet for one voice: the lick, then the bass's walk-up in the lick's silence, every bar. The break is the bass alone. The clavinet is the chip's only. The silence is the riff's own rests. |
| 3 Gravity Well | 76% | 5% | 7% | 12% | The organ's line is unbroken, so the speaker is the tune and the beat's blips; in the lift the gallop answers at the end of each bar. Nothing is arpeggiated: at this speed the tune is the arpeggio. |
| 4 Survey Station | 74% | 13% | 5% | 8% | The fanfare's leaps are written short, so the bass answers between them: fanfare and march in one voice. Its long notes arpeggiate the chord under them. |

Three things in the bank exist for the speaker (all are in
`apps/flipper/music/bank.bmb`):

- **Long notes arpeggiate on the speaker only.** A lead instrument can carry
  a pitch pattern marked `spkonly`: the speaker plays the chord under the
  note as a fast arpeggio falling from it, and the AdLib, which has chord
  voices, holds the plain note. This is an addition to Bonanza's format.
- **The bass sounds an octave higher on the speaker**, by the same mechanism.
  A speaker tone is a whole number of hertz, up to 11 cents out in the bottom
  octave and under 4 from C3 up.
- **Each drum comes in a speaking and a silent form.** A song gives the
  speaker's blips to the beats that carry the bar (kick on 1, snare on 2 and
  4) and keeps the rest of the pattern off the melody.

## Timing: the one thing to decide by ear

The sequencer's clock is Bonanza's (54.6 steps a second), but the module's
output goes out **once a call**, and the game calls it once a displayed
frame: 35, 30 or 25 times a second. So a note can only start on a frame.
A 16th note of Event Horizon is 110 ms and comes out as 86 or 114 ms at 35
frames a second (67, 100 or 133 at the CGA's 30; 79 or 118 at the
Hercules' 25). Gravity Well's 16ths are 92 ms and come out as 86 or 114.
That unevenness is in every sample above, because the samples are made at
the game's pacing. Bonanza ran its sound once a refresh (60 a second), so its
grain was half this.

The two extra samples are Gravity Well with the module called at every
refresh of the VGA (70 a second): its 16ths come out as 86 or 100 ms. If the
difference is audible and matters, the engine can call `fs_frame` at each
retrace it waits on instead of once a frame; the module takes any period.
It costs more machine time a second: about a quarter more on the speaker, an
eighth more on the AdLib (table below). This was not decided here.

On the AdLib one more thing rides on the frame: at most 8 registers are
written a frame, so on a busy downbeat the chord's notes can sound a frame
or two after the lead. Measured on the model at 35 frames a second, in the
loops: 75 to 82% of notes are struck in the frame they are due, 17 to 22% one
frame late, up to 2.6% (chord notes) two frames late, none later, none
dropped (at the Hercules' 25, up to 4.1% are two frames late). Only the first
bar of a song is slower, while the patches are written (up to 11 frames for
the first chord, once).

## What was measured

**The guest plays what the model says.** `tests/ffprobe/ffp4.py` stops the
emulated machine inside chosen frames of each song and compares the
sequencer's state with the Python model's at that frame: the song's clock,
the order row, every voice's note, pitch, volume and instrument, the
speaker's tone, and on the AdLib the chip-side record of all eight channels
(pitch, level, both frequency registers, patch). 65 frames a device,
0 differences, at 35 and at 70 calls a second; the comparison does fail when
it should (it reported 10 differences when the test started a song on a
chip that was not fresh). An effect, a second effect refused by priority,
and four volume steps are among the frames compared.

**The captured audio has the right notes.** From the emulator's recordings,
every speaker tone and every AdLib lead note of at least 85 ms was located
and its frequency measured:

| | speaker tones measured | within 5 cents of the model | against equal temperament: median, worst | AdLib lead notes measured | within 5 cents | against equal temperament: median, worst |
|---|---|---|---|---|---|---|
| 1 Event Horizon | 285 | 285 | 1.1, 6.8 cents | 230 | 229 | 1.2, 13.5 cents |
| 2 Slingshot | 340 | 340 | 1.1, 2.3 | 192 | 192 | 0.8, 4.1 |
| 3 Gravity Well | 268 | 268 | 1.1, 3.8 | 253 | 243 | 1.0, 19.6 |
| 4 Survey Station | 203 | 203 | 1.3, 3.9 | 156 | 156 | 0.9, 4.1 |

The speaker's figures are exact (one square wave). The AdLib's are a lead
note measured inside a full mix, so its misses and worst cases are notes
where another voice's harmonic sat beside the lead's; with the cleaner
timing of the 70-a-second capture Gravity Well measures 174 of 175. Past the
loop point, every measured note of the repeat is on pitch (13 to 28 a song).
No sample clips; nothing sounds a second after a song is stopped.

**The instruments are in tune by construction.** Bonanza's second Clockwork
song was written because the owner heard the first as "almost out of tune",
and its notes traced that to patches whose brightness decays under feedback
(34 cents flat at the bottom). Every pitched patch here holds its modulator
at one level, and each measured within 1 cent from D2 to A5 on the host's
OPL2. No patch uses the chip's vibrato.

**Two OPL2 emulations agree.** The emulator's card (the Nuked core) and the
host preview's (DOSBox's core) give the same balance for each song, octave
band by octave band, within 1 dB (2 dB in the top octave, above 6.4 kHz). In the
captures the snares are noise bursts as designed and the kicks are there.

**Scores.** Every note of every part is in its song's scale; the lead never
meets or crosses the bass; no two voices hold a minor ninth; each loop is a
whole number of bars.

### What was not verified, and cannot be without ears or hardware

- Whether the tunes are good, whether the mix balance is pleasant (it was set
  by measured levels: the bass 3 to 4.5 dB under the lead, the kick about 9
  under, the snare and hats 9 to 11 under, the chords 5 to 16 under - the
  short stabs measure lowest), whether the drums sit right, whether a loop
  wears thin in ten minutes.
- Whether the speaker's arpeggios read as chords or as a warble.
- A real YM3812 and a real 5150 speaker. Everything here is two emulations.
- The game's own frames. The probe paces itself off the timer at the game's
  nominal frame period; a game that misses frames will hand the module longer
  periods, which it takes (it steps the sub-ticks owed, up to 8, then drops
  the rest).

## What it costs

Measured on MartyPC's 4.77 MHz 5150s, the whole of one call to the module
(`fs_frame`), one full pass of each song. A call a frame at the VGA's 35:

| | speaker: mean, 95%, worst | of the machine | AdLib: mean, 95%, worst | of the machine |
|---|---|---|---|---|
| 1 Event Horizon | 3,958 / 10,904 / 14,989 clk | 2.9% | 6,224 / 20,951 / 32,037 clk | 4.6% |
| 2 Slingshot | 3,798 / 10,843 / 17,235 | 2.8% | 6,401 / 20,914 / 27,669 | 4.7% |
| 3 Gravity Well | 4,577 / 12,968 / 17,648 | 3.4% | 7,953 / 23,109 / 27,701 | 5.8% |
| 4 Survey Station | 3,965 / 11,101 / 17,552 | 2.9% | 6,189 / 19,746 / 32,141 | 4.6% |

Beside Bonanza's figures, which are for a call every refresh (its frame was
one refresh; Flipper's is two):

| a call every... | sequencer steps a call | speaker: mean, worst | of the machine | AdLib: mean, worst | of the machine |
|---|---|---|---|---|---|
| Flipper frame, VGA (35 a second) | 1.56 | 3.8-4.6k, 17.6k | 2.8-3.4% | 6.2-8.0k, 32.1k | 4.6-5.8% |
| Flipper frame, CGA (30) | 1.82 | 4.3-5.1k, 17.7k | 2.7-3.2% | 7.1-9.2k, 32.2k | 4.5-5.8% |
| Flipper frame, Hercules (25) | 2.15 | 4.8-5.8k, 17.7k | 2.6-3.1% | 8.1-10.6k, 32.8k | 4.3-5.7% |
| refresh, VGA (70) | 0.78 | 2.4-2.8k, 15.8k | 3.5-4.1% | 3.5-4.4k, 29.2k | 5.1-6.5% |
| **Bonanza**, refresh (60) | 0.91 | 3.3k, 13.4k | 4.2% | 6.4k, 29.9k | 8.1% |

Read against the plan's rule that a ported routine is held to its ancestor's
figure:

- Like for like (a call a refresh), the port's mean is under Bonanza's on
  both devices and the AdLib's worst call is at Bonanza's.
- **The speaker's worst call is over: 15.8k against 13.4k.** These songs key
  more on a downbeat than the Bonanza song that was measured.
- A call a frame costs more a call than Bonanza's, by 15 to 75% on the
  speaker, because a Flipper frame holds two refreshes' worth of sequencing.
  By the second it costs less.
- The AdLib's worst call is mostly the sound driver: a full batch of 8
  registers is 12.7 to 14.6k of it. The cap of 8 is the lever, as in Bonanza.
- A worst call includes the 18.2 Hz timer tick when it lands inside; the
  figure moves by a thousand clocks or so between two runs of one song.

The module is 2,736 bytes of code and 338 bytes of working memory.

## What was built

| file | what it is |
|---|---|
| `apps/flipper/music/eh1.bmu` .. `eh4.bmu` | the four songs, in Bonanza's text format, each with its own notes at the top |
| `apps/flipper/music/bank.bmb` | the instruments, and two of Bonanza's effects as placeholders for testing the effect channel |
| `tools/ffmusic.py` | the song compiler (a port of Bonanza's `bbmusic.py`), a Python model of the sequencer, the host preview, and `check` |
| `apps/flipper/ffsnd.inc` | the sound module: Bonanza's sequencer ported, as an include for the game's spine |
| `tests/ffprobe/ffp4.asm`, `ffp4.py` | a standalone player and the driver that produced everything on this page |

The compiler packs Bonanza's own bank and all thirty of its songs to the same
bytes as Bonanza's tool, and its model gives the same speaker tones and
register writes, so nothing was lost in the port. What was added: `spkonly`,
a `scale` line for the checker, effects triggered by number with a priority,
and a model of the AdLib arm exact enough to predict a late or dropped note
under the 8-register cap (Bonanza's model had no cap).

To make everything again (it needs the MartyPC build and `ffmpeg`):

    python3 tests/ffprobe/ffp4.py                    # model, cost, captures, samples: 5 minutes
    python3 tests/ffprobe/ffp4.py --do cost --fps 30 # ...and --fps 25, --fps 70: the cost table's other rows
    python3 tests/ffprobe/ffp4.py --fps 70 --songs 3 --do capture,report --tag=-70hz

To hear a song on the host without an emulator:
`python3 tools/ffmusic.py wav --fps 35 -o DIR` (the AdLib render wants
`pip install pyopl`; without it a rougher approximation is used).
`python3 tools/ffmusic.py check` prints the analysis a song is held to.

### What the engine has to do

The module goes in the spine (it calls the OS; the engine part may not).

1. Include `drivers/sound/sndpkg.inc` and `ffsnd.inc`; define `FSVAR` as the
   spine's `FFVAR` and place `FS_VARS` in the bss.
2. Have the bank (`EHSND.BIN`) and a song (`EHM<n>.BIN`) each at offset 0 of
   a segment (the table file's reserved music chunk is the place).
3. Inside the bracket: `fs_open` with the bank's segment, then `fs_song` with
   the song's. The player's choice goes in `[fs_mode]` first (AdLib if there
   is one, speaker, effects only, off).
4. Once a displayed frame: `fs_frame` with the frame's period in timer counts
   (the engine already computes it as `ffe_per`; it has to be handed to the
   spine).
5. For an effect: `fs_sfx` with its number and, if wanted, a priority.
6. `fs_vol` for the music's volume; `fs_close` on every way out.

## Not done

- **Sound effects.** That is the next request. The effect channel is built
  and tested with two borrowed effects; the table's own are not designed.
- **The game does not play music yet.** Nothing outside the files above was
  changed: the module is not in the build, the songs are not in the table
  file, and no SPEC section was written.
- **Pause, and a fade.** `fs_stop` and `fs_vol` exist; a pause that resumes
  where it stopped does not.
- **No capture at the CGA's or the Hercules' frame rate.** Their timing was
  modelled and their cost measured; the samples are the VGA's.
