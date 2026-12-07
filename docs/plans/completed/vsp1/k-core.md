# vsp1 / k-core - the resident core: kernel.asm, the heap, modules, drivers' resident half, the boot-once sections

Size pass vsp1, agent `k-core` (RESIDENT). Files: `kernel/kernel.asm`,
`memory.inc`, `mod.inc`, `instance.inc`, `sched.inc`, `apps.inc`,
`driver.inc` outside its module sections, `loader.inc`, `xmem.inc`,
`keyboard.inc` outside `.modq`, and the boot-once sections wherever they
sit (`boot/`, `boot3.inc`, `.boot2`, `.boot3`, `.ovl`). Branch
`vsp1-k-core`, base `15e31dc81` (= `5a9028e81` in code).

## BASE AND TIP

Measured ASSEMBLED: `tools/os88rdiff.py kernel 15e31dc81 . [-D ...]` (same
build number both sides) and `/home/user/vc-logs/vsp1/secs.py` on the tip.

| kernel | section | base | tip | delta |
|---|---|---:|---:|---:|
| kern_mega | `.text` | 45,330 | 45,318 | **-12** |
| kern_mega | `.cold` | 50,198 | 50,118 | **-80** |
| kern_mega | `.boot3` (rdiff; kernsize 6,705 -> 6,689) | 6,248 | 6,239 | -9 |
| kern_mega | `.bss`, `.lowbss`, `.vgabuf`, `.mega`, `.boot2`, `.ovl` | | | 0 |
| kern_mega | **resident** | | | **-92** |
| kern_mega | `KERN_SIZE` at boot | 135,680 | **135,168** | -512 (a step back) |
| kern_mega | footprint after the switch (`mres`) | 61,952 | 61,952 | 0 |
| kern_mega | **`tests/megaseg.txt` overhead** (`make mega`'s gate) | 3,394 (RED) | **3,382** (= the allowance: GREEN) | -12 |
| kern_big | `.cold` | 37,396 | 37,394 | **-2** |
| kern_big | `.boot3` (rdiff; kernsize 8,448 -> 8,432) | 7,996 | 7,981 | -15 |
| kern_big | `.text`, `.bss`, `.vga`, `.lowbss`, `.boot2`, `.ovl` | | | 0 |
| kern_emu | `.cold` / `.boot3` (os88rdiff; `make emu` is red at the base, DEFECTS) | 37,260 / 8,086 | 37,258 / 8,071 | -2 / -15 |
| kern_small | everything | | | 0 (os88rdiff: 2,642 same) |
| CTRL.DRV image (`.modu`), big / emu / mega | 15,476 / 15,441 / 15,697 | | | -1 each |

kern_big's `KERN_SIZE` stays 95,744 (the -2 resident falls into its pad);
kern_small is byte-identical. CTRL.DRV ships unpacked at the base, so its
file moves by the image's byte (m-ctrl's measure if it packs it).

**Hot parity**: kern_big and kern_small by `t_hotpar` (the fast tier,
green at the big tip); kern_mega by `os88rdiff --hot-file` with the union of
`t_hotpar`'s two lists - every hot routine kern_mega assembles is `same` at
an EVEN shift (`gfx_blit1_x` +0, `dsk_xfer`/`dsk_runcap`/`dsk_next_clus_x`/
`lz_decomp_x` -60, `font_run`/`mou_isr`/`sch_isr`/`cur_move` -12;
`mega_svc`/`mega_t08` +0). The four `.vga` names have no kern_mega routine.
One PARITY pad was needed (TAKEN 13) and is counted in the figures.

## TAKEN

**The VESA/MCGA work's own code first** (rdiff-big/mega: in my files it is
`drv_hi`/`drv_hi_move`'s VID_EXT arms, `drvf_vx_call`, `drv_boot_x`'s MCGA
ink, `.boot3` +82 and `.boot2` +7):

1. **`drv_hi_move`'s VESA hook fix-up** (driver.inc, kern_mega `.cold` -1):
   `mov ax, dx / sub ax, 8 / mov [vx_ep+2], ax` -> `xchg ax, dx / ...`: DX
   is dead there (`mov dx, bx` reloads it at once), AX dead to `.out`.
2. **`vx_boot_x`'s four driver calls through `drv_call_ent`** (vidext.inc,
   but `.boot3`: kern_big/emu -9, kern_mega -12 `.boot3`): each site loaded
   `mov bp, [bx+DRVR_ENT]` and called `drv_call`; `drv_call_ent` is exactly
   that load and falls into `drv_call`, and `b3_cgo` hands BX and BP through
   untouched (KGO_PAIR's frame restores both before its `retf`).
3. **`VSW_DISP`'s `%1_disp_other`** (vidsel.inc's macro; `.boot3`'s
   `bvs_disp_other` -1 and CTRL.DRV's `vid_disp_other` -1, every GFX_VGA
   kernel): each answer loaded ahead of its test (VGA, MCGA, then CGA as the
   fall-through) instead of CGA first with a `ret` island for VGA. Same
   order of questions, same answers: VESA, VGA, MCGA, CGA.
4. **`drv_boot_x`'s CGA/MCGA ink** (driver.inc, `.boot3` -5, kern_big/emu):
   the range check and the "already 15" check were two compares; `dec al /
   cmp al, 14 / jb` takes 1..14 to the apply and sends 0, 15 and 16-up to
   the write of 15 and past the apply. Identical for every byte value.

**Then the rest of my files**:

5. **`drv_fs_hi`'s two copies are one `.mv`** (driver.inc, kern_mega
   `.cold` -7): the write's "buffer -> scratch" and the read's "scratch ->
   buffer" were each 20 bytes of `push ds/es ... rep movsb ... pop`; `.mv`
   copies one way, `xchg si, di` and a segment swap give the other (CF in
   says which: CF = 0 out of the `test` that chose the write, `stc` for the
   read), and it keeps CX, which deletes the two reloads after it. Disk
   path: one call/ret per 512 bytes beside an `int 13h` (or a driver's
   read) per 512 - far under 1%, no added disk call. Stack: 8 bytes at the
   copy, under `drv_fs_call`'s own depth, so no new peak.
6. **`mem_ringtop`'s claim walk is `mem_next`** (memory.inc, kern_mega
   `.cold` -8): it wrote the `cmp [MC_SEG], 0 / add / cmp / jb` walk out;
   `mem_next` skips the same free records, and the success `popa` moved past
   `.no` so the loop's last test falls into the refusal.
7. **`mem_own`'s kern_mega arm asks `inst_of_seg`** (memory.inc, kern_mega
   `.cold` -22): its `.hscan` was `inst_of_seg`'s walk written out (a live
   KIND_PKG record whose I_SPTR is BX, CF = 0 on the equal compare). It is
   `.text` and near-only, so `mov bp, inst_of_seg / call ct_cw_mem_disp`
   (`.cold`'s door to `spw_near`'s `call bp`), BP and DI banked. Cold: a
   package's claim.
8. **`ct_cw_mem_disp` at two `.cold` sites that far-called its body**
   (`mem_reloc_call` -2 on big/emu/mega, `drv_hi_move` -2 on mega): the
   door is the same `call KERNEL_SEG:cw_mem_disp` behind a near call, which
   reads no DS (`mem_reloc_call` has DS = the kernel's data there anyway).
9. **`ld_hisi`** (loader.inc, kern_mega `.cold` -3): `mov ax, [ld_base]`
   is `mov ax, es` (ES = [ld_base] is its entry contract) and is banked by
   a push for the free, which re-read `[ld_base]`. DX is in its clobber
   list; the `pop` leaves the call's CF.
10. **kmain's kern_mega `.lowbss` zeroing moves to `kmain_o`'s head**
    (kernel.asm, kern_mega `.text` -12, `.boot3` +12): `mega_seg0` and
    `mega_pm` are first read by `.cold` code, and none runs before
    `kmain_o`; `kmain` reads neither. A move from resident to boot-once is
    a saving on kern_mega (`.text` is conventional after the switch;
    `.boot3` is given back at `mem_unblob`).
11. **`ld_run_body_x`'s two `.cold` far calls into `.cold`** (loader.inc,
    kern_mega `.cold` -2): `mega_s2segc` and `mega_oddsegc` are `.cold`
    FAR bodies, so `COLDCALL` (push cs + near) as everywhere else. And
    `kl_boot_x`'s `call COLD_SEG:kl_control_x` likewise (keyboard.inc,
    kern_mega `.cold` -1; boot-once code, but resident `.cold`).
12. **`mem_free_rec_x`'s above-1MB region arm is `ld_hifree`** (memory.inc,
    kern_mega `.cold` -12): it wrote out `ld_hifree` (DX the base, BL the
    slot -> `mega_pkghifree`, every register kept) a second time, with the
    AX/DX banking that `ld_hifree` already does.
13. **`mod_free_row`'s above-1MB arm goes to `mem_free_x`** (mod.inc,
    kern_mega `.cold` -13, +1 PARITY pad = -12): with BX = MEM_K_MOD,
    `mem_free_x`'s own first arm (`mem_hipool`: a pool selector and a
    kernel tag) is the same `mega_hifreef` with CF = 0 out, which is what
    the arm did; `mega_hifreef` reads no BX. Asserted: MEM_K_MOD's high
    byte is at or above MEM_PG_MIN. The pad (a `nop` after the tail jump,
    never executed) keeps `dsk_xfer`, `dsk_runcap` and `dsk_next_clus_x`
    at an even shift; without it they read -61.

## REFUSED

* **`kmain_hic`'s `call COLD_SEG:kl_boot_x` as COLDCALL** (-1): tried as
  the parity fix for TAKEN 13 - it moves `gfx_blit1_x` (after it) by -1,
  so it is msp3's parity byte, as its comment says. The pad is cheaper
  than re-padding `gfx_blit1_x`.
* **`mem_regrowp`'s `mem_dsk` staging as one masked byte** (-4): written,
  then reverted - `MEM_ALIGN_CLASS` exists only under the `MEMGRAN=16`
  knob, so no shipped kernel assembles it.
* **`osapi_mem_regrow_x`'s five pushes as `pusha` + DX written into the
  frame** (-3, kern_mega, protected mode only so 286-safe): +6 bytes of a
  package's stack on a path that goes on to far-call the pool allocator.
  Wants stkwater evidence first (DEFERRED 2).
* **`kl_control_x`'s refusal codes through SKIPF2** (-2): ovlchk rule 1
  (`.cold` holds no `db`); the source already says so.
* **`osapi_img_name`'s drv_tab + ss_row + xm_row as one walk**: the three
  are not adjacent (drv_tab 913Bh, ss_row 3A15h, xm_row 08FDh).

## DEFERRED (estimates, labelled)

1. **`vid_detect`'s mono-active arm as `max(BL, BH)`** (`.boot2`, ~-1):
   `cmp bl, bh / jae / mov bl, bh` is one byte under `cmp bl, 1 / jne`; it
   differs only for BIOS answers no 1A00h BIOS should give (an active code
   below a non-zero alternate other than MDA). Needs the PS/2 BIOS tables.
2. **`osapi_mem_regrow_x` as `pusha`** (~-3 kern_mega), behind stkwater on a
   huge-claim package (RunCPM, PIXELSTEIN 3D).
3. **`mem_hrecf`'s store-then-reload of MC_RLOC** (~-1..-3 kern_mega).
4. **`inst_icon_ptr`'s row fill as `rep stosw`** (~-3, all kernels): needs
   ES = DS at entry, which DOCK.DRV's far entry may not give - read
   `dockmod.inc`'s `dkk_inst_icon_ptr` and `dock.inc` first.
5. **`ovl_cfg_load` as a label on `ovc_load`** (`.boot3` -4): the source
   says it is a plain label for `os88ovlchk`'s sake; a `jmp` would still be
   -1. Boot-once.
6. msp3/shmem's list stands: `mem_cpq_run_x`'s `jmp KERNEL_SEG:` (-1,
   ovlchk), a shared MEGA_PCALL helper (WANTS THE OWNER there), `mx_shedf`
   -> `mx_killf` (~-7), `drv_fs_hi` in a BP frame (~-22, stack).

## WANTS THE OWNER

None. No message, mode, card path, refusal or limit changed.

## WANTS AN ABI BREAK

None. `vxabi.inc` is untouched; `drv_call_ent` is a kernel-internal entry.

## CROSS-FILE

* **k-vid / coordinator - megaseg**: TAKEN 10's -12 `.text` (kmain's
  kern_mega zeroing, now `.boot3`'s) brings the overhead from 3,394 to
  3,382, exactly the allowance, so `make mega` ends green on this branch
  alone (exit 0 at the tip). `fsx.inc`'s +10 and `toast.inc`'s +2 are still
  there; whatever k-vid takes off them is margin. `tests/megaseg.txt` not
  edited.

* **k-vid**: TAKEN 2 is in `vidext.inc` and TAKEN 3 in `vidsel.inc`'s
  `VSW_DISP` macro - `.boot3`'s code, which the brief gives this agent
  (`vx_boot_x`, `bvs_disp_*`). The macro edit also moves CTRL.DRV's
  `vid_disp_other` by -1 (**m-ctrl**). `vga12.inc:7235` far-calls
  `cw_gfx_fill` from `.cold` where `ct_cw_gfx_fill` exists: -2 (k-vid).
* **k-disk**: `files.inc:7261` and `:8378` far-call `cw_mem_disp` from
  `.cold`: `call ct_cw_mem_disp` is -2 each (-4).
* **k-vid**: `fsx.inc`'s one far call of `drvf_vx_call` (4 bytes of
  `.cold` in driver.inc for it) - no change proposed; noted.

## ROWS TO RUN (named, not run)

* kern_mega, every boot (TAKEN 10, 11): `megatree`, `megapkg`, `mega8088`
  (the refused machine: kmain_o's zeroing runs before the CPU test as it
  did), `megahiber`, `megap2hiber`.
* VESA attach and the packed display (TAKEN 1, 2, 3): `vesa`, `vesa8`,
  `vesa360`, `vesaext`, `vesaext2`, `vesacp`, `vesafsx8` (the VXV_FSX
  answer), `vesahiber`, `vesashut`, `dualcheck`, `megaext`,
  `megabank-attach`, `mega-vesablitp`.
* MCGA / CGA ink (TAKEN 3, 4): `mcga`, `mcgaext`, `mcgaink`, `inktab`,
  `monoink`, `mcgahiber`.
* `drv_fs_hi` (TAKEN 5): `megahuge`, `megapxhuge`, `megapxhugez`,
  `megargw` (a high buffer through a file driver).
* `mem_ringtop` (TAKEN 6): `ringmove-audio`, `ringmove-tracker`,
  `megasndup`, `megavidring`.
* `mem_own`, `ld_hisi`, `mem_free_rec_x` (TAKEN 7, 9, 12): `megahigh`,
  `megapixel`, `megapixelship`, `megarehome`, `megaown`, `megapiclose`.
* `mod_free_row` (TAKEN 13): `megamod`, `megamodcache`, `megashed`,
  `megahiber` (modules above 1MB dropped and shed).
* `kl_boot_x` (TAKEN 11): `megakbcodes`, `megakbtrip`.
* `mem_reloc_call` (TAKEN 8): `movable`, `megashed`, `sndmove`.

## DEFECTS FOUND

* **`make emu` fails at the base, not from this branch**: `kernel.asm:9492:
  CPWIDE.DRV is over MOD_MAX_KB` under `-DKERN_EMU` (the brief's base table
  already reads "kern_emu could not measure"). No `.modv` byte and no
  `MOD_MAX_KB` moved here; os88rdiff `-D KERN_EMU` assembles both sides and
  reads only `.cold` -2, `.boot3` -15, `.modu` -1. m-cpw's (CPWIDE) or the
  coordinator's.
