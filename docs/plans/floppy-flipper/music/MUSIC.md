# Event Horizon: the music and the sounds

The table's music is **Gravity Well**: the owner heard the four candidates and
chose it ("Eh3 can be our music; the pc speaker of it is also very good"), and
asked for cut-in music for the modes. This page is that soundtrack - the six
cut-ins, the stings, the attract loop and the 41 sound effects - and under it
the first round, the four candidates, as it was delivered.

It plays in the game (FLIPPER-SPEC 14, 28). **When this page was written nobody had heard any of
the new material**, and no real AdLib or PC speaker has played it since. It was written on paper, held
to a model of the sequencer, played by the real sequencer on an emulated
5150, and measured from the audio that came out. What the engine calls is in
[INTERFACE.md](INTERFACE.md).

## Listen

Emulator captures (MartyPC's AdLib and its PC speaker) at the VGA game's 35
frames a second, as before. MP3, mono, 245 to 530 KB. (They were sent and are not in the tree:
`tests/ffprobe/ffp4.py` makes them again.)

| | what | AdLib | PC speaker |
|---|---|---|---|
| **all of it together** | 45 s of Gravity Well under a recorded stretch of play: 48 effects, a mode starting at 0:11 (the sting, then Time Dilation's music from 0:14), the mode ending at 0:31 (the sting, then Gravity Well again at 0:34 from where it left off) | [demo-adlib.mp3](demo-adlib.mp3) | [demo-speaker.mp3](demo-speaker.mp3) |
| mode 1 | **Time Dilation**, its loop twice | [mdilate-adlib.mp3](mdilate-adlib.mp3) | [mdilate-speaker.mp3](mdilate-speaker.mp3) |
| mode 2 | **Gravity Shift**, twice | [mgravity-adlib.mp3](mgravity-adlib.mp3) | [mgravity-speaker.mp3](mgravity-speaker.mp3) |
| mode 3 | **Lights Out**, twice | [mlights-adlib.mp3](mlights-adlib.mp3) | [mlights-speaker.mp3](mlights-speaker.mp3) |
| mode 4 | **Hawking Radiation**, twice | [mhawking-adlib.mp3](mhawking-adlib.mp3) | [mhawking-speaker.mp3](mhawking-speaker.mp3) |
| mode 5 | **Spaghettification**, twice | [mspag-adlib.mp3](mspag-adlib.mp3) | [mspag-speaker.mp3](mspag-speaker.mp3) |
| the finish | **Singularity**, once and 5 s of the repeat | [msingul-adlib.mp3](msingul-adlib.mp3) | [msingul-speaker.mp3](msingul-speaker.mp3) |
| the stings | six, 4.0 s apart: mode start 0:00, mode end 0:04, jackpot 0:08, lock 0:12, ball lost 0:16, game over 0:20 | [stings-adlib.mp3](stings-adlib.mp3) | [stings-speaker.mp3](stings-speaker.mp3) |
| the title | the **attract** loop, twice | [attract-adlib.mp3](attract-adlib.mp3) | [attract-speaker.mp3](attract-speaker.mp3) |
| the effects | the **sound check**: every effect twice, in the order of the table below | [soundcheck-adlib.mp3](soundcheck-adlib.mp3) | [soundcheck-speaker.mp3](soundcheck-speaker.mp3) |

The demo is the one that shows whether it works together. Its events are a
recording of the physics model being played by its autoplayer, which makes
about one sound a second; a person flips more.

## The cut-ins

All six are in A minor (the Singularity ends in A major and falls back), on
Gravity Well's instruments and its drum kit, at its tempo or half of it - so
a cut reloads no patch on the AdLib and lands on a downbeat.

| mode | song | loop | bytes | what it is | on the speaker (lead / bass / drums / silent) |
|---|---|---|---|---|---|
| Time Dilation | `mdilate` | 4 bars at 82 BPM, 11.7 s | 271 | **Gravity Well's own figure at half speed**, note for note; the gallop gone, the bass walking in quarters, half-time drums | 91 / 0 / 3 / 6% |
| Gravity Shift | `mgravity` | 8 bars at 164, 11.7 s | 359 | **heavy and falling**: every bar walks down the scale over a bass that drops an octave, down the chords Am G F E; kick doubled, snare on 3 | 76 / 10 / 5 / 9% |
| Lights Out | `mlights` | 8 bars, 11.7 s | 257 | **sparse and tense**: a kick-kick heartbeat, a bass that taps E and will not settle on A, one or two high notes a bar (an F against that E), one tritone chord | 19 / 16 / 3 / 62% |
| Hawking Radiation | `mhawking` | 8 bars, 11.7 s | 653 | **fast and percussive**: one note hammered in 16ths with its fourth popping out, a kick on every beat, 16th hats | 65 / 4 / 10 / 20% |
| Spaghettification | `mspag` | 8 bars, 11.7 s | 588 | **frantic**: harmonic-minor scales in 16ths that never rest, over Gravity Well's gallop; it ends on that song's own tearing scale | 75 / 0 / 5 / 20% |
| the Singularity | `msingul` | 16 bars, 23.4 s | 774 | **triumphant, and not safe**: a fanfare climbing each chord over the gallop, and four last bars that reach A MAJOR - the only C sharp in the soundtrack - before the loop drops back to A minor | 75 / 10 / 8 / 7% |
| (the title) | `attract` | 8 bars, 11.7 s | 434 | Gravity Well's lift without the chase: its broad tune, the bass in quarters, kick and hats, no snare | 80 / 10 / 3 / 8% |

Lights Out is 62% silence on the speaker and that is the design. Its
dissonances (F over E, the tritone chord) are deliberate and are the only
ones in the soundtrack.

## The stings

A sting is a short song played ONCE over whatever is playing; the music
resumes on a bar line when it ends. Each is two bars (2.9 s) but the last.

| sting | song | bytes | what it is |
|---|---|---|---|
| a mode starts | `sstart` | 222 | the scale run up two octaves over a drummed E, and three notes landing on A minor |
| a mode ends | `send` | 167 | the scale falling from a high E, and a held E over E major: the way back to A minor |
| jackpot | `sjackpot` | 199 | C major: the chord thrown up three octaves in 16ths, two held Cs |
| a probe locked | `slock` | 156 | two low knocks and a third that holds, then the answer above |
| ball lost | `sdrain` | 139 | an octave down the scale, and a fall through G sharp to a low A |
| game over | `sover` | 141 | three bars, 4.4 s: a slow falling line, a bar on E, A minor held |

## How a song changes

Three calls were added to the module (INTERFACE.md has the registers):

- **cut** to a song, at once or **at the next bar line**, optionally
  remembering the song being left;
- **back** to the remembered song, **where it left off** (the start of the
  bar after the one it was left in) or from its top - both were built;
- **sting**: a song once, then whatever it interrupted, on a bar line.

A mode start is "sting, then cut to the mode's music holding the main song";
its end is "sting, then back". In the demo the mode starts at 0:11.2, Time
Dilation begins at 0:14.1 when the sting's two bars are over, the mode ends
at 0:31.1 and Gravity Well comes back at 0:34.1 at its bar 9 - the bar after
the one it was playing when the mode began.

## The effects

41 effects, each with a priority and - for all but four - a second version
written for the speaker. `apps/flipper/music/sfx.map` says which of the
physics model's events plays which; INTERFACE.md has the full table.

How they are built:

- **On the AdLib the effects have one channel, and a change of instrument on
  it costs eleven register writes** (two frames late, about 14,000 clocks -
  the mistake Bonanza first made with its drums). So everything that fires
  often - flippers, bumpers, slings, targets, lanes, the spinner - is ONE
  instrument, a glockenspiel that is a thock low down and a ting high up,
  and differs by pitch and length. Two more instruments serve the rare
  sounds: a sine for sweeps (ramp, hole, wormholes, drain) and a buzz for
  the two alarms. An AdLib effect is one to three notes; a slide is used
  only where the slide is the sound.
- **On the speaker an effect takes the one voice**, so the tune stops while
  it lasts. The speaker versions are their own designs, made of what a
  square wave does well - arpeggiated blips, sweeps, jittered pitch for a
  growl - and are short: the constant ones are a single frame.
- **The pitches are A minor's**, so a hit is never a wrong note over the
  music. The two alarms (outlane, tilt) are a tritone on purpose.
- **Priorities** run from 1 (flippers, which can never cut anything) to 7
  (drain, tilt, the Singularity). A bumper (3) cannot cut a jackpot (6).
- **Nothing is shorter than two sequencer steps.** The first build had
  one-step blips; at one output a frame, half of them fell between two
  frames and were never heard (measured: 4 triggers of 10). The model now tries every
  effect at twelve phases of the frame clock, on both devices, at 35, 30 and
  25 frames a second, on the AdLib straight after a change of instrument:
  all sound, except that at 25 a second the six one-frame speaker blips are
  missed at one phase in twelve.

### The sound check, in order

`soundcheck-adlib.mp3` and `soundcheck-speaker.mp3`: every effect, twice, 0.7 s apart, a new effect every 1.6 s, no music. The time is where the effect's first hit is in the file (within a frame).

| at | effect | what it is for | AdLib | speaker |
|---|---|---|---|---|
| 0:00.1 | `flipl` | left flipper up | a soft low thock (A2) | one frame's blip |
| 0:01.7 | `flipr` | right flippers up | the same a tone lower (G2) | one frame's blip |
| 0:03.3 | `flipdn` | a flipper let go | a quieter, lower thock | nothing |
| 0:04.9 | `spin` | one spin of a spinner | a high tick (C6); the rate is the speed | a high blip |
| 0:06.5 | `lanechg` | lane change | a higher, softer tick | a blip |
| 0:08.1 | `nudge` | nudge | a low thump | a short falling blip |
| 0:09.7 | `bonus` | one count of the bonus | a tick on A5 | a blip |
| 0:11.3 | `bump` | bumper | two notes, E5 slurred up to A5: ba-DING | three blips up an octave and a half |
| 0:12.9 | `sling` | slingshot | A4 slurred down to D4: a thwack | a fast sweep down two octaves |
| 0:14.5 | `moon` | the moon | one ringing high C | three blips climbing an octave |
| 0:16.1 | `standup` | stand-up target | E5 then B5: di-ding | two blips |
| 0:17.7 | `drop` | drop target down | G5 slurred down to C5 | three falling blips |
| 0:19.3 | `toplane` | top lane | a ringing A5 | two blips, a fifth up |
| 0:20.9 | `inlane` | inlane | a soft D5 | two blips |
| 0:22.5 | `rampin` | ramp entered | a rising sweep, 180 ms | a faster rising sweep |
| 0:24.1 | `rampback` | rolled back off the ramp | a soft falling sweep | a falling sweep |
| 0:25.7 | `orbit` | orbit lane entered | a short rising sweep | a short rising sweep |
| 0:27.3 | `hole` | hole capture | a falling sweep, 220 ms | a falling warble |
| 0:28.9 | `eject` | the hole's eject | a low pop and its octave | a fast rising sweep |
| 0:30.5 | `wormin` | wormhole in | a long fall from a high E | a falling, jittering warble |
| 0:32.1 | `wormout` | wormhole out | the same, rising | a rising warble |
| 0:33.7 | `kickback` | kickback fired | a low thud and a note two octaves up | a rising sweep |
| 0:35.3 | `plunge` | plunger released (twice: soft, then full strength) | a thock and a higher one; stronger is higher | a rising sweep; stronger is higher |
| 0:36.9 | `launch` | ball leaves the plunger lane | a soft rising whoosh | nothing |
| 0:38.5 | `serve` | ball served | two soft notes, a fourth up | two blips |
| 0:40.1 | `rampmade` | ramp made | three notes up: E A E' | four blips up |
| 0:41.7 | `orbmade` | orbit made | three notes up the C chord | four blips up |
| 0:43.3 | `lanes` | all top lanes | three notes up: A C E | five blips, a turn at the top |
| 0:44.9 | `horizon` | HORIZON bank complete | five notes up two octaves, the last held | eight blips up and a turn |
| 0:46.5 | `skill` | skill shot | four quick notes to a high A | a five-blip sparkle |
| 0:48.1 | `saved` | ball saved | four notes up the C chord | four blips up |
| 0:49.7 | `mode` | a mode starts | a rising sweep | a faster rising sweep |
| 0:51.3 | `modeend` | a mode ends | a falling sweep | a falling sweep |
| 0:52.9 | `outlane` | outlane: the warning | a buzzing two-note alarm, a tritone | the same alarm in blips |
| 0:54.5 | `lock` | probe locked | two low knocks and a ding | two low blips, a gap each, two high |
| 0:56.1 | `jackpot` | jackpot | a fast high trill to a top E | a high trill |
| 0:57.7 | `extra` | extra ball | six notes, a call and its answer higher | eight blips |
| 0:59.3 | `tiltwarn` | tilt warning | two low buzzes | two low growls (jitter) |
| 1:00.9 | `tilt` | tilt | a long buzz that drops and sags | a long growl, falling |
| 1:02.5 | `drain` | drain | a half-second fall | a half-second fall with a shake |
| 1:04.1 | `singul` | the Singularity begins | a long rising siren, 0.7 s | a rising siren |

## What was measured this round

- **The guest plays what the model says, switches included.** A script of
  every kind of switch (a cut at the bar with a hold, a sting over it, a
  back at the bar, a cut at once, a sting with a cut named after it, a back
  from the top, a sting over a sting, a stop) and the demo's recorded play
  were run on the emulated machine and stopped inside 63 frames; the
  sequencer's whole state matched the model's on both devices, 0 differences.
  The comparison found two real things on the way: a volume left turned down
  by the previous script, and that the model forgot which drum channel a
  silenced drum voice had been on (the guest remembers; the model now does).
- **The cut-ins' notes.** Speaker: every tone of at least 85 ms in every
  capture is on the model's pitch (56 to 127 a song, 678 in all). AdLib:
  the lead's notes, in the mix: 75/75, 83/84, 29/29, 142/142, 148/148,
  96/96, attract 67/67, the stings 60/61, the demo 154/155.
- **The effects.** In the sound check's capture every trigger makes sound
  within 120 ms of where the model puts it: 82 of 82 on the AdLib, 78 of 82
  on the speaker (the other four are the two effects the speaker is meant
  not to play). Every effect note or tone long enough to measure is on
  pitch (109 on the AdLib, 60 on the speaker).
- **Scores.** Every note of every cut-in and sting is in its declared scale;
  the lead never crosses the bass; apart from Lights Out no two voices hold a
  minor ninth. Checked as they are played - cut in from Gravity Well - no
  note in any of them is dropped or more than two frames late on the AdLib
  (one chord note of the jackpot sting is three frames late at the
  Hercules' 25 a second).

## What it costs with effects

One call to the module a frame, 35 a second, 45 s (1,576 frames) each, on
MartyPC's 4.77 MHz 5150s. "Play" is the demo: Gravity Well, the recorded
events, the mode's stings and cut-in. "Two streams" overlays a second
recorded stretch, twice the autoplayer's rate of events.

| | AdLib: mean / 95% / 99% / worst | of the machine | speaker: mean / 95% / 99% / worst | of the machine |
|---|---|---|---|---|
| Gravity Well alone | 7,959 / 22,570 / 28,011 / 30,125 clk | 5.9% | 4,494 / 12,013 / 14,348 / 15,740 clk | 3.3% |
| play | 6,658 / 21,690 / 24,843 / 28,650 | 4.9% | 3,894 / 11,579 / 14,315 / 17,310 | 2.9% |
| play, two streams of events | 7,250 / 22,002 / 25,444 / 32,226 | 5.3% | 4,060 / 11,560 / 14,417 / 17,310 | 3.0% |
| the effects alone, two streams | 2,558 / 10,373 / 15,612 / 17,706 | 1.9% | 1,582 / 5,369 / 5,945 / 7,629 | 1.2% |

- **Effects add little.** Their own cost is 1.2 to 1.9% of the machine at
  twice the recorded rate, and the mean with them is LOWER than Gravity Well
  alone only because twenty of the demo's seconds are the slow Time
  Dilation.
- **The worst call is about 32,000 clocks on the AdLib and 17,000 on the
  speaker, with or without effects.** On the AdLib 14 to 33 frames in 1,576
  pass 25,000. What bounds it: a call steps at most two sequencer steps at
  this frame rate (three on the Hercules), each at most one row's reads and
  key-ons on four channels; then ONE batch of at most 8 registers. In the
  worst frames measured the batch was 8,800 to 12,700 of the total (the
  sound driver's write delays; a full batch has measured up to 14,600) and
  the rest, about 20,000, was the two steps: a bar's first row loading four
  phrases and keying six voices, and working out their frequencies. An
  effect cannot raise that ceiling: its registers go into the same capped
  batch, first, and what does not fit waits a frame. On the speaker the
  bound is the two steps and one tone.
- The cap of 8 is the lever if the worst AdLib frame has to come down: each
  register less is about 1,050 clocks, and the chord's notes a frame later.
- Not in these figures: the calls that trigger an effect or a switch
  (`fs_sfx` and the others run when the rules call them, outside `fs_frame`).
  They were not measured; each is a table lookup and a few stores.

## What is weak, or not verified

- **Nobody has heard any of it.** Whether the cut-ins sound like one
  soundtrack with Gravity Well, whether each has its mode's character,
  whether the stings are satisfying, whether the effects are - only ears.
- **The effects' levels against the music** were not tuned by ear. On the
  AdLib an effect is at most as loud as one voice can be, about the level of
  the lead; whether a flipper's thock is too much, or a jackpot too little,
  under a full arrangement is a listening question.
- **The speaker under heavy play.** Every effect stops the tune while it
  sounds. The constant ones are one frame, but a bumper frenzy is a bumper
  effect (110 ms) every hit; Hawking Radiation's music will be mostly
  effects on the speaker. If that is too much, the bumper's speaker version
  can be shortened or dropped per effect in `bank.bmb` (`sfxspk bump : none`).
- **A sting and an effect at once** (a lock, a drain, a mode's start): on
  the AdLib they layer; on the speaker the effect is heard and then the
  sting from where the effect ends. The engine may prefer one or the other.
- **The recorded play is the autoplayer's**: about one sound a second. The
  "two streams" row is the allowance for a person; nothing heavier was run.
- **Timing grain**, as in round one: a note or an effect starts on a frame.
  An effect can be up to a frame (29 ms; 40 on the Hercules) after its
  event, and on the AdLib two more after a sweep or an alarm has changed the
  effect channel's instrument.
- The CGA's and the Hercules' frame rates were modelled (every effect at
  every phase; every song's lateness) and not captured. A real YM3812 and a
  real speaker: not at all.

## What was built

| file | what it is |
|---|---|
| `apps/flipper/music/eh3.bmu` | Gravity Well, the table's music |
| `docs/plans/floppy-flipper/music/unused/` | `eh1`, `eh2`, `eh4`: the candidates not chosen. The owner had them taken off the disk (2026-12-24); `python3 tools/ffmusic.py wav --only <file> --arm fm -o <dir>` plays one |
| `apps/flipper/music/mdilate.bmu` `mgravity` `mlights` `mhawking` `mspag` `msingul` | the cut-ins |
| `apps/flipper/music/sstart.bmu` `send` `sjackpot` `slock` `sdrain` `sover`, `attract.bmu` | the stings, and the attract loop |
| `apps/flipper/music/bank.bmb` | the instruments and the 41 effects |
| `apps/flipper/music/sfx.map` | which event plays which effect, and what the music does |
| `tools/ffmusic.py` | the compiler, the sequencer's model, the host preview, `check` |
| `apps/flipper/ffsnd.inc` | the sound module (3,517 bytes of code, 352 of working memory), pause and resume included |
| `tests/ffprobe/ffp4.asm`, `ffp4.py`, `ffp4.evt` | the standalone player, its driver, and the two recorded stretches of play |
| `docs/plans/floppy-flipper/music/INTERFACE.md` | what the engine calls |

What the game carries - the bank, Gravity Well, six cut-ins, six stings and
the attract loop - is **8,114 bytes** before compression.

To make everything on this page again (the MartyPC build and `ffmpeg`):

    python3 tests/ffprobe/ffp4.py                       # switches held to the model, cost under play, captures, samples
    python3 tests/ffprobe/ffp4.py --do model,cost,capture,report    # round one's: the songs alone

To hear anything on the host without an emulator: `python3 tools/ffmusic.py
wav --fps 35 -o DIR` (every song), `... wav --sfx` (every effect);
`python3 tools/ffmusic.py check` prints the analysis each song is held to.

## Not done

- (The game plays all of it since FLIPPER-SPEC 14 and 28.)
- **A fade** (`fs_vol` exists; nothing ramps it). Pause and resume were added
  after this page's samples: INTERFACE.md has the contract and what was
  measured (the guest held to the model at 69 frames around pauses on both
  devices, 0 differences; a capture silent while paused and on pitch after).
- **Effects for events the model does not raise** (lane change, bonus
  count, extra ball, tilt warning, jackpot) were written unwired. All sound now
  (FLIPPER-SPEC 28, 95.2) but the extra ball's: the rules award none.
- No cut-in was written for a second table, and the candidates not chosen
  have no cut-ins.

# Round one: the four candidates (as delivered)

The owner asked for four options for the table's music, on the AdLib and on
the PC speaker, upbeat and energetic, built on Bounce Bonanza's music system.
These were the four. What follows is that round's account, unchanged but for
its file list; its cost table is for the songs alone, before the effects.

### Listen

Each sample is the emulator's own output: MartyPC's AdLib and its PC speaker,
recorded while the game's sound module played the song at the VGA game's
frame rate (35 a second). One full pass (the intro and the loop), then five
seconds of the repeat, fading out.

| | song | AdLib | PC speaker |
|---|---|---|---|
| 1 | **Event Horizon** | `eh1-adlib.mp3` | `eh1-speaker.mp3` |
| 2 | **Slingshot** | `eh2-adlib.mp3` | `eh2-speaker.mp3` |
| 3 | **Gravity Well** | `eh3-adlib.mp3` | `eh3-speaker.mp3` |
| 4 | **Survey Station** | `eh4-adlib.mp3` | `eh4-speaker.mp3` |

Two more, for one decision (see *Timing*): Gravity Well with the sound module
called at every refresh instead of once a frame:
`eh3-adlib-70hz.mp3`,
`eh3-speaker-70hz.mp3`.

The speaker samples are the emulator's raw square wave, centred and halved in
level, with nothing standing in for a cone: a real 5150's speaker is duller
and quieter. The AdLib samples are scaled to one peak level and have DC
removed. All are MP3, mono, 80 kbit/s, 550 to 667 KB.

### The four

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

### How the music system is really used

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

### What the speaker does to each song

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

### Timing: the one thing to decide by ear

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

### What was measured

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

#### What was not verified, and cannot be without ears or hardware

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

### What it costs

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

