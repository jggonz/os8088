# msp3 / xmega - the cross-file sweep of kern_mega's own files

kern_mega size pass 3 (BRIEF.md). This is the sweep agent that ran after
the fourteen area agents were merged.

**Files owned.**
- From the start: `kernel/mega.inc`, `megainit.inc`, `megados.inc`,
  `memory.inc`, `mod.inc`, `driver.inc`, `kernel.asm`, `compress.inc`,
  `hiber.inc` and `snd.inc`.
- After xdisk and x286 finished: also `diskw.inc`, `cpw_wal.inc`,
  `ascw.inc` and `mouse.inc`.

**Brief.** Apply the cross-file leads the area agents handed over, then
look for what crossed their range boundaries: shared tails, and refusals
out of a short jump's reach.

**Not touched.** Nothing under `apps/`, the SDK, the ABI lock, or the
global `CSEG` define, which is xdisk's. Also left alone: pmclaim's
`mega_subsegf` via `mega_dfind`, which is the owner's decision. fix8088's
sites are left byte-for-byte alone: `api_far`, PUSH_KCODE's body,
MEGA_PCALL and MEGA_PCALLC's bodies, `dskw_hiseg` and `mega_pcin_n`'s
catch.

## BASE AND TIP

- **Branch:** `msp3-xmega`.
- **Cut at:** `5d47c7753`.
- **Merged in:** the pass tip `9cca315d8`, which carries xdisk's and
  x286's sweeps, at `a92031d29`.
- **Code commits:** `59bbdb873`, `b2e50df90`, `b3ee212e1` and
  `5dd3aa214`, plus this note.

Every figure is ASSEMBLED. "Mine" means against `9cca315d8`, i.e. this
branch's own work with the merged sweeps removed. The tools:
- `tools/os88rdiff.py kernel <base> . [-D ...]`;
- `tools/kernsize.py --json --build build/megak`;
- `/tmp/msp3/mods.py build/megak`.

### kern_mega, mine (`9cca315d8` -> tip)

| section | delta |
|---|---:|
| `.text` | -6 |
| `.cold` | -53 |
| `.mega` | -103 (`MEGA_SIZE` -102, persisting) |
| `.bss`, `.lowbss`, `.vgabuf` | 0 |
| **persisting resident** | **-161** |
| `.boot3` (transient) | -21 |
| `.modl` DISKOPS.DRV | -22 |
| `.modh` HIBER.DRV | -32 |
| `.modf` FORMAT.DRV | -31 |
| `.modc` CTRL.DRV core | -3 |
| `.modv` CPWIDE.DRV | -14 |

### kern_mega, the whole branch from its cut (`5d47c7753` -> tip, xdisk and x286 included)

| | base | tip | delta |
|---|---:|---:|---:|
| `.text` | 45,041 | 45,025 | -16 |
| `.cold` | 50,342 | 50,126 | -216 |
| `MEGA_SIZE` / scratch | 21,668 / 1,522 | 21,566 / 1,512 | -102 / -10 |
| `.bss` / `.lowbss` / `.vgabuf` | 5,213 / 5,600 / 336 | same | 0 |
| **persisting resident** | **128,200** | **127,866** | **-334** |
| `KERN_SIZE` (`ksize`) | 136,192 | 135,680 | -512 (one step, not the point) |
| `mres` | 61,952 | 61,952 | 0 |
| code area above 1MB (megaseg) | - | 73,254 of 261,120 | - |

`os88megaseg` reports an overhead of 3,494, within the 3,763 that
`tests/megaseg.txt` allows.

**Module files at tip** (packed / image):
- DISKOPS.DRV: 9,957 / 11,763
- HIBER.DRV: 9,125 / 11,246
- FORMAT.DRV: 3,014 / 3,427
- CPWIDE.DRV: 19,067 / 28,912
- CTRL.DRV: 18,607

### The other kernels, mine

| section | kern_big | kern_emu | kern_small |
|---|---:|---:|---:|
| `.text`, `.cold`, `.bss` | 0 | 0 | 0 |
| `.boot3` | -4 | -4 | -8 |
| `.modf` | -22 | -22 | - |
| `.modg` | -16 | -16 | - |
| `.modh` | -19 | -19 | - |
| `.modu` | -4 | -4 | -4 |
| `.modv` | -18 | -18 | - |

No kernel grows anywhere.

### Hot parity

`os88rdiff --hot-file /tmp/msp3/bootonce/hot.txt` on kern_mega:
- Every hot routine is identical and at an even shift, except two.
- `mega_fd13` is deliberately six bytes shorter: redundant `[ss:bp]`
  prefixes are gone, which makes it faster. The three prefixes that hold
  every label at an even shift are kept.
- `dsk_next_clus_x` is at an odd shift. That arrived with the merge; see
  DEFECTS FOUND.

On the other kernels, the only hot failures are the mega-only names in
the list.

## TAKEN

**Leads handed over by the area agents**
- `mega_xdstset` is now a label inside `mega_dpdstx`, so dpdstx's store
  pair is its body.
  - Used at `mega_modhif` (-4) and at the drop-copy site.
  - `mx_copy` keeps its stores inline, because it is hot.
- `mega_xdesc` became `mega_xdescf`, a far body, and its `.text` door is
  deleted (-4).
- `mega_r286`'s `mov cl, 0` is now only on MEGA_DIAG builds (-2).
- KSEG's `.modl` helpers hand AX back off the stack with `ret 2`, so no
  site pops it (DISKOPS.DRV -22).
  - The rows are written out under labels that carry
    `STKBALANCE-NET: -1`.
- `mx_tab` walks run downward where their order is free: `mega_mxat`,
  `mega_xmrunf`, `mega_rgnblk`, `mega_dosclaimf`'s `.hma` sum,
  `snd_ringhif`, and `hbm_xplan`'s inner walks.
- `[ss:bp]` prefixes dropped:
  - `mega_bfmap`: 6;
  - `mega_fd13`: 6 (three kept for parity);
  - `mega_wrprobe`: 13;
  - the strcal `#GP` handler: `xchg ax, [bp]`.
- On the shipped build, `mega_tellf` is `mega_tell`'s body behind a
  `retf`.
- `mega_fkdo`'s `push word LOW_SEG`. This is PM-only, in `.mega`.

**Cross-file: COLDCALL**
- COLDCALL replaces `call COLD_SEG:` at 18 sites inside `.cold`, -1 each.
- `kmain_hic`'s site went back to a far call: its byte holds
  `gfx_blit1_x` and the `dsk_*` routines at an even shift.

**Trampolines: a synthesized `jcc +3 / jmp near` made short**

| where | how | bytes |
|---|---|---:|
| `mega_fkill` | `.ret` moved mid-routine; covers 16 refusals | -48 |
| `mx_alloc` | `.tonr`, `.toslot`, `.totake` | |
| `mega_idt_gate` | `.tput` | -7 |
| `mega_wrprobe` | `.o` | |
| `hbm_sweep` | `.tonext` | -9 |
| `cpl_load` | `.tonext`, plus `cpl_claim.r` | -12 |
| `asw_dir` | `.tonext`, and `.end`'s ret in place of `.out`'s | -19 |
| `asw_header` | the refusal moved above it as `asw_hdrno` | -12 |
| `hbm_wrimg` | `.tnos` | -3 |
| `hbm_ask` | `.tgone` | -3 |
| `hbm_perform` | moved above `hbm_ask`: the question falls through, and `hbm_drvsusp` is a short jump back | -6 |
| `dskw_rbody`, kern_mega only | a bare ret of its own | -5 |

**Shared refusals**
- `osapi_xmem_walkc`'s `.cold` body now sits beside `osapi_xmem_selc`'s,
  whose refusal it shares (-3).
- `mega_imgnf` keeps AX on a miss and answers in CH, the register
  `.name` takes. `osapi_img_name`'s mega arm needs no bank and no
  compare (-9 there, +1 in `mega_imgnf`).

**Forwarded leads (coordinator)**
- **1:** the `.modc` block that holds CTRL.DRV's three CSDO sites defines
  `CSEG` empty on kern_mega, as a per-block override in `driver.inc`
  (-3). The global define is left alone.
- **2:** KGO_PAIR under ROM_ADOPT pushes `[api_coldseg]` straight into
  the frame's segment slot (-4 per expansion, on kern_big and
  kern_small).
- **4:** `dskw_dfree_x`'s `jae / jmp short` is one inverted jcc (-2).
- **5:** `cpl_sysd`'s `jc / jmp short` is `jnc cpl_cd` (-2).

**Small items**
- `mega_hzmap`: `xchg ax, dx` (-1).
- `hbm_xplan`'s inner walks (listed above with the `mx_tab` walks).

## REFUSED

- **Forwarded lead 6** (KBM_EAT's `[ss:bp]` prefix). Dropping it alone
  flips kern_big's hot `.text` parity, `mou_isr` included. No odd `.text`
  change between `kbm_isr` and `mou_isr` keeps behaviour identical.
  - The candidate `inc byte [kbd_ovb]` changes the 256th unspent overrun.
- **Forwarded lead 3** (`mega_pcj` through an `xchg`, -2). It was built
  and then reverted, because it is now fix8088's.
- **`osapi_xmem_walkc` as a far tail jump** (-1). `os88ovlchk` refuses
  it, because the body has no `retf` of its own to prove it far. It went
  back to call + `retf`, and the -3 was taken by moving it instead.
- **`mega_fddir`, a dead `resb 1`.** Removing it moves 631 `.bss` labels
  by one byte, 256 of them word-aligned, including `font_rn_*` and the
  clock's words. No paired dead `.bss` byte exists in these files.
- **`MOD_MAX_KB`.** Lowering it saves 0 bytes and changes a limit.
- **`mx_shedf`'s walk.** Ties pick the first entry.
- **`megados`' `.mx` park walk.** Overflow past MPK_RMAX drops regions
  in list order.
- **`mx_inblk`.** `mega_fbown` relies on its not-found SI.
- **`mmf_mem_claim_own`'s `mov dx, 0`.** It must keep `mem_own`'s CF.

## DEFERRED

Each item below is a synthesized-jump ladder that needs a restructure
rather than a stub, and each was measured below 5 bytes:
- `hbm_dosrun`'s failure ladder: 12 synthesized jumps. Moving
  `.b6`-`.nox` to after `jmp .kbimg` nets about -4, and `.b2`-`.b5` stay
  out of reach.
- `mx_cpmove`: -3 with a near stub.
- `cmz_jloop`, `cmz_uncomp` and `drv_boot_x`: each target is 1-4 bytes
  out of reach.
- `asw_one`, `ascw_flush_x`, `drv_fs_hi` and `mou_p2_init`.
- `hbm_perform`'s four-way dispatch as a table: no saving at these
  values.

## WANTS THE OWNER

- Whether a door body may hand an API caller a different ZF where only
  CF is documented (`osapi_img_name`'s `.no` beside `.out`, -1 more).
  Not taken.

## WANTS AN ABI BREAK

- None.

## CROSS-FILE

- **The `dsk_next_clus_x` parity.** It belongs to `disk.inc`'s owner. The
  odd byte is `dsk_up_open`'s -5 from xdisk. One more odd byte in
  `disk.inc` between `dsk_up_open` and `dsk_next_clus_x` restores it.
- **The `lz.inc` dispatchers.**
- **`mx_caps`' CF = 0 contract**, whose `clc` lives in `fsx.inc`.
- **Stale names in other agents' prose:**
  - SPEC.md: `mega_imghuge`, `mega_rgnconv` and `mega_rgnsubfree`, whose
    bodies are now `mega_pkghif`, `mega_subsegf` and `mega_pkghifree`;
  - KERN-MEGA-PLAN 14.125: `mega_fdtk` and `mega_fdms_wait`, now in
    `mega_fdgo`.
  None of these was renamed here, so none was edited.

## ROWS TO RUN

- **The mega rows:** megainst, megahuge, megaxmove, megafdnat, megaflt,
  megatrap0, megadosp, megadosroom, megahiber, megahibfull, megap2hiber,
  megahigh and megamod.
- **The KSEG and DISKOPS changes:** the DISKOPS clone and compress rows,
  and `modkeep`.
- **`hbm_*`:** the hiber rows on kern_big and kern_mega.
- **`asw_*`:** the FORMAT.DRV and ASSOC rebuild rows.
- **`cpl_*`:** the CPWIDE wallpaper page.
- **KGO_PAIR:** the Control Panel, Wall and Hiber rows on kern_big and
  kern_small.
- **The knob builds:** the buildmatrix megadiag and megatrap legs.
- **86Box:** megahw86, for `mega_fd13` and `mega_wrprobe`.

## DEFECTS FOUND

- **Hot parity.** At the pass tip `9cca315d8`, `dsk_next_clus_x` is at
  an odd shift (-27 there). It is in CROSS-FILE.
- **No new defect** was found in the files owned here. ovlchk's far
  tail-jump rule caught this branch's own `osapi_xmem_walkc` tail jump
  before it was committed.
