# Size pass vsp1, round 2: the resident bytes still owed

Round 1's eighteen branches are merged at `96b485bc2`. Read `BRIEF.md` first:
every rule in it binds here (worktree `/home/user/vc/<name>`, branch
`vsp1-<name>`, the trailer, no rows, the note, the log).

## Where round 1 left the resident image (assembled)

| kernel | this work added | round 1 took back | still owed |
|---|---|---|---|
| kern_big | `.text` +213, `.bss` +15, `.cold` +34, `.vga` +16 = **278** | `.text` -56, `.bss` -2, `.cold` -19 = **77** | **201** |
| kern_mega | `.text` +241, `.bss` +15, `.cold` +57, `.mega` +8 = **321** | `.text` -82, `.bss` -2, `.cold` -122 (+ `.mega`) = **206+** | ~**110** |
| kern_small | 0 | `.text` -26, `.bss` -3, `.cold` -12 | - |

```
kernel         text     bss    cold     vga  lowbss  vgabuf     ovl   boot2   boot3   ksize    mres
kern_big      39890    5004   37377    2213    5358     336    2101    3271    8432   95744       -
kern_small    28929    2795   20452       0    2868       0    1484    3004    2400   56832       -
kern_emu      40065    4972   37241    2213    5358     336    2073    3267    8528   95744       -
kern_mega     45248    5227   50076       0    5602     336    3270    3163    6689  135168   61952
```

The owner's point stands unanswered on kern_big: *"this pass mostly benefits
VESA, and it costs non-VESA."* A machine with a CGA, a Hercules or a plain
VGA still carries about 200 resident bytes it will never run. Round 2 has
two agents, by FILE:

| agent | owns | the question |
|---|---|---|
| **r2-move** | `vga12.inc`, `vidext.inc`, `vxabi.inc`, `viddet.inc`, `vidsel.inc`, `fsx.inc`, `menu.inc`, `extmod.inc`, `drivers/vesa/`, and `kernel.asm`'s `VID_EXT`/MCGA blocks and API-table rows only | **Which of the added resident bytes can stop being resident on a machine that has no VESA card?** Every routine the VESA/MCGA work added or grew in `.text`/`.cold`/`.bss`/`.vga` is in `/home/user/vc-logs/rdiff-big.txt` (`gfx_bdwalk`, `gfx_bdpiece`, `api_gfx_blitd`, `drvf_vx_call`, `fsx_vbeok`, the hooks in `gfx_blitp`, `menu_drop`'s test, `EXT_MENU`'s caller, `vid_detect`'s DCC arm, `vid_bk`/`vid_reboot` arms, the `vx_*` cells). For each: can its body live in VESA.DRV (already loaded only where there is a VESA card, behind the VIDEXT hook: SPEC.md 120.3), in EXTD.DRV, in CTRL.DRV, or on the `.vga` rung that a CGA/Hercules/MDA machine slides away (SPEC.md 2.10.9 and `tests/vgarefs.txt` - a run-time door, registered)? What stays resident is the door: a test and a far call. An MCGA is kind 5 in the kernel itself, so its bytes can only be made smaller or moved to a rung/module the MCGA path already requires. Take every move that is net smaller on every kernel it reaches and no slower on a hot path (THE SPEED RULE: a per-pixel or per-row hook does not gain a far call). `vxabi.inc` is kernel-internal: it may change, VESA.DRV and the kernel in one commit, `VX_ABI_VER` stepped, said in the note. Then k-vid's DEFERRED list (`k-vid.md`: `fsx_vbe` into `fsx_mtab` row 9 with CTRL's `cp_vx_fsx`, bit 9 of `fsx_capstab` written at attach, `VSEGS` in parity-keeping pairs) and d-vesa's CROSS-FILE (`VXB_KIND`, `VXB_CFGVE`) |
| **r2-big** | every other resident file (`wm.inc`, `toast.inc`, `events.inc`, `memory.inc`, `mod.inc`, `instance.inc`, `sched.inc`, `apps.inc`, `driver.inc`, `loader.inc`, `files.inc`, `filecp.inc`, `fdlg.inc`, `disk*.inc`, `assoc.inc`, `mouse.inc`, `icons.inc`, `softgfx.inc`, `font*.inc`, `keyboard.inc`, `fprog.inc`, `kernel.asm` outside r2-move's blocks, ...) | **kern_big's resident bytes, wherever they are**: the DEFERRED and CROSS-FILE lists of round 1's notes are the starting list (`k-wm.md`: the band walk's zero words, `fprog.inc`'s unsized +37, `wm_su_try`, `wm_su_edge`; `k-disk.md`: the `inc/jz/dec` sweep of the rest of the kernel, kern_small's single-caller routines, `files.inc`'s two `ct_cw_mem_disp` sites; `k-core.md`; `k-vid.md`'s unread `softgfx.inc`/`icons.inc`), then every routine round 1 says it did not re-read. The target is the 201 bytes on kern_big between the two of you, and whatever kern_mega and kern_small gain on the way |

Both: `.cold` is resident; a move between resident sections is zero; a
rung is not the goal, the bytes are. Hot parity: `tests/hotpar.txt` and
`t_hotpar` in the fast tier. megaseg reads 3,368 of 3,382 at this base and
must not rise past it. Note: `docs/plans/completed/vsp1/<name>.md`.
