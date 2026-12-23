# ESCAPEMENT: the music and the sounds

Three songs in two dresses each, midnight, ten stings, an attract piece and 80
effects, for the AdLib and the PC speaker. **12,392 bytes unpacked** (640K: 13,081).

**Nobody has heard any of it and nothing here has run on a guest.** It was written on
paper, played by `tools/ffmusic.py`'s model of the game's sequencer, and measured from
its renders (the AdLib is `pyopl`, DOSBox's core; the speaker is the exact square wave).

**To hear it: `listen.html`** (4.0 MB, one file, no network). Every piece and effect on
either device. A song's other dress comes in at the next bar, a sting interrupts the
song and gives it back at its next bar, and effects play on top, as in the game.

## The songs

All three share one scale, G major and E minor, so one set of stings and effects fits
them all. The box plays the tune in every one; what changes is what stands round it.

| song | key, pace | `play` (its 30 seconds) | `under` (afterwards) | a pass |
|---|---|---|---|---|
| `clock` Grandfather's Clock | G, 126 | the open box, a plucked bass on every beat, chords off it, tick and tock, a bell | the lid down: the tune, one soft bass note a bar, the tick | 30.5 s, after a bar of ticks |
| `king` In the Hall of the Mountain King | E minor, 131 to 246 | tune, bass and tick on tiptoe; louder, higher and faster bar by bar; chords, then a drum | 109 and steady: the theme, the theme higher, the dominant, two bars standing still | 30.8 s |
| `green` Greensleeves | E, the old mode, 6/8 at 64 | the box over a bowed bass, broken chords in six | the tune, a low note a bar, tick on one and tock on four | 29.9 s, after a bar |

- **In `clock`, at "it stopped, short", everything stops**, the tick too, in both dresses.
- **`king` really does speed up**, though the sequencer has one tempo a song: a row there
  is one sub-tick, a pattern always 240 of them, and it holds 4, 5, 6, 7, 8, 9 and then 9
  bars. `emusic.py king` works out the lengths and writes the file.
- **The dresses share every bar line** and `clock` and `green` are at the same place in the
  tune in both, so the band drops out and the box goes on. `king`'s do not: `under` starts
  a phrase of its own at the bar.
- **On the speaker** a tooth of the comb is one frame of the octave above and then the
  note; `play`'s long notes become their chord a tooth at a time, not a buzz; the bass
  and the clock are heard in the rests. `under` is an octave lower, detached, 3 to 5
  tones a second against 7 to 11.

### The melodies, against the played page

Checked from memory: no score could be reached from here.

- **Grandfather's Clock was wrong.** The page has the first four bars twice and then an
  invented chime. The song now has its first strain, its second ("It was bought on the
  morn") and its whole refrain, the tick-tocks in it and "it stopped".
  Least sure: the refrain's words between "Ninety years" and "slumbering", and the
  sixth bar of the refrain ("never to go again").
- **The Mountain King was right**; the page's form (A A B) is now Grieg's A A B B A A.
- **Greensleeves was right**, raised sixth and all.

## Midnight

`midnight`, E minor, 164: two bars under the 3.0 s clip (three low strokes, a drum coming
nearer), then 16 bars round and round, cut at any one. One bass, one drum, one set of
chords, and **three order tables: the tune of the song last chosen**, in the minor and at
that pace. Greensleeves' six is beaten out as eight, 3 + 3 + 2.

**The twelve strokes** are bells from E up to G: E G A B D E G A B D E G. Midnight is in E minor
and the tower runs in G, so the last bell is the one that arrives. They hold only
those five notes, which no chord of the song quarrels with.

## The stings

| song | s | what |
|---|---|---|
| `sjob` | 2.9 | the hour's bell; half a bar left for the cuckoo; the end of the Westminster quarters (1793), and the hour |
| `sruns` | 3.5 | a wheel starts the next, the comb from bottom to top; then G major, every bell |
| `smissed` | 1.8 | from twelve down to seven, and the bottom bell |
| `slost` | 1.8 | the box runs down, the notes further and further apart |
| `sover` | 5.9 | "But it stopped. Short. Never to go again, when the old man died" |
| `sbest` | 2.9 | eight bells in rounds, a change, and home |
| `stilt` | 1.8 | what hangs on the mainspring coming down; the spring is the effect `tilt` |
| `sback0` `sback1` `sback2` | 4.6, 4.6, 4.7 | the last song's tune **backwards**: on the AdLib each note swells and stops dead, on the speaker its octave comes last; tock before tick |

`eattract`, 16.4 s: the Clock at half its pace, the lid down, a bell far away.

Every sting's notes are in the songs' scales but these: `stilt`'s B flat (meant), the
King's own chromatic notes in `sback1`, and a C natural where Greensleeves has C sharp.

## The effects

`sfx.map` lists every event of DESIGN's section 5 with its effect and what the music does;
`bank.bmb` has each effect's priority, 1 (flippers) to 7 (tilt), and what it is meant to
be. Every held pitch is one of G A B D E. Six families (`cup0+`, `stroke1+` ...) take the
event's argument. Three rules of note:

- **The box says its songs' beginnings** as each is picked.
- **The cuckoo falls a minor third**, G to E: the page's fell a major one, F sharp to D, and F
  sharp is not one of the five.
- **Seven sounds have no event** and are the engine's to call: the four flippers and the
  key let go, `wind` (every 4th frame while the shaft winds, strength 0 to 112 lifts it
  seven semitones), `railjoint` (a joint every 24 units of the ride), `stopped` (a game's
  first launch).

## What the engine does

Nothing in `ffsnd.inc` changes: fittings are already its own (FLIPPER-SPEC 88.1). This
bank is version 2 (no table of fittings), so a phrase plays on the instrument it names.

| when | calls |
|---|---|
| a new game | `clock`, `[fs_fit]` = 0; last chosen = 0 |
| GRAB | `fs_stop`: the box is silent while it is asked. JOB's sting, if it comes, after |
| SONG(i) | last chosen = i; `[fs_fit]` = 1 and `fs_cut` to song i, at once, or `FSC_BAR` if a sting is playing |
| SONGEND | `[fs_fit]` = 0. No call: it is heard at the next bar |
| MIDNIGHT | `[fs_fit]` = last chosen, `fs_cut` to `midnight` AT ONCE, over `sjob` |
| SONG, SONGEND, GRAB while midnight runs | nothing, but for the effect |
| RUNS, MISSED | the sting, then `[fs_fit]` = 0 and `fs_cut` `FSC_BAR` to the song last chosen |
| TURNBACK | `fs_sting` `sback0` + last chosen; `[fs_fit]` untouched |
| GAMEOVER | `sover` (or `sbest`), then `eattract` |

**`[fs_fit]` must be right in the frame of the cut**: `midnight` has three order tables and
the songs two, and the guest does not check. A song with a 2 there would play garbage.

## Sizes

| | bytes |
|---|---|
| bank: 19 instruments, 80 effects | 4,304 |
| `clock` 1,336, `king` 2,142, `green` 825 | 4,303 |
| `midnight` | 1,403 |
| `eattract` | 249 |
| ten stings | 1,975 |
| the event map | 158 |
| **total** | **12,392** |

With each part on a paragraph, 12,336 of the 13,440 behind the first collision map (the
map of events is not there). If more is wanted: `sback0` to `sback2` as one, 470; the twelve
strokes as one record and a scale, about 500, with a small change to `fs_sfx`.

## Measured

- Loudness on the AdLib: `under` -29 to -30 LUFS, `play` -19 to -22, midnight -19, stings
  -16 to -24. 640K's full band is -18. Effects peak 3 to 5 dB over `under`'s tune.
- Every sounded note of every tune is on pitch (under 5 cents). The plucked bass was 28
  cents flat after its key went up: its modulator was let go too. It is mended here, and
  a bass with a short gate in the other two tables' banks may have it.
- The tune is never struck more than a frame late. A sting's chords come up to 8 frames
  late as they are cut in (eight registers a frame), a rolled chord.
- Estimated cost, by 640K's line: 2,600 to 4,500 clocks a frame on the speaker, 3,800 to
  7,100 on the AdLib. Gravity Well measured 4,577 and 7,953.

## What is weak

- **No ears.** Whether the box sounds like a box, and whether `under` is pleasant for ten
  minutes, are the first two things to judge.
- **`king` under** is the poorest of the six: steady, the piece loses its point.
- **`stilt`** on the speaker is mostly the effect: 80% of the sting is silence.
- **`green` play on the speaker** is close to the bare tune, held, with a ping on each note.
- `midnight` in the Clock's dress: the tune is less itself in the minor than the other two.
- `king`'s patterns are 4.4 s, so its other dress, or the song after a sting, can take
  that long to come. The others' bars are 1.9 s.
- The first bar after a cut loads instruments: 1 to 3 chord notes come late there.

**What the sequencer cannot do, and was wanted:** a tempo that moves (a groove an order
row would halve `king`); a song that keeps ringing under a sting; a volume swell on one
voice; and an effect with two notes at once, for the bells.

## Running it

    python3 emusic.py all            # king.bmu, the checks, the measurements, listen.html
    python3 emusic.py --selfcheck    # packed == source; sfx.map against ../esim.py; every effect heard
    python3 emusic.py check -v       # ffmusic's analysis, and how late the AdLib strikes
    python3 emusic.py wav -o DIR     # every piece and effect, both devices
    python3 emusic.py emit -o DIR    # the parts

Needs `numpy`, `pyopl` and `ffmpeg` for anything but the selfcheck, `sizes` and `emit`.
`listen.src.html` is the page without its sound. `king.bmu` is written by the script: change
it there.
