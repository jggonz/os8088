# The sound module's interface (for the engine)

`apps/flipper/ffsnd.inc` is included by the spine. What was published with the music (`fs_open`, `fs_song`, `fs_stop`, `fs_frame`, `fs_sfx`, `fs_vol`, `fs_close`, `FS_VARS`/`FSVAR`, `[fs_mode]`, `[fs_arm]`) is unchanged. This page is what was ADDED for the modes' music, the stings, the effects and the pause, and the numbers the engine needs. `MUSIC.md` is the account of the music itself.

Every routine is near, wants DS = the including segment, preserves every register but the flags, and does nothing when no arm is open.

## Changing song

| routine | in | does |
|---|---|---|
| `fs_song` (as before) | DX = a song's segment, 0 for none | that song at once, from its top. It ends a sting and forgets a cut that was waiting; the held song is kept |
| `fs_cut` | DX = a song's segment (0: silence), AL = flags | to that song, from its top. `FSC_BAR` (1): at the next bar line; without it, at once. `FSC_HOLD` (2): remember the song being left, and the bar it would have played next, for `fs_back` |
| `fs_back` | AL = flags | back to the held song **where it left off** (the start of the bar after the one it was left in). `FSC_TOP` (4): from its top instead. `FSC_BAR`: at the next bar line; without it, at once |
| `fs_sting` | DX = a song's segment | that song ONCE, at once. When it ends, the song it interrupted resumes at its next bar - or, if `fs_cut` or `fs_back` was called while the sting played, the song that call named. A sting over a sting replaces it |

- **A bar line** is the end of the pattern playing: every song of this soundtrack is one bar a pattern (1.46 s at Gravity Well's tempo; Time Dilation's bars are twice as long). A cut with `FSC_BAR` therefore waits at most one bar; the two songs are in the same key and their tempos are the same or one to two, so the change falls on a downbeat.
- **One held song.** `FSC_HOLD` overwrites it. A mode replaced by another mode: cut to the new one WITHOUT `FSC_HOLD`, so the main song stays held.
- **Which was built:** both. `fs_back` returns where the song left off; `fs_back` with `FSC_TOP` (or `fs_song`) from its top.
- Every song of the soundtrack keeps Gravity Well's instruments on its channels, so no cut reloads a patch on the AdLib.

The recipes the samples were made with:

```
; a mode starts (EV_MODE, argument = the mode, 1..5)
    mov al, FSX_MODE / xor ah, ah / xor dx, dx / call fs_sfx
    mov dx, [seg of sstart]          / call fs_sting
    mov dx, [seg of the mode's song] / mov al, FSC_BAR | FSC_HOLD / call fs_cut
; ...it ends (EV_MODE_END)
    mov dx, [seg of send] / call fs_sting
    mov al, FSC_BAR       / call fs_back
; a lock, a jackpot, a drain: the effect, and the sting over the music
    mov dx, [seg of slock] / call fs_sting
; the Singularity: cut to its music (hold the main song), back when it is over
    mov dx, [seg of msingul] / mov al, FSC_BAR | FSC_HOLD / call fs_cut
```

With the effect and a sting both asked for: on the AdLib they play together (the effect has its own channel); on the speaker the effect is heard first and the sting from where the effect ends.

## Pause

| routine | does |
|---|---|
| `fs_pause` | silence, and everything frozen exactly where it is: the song's row and sub-tick, held notes, a sting, a cut waiting for its bar, the effect. Speaker: the tone is turned off in the call. AdLib: every key that is down is released, in one batch of at most 8 registers sent from the call. Calling it twice is calling it once |
| `fs_resume` | on from where it stopped. Calling it when not paused does nothing |

- **`fs_frame` while paused does nothing**, and may be called. The time is not added to the clock, so nothing is caught up afterwards: the first frame after `fs_resume` continues from the sub-tick the pause interrupted.
- **Held notes, on resume.** The speaker sounds the tone that was sounding again (a square wave has no attack to replay). On the AdLib a SUSTAINED note - the organ lead, the bass, the outlane's alarm - is keyed again, because otherwise a long note would be a hole until the next one; a STRUCK note - drums, the chord stabs, a bumper's ding, a sweep - is NOT struck again: it already rang, and striking it at the resume would be a hit that never happened. What was left of a struck effect is not heard.
- **Called while paused:** `fs_sfx` is dropped. `fs_song`, `fs_cut`, `fs_back`, `fs_sting` and `fs_vol` are taken and nothing is heard until `fs_resume`: an at-once cut or a sting starts from its top at the resume, a cut at the bar still waits for the bar. `fs_stop` stops the music; the resume is then silent. `fs_close` closes (and a later `fs_open` is not paused).
- **The AdLib fades, it does not cut.** A released note ends by its own envelope: measured on Gravity Well, 10 dB down 0.2 s after `fs_pause`, 20 dB at 0.37 s, 40 dB at 0.72 s (the organ lead's release). No click, no hanging note, but not instant. The speaker is silent within the call.
- `fs_pause` sends its batch itself, once: on the AdLib up to 8 registers (not priced by itself; a full batch measured 12,700 to 14,600 clocks in the frame runs), on the speaker one tone call. Call it outside a frame's tight part.

## Effects

`fs_sfx`: AL = the effect's number (`FSX_<NAME>`, below), AH = a priority (0: the effect's own), DX = a strength (0: as written). It plays unless the channel holds an effect of a HIGHER priority; an equal one is replaced. Only `plunge` uses the strength: 0 to 255 (the plunger's charge) raises it up to seven semitones.

The numbers are an effect's place in `apps/flipper/music/bank.bmb`; `tools/ffmusic.py emit` writes them, and everything else on this page that is a number, to `build/ffp/ffsndgen.inc` - include that rather than copy from here.

| no. | `FSX_` | priority | AdLib: length, notes | speaker: length | played by |
|---|---|---|---|---|---|
| 0 | `FLIPL` | 1 | 92 ms, 1 (fxhit) | 37 ms | KEY_FLIP_L |
| 1 | `FLIPR` | 1 | 92 ms, 1 (fxhit) | 37 ms | KEY_FLIP_R |
| 2 | `FLIPDN` | 1 | 92 ms, 1 (fxhit) | none | KEY_FLIP_DOWN |
| 3 | `SPIN` | 2 | 92 ms, 1 (fxhit) | 37 ms | EV_SPIN |
| 4 | `LANECHG` | 2 | 92 ms, 1 (fxhit) | 37 ms | LANE_CHANGE |
| 5 | `NUDGE` | 2 | 92 ms, 1 (fxhit) | 37 ms | EV_NUDGE |
| 6 | `BONUS` | 3 | 92 ms, 1 (fxhit) | 37 ms | BONUS_TICK |
| 7 | `BUMP` | 3 | 146 ms, 2 (fxhit) | 110 ms | EV_BUMPER |
| 8 | `SLING` | 3 | 92 ms, 2 (fxhit) | 73 ms | EV_SLING |
| 9 | `MOON` | 3 | 146 ms, 1 (fxhit) | 110 ms | EV_MOON |
| 10 | `STANDUP` | 3 | 146 ms, 2 (fxhit) | 92 ms | EV_STANDUP |
| 11 | `DROP` | 3 | 128 ms, 2 (fxhit) | 110 ms | EV_DROP |
| 12 | `TOPLANE` | 3 | 110 ms, 1 (fxhit) | 92 ms | EV_TOPLANE |
| 13 | `INLANE` | 3 | 92 ms, 1 (fxhit) | 73 ms | EV_INLANE |
| 14 | `RAMPIN` | 4 | 183 ms, 1 (fxsyn) | 183 ms | EV_RAMP_IN |
| 15 | `RAMPBACK` | 4 | 146 ms, 1 (fxsyn) | 110 ms | EV_RAMP_BACK |
| 16 | `ORBIT` | 4 | 92 ms, 1 (fxsyn) | 73 ms | EV_ORBIT |
| 17 | `HOLE` | 4 | 220 ms, 1 (fxsyn) | 220 ms | EV_HOLE |
| 18 | `EJECT` | 4 | 110 ms, 2 (fxhit) | 73 ms | EV_EJECT |
| 19 | `WORMIN` | 4 | 256 ms, 1 (fxsyn) | 220 ms | EV_WORM |
| 20 | `WORMOUT` | 4 | 183 ms, 1 (fxsyn) | 146 ms | WORMHOLE_OUT |
| 21 | `KICKBACK` | 4 | 110 ms, 2 (fxhit) | 110 ms | EV_KICKBACK |
| 22 | `PLUNGE` | 4 | 128 ms, 2 (fxhit) | 128 ms | EV_PLUNGE |
| 23 | `LAUNCH` | 3 | 110 ms, 1 (fxsyn) | none | EV_LAUNCH |
| 24 | `SERVE` | 4 | 146 ms, 2 (fxhit) | 73 ms | EV_SERVE |
| 25 | `RAMPMADE` | 5 | 256 ms, 3 (fxhit) | 183 ms | EV_RAMP_DONE |
| 26 | `ORBMADE` | 5 | 256 ms, 3 (fxhit) | 165 ms | EV_ORBIT_DONE |
| 27 | `LANES` | 5 | 256 ms, 3 (fxhit) | 201 ms | EV_LANES |
| 28 | `HORIZON` | 5 | 403 ms, 5 (fxhit) | 311 ms | EV_HORIZON |
| 29 | `SKILL` | 5 | 256 ms, 4 (fxhit) | 201 ms | EV_SKILL |
| 30 | `SAVED` | 5 | 311 ms, 4 (fxhit) | 183 ms | EV_SAVED |
| 31 | `MODE` | 5 | 146 ms, 1 (fxsyn) | 146 ms | EV_MODE |
| 32 | `MODEEND` | 5 | 146 ms, 1 (fxsyn) | 146 ms | EV_MODE_END |
| 33 | `OUTLANE` | 5 | 293 ms, 4 (fxbuzz) | 220 ms | EV_OUTLANE |
| 34 | `LOCK` | 6 | 293 ms, 3 (fxhit) | 275 ms | EV_LOCK |
| 35 | `JACKPOT` | 6 | 366 ms, 6 (fxhit) | 256 ms | JACKPOT |
| 36 | `EXTRA` | 6 | 494 ms, 6 (fxhit) | 348 ms | EXTRA_BALL |
| 37 | `TILTWARN` | 6 | 183 ms, 3 (fxbuzz) | 183 ms | TILT_WARNING |
| 38 | `TILT` | 7 | 732 ms, 3 (fxbuzz) | 659 ms | EV_TILT |
| 39 | `DRAIN` | 7 | 549 ms, 1 (fxsyn) | 513 ms | EV_DRAIN |
| 40 | `SINGUL` | 7 | 732 ms, 1 (fxsyn) | 549 ms | EV_SINGULARITY |

Priorities: 1 the flippers; 2 spinner, lane change, nudge; 3 bumpers, slings, targets, lanes, the bonus count; 4 a shot's start (ramp, orbit, hole, wormhole, plunger, kickback); 5 a shot made, the outlane's alarm, a mode's start and end; 6 lock, jackpot, extra ball, tilt warning; 7 drain, tilt, the Singularity. So a flipper never cuts anything, a bumper never cuts a jackpot, and the drain cuts everything.

## Events

`apps/flipper/music/sfx.map` is the table: the model's event (`ffsim.py`'s `EV_*`), its number, the effect, a priority override (0: the effect's own) and what the music does. `emit` packs it two ways, the same bytes: `build/ffp/EHEVM.BIN` (for the table file) and the `FS_EVMAP` macro in `ffsndgen.inc` (to assemble in): for event number N, byte 2N is the effect's number (0FFh: none) and byte 2N+1 the priority. `FS_NEV` is the count (39: events 0 to 38).

| event | no. | effect | music |
|---|---|---|---|
| `EV_WALL` | 1 | - |  |
| `EV_BUMPER` | 2 | `bump` |  |
| `EV_SLING` | 3 | `sling` |  |
| `EV_STANDUP` | 4 | `standup` |  |
| `EV_DROP` | 5 | `drop` |  |
| `EV_TOPLANE` | 6 | `toplane` |  |
| `EV_SPIN` | 7 | `spin` |  |
| `EV_ORBIT` | 8 | `orbit` |  |
| `EV_ARCH` | 9 | - |  |
| `EV_HOLE` | 10 | `hole` |  |
| `EV_WORM` | 11 | `wormin` |  |
| `EV_RAMP_IN` | 12 | `rampin` |  |
| `EV_RAMP_DONE` | 13 | `rampmade` |  |
| `EV_RAMP_BACK` | 14 | `rampback` |  |
| `EV_INLANE` | 15 | `inlane` |  |
| `EV_OUTLANE` | 16 | `outlane` |  |
| `EV_KICKBACK` | 17 | `kickback` |  |
| `EV_DRAIN` | 18 | `drain` | sting=sdrain |
| `EV_LAUNCH` | 19 | `launch` |  |
| `EV_MOON` | 20 | `moon` |  |
| `EV_FLIP` | 21 | - |  |
| `EV_FEED` | 22 | - |  |
| `EV_NUDGE` | 23 | `nudge` |  |
| `EV_EJECT` | 24 | `eject` |  |
| `EV_SERVE` | 25 | `serve` |  |
| `EV_LOCK` | 26 | `lock` | sting=slock |
| `EV_MODE` | 27 | `mode` | sting=sstart,cut=mode |
| `EV_SINGULARITY` | 28 | `singul` | sting=sjackpot,cut=msingul |
| `EV_HORIZON` | 29 | `horizon` |  |
| `EV_LANES` | 30 | `lanes` |  |
| `EV_ORBIT_DONE` | 31 | `orbmade` |  |
| `EV_OVER` | 32 | - | sting=sover |
| `EV_SAVED` | 33 | `saved` |  |
| `EV_TILT` | 34 | `tilt` |  |
| `EV_PLUNGE` | 35 | `plunge` |  |
| `EV_SKILL` | 36 | `skill` |  |
| `EV_MODE_END` | 37 | `modeend` | sting=send,back |
| `EV_BALL_END` | 38 | - |  |
| `KEY_FLIP_L` | (the engine's own) | `flipl` |  |
| `KEY_FLIP_R` | (the engine's own) | `flipr` |  |
| `KEY_FLIP_DOWN` | (the engine's own) | `flipdn` |  |
| `LANE_CHANGE` | (the engine's own) | `lanechg` |  |
| `WORMHOLE_OUT` | (the engine's own) | `wormout` |  |
| `BONUS_TICK` | (the engine's own) | `bonus` |  |
| `EXTRA_BALL` | (the engine's own) | `extra` |  |
| `TILT_WARNING` | (the engine's own) | `tiltwarn` |  |
| `JACKPOT` | (the engine's own) | `jackpot` | sting=sjackpot |

Notes on the map:

- `EV_FLIP` is the ball being struck by a flipper - it fires on every step of a cradle - and makes no sound. The flipper's thunk is the KEY going down (`flipl`, `flipr`), and `flipdn` the key coming up (AdLib only: the speaker plays nothing for it).
- `EV_EJECT`'s argument tells the hole's eject (0: `eject`) from a wormhole's (1, 2: `wormout`).
- `lanechg`, `bonus`, `extra`, `tiltwarn` and `jackpot` have no event in the model yet; they are there for the rules to call.
- A spinner's tick (`spin`) is one trigger a spin, so its rate is the spinner's speed. Two inside 90 ms: the second replaces the first.

## Songs

A song is one part, at offset 0 of a segment. `FS_SONG_<ID>` is its number and `build/ffp/EHM<number>.BIN` its file.

| no. | id | what | bytes | length |
|---|---|---|---|---|
| 0 | `eh1` | (a candidate not chosen) | 1389 | a loop of 56.2 s |
| 1 | `eh2` | (a candidate not chosen) | 1045 | a loop of 57.4 s |
| 2 | `eh3` | **the table's music** (Gravity Well) | 1567 | a loop of 46.9 s |
| 3 | `eh4` | (a candidate not chosen) | 1286 | a loop of 51.6 s |
| 4 | `mdilate` | mode 1, Time Dilation | 271 | a loop of 11.7 s |
| 5 | `mgravity` | mode 2, Gravity Shift | 359 | a loop of 11.7 s |
| 6 | `mlights` | mode 3, Lights Out | 257 | a loop of 11.7 s |
| 7 | `mhawking` | mode 4, Hawking Radiation | 653 | a loop of 11.7 s |
| 8 | `mspag` | mode 5, Spaghettification | 588 | a loop of 11.7 s |
| 9 | `msingul` | the Singularity | 774 | a loop of 23.4 s |
| 10 | `sstart` | sting: a mode starts | 222 | 2.9 s, once |
| 11 | `send` | sting: a mode ends | 167 | 2.9 s, once |
| 12 | `sjackpot` | sting: jackpot | 199 | 2.9 s, once |
| 13 | `slock` | sting: a probe locked | 156 | 2.9 s, once |
| 14 | `sdrain` | sting: ball lost | 139 | 2.9 s, once |
| 15 | `sover` | sting: game over | 141 | 4.4 s, once |
| 16 | `attract` | the attract loop | 434 | a loop of 11.7 s |

The modes' songs are in the modes' order, so mode M (1..5) is song `FS_SONG_MDILATE + M - 1`. What the game carries: the bank (`EHSND.BIN`, 2187 bytes: the instruments and all 41 effects), Gravity Well, the six cut-ins, the six stings and the attract loop: **8114 bytes** in all, before compression. The three candidates not chosen stay in the manifest (a song's number is its place) and need not be shipped.

## Sizes, and what changed under the engine

- The module is now 3,517 bytes of code (2,736 at first, 3,230 before the pause) and 352 bytes of `FS_VARS` (338, then 350). New variables are always at the END of `FS_VARS`; the last two are `fs_paus` and `fs_fxmute`.
- `fs_sfx`'s AL was documented as "an effect (`FSX_*`)" and still is; the numbers are generated, so use the names.
- The bank part's format moved (its version byte is 2): where Bonanza's event map was, it carries two bytes an effect - the record the AdLib plays and the record the speaker plays. The module and the tool moved together; an `EHSND.BIN` from before this must not be mixed with this `ffsnd.inc`.
- `fs_frame` is as before. With no song playing it still runs the effects.
