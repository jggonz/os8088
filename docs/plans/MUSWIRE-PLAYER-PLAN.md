# Music Wire: a Wire app with its own player

Contract: SPEC.md §147.9-147.11 (Music Wire). Diary:
docs/HOW-MUSWIRE-WAS-BUILT.md, section 9. Builds on PR #505 and replaces
#506's first design (play from memory through a RAM disk and Tracker), whose
plan this file supersedes.

**The ask (the owner, 2026-12-19):** "It looks like the disk image does not
have TRACKER built in. Could we make "Music Wire" a downloadable app from
"The Wire" instead of baking it into the operating system and then upgrade
"Music Wire" so that it includes music playback built in?"

**Decided with the owner (2026-12-19), recorded in SPEC §147:**

1. Music Wire leaves the OS disks (`SYSOPTIONAL`, `network360.img`); it stays
   a build target and on the gate disks; every inventory follows.
2. The desktop network link (§147.9, #505) goes: `ETHER.DRV`'s `wz_mlink`,
   `CTRL.DRV`'s `'N'` rows, `OSAPI_NET_MARK`, `tests/muslink.py`. The Wire's
   own shortcut question (§92.17) is the icon.
3. A built-in player replaces "Play in Tracker": Tracker's replayer and
   ring stream by inclusion, the module fetched into one claim sized from
   `Content-Length`, the LCD and the transport disks the player's.
4. #506's RAM-disk route comes out; `RAMDISK.DRV` ends byte-identical to
   main. Commit 61a6f2ab3 (`Connection: keep-alive`) stays.
5. The Wire catalog record is a draft PR in os8088-web, not merged or
   deployed.

## 1. What exists

| Need | Existing | Use |
|---|---|---|
| a MOD replayer | `apps/tracker/trkplay.inc` (§45) | included whole |
| a background stream and its worker feed | `tracker.asm`'s ring code (§45.2, 45.16, 45.18) | moved verbatim into `trkring.inc`, `trkstream.inc`, `trkfeed.inc` |
| the module's relocation | `trk_reloc` | its body as the `MP_REBASE` macro |
| a fetch of any size | `wr_afeed` and the client's archive pause (`wrhttp.inc`, unchanged) | a first-byte pause to claim, then straight into the claim |
| a claim past 64KB on kern_mega | `OSAPI_MEM_HUGE` `HUGE_NOBRIDGE` (Tracker's arm, Browser) | the claim in protected mode |
| the desktop icon | The Wire's shortcut question (§92.17) | nothing to build |

## 2. Stories

- [ ] **P1 Tracker's stream by inclusion.** `trkplay.inc`, `trkring.inc`,
  `trkstream.inc` and `trkfeed.inc` are shared; Tracker's bytes do not move.
  *Evidence:* seven builds of `tracker.asm` (shipped, `PKG_MEGA`, `TRK_VSH`
  0 and 1, `TRKLOG`, `TRKDBG`, `TRKLOG` with `TTXNOALL`) byte-identical
  before and after.
- [ ] **P2 Off the OS disks.** No OS image, setup disk, live medium or
  installer inventory names `MUSWIRE.O88`; `make muswiretest` still carries
  it; the manual says it comes from The Wire. *Evidence:* `t_image`,
  `t_diskverify`, the guide gates, an image listing.
- [ ] **P3 The desktop link goes.** `CTRL.DRV` and `ETHER.DRV` assemble to
  their bytes before #505; `OSAPI_NET_MARK` gone with an abilock entry.
  *Evidence:* sizes before and after (`MODS_SIZE`, `ETHER.DRV` packed), a
  byte compare against main's parent build.
- [ ] **P4 The RAM disk route goes.** `RAMDISK.DRV` byte-identical to main's
  build; SPEC §62.9.16 as main has it. *Evidence:* `cmp` against main.
- [ ] **P5 Play plays from memory.** Play on a store song fetches it into a
  claim sized from `Content-Length`, the claim holds the module
  byte-identical, `mp_load` accepts it and the replayer advances with the
  stream open; no file is written. *Evidence:* `muswire` row step 11; a VGA
  shot loading and playing.
- [ ] **P6 The transport.** `>>|` and `|<<` play the next and previous row
  while a song is loaded; `>` pauses and resumes; each change frees the last
  song's claim first. *Evidence:* row steps 12-13.
- [ ] **P7 LIBRARY plays from disk.** Play in LIBRARY > Downloaded reads the
  file into the same player with no request. *Evidence:* row step 14.
- [ ] **P8 Too big is refused.** A song whose `Content-Length` no claim can
  hold says `Too big for memory` over `Download... saves it`, the socket is
  closed and no claim is left. *Evidence:* row step 15 (kern_big's 640KB).
- [ ] **P9 Close gives everything back.** After a close while playing, the
  heap map holds no claim of Music Wire's and no stream is open.
  *Evidence:* row step 16.
- [ ] **P10 Every face shows it.** The LCD and the play/pause disk on VGA,
  EGA, CGA (compact) and Hercules. *Evidence:* `--video` shots in
  `docs/muswire/shots/`, pinned in the PR.
- [ ] **P11 The XT.** Playback on a 4.77 MHz 8088 with fetches while it
  plays: the ring's lowest lead measured, and the rule for network work
  during playback decided by it. *Evidence:* the diary's figures.
- [ ] **P12 kern_mega.** The row on kern_mega (86Box, native build).
  *Evidence:* the log and a shot.
- [ ] **P13 The Wire's record.** A draft PR in os8088-web adding Music Wire
  (kind 4 Media, tier 0) with its screenshot. *Evidence:* the PR link, its
  `tools/wire.py`/`build.py`/`linkcheck.py` output.
- [ ] **P14 The owner's try-it disks.** `build/vm-muswire-xt/`: A: the 720KB
  system disk with ETHER on, B: a 1.44MB disk with `MUSWIRE.O88` and a
  `MEDIA` folder.

## 3. Verification schedule

Host builds and fast checks during the waves (`make`, the Tracker identity
script, kernel sizes). At the end, once: the soak union of `muswire`,
`thewire`, `thewirexms`, the RAM disk rows, the desktop-link rows, the
Tracker rows and the image rows, then `make test-full`, `make
budget-check` and the orphan sweep.
