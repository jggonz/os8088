# Size pass vsp1: d-other (every driver under `drivers/` but `vesa/`)

Agent `d-other`, branch `vsp1-d-other`, cut from `15e31dc81` (the brief).
MODULES pass, drivers: disk bytes (the packed `.drv`) first, then the image.
The VESA/MCGA work added almost nothing in these files: HDDTOOL.DRV's
setup-choice table gained its VESA row (`drvchoice.inc`, +1 entry and a
string, needed), and `ipkg.inc` dropped four `ss:` prefixes. So this pass is
the OFFSET half: JOYSTICK.DRV and ZIP.DRV, the two drivers no earlier size
pass had read (dsp1 and dsp2 swept the others), and HDDTOOL.DRV's buffer pad,
which had drifted to 456 bytes since dsp2 tuned it to 11.

## 1. BASE AND TIP

Assembled, `build/` at the base against `build/` at the tip
(`/home/user/vc-logs/vsp1/mods.py`'s `image_unwrap` for the image, the file
for the packed size; "RAM" is the `.bin`, image plus the bss `os88drv.py`
strips - what the driver's claim holds while loaded).

| driver | RAM (image + bss) | image (unwrapped) | packed file | claim |
|---|---:|---:|---:|---|
| JOYSTICK.DRV | 11,155 -> **10,984** (-171) | 10,755 -> 10,760 (+5: the strip stops at the claim rung, `os88drv.py`) | 8,523 -> **8,438** (-85) | 22 granules either way |
| ZIP.DRV | 4,747 -> **4,726** (-21) | 4,635 -> **4,614** (-21) | 4,049 -> **4,031** (-18) | 10 granules either way |
| HDDTOOL.DRV | 18,548 -> **18,210** (-338) | 18,548 -> **18,210** (-338) | 12,242 -> **12,197** (-45) | **37 -> 36 granules (-512) while the tool is open** |
| HDD.DRV | 4,608 = 4,608 | 4,592 = 4,592 | 4,083 = 4,083 | `HDTOOL_PARA` 1,160 -> 1,143 (two immediates, `cmp -l`) |
| every other driver | unchanged | unchanged | unchanged | |

**Disks: no cluster count moved on any of the 84 images** (`disks.py`, base
against tip: identical). Bytes only. ZIP.DRV and HDDTOOL.DRV ship on the
tight `os8088-360.img`/`setup-360.img` (512-byte clusters there: ZIP is 447
bytes into its 8th cluster, HDDTOOL 421 into its 24th); JOYSTICK.DRV is off
360KB (SPEC.md 24.3.1.6) and ships on the 720KB-and-larger system and setup
disks. **No kernel source was touched**: every resident section, every
module image and kern_mega/kern_small/kern_emu are as the base.

## 2. TAKEN

All cold paths (Control Panel pages, attach, the installer's data). No
transfer loop, ISR, sample window or `int 13h` path was touched; no `int 13h`
call is added anywhere.

### 2.1 JOYSTICK.DRV - `drivers/joy/joyui.inc` (RAM -171, file -85)

| item | bytes |
|---|---:|
| `jui_anwide`/`jui_ancal`: each anchor stored direct (`mov [jui_anch+2*JN_x], ax`, 3 bytes) instead of `mov bx, JN_x / call jui_setan` (6); `jui_setan` deleted. BX is dead after every site (read: each later use reloads it) | -53 |
| `jui_wptr` (index -> widget: `*JW_SZ + jui_wl`) shared by `jui_pass`, `jui_settype`, `jui_rows`, `jui_emit`; `jui_pass` computes the list's end ONCE (CX) instead of a `mul` per widget - faster on every tick. Safe: no draw proc writes `[jui_nw]` (writers: close, settype, layout, emit) | -9 |
| `jui_d_text` and `jui_d_dtxt` were the same 5 bytes (`mov di, ax / jmp jui_tw`): one proc, placed to fall into `jui_tw`, both `jui_tdraw` slots name it | -8 |
| `joyui_close`'s four zero stores through AX (DSV_CPCLOSE: `drv_cp_closed`'s walk reloads AL per class and holds its count in CL, which is untouched) | -9 |
| `jui_layout`: the mono flag by `cmp dh,4 / sbb / neg` (ZF is the colour test, so the `cmp byte [jui_mono]` goes), the icon header as one word store, the three zero stores through AX | -13 |
| `jui_res`: the 12-bit offset sign-extended by `shl/sar` 4 (CL was already banked) | -5 |
| `jui_s_box`: `xor bx, bx` for `mov bx, 0` | -1 |
| (the six rows above, assembled together: **-48**; the per-row figures are estimates that sum to -45) | |
| eleven short strings are the TAILS of longer ones, their labels inside those strings (`'raw'` of `'Hat raw'`, `'Y'` of `'Invert Y'`, `'B'`, `'T'`, `'R'`, `'W'`, `'E'`, `'S'`, `'-'` of `'--'`, `'Calibrate...'` of the uncalibrated status, `' and press a stick button (or Enter)'` of step 1/2's banner). Every one checked byte-for-byte against the assembled image | -70 |

### 2.2 ZIP.DRV (image -21, file -18)

* `zt_vec` keeps the probed transport's `_cmd` and `_reset` only: nothing
  read its `_probe` slot (attach calls `ppa_probe`/`imm_probe` by name), so
  the copy, the two tables' probe words and the bss word go. `ZTV_*`
  renumbered (driver-internal, `ziptrans.inc`), with an assertion where
  `zip_try` copies them. -12.
* `zip_attach`'s refusal and success exits share their four pops (`jc`
  after them), and the "attached twice" refusal jumps to `zip_entry`'s own
  `stc / ret`. -3.
* `zs_cmd`'s `.t20` is the existing `mov al, 20h` that falls into `.fail`;
  `zs_sense`'s not-GOOD answer joins `.terr`. -6.

### 2.3 HDDTOOL.DRV: the pad in front of the sector buffers (image -338, file -45, claim -512)

`hdsec.inc` aligns the buffers to 512; what sits in front is TUNED so the
pad is small (hddtool.asm's note). Since dsp2 (pad 11) the image grew by
~2,300 and the pad had drifted to **456** - a claim of 37 granules for an
18,548-byte image. Moved in front: `hd_tshut`, `hd_tbusy`, `hd_win_live`
(78), `ipkg.inc`'s last strings and `hd_setup_bios` (120), and
`drvchoice.inc`'s strings, cells and its VESA-bearing driver table (137;
`drvchoice.inc` is now included twice, `ipkg.inc`'s way, and includes the
guard-protected `install/drvchoice.inc` for `IN_DRIVER_FILES`). **Pad 133,
image 18,210, claim 36 granules (18,432).** Placement was measured (the file
is the judge): drvchoice's data at eight spots and the routines at six; the
best is -45. The table move alone was +1 on the file at the first spot, so
it was taken only in the placement where the whole is smaller. Five more
short strings are tails of longer ones (`'S'` of `'BIOS'`, `'K'` of
`'OSSETUP.LNK'`, `'h'` of `'Past BIOS Reach'`, `': '`, `', '` of two log
strings) - those bytes are in front, so they fed the pad and are counted in
the 338. HDD.DRV's `HDTOOL_PARA` follows (1,143 paragraphs).

**Equivalence**: every move is DS-relative data or a whole routine ending
in `ret`; nothing falls into or out of a moved block (`os88rseq.inc` ends
`ret`, `hd_win_live` ends `ret`); `hd_tentry`'s `je hd_tshut/hd_tbusy` were
already relaxed long branches. `stkbalance` over the six touched files: the
same six pre-existing `os88_r_es` reports at base and tip, none new.

## 3. REFUSED

* **ETHER.DRV `ec_s_l1` ('Subnet') as the tail of `ec_s_ready`**: image -16,
  **file +5** (lz4 already matched it). Refused on the file.
* **HDDTOOL `hd_s_two`** (`'  '`) as a tail of `hd_s_four`: `hdcom.inc` is in
  HDD.DRV too, where the host string is not.
* **HDDTOOL `hd_s_lkb` (`' KB'`)** as the tail of `hd_s_bbuf`: the host is
  bench-only (not assembled in the shipped tool).
* **RAMDISK `rd_label` 'RAM'** in `'RAMDISK.RAM'`: different images.
* **Tail calls** (`call x / ret` -> `jmp`): the five left in `drivers/` are
  `os88ui_btn` sites that `t_btnrules`/`btnsites.txt` count by their `call`,
  and `tcp.inc`'s documented one.
* `call OSAPI_* / ret` cannot be a tail jump: the cells are FAR.

## 4. DEFERRED (pass 2's list; estimates labelled)

1. **HTTPPAGE.DRV is 60 bytes from a cluster** on `os8088-360.img` AND
   `setup-360.img` (2,108 packed, 5 clusters of 512; 2,048 is 4). Its own
   code is ~800 bytes and tight; ~1,200 is `os88ui.inc`/`os88line.inc`
   (p-sdk's). A knob that drops unused paths of `os88ui_btn` (373 bytes here,
   one style of button) is where -60 might be. Est. -60..-120 packed, needs
   p-sdk.
2. Other 360KB-disk drivers near a cluster (bytes past the boundary, packed):
   THMPAL 195, SOUND 160, RAMPAGE 233, EMS 203. Each wants a read of the
   whole driver; dsp1/dsp2 swept them already.
3. **HDDTOOL pad still 133**: up to 133 more bytes of back code
   (`ipkg.inc`'s small routines: `hd_pcopy` 13, `hd_pv_quit` 19,
   `hd_library_match` 43, `hd_il_*`) can come in front for -133 image (no
   granule: 36 needs -290 more). Fall-throughs need reading first.
4. joyui: `jui_d_num`'s two NUL-copy loops (~-6), `jui_d_box .full`'s
   push/pop ladder (~-6), `jui_s_bar`/`jui_s_box` sharing one `0FFFFh` tail
   (-4 if the jump reaches), `jui_status`'s compare ladder as a type table
   (~-15), the layout descriptors (10 bytes each, ~1,000 bytes: x/y/w/h
   words where most are bytes - a packed descriptor and a decoder in
   `jui_emit`, est. -200 image, packed unknown).
5. ZIP: `zv_learn`'s four type compares as a 4-byte scan (~-6), `zs_cdb6`'s
   zero stores (~-4).
6. JOYSTICK `joy.asm` core was not changed (the sample is timed); its cold
   halves (`joy_apply`, `joy_save`, `joy_defaults`) were read and found tight.
7. USBMOUSE, XMEM, EMS, LIGHTPEN, VMMOUSE: never size-passed as a whole;
   read in part here, found hand-tight. A full read is pass 2's.

## 5. WANTS THE OWNER

None. No wording, limit, refusal, adapter or behaviour changed.

## 6. WANTS AN ABI BREAK

None. `drivers/os88drv.inc`, `hddabi.inc`, `joypkg.inc`, `zippkg.inc`, every
verb and header are as they were. `ZTV_*` is ZIP.DRV-internal.

## 7. CROSS-FILE

* `apps/os88ui.inc` (p-sdk): `os88ui_btn` is 373 bytes in every driver page
  that draws one button style (HTTPPAGE, ZIP, NET, RAMPAGE, HDDTOOL,
  JOYSTICK...). A knob for the paths a plain FILL/DOWN/DIS button never takes
  would pay in each image (DEFERRED 1).
* `SPEC.md` 138.2 says attach "copies the one that probed into `zt_vec`": it
  still does, minus the `_probe` entry nothing read. The sentence holds;
  `ziptrans.inc` says the new shape.

## 8. ROWS TO RUN (named, not run)

* JOYSTICK.DRV page: `joystick`, `joycal`.
* ZIP.DRV: `zipimg`, `zipmodel`, `zipdrive-vpi0`, `zipdrive-vpi2`,
  `zipdrive-z250`, `zipdrive-ps2-0`, `zipdrive-ps2-2`, `zipdrive-super`,
  `zipnone-cga`, `zipnone-herc`, `zipfree` (the `zipspeed-*` rows only if the
  coordinator wants the transfer re-timed: no transfer code moved).
* HDDTOOL.DRV / HDD.DRV's `HDTOOL_PARA`: `install`, `instdeep`, `instassoc`,
  `inststate`, `instkeep`, `instimg`, `instcross`, `installabi`,
  `setupwizard`, `setupfixed`, `wasetup`, `httpinstall`, `hddcp`,
  `cpnameshdd`, `hdbounce`, `hdmap`, `hdsize`, `hdnoclaim`, `hdauto`,
  `fmtlow`, `fmtpair`, `fmtreach`, `fmthumb`, `drvovl`, `hmadrv`.

## 9. DEFECTS FOUND (not fixed: behaviour)

* **joyui.inc `jui_s_box`, the calibration's raw view**: when stick A's X
  axis answers and its Y does not, `.none2` pops X's position and FALLS INTO
  `.rpos`, which scales it as a raw count and returns a small position - so
  the dot is drawn near the box's left edge instead of the box showing "not
  answering" (`0FFFFh`). The fix is free: put `.none2` directly above
  `.none` (move `.rpos` above it), 0 bytes. Left for the owner/coordinator
  because it changes what the page shows.

## 10. NOT REACHED

The remaining drivers (CDROM, RAMDISK/RAMPAGE, SOUND, ETHER/PCIETHER, NET,
HTTPFS, SAVER, THMPAL, USBMOUSE, PC1MOUSE, XMEM, EMS) beyond the string-tail
scan above, which ran over every driver directory.
