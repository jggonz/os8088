# kern_mega size pass 3: the coordinator's record

Branch `claude/mega-size-pass-ncei1j`, base `33356f648`; the brief is
`BRIEF.md` (`1246e1a31`), and each agent's note beside it is the authority on
its own items. This file is the merged figure, what the merge and the final
pass changed, what ran, and what is waiting on the owner. The owner's words:
*"on mega, ram is ram; dig into all components; no exact target; even small
wins add up; wins on big/small accepted; NOT an ABI-breaking run."* No ABI
moved (`tools/abi.lock.json` untouched).

## BASE AND TIP (assembled, `tools/kernsize.py --json`, `os88rdiff` at one build number)

| kern_mega | base `33356f648` | tip | delta |
|---|---:|---:|---:|
| `.text` | 45,231 | 45,005 | **-226** |
| `.bss` | 5,217 | 5,213 | -4 |
| `.lowbss` | 5,602 | 5,600 | -2 |
| `.vgabuf` | 336 | 336 | 0 |
| `.cold` (above 1MB) | 52,576 | 50,138 | **-2,438** |
| `.mega` that PERSISTS (above 1MB; `MEGA_SIZE`) | 24,848 | 21,558 | **-3,290** |
| **resident, every section a byte is kept in** | | | **≈ -5,960** |
| `.boot3` (transient) | 6,689 | 6,625 | -64 |
| `.ovl` | 3,274 | 3,270 | -4 |
| **`KERN_SIZE` at boot** | **141,312** | **135,680** | **-5,632** |
| `MEGA_CODE_KB` (1KB pool granules) | 78 | 72 | **-6: 6KB more pool above 1MB** |
| `MEGA_RESIDENT` (conventional after the switch) | 61,952 | 61,952 | 0 (6,144 spare of 68,096) |
| `tests/megaseg.txt` | 3,763 | 3,474 | -289 |

The `.mega` figure is what persists: bootonce moved boot-once code into an
INIT TAIL (`kernel/megainit.inc`) at `.mega`'s end, under the park's scratch,
which the scratch overwrites from the first DOS trip on.

**Module images on kern_mega** (assembled, `os88rdiff` sections): CTRL -49,
FORMAT -43, `.modg` -114, HIBER -384, `.modj` -240, `.modk` -14, DISKOPS
-344, `.modn` -248, `.modq` -48, `.mods` -86, `.modu` -167, WIN95 -25,
`.modx` -11 = **-1,773**; KEYBOARD.DRV -48 and HDDTOOL.DRV -5 (drivers);
CPWIDE.DRV **-276 on top of the owner's round** (29,190 -> 28,914; with the
round, 31,718 -> 28,914). Packed files move by less (lz4), and none grew a
cluster on any geometry.

**kern_big and kern_emu**: `.cold` -14, `.ovl` -4, `.boot3` -6, every
resident section otherwise identical; modules -23 CTRL, -22 FORMAT, -114,
-48 HIBER, -5, -12 DISKOPS, -50, -20, -112, -12 WIN95, -2. **kern_small**:
`.cold` -13, `.ovl` -4, `.boot3` -8; modules -1, -14, -20, -26. No kernel grew
in any section.

## WHO TOOK WHAT (each note itemises)

| agent | kern_mega | elsewhere |
|---|---|---|
| pmmem | -276 (pool, LDT allocator, tail; `mx_lcopy` faster) | |
| pmsvc | -446, `KERN_SIZE` -512 (doors, `mega_gpw`, `mega_strfix`) | |
| pmfd | -356 (`.text` -36, `.mega` -320) | |
| megados | -368 resident, `.boot3` -27 | HIBER -103 |
| pmclaim | -472 (`.mega` -464) | |
| pmsw | -332; `mega_k09` -88 and faster | |
| bootonce | -1,688 persisting, `KERN_SIZE` -1,536, `MEGA_CODE_KB` -1 (the init tail, the bootstrap GDT) | |
| shmem | -324 (`.cold` -294) | big/small/emu `.cold` -8/-9 |
| shdisk | `.cold` -316 | |
| shdiskw | `.cold` -505, `.bss` -4 | big/small/emu `.cold` -5 |
| shvid | -568 (`font_run_x` 260 clocks faster a run) | |
| modctrl | images -263 | big/emu -175, small -43 |
| moddisk | images -1,126 | big/emu -191, small -14 |
| modcpw | CPWIDE -260 (CPWIDE.DAT without a header, 16-byte records), kept ON TOP of the owner's `elendilon` round (the owner's icon encoding wins: the planar path rests on it) | big/emu the same |
| xdisk | -173; module images -148, files -89 | |
| x286 | -2 resident, `.boot3` -15; KEYBOARD.DRV -48; the 286 audit (638 sites) | big/emu/small `.ovl` -4 |
| xmega | -161 persisting, `KERN_SIZE` -512; modules -102 | small modules |
| fix8088 | +12 module bytes, `.text` -20/`.cold` +12: kern_mega runs on an 8088 again (below) | identical |
| fixxm | `.mega` -8 (the final-pass defect, below) | |

## THE 8088 FALLBACK (the owner: "fix it so it still works")

x286's audit found kern_mega could not boot on an 8086-class CPU at all, and
the base `33356f648` hung at "Loading Kernel 89%" on MartyPC's 8088 exactly as
the tip did - pre-existing, not this pass's. fix8088 fixed D1 (`api_far`), D2
(`PUSH_KCODE`, every boot), D3/D3b (`MEGA_PCALL`/`MEGA_PCALLC`, as the owner's
SHARED HELPER `mega_pcallw`: +8 clocks a package callback on a 286), D5
(`dskw_hiseg`), and two the boot revealed: D7 (`kbm_isr` read the 8042 on an
XT's 8255, dropping most keys) and D8 (`dskw_norm`'s granule rounding refused
packed reads in real mode, so the wallpaper gallery was empty). x286 fixed D4
(KEYBOARD.DRV's SMSW - POP CS on an 8088 - on every key). On the 8088: the
desktop, the "No PM: 8086-class CPU" toast, a package, a file, the keyboard
layout, the Control Panel, Wallpaper, Sticky Apps; Hibernate on an XT with a
hard disk. **`mega8088`** (soak) is the row: red, naming the hang, with D2 put
back. D6 (`osapi_vol_fence`) stays latent - packages are trusted.

## WHAT THE FINAL PASS FOUND AND FIXED

* **`megaxmove` (pmclaim's)**: `mega_segaim`'s shared unwind ended with
  `add sp, 2` AFTER the refusal's `stc`, so every SEG_AIM refusal answered
  CF = 0; `mega_seglow` (SEG_LOW) had the same shape. Both fixed at -4 each;
  MEGAXM gained step 66 for SEG_LOW; red on purpose for each.
* **`toast`**: CPSTAGEN's arm hid drv_errstg's TOASTSTR table from t_toast's
  one level of expansion - spelled out, same bytes.
* **`seg0`**: a false site (AX = 0 is `mega_hzaim`'s argument; the call
  returns the selector ES takes) - registered with that reason.
* **`kernmods`**: `megainit.inc` was included under `%ifdef KERN_MEGA`, so
  kernsize's per-module markers vanished on kern_big - it guards itself now,
  as `mega.inc` does.
* **`buildmatrix` (NOVIDEXT=1)**: PRE-EXISTING at the base (#411's `wl_vesa`
  named `vx_ep` unguarded) - put behind `VID_EXT`, every shipped routine
  unchanged.

**wallimp, fixed after the pass.** A stale expectation in the row, not a
drawing defect. Bisected over the CPWIDE round: green at `ed8cd6e81`, red at
`aa5e2ff1e` ("every Display, Theme and Wallpaper text run starts on a byte"),
which widened the gallery group from 286 to 294 so that each card's label
starts on a byte. That moved the Preview group to L + 302 = 431, as SPEC.md
136.7.2 says, and the centred monitor moved 4px right. Screenshots of the
monitor at both commits, cropped and zoomed, show the same picture: the same
tile, menu bar and window, only 4px further right at the tip. The row's
`wide_preview_bad` still used the old left of 423 (`mx = 423 + (cw - 543) // 2`),
so it compared the screen 4px off and counted 2,554 to 2,712 misses. It now
derives the left from L + 302 the way `cpl_geo` does. No kernel or CPWIDE
byte changed, and modcpw, xdisk and xmega are not involved. Green at the tip
on both arms (VGA wide, CGA compact). Red on purpose twice: with `cpl_lv`
made to refuse (None's ground in the monitor, 4,300 and 4,335 bad px) and
against the pre-round tree, where the monitor really is 4px left (2,518 and
2,675). The neighbours `cpwide`, `wall360`, `wallbrowse`, `wallimpxt`,
`walljit` and `wamono` passed. `deskwall` is still red, as it was at the base
(listed below).

## ROWS RUN (once, after the last batch)

* The fast tier on every gate.
* **Scoped soak**: the union of every row the notes named plus `mega8088`,
  364 rows, `build/soak/20261205-104313` at `3640a7fe2`: 333 ok, 31 FAIL.
  Bochs, DOSBox, 86Box, the C toolchain, rgbds, the Win16 fixtures,
  PicoMEM's host library and QEMU 9 were installed first, so **no row skipped**.
* **The 31, A/B'd**: re-run at the tip after the fixes above, and the 26
  still red re-run at the BASE `33356f648`: **25 are red at the base too**
  (pre-existing, below). The one that was green at the base, `wallimp`, is red
  at `d7793edb8` - the owner's `elendilon` CPWIDE round, before this pass
  merged it - so it is that round's, not this pass's.
* **`test-full`**: 83 passed, 0 failed, 1 skipped.
* `make budget-check`: every budget met. `tests/megaseg.txt` ratcheted.

### Red at the base `33356f648` as well (not this pass's)

`mega-kbdlayouttext-vga` (and `kbdlayouttext-vga`), `mega-kbdlayouthiber`,
`kbdlayouthiber`, `fdlgchoose`, `fdlgchsmall`, `fdlggrey`, `fdlgsmall`,
`mega-cpnames`, `cpnames`, `cpnameshdd`, `fcproom`, `regrowshed`,
`lzload-lz4`, `lzship`, `rdcz`, `dockmark`, `mega-dockmark`, `mega-hddcp`,
`modstr`, `assocwake`, `ldcost`, `deskwall`, `stikmovecga`, `czseq`,
`czseqnone`. Most share two shapes: a window that now opens over the drive
icons (`open_drive` refuses a covered zone), and disks a few clusters too full
for what the row puts on them. Both are older than this pass and want their
own look.

## WANTS THE OWNER

1. ~~**`wallimp` red on `elendilon`'s CPWIDE round** (`d7793edb8`): the wide
   page's monitor preview of an imported tile differs by 2,554 px.~~ Fixed
   after the pass: the row read the monitor 4px left (see "wallimp, fixed
   after the pass" above).
2. **pmclaim**: `mega_subsegf` through `mega_dfind` (-25 `.mega`), which also
   fixes a latent defect - OSAPI_MEM_SUBSEG can answer another program's
   window or handle descriptor at the same base and limit. Behaviour change,
   so not taken.
   **TAKEN** (owner-approved, agent `subseg`): -54 `.mega`, SPEC.md 50.3.6;
   `megaxmove` step 68 red before, green after (pmclaim.md TAKEN 14).
3. **megados**: W7's "header shrunk in both places" check never runs - make
   it live (0 bytes, or -5)? **TAKEN** (owner-approved, the smaller form,
   agent `w7`): `.modh` (HIBER.DRV, kern_mega) **-7**, every other section
   and kernel identical; red on purpose under Bochs - a header shrunk in
   both places, at the stub and by W7's Ctrl-Alt-Del, is refused at the
   fix and restored short into a `#GP` at the base (megados.md TAKEN 19).
   `mega_parkcap` needs nothing: the owner gated it behind MEGADIAG=1 in
   pass 2 (msp2 SUMMARY), and megados.md's question was stale.
4. **moddisk**: a near door per module (~-600 images for ~+430 packed
   files). **Owner: no** - at that rate the disk is worth more.
5. **pmfd**: 9-sector media read CMOS per call rather than caching it (veto
   costs 9 bytes back). **Kept**: about 2 us (two CMOS I/O cycles) per
   360KB/720KB transfer against a ~400 ms int 13h, on a path pmfd made
   ~17 us faster overall.
6. **xmega**: may a door body hand back a different ZF where only CF is
   documented (-1)? **Owner: later, if it is worth its size.**

## WATCH

* `kernsize`'s kern_big step line read 185 -> 186 at the bless: against the
  STORED baseline, which predated this pass's base. Base and tip both
  assemble kern_big `KERN_SIZE` 95,232.
* `kernsize --build build/smallk` does not assemble (kernel/cpw...), at the
  base as at the tip; the small figures here are the map's.
