# Music Wire: play from memory

Contract: SPEC.md §147.7 and §147.11 (Music Wire), §62.9.16 (`RDPV_UNMOUNT`).
Diary: docs/HOW-MUSWIRE-WAS-BUILT.md, section 8. Builds on PR #505.

**The ask (the owner, 2026-12-18):** Music Wire should load MOD files into
memory and play them from memory by default, and only save them to disk when
the user chooses Download. **Decided:** a RAM disk (RAMDISK.DRV), over a new
OS memory hand-off or Tracker streaming through HTTPFS.

## 1. What exists

| Need | Existing | Use |
|---|---|---|
| a volume that is memory | RAMDISK.DRV, `RDPV_STATE`/`RDPV_MOUNTC` (§62.9.16) | mount a store for Play |
| load a driver that is off | `OSAPI_DRV_USE` `DRVU_UP` (§117.3); `DRVC_FILE2`'s first row is the RAM disk | bring RAMDISK.DRV up on demand |
| the precedent | The Wire's `wr_ramck` (`apps/thewire/wrarc.inc`, §92.14) | the IDENT/STATE/MOUNTC sequence |
| the transfer | Music Wire's Download pieces (`mw_saved` .. `mw_dldone`, `os88wseq.inc`) | the same writer, aimed at the store |
| give memory back | `rd_unmount`, reachable from the page only | new `RDPV_UNMOUNT`, empty stores only |

## 2. Stories

- [x] **M1 Play plays from memory.** With ETHER.DRV up and RAMDISK.DRV not
  loaded, Play on a store song loads RAMDISK.DRV, mounts a store, fetches the
  song there with the progress bar and `Loading NNK of MMK`, and Tracker
  plays it. No file appears on A: or B:. *Evidence:* the `muswire` row
  asserts Tracker loaded the module, the store holds it byte-identical, and
  B:'s directory is unchanged; a VGA screenshot.
  *Done:* `muswire` step 11 on a boot with RAMDISK.DRV off: the driver came
  up, a 32 KB store held `MEMA.MOD` byte-identical (30,000 bytes), one
  `get?id=700001`, LCD `Opening MEMA.MOD`, Tracker's `mp_title` `MEMPLAY A`;
  B: holds only `BEVERLY1.MOD` at the end. Shots
  `docs/muswire/shots/mem-1-loading.png`, `mem-2-playing.png` (QEMU VGA).
- [x] **M2 One song at a time.** Playing a second song deletes the first from
  the store; playing the same song again fetches nothing. *Evidence:* the
  row's request log and a host read of the store's directory via guest
  memory or the RAM disk's listing.
  *Done:* step 12: B (60,000 bytes, served at 20 KB/s) showed `Loading`,
  then the store (64 KB, remounted since A's 32 KB one was too small) held
  `MEMB.MOD` alone, byte-identical; B again: no `get` in the request log.
  The store's directory is read out of RAMDISK.DRV's own table.
- [x] **M3 Download still saves.** Download... opens the Save chooser,
  writes the chosen disk and does not open Tracker; Play of that song then
  opens it from the disk. *Evidence:* the row's existing download
  assertions; Tracker not started by Download.
  *Done:* step 6 asserts no Tracker window and no store after Download...;
  step 7 opens `BEVERLY1.MOD` from B: (`mw_doc` names B:) with no `get`;
  step 15's Download... of D to the store opened no Tracker.
- [x] **M4 Refusals say what to do.** Too big for memory, RAM disk full and
  no RAMDISK.DRV each give their toast and LCD line and leave nothing
  behind. *Evidence:* `MUSWIRE_BREAK` or fixture-sized songs forcing each.
  *Done:* fixture-sized songs. Step 14: a 900,000-byte record gives `Too big
  to play from memory`, no fetch, no store left. Step 15: a store holding a
  user's file gives `The RAM disk is full`, no fetch, the store holding that
  file alone. Step 16: RAMDISK.DRV renamed away gives `Play needs
  RAMDISK.DRV`, no fetch. The LCD shows each over `Download... saves it`
  (two lines; SPEC 147.11 amended).
- [x] **M5 Close gives the memory back.** Closing Music Wire deletes its song
  and unmounts a store it mounted; a store it did not mount, or one holding
  another file, stays. *Evidence:* the row reads RDPV state (desktop zone
  gone, heap back) after close; a store with a user file survives.
  *Done:* step 13: after the close `RDPV_STATE` reports no store and only
  A: and B: are live volumes (RAMDISK.DRV stays loaded, as the page leaves
  it). Step 15: the store holding the user's `MEMD.MOD` survives the close
  with that file. Red when `mw_onclose`'s `call mw_mgive` is removed (eight
  failures).
- [x] **M6 RDPV_UNMOUNT.** The verb unmounts an empty store and refuses one
  holding a file. *Evidence:* the RAM disk's existing rows (`ramdisk*`,
  `wireload*`) green; RAMDISK.DRV under `DRVM_IMG_RAM`; disk cluster counts.
  *Done:* RAMDISK.DRV 4,595 to 4,605 bytes, nine 512-byte clusters before
  and after on every disk that carries it (`setup-360.img` keeps its one
  free cluster); `DRVM_IMG_RAM` 11 unchanged (`t_drvmem`). Soak, once at
  the end: `rdup`, `rdpreserve`, `rdxms`, `rdcz`, `rdboot`, `rdicon`,
  `rdmount`, `rdmove`, `drvcall`, `drvmove`, `fsclass`, `lzdrv`, `thewire`
  and `thewirexms` (`wr_ramck`'s RAM-disk Load) all green, with `muswire`
  and `muslink`: 16 of 16. There are no `wireload*` rows; The Wire's
  RAM-disk path is `thewire`/`thewirexms`. `muswire` meets both answers:
  steps 12 and 13 unmount an empty store, and in step 15 the store Music
  Wire mounted holds the user's `MEMD.MOD`, so B's Play and the close are
  each refused `RDERR_HELD` and the store survives with that file.
- [ ] **M7 XT and kern_mega.** The XT (MartyPC or 86Box) plays a song from
  memory; kern_mega passes the row on 86Box. *Evidence:* timings, the
  kern_mega log.
  *kern_mega (2026-12-18), native arm64 86Box
  (`OS88_MEGA=1 OS88_MEGA_EMU=86box`): the product works.* Song A was
  loaded into the RAM disk store and checked byte-identical. Tracker played
  it, 28 s in, with `MEMPLAY A` on its display
  (`docs/muswire/shots/mega-mem-2-playing.png`). B loaded under the bar
  (`Loading 27K of 59K`). Closing Music Wire unmounted the store. The 879K
  song was refused with `Too big to play from memory`, and a store holding
  someone else's file got `The RAM disk is full`, with no fetch in either
  case. *The row still reports 8 failures there, none of them the
  product's:*
  - The four "Tracker did not load" lines come from the row reading
    `trk_modseg` as 0 and the same unreadable title bytes each time, while
    the screen shows the module playing. Why that read goes wrong under
    kern_mega isn't known yet; step 7's read of the same symbol passes.
  - The B: lines (step 7's volume and the host-side `B: holds []`) and step
    16 fail the same way on origin/main's own row
    (`~/Repos/os8088-mwdesk`, 135 s, 1 failure). Under kern_mega the
    86Box launcher does not boot the row's patched RUNDIR disks, so neither
    the B: image nor the renamed driver is the one the row checks.
  *XT (2026-12-19), the owner on 86Box: IBM XT, 8088 at 4.77 MHz, 640 KB,
  NE1000 on slirp, Sound Blaster 2.0.* Lists and songs came, but a
  download stopped part way with `Music Wire stopped answering`. Cause:
  asked to close, Cloudflare's edge sends its FIN as soon as the body is
  out and resets the socket about 8.5 s later. The host socket under slirp
  had the whole module by then, and slirp answers the reset by dropping the
  guest's connection with the undelivered tail. A fast guest drains in time
  and a slow one does not. Fixed by asking `Connection: keep-alive`
  (§147.2): the edge then waits for the machine to close. The row's host now
  plays the edge, a FIN and then a reset 0.5 s later, and failed 7 lines on
  the old request (`Music Wire stopped answering` on the 116 KB download)
  and passes on the new one (143 s). Still open: the owner's rerun on the
  XT.

## 3. Verification schedule

Host builds and fast checks while building; then the soak rows `muswire`,
`muslink`, `thewire`, `thewirexms`, the RAM disk rows, and `make test-full`
once at the end; `make budget-check`; the orphan sweep.
