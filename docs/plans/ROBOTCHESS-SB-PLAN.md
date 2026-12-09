# RobotChess on a Sound Blaster — delivery plan

The owner asked for full Sound Blaster sound in RobotChess (2026-12-08). The
binding contract is SPEC.md §142.6 (the routes) and §143.4 (the mixer,
`apps/os88sbmix.inc`). The diary is the "Sound Blaster and AdLib" section of
[HOW-ROBOTCHESS-WAS-BUILT.md](../HOW-ROBOTCHESS-WAS-BUILT.md).

## The owner's decisions (2026-12-08)

1. **Effects: sampled and mixed.** Host-synthesized PCM effects, one per
   robot attack plus the board's, are mixed into the same DMA stream as the
   voices so a battle cry and its effect overlap. FM instruments cover an
   AdLib alone.
2. **No music.**
3. **Committed WAVs at full length, and RobotChess leaves `games360.img`.**
   The effects pack to about 20 KB, and that disk had 11 KB free. Per the
   2026-11-15 rule for the second games disk ("the next game too big for
   games360 goes here"), it goes to `games2-360.img`. `megaapps120.img` was
   exactly full, so RobotChess leaves that disk too. `megaapps.img` keeps it.

## Delivery stories

- [x] **Foundation.** Feature branch `feat/robotchess-sb` in
  `~/Repos/os8088-rcsound`, with SPEC.md §142.6 and §143.4, this plan, and
  `os88speak.py pack`'s `[bank] prefix`. The voice bank packs byte-identical
  with it.
- [x] **Effects bank.** `tools/roboches_sfx.py` synthesizes 13 clips (27,110
  bytes, 5.4 s at 5,000 Hz) from oscillators, LFSR noise, filters and
  envelopes. `apps/roboches/sfx/` holds the committed WAVs, `sfx.toml` and
  `RENDER.json`, and `make robochessfx` re-renders them. The bank is the
  package's second lazy part (21,245 bytes packed).
- [x] **The mixer.** `apps/os88sbmix.inc` keeps one 8 KB external ring in
  256-byte blocks. Clips are summed with saturation at `rate/16` ahead of
  the card, each total is a whole padded block with one guard block, and
  verb 1 extends or resumes. The stream is pinned while open and closed
  after 2 s of quiet.
- [x] **RobotChess routes.** `apps/roboches/rcsound.inc` chooses Sound
  Blaster, FM or speaker at entry. Cues are posted from any task and played
  on `W_ONWAKE`. On a Sound Blaster the voices are mixed and non-blocking.
  New cues: a footfall every other walk frame, and sampled check and mate.
  When the card goes away, the game falls back to the speaker.
- [x] **Disks and docs.** Placement as decided above. README, guide manual
  and SPEC §142.4/142.5 updated.
- [x] **Verification on MartyPC.** `tests/robochessound.py` passes on the
  4.77 MHz XT with a Sound Blaster (`robochessound-sb`), with an AdLib only
  (`-fm`) and with the speaker only (`-spk`). `--break-route` fails as
  designed. `ringmove-roboches` passes: the ring moved 8b40 to 9060 and
  played from there. It fails with `sbmix_moved` as a bare `ret`. The runs
  found and fixed a SOUND.DRV bug (§34.5.3: the block shift clobbered verb
  0's CX), verb 0's 2,048-byte minimum, and FM patches that only clicked.
- [x] **The final pass.** The soak union (12 rows: the four new ones and
  the vidsnd, ringmove and snddiag rows that share SOUND.DRV) passed in
  69 s. `make test-full` gave 78 passed and 1 failed (hostwait, on two
  `advance(frames=)` calls in `tests/robochessound.py`); after the fix,
  hostwait and the three route rows pass.

## Verification per story

| Story | Evidence |
|---|---|
| Effects bank | `python3 tools/roboches_sfx.py --check` is clean, and `os88speak.py pack` gives 27,110 bytes |
| Mixer | the `robochessound` sb route shows a key handled while a voice plays, battle frames drawn while the stream sounds, the stream closing after the quiet, and the Sound Blaster capture carrying the sound |
| Routes | the `robochessound` fm and spk routes |
| Ring movable | the `ringmove-roboches` row: movable while idle, pinned while playing |
| Disks | `make` (t_image, t_diskverify, guidelock), with the free-cluster figures in the PR |
