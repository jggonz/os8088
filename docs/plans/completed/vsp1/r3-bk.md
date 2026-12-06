# Size pass vsp1, round 3: r3-bk

Two items the owner approved after round 2. Branch `vsp1-r3-bk`, base
`b428ff492` (round 2 merged, m-ctrl2 merged). Rules: [BRIEF.md](BRIEF.md);
item 1 is r2-move's REFUSED 1 / WANTS THE OWNER 1 ([r2-move.md](r2-move.md)),
item 2 is d-other's DEFECTS FOUND ([d-other.md](d-other.md) section 9).

**Item 1 (`vid_bk`'s VESA screen-blank arm into VESA.DRV) was BUILT,
MEASURED and NOT COMMITTED: `os88megaseg` reads 3,392, past the 3,386 the
owner approved.** The approval was sized on r2-move's reading (3,372 + 14 =
3,386); r2-big's merge has since put the base at 3,378, so the same -14 on
kern_big now reads 3,392. No claim, cluster or window moved (evidence below).
WANTS THE OWNER 1. The diff is kept whole at
`/home/user/vc-logs/vsp1/r3-bk-vxbk.patch` (applies to `b428ff492`).

**Item 2 (the joystick calibration view's stray dot) is committed**
(`005ffdafe`): fixed, and JOYSTICK.DRV is 3 bytes smaller packed.

## BASE AND TIP

Assembled (`secs.py`, `mods.py`, `disks.py` from `/home/user/vc-logs/vsp1/`,
`kernsize`, `os88megaseg`), every figure at one build number.

```
kernel         text     bss    cold     vga  lowbss  vgabuf     ovl   boot2   boot3   ksize    mres
kern_big      39792    4997   37381    2213    5358     336    2101    3271    8416   95232       -
kern_small    28883    2795   20442       0    2868       0    1484    3004    2400   56832       -
kern_emu      39967    4965   37245    2213    5358     336    2073    3267    8512   95232       -
kern_mega     45160    5220   50088       0    5600     336    3270    3163    6689  135168   61952
```

That is the base AND the committed tip: item 2 is a driver change, and no
kernel section moved. megaseg reads **3,378** at both (allowance 3,382;
`tests/megaseg.txt` not edited).

| file | | base | tip | delta |
|---|---|---:|---:|---:|
| JOYSTICK.DRV | bin (claim content) | 10,984 | **10,979** | **-5** |
| | image (`mods.py`) | 10,760 | 10,760 | 0 (stripped to the claim's rung) |
| | **packed file** | 8,433 | **8,430** | **-3** |
| | claim / `DRVM_IMG_JOY` | 22 x 512 | 22 x 512 | 0 |
| every disk (`disks.py`, build/, megak/, emuk/) | clusters | | | **0 moved** |

### Item 1 as built (not committed)

| | base | with VX_BK | delta |
|---|---:|---:|---:|
| kern_big `.text` | 39,792 | 39,778 | **-14** (`.seq` 22 -> the hook's 5, a `jmp`, a parity byte) |
| kern_emu `.text` | 39,967 | 39,953 | **-14** |
| kern_big/emu `.bss`, `.cold`, `.vga`, `.lowbss`, `.boot*`, `KERN_SIZE` | | | 0 (95,232, no rung) |
| kern_mega, every section, `mres`, `KERN_SIZE` | | | **0** (arm kept in line) |
| kern_small | | | byte-identical (no `VID_EXT`) |
| **`os88megaseg`** | **3,378** | **3,392** | **+14** - allowance 3,382, approved ceiling 3,386 |
| VESA.DRV shipped arm: bin | 7,896 | 7,919 | +23 (`vxp_bk` 20, its `vx_jt` row 2, +1 pad in the image) |
| VESA.DRV shipped arm: image / packed | 7,688 / 4,002 | 7,695 / 4,026 | +7 / **+24** |
| VESA.DRV kern_mega arm (`PKG_MEGA`) | 8,783 bin, 5,009 packed | the same | **0** - `cmp -l` differs in exactly 3 bytes, `VX_ABI_VER` 7 -> 8 (offsets 11, 88, 538) |

Net on kern_big: -14 resident, +24 on disk (VESA.DRV is on the system disk
of every machine whether or not it has a VESA card).

## THE OWNER'S CONDITION: "if it doesn't cause claim size jumping issues"

Measured on item 1's build, kern_big, kern_emu and kern_mega:

- **(a) VESA.DRV's heap claim**: shipped arm bin 7,896 -> 7,919, still 16 x
  512 = **8,192** (273 bytes under it); kern_mega's arm unchanged at 8,783
  bin, **9,216** (it never got the body: `%ifndef PKG_MEGA`; byte-identical
  but for the version word). No claim steps.
- **(b) `DRVM_IMG_VESA`** (`kernel/driver.inc`, ceil(vesa.drv/512)) stays
  right at **16**; `t_drvmem` green in the fast tier. No other constant or
  boot-time reservation is sized off VESA.DRV (`DRVM_VESA` is the same
  number).
- **(c) what megaseg guards**: `tests/megaseg.txt` and
  KERN-MEGA-SEGMENTS-PLAN W0 - a RATCHET on the difference between kern_mega's
  and kern_big's `.text`+`.bss`+`.vga` windows, nothing else. The +14 here is
  kern_big getting smaller under an unchanged kern_mega: kern_mega's window
  stays 50,380 of 65,536 (15,156 left), `mres` 61,952, `KERN_SIZE` 135,168,
  `.cold` 50,088 and `.mega` unchanged so `MEGA_CODE_KB` is unchanged, the
  HMA fit and every boot reservation unchanged. Crossing 3,386 changes no
  claim, window, rung or reservation; it only fails `make mega`'s check
  until the file says so.
- **(d) disk clusters**: VESA.DRV 4,002 -> 4,026 stays 8 of 512 B and 4 of
  1 KB; `disks.py` on build/, megak/ and emuk/ - **no image moved a
  cluster**.

So no claim jumps. The one thing past the approval is the megaseg figure.

## TAKEN

1. **Item 2: `jui_s_box`'s raw view** (`drivers/joy/joyui.inc`, SPEC.md
   137.6.5). JOYSTICK.DRV bin -5, packed -3. What the stick A box shows in
   the calibration's raw view (port axes behind stick A), by reading and by
   the harness below (W = 200, raw X 1000, Y 500):

   | case | before | after |
   |---|---|---|
   | both answer | the dot at the raw position (`5F30h`) | the same |
   | **X answers, Y does not** | **a dot at x = 0, y small (`0009h`): the box's top-left edge** - `.none2` popped X's position and fell into `.rpos`, which scaled it as a raw count | **"Not connected", no crosshair** (`0FFFFh`), as for X missing |
   | Y answers, X does not | "Not connected" (`0FFFFh`) | the same |
   | neither | "Not connected" | the same |

   - The fix: `.none2: pop ax` moved below `.rpos`, directly above `.none`.
     Alone it is 0 bytes of bin but **+1 packed** (8,434), and so were ten
     other 0-byte spellings tried (pop into BX/DI/BP, X held in DI instead
     of the stack, the block above `.raw`, `or ax, -1`). So two savings in
     the same routine go with it: the raw view's tail `pop dx / mov ah, dl
     / ret` becomes `jmp short .tl` into the logical view's identical tail
     (-2), and the Swap offset `xor bx,bx / test [flags],JOYF_SWAP / jz /
     mov bx,4` becomes `mov bl,[flags] / and bx,JOYF_SWAP / shl bx,1` (-3;
     the `and` clears BH; `%error` if `JOYF_SWAP` is ever not bit 1).
   - **Equivalence**: a unicorn A/B (`/tmp/vsp1/r3-bk/h/joybox.py`,
     scratch) runs `jui_s_box` out of the BASE and TIP images on 564 cases -
     the raw view over six raw values per axis (0, 100, 1000, 2047, 3000,
     `JOY_NONE`) squared, three Swap states (0, `JOYF_SWAP`, 0FFh) and three
     box widths; the logical view over both sticks, eight `joy_llive` masks
     and five positions - comparing AX, SP, CX, SI, BP. **Only the 45
     X-without-Y raw cases differ, each base = a dot and tip = 0FFFFh**;
     everything else, SP included, is identical. `.rpos` keeps BX (the
     index the Y read needs), so the shared tail is the same instruction
     sequence on the same stack shape.
   - SPEC.md 137.6.5 now says the raw box shows "Not connected" unless both
     axes answer. The logical box (sticks A/B outside calibration) is
     unchanged: it is "not answering" only when NEITHER axis is live and
     draws a missing axis at its centre (`JOYS_*` reads 0) - see DEFERRED 2.
   - Not hot: the page's tick, ~9 a second, one call per box.

**Taken in files outside my row**: none (the joystick driver is d-other's
by directory, and this item was assigned here).

## REFUSED

1. **Item 1, `vid_bk`'s `.seq` into VESA.DRV (`VX_BK`, selector 18,
   `VX_ABI_VER` 7 -> 8)** - built (`r3-bk-vxbk.patch`): kern_big/emu
   `.text` -14, kern_mega 0, VESA.DRV +23 bin / +24 packed, megaseg 3,392.
   Refused on the brief's rule (over 3,386); WANTS THE OWNER 1. What the
   build was, for whoever takes it:
   - `vxabi.inc`: `VX_BK equ 18`, `VX_NSEL equ 19`, `VX_ABI_VER equ 8`
     (a version-7 image would refuse selector 18 and leave a VESA display
     lit, so the attach must refuse it: a step, not ADDITIVE).
   - `vidsel.inc` `vid_bk.seq`, `%ifndef KERN_MEGA`: `call far [vx_ep] / db
     VX_BK | VX_CONT / jmp short .pf / db 0` (VXCALL spelt out: vidsel.inc
     is included before vidext.inc defines the macro; the pad keeps
     `t_hotpar` - 12 hot routines went odd without it). kern_mega keeps the
     22-byte inline arm.
   - `vesa.asm`: `vxp_bk`, the same eleven instructions the kernel had
     (`cmp al,1 / sbb ah,ah / and ah,20h / mov dx,3C4h / mov al,1 / out /
     inc dx / in / and al,0DFh / or al,ah / out`), and its `vx_jt` row under
     `%ifndef PKG_MEGA`, with `VX_JTN` (`VX_NSEL`, or `VX_BK` on the mega
     arm) as `vx_prim`'s bound - so the mega arm's table, bound and every
     byte but the version are what they were.
   - `tests/unit/t_vidext.py`: its `vx_jt` row reader accepts the
     `%ifndef`/`%endif` lines.
   - **Equivalence, by reading**: `vxp_bk` is the inline arm's instruction
     sequence verbatim; it runs with AL = DH (the direction byte, as
     `.planar`'s `mov al, dh` left it), the kernel's `pushf / cli` already
     done (`vx_prim` never sets IF, and a far call does not), every register
     restored by `vx_prim`'s frame, and the flags restored by the kernel's
     own `popf` at `.pf` - so ports written, values, order, interrupt state
     and register/flag results are those of the base arm. Fast tier green
     on that build (`hotpar`, `t_vidext`, `abilock`, `t_drvmem`),
     `make emu`, `make small` green; `make mega` red only at megaseg.
   - **Who still reaches the arm through the hook on kern_big, re-checked
     by reading** (all with VESA.DRV attached): the saver's walk
     (`blk_set`, per display via `vid_kind_of`), `vid_disp_init`'s SINGLE
     arm (CTRL.DRV's and the boot's `bvs_`, after `vx_boot_x` armed
     `[vx_ep]`), and EXTD.DRV's `vid_fsx_enter`/`vid_fsx_unblank`. **Shut
     Down does not**: `drv_shutdown_x` detaches VESA.DRV first, the detach
     clears `VID_A_VESA`, so `vid_disp_other` names `VID_VGA` and the AC arm
     runs - on the base and with the hook alike. Restart (`vid_reboot`) never
     enters `.seq`.
2. **0-byte spellings of item 2** - each packs to 8,434 (+1): refused for the
   -5/-3 form above (TAKEN 1).

## kern_mega's inline arm: r2-move's reason, re-verified by reading

r2-move: kern_mega must keep `.seq` in line because inside its real-mode
bracket the hook points at `vx_null`. Confirmed:

- `fsx.inc` (`fsx_rdownf`'s real-mode set-up, ~line 2588) banks `[vx_ep]` in
  `fsx_rvxep` and writes `vx_null:KERNEL_SEG` for the bracket ("VESA.DRV's
  code half above 1MB, a selector real mode cannot follow"); `fsx_rupf` puts
  it back.
- Inside that bracket the package's `OSAPI_FSX_MODE` reaches `fsx_mode`,
  whose `%ifdef KERN_BIG` arm (kern_mega defines it) does `EXTCALL EXT_FSX`,
  `EXTF_ENTER` - and the bracket keeps EXTD.DRV's slots LOADED at its low
  copy (`fsx_rexfill`, W7). `vid_fsx_enter` (`extmod.inc`) then darks the
  display that is not the bracket's with `EXK vid_blank_kind`; on a Hercules
  primary extended onto VESA (SPEC.md 120.22) that display's kind is
  `VID_VESA`, so `vid_bk` reaches `.seq`. Through the hook it would call
  `vx_null` and the VESA monitor would stay lit, showing a frozen desktop -
  so on kern_mega the arm must stay where real mode can run it.

## DEFERRED

1. **Item 1 again, once megaseg has the room** - or with the allowance the
   owner names. Paying for it on kern_mega's side: r2-move DEFERRED 4 /
   k-vid DEFERRED 1 (`VSEGS` in pairs, ~-16 of kern_mega's low segment) would
   buy the +14 back; r2-move DEFERRED 3 (a real-mode `VX_BK` answer in the
   bracket's `vx_null`) lets kern_mega take the hook too but moves megaseg the
   same +14.
2. **The logical stick box with one axis live** draws the dead axis at the
   centre, where the raw view (now) says "Not connected" - a consistent rule
   (either "not answering" on any dead axis, or the dead raw axis drawn at
   centre in the raw view) is a behaviour choice; the latter costs bytes.
   The owner's call if it matters; nobody has reported it.
3. joyui (d-other DEFERRED 4): `jui_s_box`'s `.a` path's second pointer
   `mov di, joy_st+JOYS_X2` could be `inc di / inc di` (-1), unbuilt here
   (packing decides).

## WANTS THE OWNER

1. **`vid_bk`'s VESA screen-blank arm**: kern_big and kern_emu **-14
   resident**, VESA.DRV **+24 packed** (no claim, `DRVM_IMG_VESA`, window,
   reservation or cluster moves on any kernel), **megaseg 3,378 -> 3,392**:
   10 past the current allowance (3,382), 6 past the approved 3,386 - the
   approval was sized at 3,372 + 14, before r2-big's merge took the base to
   3,378. Approve 3,392 and the patch goes in as built (with a
   `tests/megaseg.txt` line), or leave the 20 bytes resident.

## WANTS AN ABI BREAK

None. (Item 1's `VX_ABI_VER` 7 -> 8 would be kernel-internal, both sides in
one commit, recorded by `abilock.py --update` - it is in the patch, not the
tree.)

## CROSS-FILE

- **d-other** (`drivers/joy/`): item 2 lands in its directory, assigned here.
- **k-vid / r2-move** (`kernel/fsx.inc`, `vidext.inc`): DEFERRED 1's
  kern_mega-side payment.

## ROWS TO RUN

Named, not run (BRIEF section 1).

- **Item 2**: `joystick`, `joycal` (the calibration's raw view).
- **Item 1** (only if the owner takes it): `dispsaver`, `vesashut`,
  `mega-vesashut`, `vesaext2`, `megaext`, `paintblank`, `hdtakeblank`,
  `dispreboot`, plus `vesa`, `vesaext`, `vesahiber`, `vesamodel`, `t_vidext`,
  `hotpar`, `abilock`, `megaseg`.
- Host (fast tier, green here): `hotpar`, `t_drvmem`, `abilock`, `stkbalance`,
  `ovlchk`.

## DEFECTS FOUND

- **The one fixed** (item 2): the raw view's X-without-Y dot, as d-other
  described it - confirmed by the harness (base `0009h`: x 0, y 9).
- **Not a defect, recorded**: Shut Down on a Hercules primary extended onto
  a VESA display darks that display through the Attribute Controller arm
  (`vid_disp_other` answers `VID_VGA` once the detach has cleared
  `VID_A_VESA`), not SR01: in an 8/16bpp packed mode Color Plane Enable may
  not darken it. `vesashut`/`mega-vesashut` are the rows that would show it;
  unchanged by anything here.
