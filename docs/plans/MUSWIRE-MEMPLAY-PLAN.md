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

- [ ] **M1 Play plays from memory.** With ETHER.DRV up and RAMDISK.DRV not
  loaded, Play on a store song loads RAMDISK.DRV, mounts a store, fetches the
  song there with the progress bar and `Loading NNK of MMK`, and Tracker
  plays it. No file appears on A: or B:. *Evidence:* the `muswire` row
  asserts Tracker loaded the module, the store holds it byte-identical, and
  B:'s directory is unchanged; a VGA screenshot.
- [ ] **M2 One song at a time.** Playing a second song deletes the first from
  the store; playing the same song again fetches nothing. *Evidence:* the
  row's request log and a host read of the store's directory via guest
  memory or the RAM disk's listing.
- [ ] **M3 Download still saves.** Download... opens the Save chooser,
  writes the chosen disk and does not open Tracker; Play of that song then
  opens it from the disk. *Evidence:* the row's existing download
  assertions; Tracker not started by Download.
- [ ] **M4 Refusals say what to do.** Too big for memory, RAM disk full and
  no RAMDISK.DRV each give their toast and LCD line and leave nothing
  behind. *Evidence:* `MUSWIRE_BREAK` or fixture-sized songs forcing each.
- [ ] **M5 Close gives the memory back.** Closing Music Wire deletes its song
  and unmounts a store it mounted; a store it did not mount, or one holding
  another file, stays. *Evidence:* the row reads RDPV state (desktop zone
  gone, heap back) after close; a store with a user file survives.
- [ ] **M6 RDPV_UNMOUNT.** The verb unmounts an empty store and refuses one
  holding a file. *Evidence:* the RAM disk's existing rows (`ramdisk*`,
  `wireload*`) green; RAMDISK.DRV under `DRVM_IMG_RAM`; disk cluster counts.
- [ ] **M7 XT and kern_mega.** The XT (MartyPC or 86Box) plays a song from
  memory; kern_mega passes the row on 86Box. *Evidence:* timings, the
  kern_mega log.

## 3. Verification schedule

Host builds and fast checks while building; then the soak rows `muswire`,
`muslink`, `thewire`, `thewirexms`, the RAM disk rows, and `make test-full`
once at the end; `make budget-check`; the orphan sweep.
