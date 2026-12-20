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

- [x] **P1 Tracker's stream by inclusion.** `trkplay.inc`, `trkring.inc`,
  `trkstream.inc` and `trkfeed.inc` are shared; Tracker's bytes do not move.
  *Evidence:* seven builds of `tracker.asm` (shipped, `PKG_MEGA`, `TRK_VSH`
  0 and 1, `TRKLOG`, `TRKDBG`, `TRKLOG` with `TTXNOALL`) byte-identical
  before and after.
  *Done:* all seven builds byte-identical after the move and after the player round (`trkvar.sh`, scratch).
- [x] **P2 Off the OS disks.** No OS image, setup disk, live medium or
  installer inventory names `MUSWIRE.O88`; `make muswiretest` still carries
  it; the manual says it comes from The Wire. *Evidence:* `t_image`,
  `t_diskverify`, the guide gates, an image listing.
  *Done:* SYSOPTIONAL and network360.img no longer carry it; `apps/RETIRED.txt` `local muswire`; `all` builds `build/muswire.o88` for the web release; manual and guide line say The Wire; `make` green (retired, livefull, image, diskverify).
- [x] **P3 The desktop link goes.** `CTRL.DRV` and `ETHER.DRV` assemble to
  their bytes before #505; `OSAPI_NET_MARK` gone with an abilock entry.
  *Evidence:* sizes before and after (`MODS_SIZE`, `ETHER.DRV` packed), a
  byte compare against main's parent build.
  *Done:* ETHER.DRV 11,726 -> 11,602, identical to the build before #505; CTRL.DRV 18,227 -> 18,045 (`MODS_SIZE` 3,611 -> 3,424), differing from that build only at byte 5 (the build number); abilock recorded without a bump; `tests/muslink.py` removed.
- [x] **P4 The RAM disk route goes.** `RAMDISK.DRV` byte-identical to main's
  build; SPEC §62.9.16 as main has it. *Evidence:* `cmp` against main.
  *Done:* RAMDISK.DRV 4,595 bytes, `drivers/ramdisk/` and SPEC 62.9.16 as main has them.
- [x] **P5 Play plays from memory.** Play on a store song fetches it into a
  claim sized from `Content-Length`, the claim holds the module
  byte-identical, `mp_load` accepts it and the replayer advances with the
  stream open; no file is written. *Evidence:* `muswire` row step 11; a VGA
  shot loading and playing.
  *Done:* `muswire` step 7 (the claim byte-identical, `[trk_sopen]`, the clock); `shots/play-beverly.png`, `vga-play-1-loading.png`, `vga-play-2-playing.png`.
- [x] **P6 The transport.** `>>|` and `|<<` play the next and previous row
  while a song is loaded; `>` pauses and resumes; each change frees the last
  song's claim first. *Evidence:* row steps 12-13.
  *Done:* steps 7b (pause/resume), 7c (no refetch), 11 (>>| and |<< with one module claim) and 12 (> stops a load).
- [x] **P7 LIBRARY plays from disk.** Play in LIBRARY > Downloaded reads the
  file into the same player with no request. *Evidence:* row step 14.
  *Done:* step 8 (no request, byte-identical, plays); `shots/play-library.png`.
- [x] **P8 Too big is refused.** A song whose `Content-Length` no claim can
  hold says `Too big for memory` over `Download... saves it`, the socket is
  closed and no claim is left. *Evidence:* row step 15 (kern_big's 640KB).
  *Done:* step 14 on kern_big (`shots/play-toobig.png`); on kern_mega the same 900,000 bytes fit a HUGE claim and play (`shots/mega-play-big.png`).
- [x] **P9 Close gives everything back.** After a close while playing, the
  heap map holds no claim of Music Wire's and no stream is open.
  *Evidence:* row step 16.
  *Done:* step 13 (no claim of Music Wire's in mem_tab after the close, and a relaunch plays). The kernel also frees a closing package's claims and SOUND.DRV its grant, so removing `mw_onclose`'s free does not turn the row red; the deliberate failure is `mw_pdrop` removed (step 11).
- [x] **P10 Every face shows it.** The LCD and the play/pause disk on VGA,
  EGA, CGA (compact) and Hercules. *Evidence:* `--video` shots in
  `docs/muswire/shots/`, pinned in the PR.
  *Done:* `shots/<kind>-play-{1-loading,2-playing,3-paused}.png` for VGA, EGA, CGA (compact) and Hercules.
- [x] **P11 The XT.** Playback on a 4.77 MHz 8088 with fetches while it
  plays: the ring's lowest lead measured, and the rule for network work
  during playback decided by it. *Evidence:* the diary's figures.
  *Done:* 86Box XT (diary section 9): records and lists during playback 0.99-1.00 heard/guest; the chooser and a download 0.49/0.61, so an XT pauses the song for Download....
- [x] **P12 kern_mega.** The row on kern_mega (86Box, native build).
  *Evidence:* the log and a shot.
  *Done:* native 86Box, 274 s, every player step passed; the one failure was the B: read-back. *Fixed 2026-12-19:* the row pressed Save before the chooser had listed (its reused pool block still said B:), so the song went to A:\MEDIA; the row now waits for the listing, and kern_mega passes whole (346 s, `BEVERLY1.MOD` byte-identical on B:). See diary section 10.
- [x] **P13 The Wire's record.** A draft PR in os8088-web adding Music Wire
  (kind 4 Media, tier 0) with its screenshot. *Evidence:* the PR link, its
  `tools/wire.py`/`build.py`/`linkcheck.py` output.
  *Done:* jggonz/os8088-web#197 (draft), a `music` complementary catalog because the main one has 64 bytes left.
- [x] **P14 The owner's try-it disks.** `build/vm-muswire-xt/`: A: the 720KB
  system disk with ETHER on, B: a 1.44MB disk with `MUSWIRE.O88` and a
  `MEDIA` folder.
  *Done:* `build/vm-muswire-xt/mwxt-a.img` (os8088-720 + `build/system.cfg`) and `mwxt-b.img` (1.44MB, MUSWIRE.O88 and MEDIA).

## 3. Verification schedule

Host builds and fast checks during the waves (`make`, the Tracker identity
script, kernel sizes). At the end, once: the soak union of `muswire`,
`thewire`, `thewirexms`, the RAM disk rows, the desktop-link rows, the
Tracker rows and the image rows, then `make test-full`, `make
budget-check` and the orphan sweep.
