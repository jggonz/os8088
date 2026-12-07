# Size pass vsp1: d-vesa (VESA.DRV, both arms)

Branch `vsp1-d-vesa`, cut from `15e31dc81` (the brief) on the base
`5a9028e81`. Brief: [BRIEF.md](BRIEF.md). The driver's third size pass after
driver size passes 1 and 2 (`docs/plans/completed/dsp1/vesa.md`,
`dsp2/RECORD.md`), and the first since the VESA/MCGA work added `vx_fsx`,
`vx_dac16v`, `vxp_blitp`, the split pair, the bank self-check and kern_mega's
per-chip arm.

Two commits, the second revertable alone:

* `77cf573e4` - the bodies, the attach region and the mega arm's chip code;
* `b5a8aa44e` - protected-mode code is the kern_mega arm's alone (SPEC.md
  20.18). A policy reading as much as a size item: see TAKEN 16.

## BASE AND TIP

Assembled, `tools/os88drv.py --compress-if=lz4` (what `make` runs; `make`'s
own lines agree). "bin" is the assembled image, `OS88_DRV_SIZE`, which is the
heap claim's content; "image" is what `mods.py` reports - the file before
packing, its trailing zeros stripped DOWN TO THE CLAIM'S 512-byte RUNG
(os88drv.py, `DRV_RUNG`), so on this driver it sits within 16 bytes of the
rung whatever the code does and is not a measure of the code.

| arm | | base | after `77cf573e4` | tip | delta |
|---|---|---:|---:|---:|---:|
| shipped `build/vesa.drv` | bin | 8,084 | 7,985 | **7,890** | **-194** |
| | image (`mods.py`) | 7,684 | 7,681 | 7,682 | -2 |
| | **packed** | 4,173 | 4,090 | **3,999** | **-174** |
| | claim (512 rungs) | 8,192 | 8,192 | 8,192 | 0 |
| kern_mega's arm `build/megak/vesa.drv` | bin | 9,118 | 8,777 | **8,777** | **-341** |
| | image (`mods.py`) | 8,718 | 8,713 | 8,713 | -5 |
| | **packed** | 5,099 | 5,002 | **5,002** | **-97** |
| | claim | 9,216 | 9,216 | 9,216 | 0 (now 73 bytes above the 8,704 rung) |
| `VXNOBANK=1` knob arm | bin / packed | 9,118 / 4,849 | | 8,777 / 4,760 | -341 / -89 |

**Disks** (`disks.py`, base `base-disks.txt` against the tip build): VESA.DRV
9 -> 8 clusters of 512 bytes and 5 -> 4 of 1KB, so **-1 cluster** on
`os8088.img`, `os8088-120.img`, `os8088-720.img`, `setup.img`,
`setup-120.img`, `setup-720.img` and the four `debug-*` disks; every other
image unchanged. kern_mega's disks unchanged (5,099 and 5,002 are both 10
clusters of 512 and 5 of 1KB).

**Kernels**: no kernel file touched. `make` (fast tier: 59 passed, 1 skipped)
green at both commits; `make mega` builds every kern_mega artefact and stops
at `os88megaseg` reading **3,394** - the base's own figure, not this
branch's (BRIEF section 1).

## TAKEN

Measured one at a time in the order taken, each against the state before it
(shipped packed / mega packed; bin is the same on both arms unless said).
Every item was judged PACKED first; the three that packed larger are REFUSED
below.

| # | item | bin | packed shipped / mega | speed |
|---|---|---:|---:|---|
| 1 | `vx_x`, `vx_y` and `vx_bpp` ARE `vx_tab`'s `VXS_X`, `VXS_Y`, `VXS_BPP` (labels inside the attach answer; `vx_publish` wrote both copies alike, the kernel reads the answer once). `%error` pins the offsets | -14 | -9 / -9 | 3 stores fewer a pick |
| 2 | The arrow's cell stored ONCE: `vx_curcell` stores `vx_cx..vx_ch` only on success (it wrote x/y before the off-display test), so they are also the save-under's cell; `vx_cursave`'s copy into `vx_scx..vx_sch` and those four words gone | -32 | -34 / -33 | faster: 8 moves fewer a cursor put |
| 3 | `vx_fsx`'s two exits share their pops (`db 0A8h` over the `stc`, `vx_info`'s idiom) | -4 | -2 / -5 | cold |
| 4 | `vx_sr_setup`'s one-plane test: `[vx_one]` stored from AL on both arms | -3 | -1 / 0 | faster (16 bytes a full-depth path against 18) |
| 5 | `VX_ICON`'s seven kernel cells copied with `movsw`/`lodsw` into `vx_iww..vx_ip2` (order pinned by `%error`) | -25 | -23 / -19 | neutral: 356 against 359 cycles on an 8088 (counted), faster on a 286 |
| 6 | `VX_PAT`: the row's pattern byte rotated once so bit 7 is the first pixel, then `rol dh,1` a pixel - where a `shr` built the bit's mask every pixel | -11 | -5 / -5 | FASTER: ~70 cycles a pixel fewer; the row's `rol dh,cl` is the shift the first pixel paid before |
| 7 | `VX_GRAY`: the colour decided once a row (`(x+y)&1`, `dec`, `and 15`) and flipped with `xor al,15` a pixel; x kept on the stack for the row | -5 | -2 / -3 | FASTER: ~50 cycles a pixel; a 1-pixel row ~44 against ~66 |
| 8 | `VX_FONTCHAR`: the ink loaded only for an ink pixel, x kept on the stack for the row (no push/pop a pixel) | -2 | -3 / -3 | FASTER: -27 cycles an ink pixel, a blank row identical |
| 9 | `VX_FONTRUN`: a dead `xor bh,bh` (BH is 0 from the first lookup; AL is a colour) | -2 | -2 / -2 | faster |
| 10 | `vx_offer`: XRES read once | 0 (once region) | -2 / -2 | attach |
| 11 | mega: `vx_bkchk`'s `vx_chtab` row by `mul` | -7 | - / -7 | cold |
| 12 | mega: `vx_m64r`'s two weighted pairs through one local `.pair` (same port order) | -5 | - / -3 | cold (the reader only proves) |
| 13 | **The `4F00h` buffer leaves the once region** (`vx_vbe equ vx_rowbuf - 488`: `vx_patbuf`, `vx_pal16`, `vx_cursave_b`, `vx_modes` and the bounce's first 24 bytes, each written before it is read and none live during `4F00h`; it ends under the list's copy, whose source may lie inside it - both pinned by `%error`). The region is now the attach code and the 898-byte stack it becomes, so **kern_mega's arm's `VX_STK` 1,128 -> 898**: its 288-byte `vx_ident` no longer lengthens it. `4F00h` gets 2,024 bytes of the bounce for its stack (more than the 1,662 every `4F01h` gets, which is unchanged); the post-attach stack is 898 on both arms as before. At 8bpp `vx_pal16` now holds `4F00h`'s bytes instead of zeros: it is read only at 16bpp, and every 16bpp publish builds it (`vx_mkpal`) | mega -230, shipped 0 | 0 / **+2** | attach |
| 14 | mega: `vx_ident`'s five Trident IDs by `repne scasb` over a 5-byte table (the `cld` moved ahead of the call; DI was free) | 0 (once region) | - / -8 | attach |
| 15 | `vx_b1adp`, a byte nothing reads | -1 | 0 / 0 | - |
| 16 | **(`b5a8aa44e`) The shipped image assembles no protected-mode code**: `VXV_PM` and `vx_pm`, the selector twin and `vx_dsel` in `vx_prim` (DS is CS), the dispi port in `vx_setwin`, `vx_int10`'s protected-mode test, `vx_dispi`. The shipped image is never on a kern_mega disk (`$(MEGADRIVERS)` substitutes the arm); it now refuses `VXV_PM` as an image that predates the verb does, so a kern_mega handed it keeps the VGA - "refuse the one tier", CLAUDE.md's rule for a shipped build on kern_mega. kern_big and kern_emu never send the verb. Where a selector would have been loaded, `VXOURS sreg, reg` loads CS through a scratch register (one byte shorter than the old load and faster than it on every CPU; a `push cs / pop` form was 6 bytes smaller still and 3 cycles slower a window switch on a 286, so not taken). SPEC.md 120.3.4 says so | shipped -95, mega 0 (byte-identical) | -91 / 0 | FASTER: `vx_prim` loses `test`/`jz`/`add`/the store every primitive (~39 cycles on an 8088, ~13 on a 286); `vx_int10` a compare |

Items 13 and 14 are one change to the mega arm's attach region: together
-230 bin, -6 packed; 13 alone measured +2 packed (an LZ4 parse shift) and is
taken with 14 on the grounds that the region's change is one change - say so
if the coordinator reads the rule per line.

**Equivalence** - by two unicorn A/B harnesses, base image against tip image
on the same model, kept at `/tmp/vsp1/d-vesa/h/` (not rows; scratch):
`diff.py` runs every changed body through `vx_prim` the way the kernel's hook
does - FILL, GRAY, PAT, SAVE, RESTORE with and without a sub-rect, FONTCHAR,
ICON, the arrow's put/move/get sequence including an off-display move and a
double get, FONTRUN and SCROLL - on a banked model card at 8 and 16bpp,
granularity 64/32/16/4/1KB and strides that put a window edge mid-row, both
arms, 12-60 random cases a configuration, comparing the card's whole memory,
the kernel's cells, the save-under, the driver's state and every register the
body hands back. `att.py` runs `vx_attach` on both arms against a model BIOS
(lists with modes accepted and refused, a 1.x BIOS whose list lies INSIDE the
`4F00h` block) and a port model of Cirrus, Trident, S3, ET4000, Mach64 and a
plain VGA, comparing every port access in order, the chip found, the records,
the attach answer and the registers; then PICK, NEXT, INFO and FSX over the
result; `vx_bkchk` per chip at two granularities, split and not; and
`vx_m64r` on 300 random port values. All green at the tip; a deliberate
break (`xor al,14` in VX_GRAY) goes red. `tools/stkbalance.py`: 0 unbalanced
paths, base and tip.

## REFUSED

* **`vx_geom`'s second `[vx_bpsl]` through `xchg ax,cx`**: -2 bin, **+5
  packed** (the repeated `mov ax,[vx_bpsl] / stosw / xor ax,ax` was an LZ4
  match).
* **VX_BLITD: one depth test a row** (SI and CX doubled under one compare):
  -7 bin and ~21 cycles a row FASTER, but **+5 packed** shipped, +5 mega -
  the removed `cmp byte [vx_bpp],8 / je / add cx,cx` is a match for the same
  three lines in save, restore and scroll. Worth re-measuring after any other
  change to those bodies.
* **mega: one indexed-read helper for the three cold readers**
  (`vx_clr`/`vx_tsr`/`vx_s3r`): -10 bin, **+23 packed** - the readers'
  repetition is what LZ4 was compressing.
* **`vx_dac16` generated at attach** (37 bytes in the once region's pad, the
  table becoming zero state): 0 bin, **+15 packed** shipped, +21 mega. dsp1
  refused it for code; it now refuses on disk.
* **mega: `vx_ident` moved into the `vx_cursave_b`/`vx_modes` buffers**
  instead of item 13: the same -230 bin but **+8 packed** (a code island in
  zeros), and the shipped arm +7 when the buffers moved. Superseded by 13.
* **`vx_prim`'s dispatch as `call .go` / `push word [vx_jt+bx]` / `ret`**:
  -4 bin (and `vx_tgt`), neutral on an 8088 (72 against 71 cycles) but
  slower on a 386.
* **`push cs / pop ds` in `vx_prim`** (shipped): -2 bin, slower on every CPU.
* **A dispatch table in `vx_entry`** for VXV 40h-46h: larger (the verbs keep
  AL for VXV_DAC16's "preserves every register", so the table needs a
  second register and a state word).
* **dsp1's shared clip prologue for VX_BLIT4/VX_BLITD** (~45): still a
  call/ret a primitive, and the wallpaper calls VX_BLITD once a row.

## DEFERRED (the next pass's list)

1. **kern_mega's arm is 73 bytes above the 8,704 rung** (bin 8,777): 73
   more is 512 bytes off its claim on every kern_mega VESA machine. Not a
   design input; the places left: the cold bank proof (`vx_bkchk`,
   `vx_bkone`, `vx_bkbios`, ~20), the readers' helper if LZ4 ever stops
   charging for it (-10 bin), `vx_tvp`/`vx_clp`'s GDC reads (~4).
2. **`VX_BLITD`'s one depth test a row** (REFUSED above on packing alone):
   -7 bin and faster; retry it with the next change to save/restore/scroll.
3. **VX_FONTCHAR's blank rows**: a row whose masked byte is 0 still calls
   `vx_skip` eight times; skipping the row is much faster but changes which
   window is current afterwards (not the picture) - an equivalence argument
   to make, est. +/-4 bytes.
4. **VX_FONTRUN's per-cell `mov si,[vx_x] / sub si,8`** hoisted to once a
   run: +4 bytes, faster - a speed item, not a size one.
5. **Two pointer words nothing in the driver reads**: `vx_p_kind`
   (`VXB_KIND`) and `vx_p_cfgve` (`VXB_CFGVE`): 4 bytes of the driver's state
   and 4 of the kernel's `vx_blk` (`.boot3`, transient). The VXB layout is
   kernel-internal (both sides in one commit, k-vid's `vidext.inc` and this
   file) but moving it needs `VX_ABI_VER` stepped so a stale driver is
   refused - small for what it costs.
6. **The arrow's save/restore loops** through `vx_rowread`/`vx_rowcopy`
   (~-24, faster): dsp1 refused it for 6 bytes of depth on the mouse ISR's
   stack; still refused for that reason, listed because the bytes are there.
7. **`vx_info`'s two `sub ax,vx_modes / shr ax,cl`**, `vx_next`'s and
   `vx_find`'s walks - cold, a few bytes each, all LZ4-sensitive.

## WANTS THE OWNER

* **`VX_STK` 898 -> 768**, dsp1's item, still open: -130 bin on both arms
  (shipped 7,890 -> 7,760; mega 8,777 -> 8,647, **under the 8,704 rung**:
  -512 of claim on kern_mega). With `4F00h`'s buffer gone the region's code
  is 328 bytes shipped and 614 mega, under either figure; it is the int 10h
  stack's headroom that is the question, and SPEC.md 120.3.4 documents 768
  as what the probe's buffers gave before dsp1.
* **`vx_offer` refusing a mode the class byte cannot name** (dsp1's, ~+6):
  unchanged, still the owner's.
* **Item 16 is a reading of SPEC.md 20.18 that the coordinator may want the
  owner to confirm**: the shipped image no longer draws in protected mode if
  a kern_mega is ever handed it (it keeps the VGA instead). It is commit
  `b5a8aa44e` alone; reverting it costs 91 packed bytes.

## WANTS AN ABI BREAK

None. (`vxabi.inc` untouched; DEFERRED 5 is a kernel-internal layout move
with a `VX_ABI_VER` step, not an SDK change.)

## CROSS-FILE

* **k-vid** (`kernel/vidext.inc`): `vx_blk`'s `VXB_KIND` and `VXB_CFGVE`
  words feed nothing in the driver (DEFERRED 5): -4 bytes of `.boot3`. The
  kernel's `vx_boot_x` sends `VXV_PM` only under `%ifdef KERN_MEGA`, so item
  16 needs no kernel change.
* **k-core** (`kernel/driver.inc`): `DRVM_IMG_VESA equ 16` (the Drivers
  page's ceil(vesa.drv/512)) is still right at 16 granules; no edit.
* `vx_info`'s record path does not keep BX, against its own header ("BX is
  kept"): `vx_encode` spends it. Both callers (`hiber.inc`'s `hbm_vxchk`,
  `ctrl.inc`'s `cp_vid_vxcall`) re-establish or save BX, so nothing breaks;
  the header is what is wrong (DEFECTS FOUND).

## ROWS TO RUN (named, not run)

* kern_big: `vesa`, `vesa8`, `vesacp`, `vesafc`, `vesatick`, `vesaext`,
  `vesaext2`, `vesashut`, `vesablitd`, `vesablitp`, `vesablit4`,
  `vesaclip`, `vesafsx`, `vesafsx8`, `vesatrk`, `vesapref`, `vesagrow`,
  `vesagor`, `vesasu`, `vesamenu2`, `vesakbd`, `vesahiber`, `vesados`,
  `vesafaces`, `vesasplit`, `vesabench`, `vesa360`, `walldepth`,
  `win16vesa`, `mixervesa`, `boratypevesa800`, `boratypevesa1024`;
* kern_mega: every `mega-vesa*` in `tests/megaport.txt` (`mega-vesa`,
  `-vesa8`, `-vesacp`, `-vesafc`, `-vesablitp`, `-vesaclip`, `-vesafsx8`,
  `-vesafaces`, `-vesagrow`, `-vesapref`, `-vesasu`, `-vesagor`,
  `-win16vesa`, `-vesablit4`, `-vesafsx`, `-vesashut`, `-vesakbd`,
  `-vesatick`, `-vesados`) and the bank arm: `megabank`, `megabank8`,
  `megabank-trident`, `-tvga9000`, `-tgui`, `-s3`, `-w32`, `-mach64`,
  `-attach` (item 13's attach region, item 14's identification, items 11-12);
* `vesamodel` (unicorn: `vx_offer`, the split pair, BLITP, BLITD, the rows
  and the class cycle on the shipped image - item 1 moved `vx_x`/`vx_y`,
  which it pokes by map symbol, and they are still in the map).

## DEFECTS FOUND

* `vx_info` (VXV_INFO) for a RECORD returns BX = an address inside the class
  tables, though its header says BX is kept. Harmless today (both callers
  restore BX); fixing the header is free, keeping BX costs a push/pop.
* No other; the base's bodies agreed with the tip's on every case the
  harnesses ran.
