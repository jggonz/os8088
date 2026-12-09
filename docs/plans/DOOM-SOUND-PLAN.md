# DOOM sound: effects on the Sound Blaster, music on its FM chip

Contract: SPEC.md 141.6. Row: `doomsound` (soak). Evidence: `docs/doomsound/`.

DOOM on kern_mega (SPEC.md 141) was silent. This plan gives it the two
halves a 1993 Sound Blaster gave it: digitized effects through
`SOUND.DRV`'s stream and MUS music on the card's OPL, at once, chosen from
what the card offers.

## Stories

### S1. Effects play through the card's DSP - DONE

*As a player with an SB, SB Pro or SB16, I hear DOOM's effects, in stereo
where the card has it.*

- The format follows the caps (141.6.1). The 16-bit stereo, 8-bit stereo
  and 8-bit mono formats each fall back to the next on refusal.
- The 32-bit side mixes eight channels straight into an external ring
  (141.6.2) at DOOM's own 11,025 Hz. It writes the ring through its own
  selector, with no hostcall copies.
- A started or stopped sound is applied three blocks past the card's
  position (the shadow mix), so a long lead costs no latency.

Verified: row `doomsound` legs 1 and 3 on QEMU's `sb16` (16-bit stereo).
The `nosb` leg fails red on both checks as intended.

### S2. Music plays on the OPL - DONE

*As a player, I hear D_INTRO on the title and each level's music in play,
on the card's FM chip.*

- A MUS sequencer with DMX's model (GENMIDI patches, double voices,
  percussion) runs in 32-bit C ahead of the clock. It fills a timed queue
  that the host plays out (141.6.3).
- OPL3 mode with 17 voices and pan where the chip has it, OPL2 with 8
  voices otherwise.

Verified: row legs 2 and 4. The `nofm` leg fails red on 1, 2 and 4 as
intended. E1M1's spectrum on QEMU's AdLib peaks at E2 (+8 cents) and E3,
the riff's root, so the pitch table is right.

### S3. The music keeps time on a slow machine - DONE, with a measured limit

*As a player on a slow 386, the music does not stall when the game is
busy.*

- Polls come from the renderer, the tic clock, the dither, file reads and
  the sleep (141.6.4). The windowed present goes down in four bands with a
  pump between each.
- The worker pumps with interrupts off, one batch at a time, so a worker
  preempted mid-pump can no longer lock the polls out for a whole step.
- `__divdi3` now uses the 386's `DIVL`. It took 26.5% of DOOM's time.

Measured on QEMU, where DOOM's steps take 230-300 ms (about four frames a
second): pumps refused busy fell from 1,311 to 7 in 30 s. Writes played
more than 50 ms late fell from 816 to 34 in each 10 s report. The worst is
90-190 ms, during single game tics.

### S4. Every way out is silent - DONE

`dm_snd_close` runs on DOOM's quit, the window's close and DOOM's stop
(141.6.5). It closes the stream, frees the ring and gives back the FM chip
before the arena goes.

### S5. A sample video with sound - DONE

`docs/doomsound/doomsound-qemu-sb16.mp4` comes from QEMU (SB16 + AdLib,
VGA). It boots into DOOM, plays the title music, starts a new game in the
window, switches to fullscreen Mode 13h and plays E1M1 with the pistol.
SPEC.md 141.6.6 gives the capture method, including the correction for the
WAV backend's 9% drift.

## Open

- **OPL3 mode has not been heard.** QEMU's `adlib` is an OPL2. Whether
  86Box's SB16 in `vm/386sx-doom` answers `SND_OPL3` has not been checked.
  If it does not, a real SB16 or OPL3 card is the test.
- **The 8-bit formats have not been run.** The SB Pro's 8-bit stereo and
  the SB / SB 2.0's 8-bit mono need 86Box (`vm/386sx-doom` with its card
  changed) or hardware. The route table and the fallback code are shared,
  but the 8-bit clip and the 256-byte block are unexercised.
- **No real-hardware run.** Lateness figures are QEMU's. A 386SX-16 renders
  more slowly than QEMU's TCG does, and a 486 renders faster.
- **Positional changes apply at the head**, so a moving source's pan lags by
  the lead. On QEMU the lead is about 300 ms; on faster machines it is
  shorter.
