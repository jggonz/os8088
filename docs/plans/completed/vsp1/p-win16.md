# vsp1 p-win16: WIN16 and DOS (packages pass, disk bytes first)

Agent `p-win16`, branch `vsp1-p-win16`, from `15e31dc81` (base `5a9028e81` +
the brief). Owns `apps/win16/` and `apps/dos/`. Judge: the PACKED `.o88` and
its clusters; the unpacked image second. Every figure below is assembled
(`nice make -j1`, `nice make -j1 mega`; `/home/user/vc-logs/vsp1/pkgs.py`,
`disks.py`), never estimated.

## BASE AND TIP

| file | base packed | tip packed | delta | base image | tip image |
|---|---:|---:|---:|---:|---:|
| `build/win16.o88` (shipped) | 145,243 | **143,835** | **-1,408** | 36,830 | 36,807 (-23) |
| `build/megak/apps/win16.o88` (kern_mega arm) | 162,748 | **161,148** | **-1,600** | 38,634 | 38,611 (-23) |
| `build/dos.o88`, `kdos/DOS.O88`, `kdos360/DOS.O88` | 36,181 / 56,003 / 49,816 | unchanged | 0 | - | - |

WIN16's parts, shipped arm, unpacked -> lz4 (base -> tip):

| part | base | tip |
|---|---|---|
| image | 36,830 -> 28,876 | 36,807 -> 28,870 |
| 3 library (`.w16dlg`) | 64,192 -> 47,093 | 64,180 -> 47,132 (+39 packed: lz4 noise from the image's bss addresses moving by an odd 23, see TAKEN 2/3) |
| 5 loader (`.w16ld`) | 18,760 -> 14,543 | 18,737 -> **13,167** |
| 9 system library (`.w16sys`) | 18,464 -> 13,418 | 18,379 -> 13,346 |
| others (fonts, fp, icons, DOS core, DOS host, tsk, rare) | | within +-2 |

Disks (`disks.py`, clusters used):

| disk | base | tip |
|---|---:|---:|
| `win16-360.img` (1KB clusters) | 169 | **168** |
| `win16-720.img` | 169 | **168** |
| `win16.img` | 332 | **329** |
| `win16-120.img` | 332 | **329** |
| `megawin16.img` | 366 | **363** |
| `megawin16-120.img` | 366 | **363** |
| `os8088-360`, `setup-360`, `small360`, `apps.img` | unchanged (no WIN16 or DOS byte there moved) | |

Kernels: untouched (no kernel file edited). `make mega` ends RED in
`os88megaseg` at **3,394**, the base's reading (k-vid's item), not this
branch's.

## TAKEN

1. **WIN16's export rows stored as COLUMNS** (`win16.asm`, `w16load.inc`,
   `w16api.inc`; SPEC.md 124.19.1). The 690 rows of seven bytes (module,
   ordinal, argument bytes, part, handler) are now seven columns:
   `w16x_mod`, `w16x_ordl`, `w16x_ordh`, `w16x_argb`, `w16x_part` as bytes and
   `w16x_proc` as words (a handler is a label, which nasm cannot split into
   bytes; split planes would have packed 17 bytes better). Same 4,830 bytes;
   lz4 finds matches in a column of like values and not in interleaved
   records: **part 5 14,543 -> 13,167 packed (-1,376)**, unpacked -23 (the
   two readers are smaller: `w16_findexp` indexes by the row and lost its
   counter, `w16_bindrow` lost the `mul` by seven and loads the handler once
   before the slot search; its `.new` branch writes the slot from DX rather
   than reading it back). Not hot: once per import at load. Every column
   read is `cs:` as before (XSEC-OK marked). `tests/unit/t_w16xsec.py`
   (fast tier) reads the part and handler columns now, and passed: 690 rows.
2. **`w16_pk16` written into `w16_pkrow`** (`w16gdi.inc`, image; SPEC.md
   120.19's decode): the call/ret and BP go; the best match is kept as a
   distance byte (DH, at most 93) and its entry (CH) instead of `distance *
   16 + entry` in BP (four shifts and an OR a candidate gone); the nibble
   store takes its keep-mask in AH and one AND/OR pair. Same answer on every
   word, including the tie rule (the lowest entry, by `jae` on a strict
   compare as before). The 16bpp body sits after the loop's `ret`, reached
   by `jae .w` and returning by `jmp short .st` (the loop would not reach
   otherwise). Image **-23** (`w16_pk565` + `w16_pkrow` 229 -> 206; SPEC.md
   124.17.4 and the W16_NOPK comment updated). Per pixel FASTER (no call,
   ret, BP push, nor the 4 shifts per candidate x16).
3. **`w16d_565` written into `w16d_row`, and the 8-bit index copy gone**
   (`w16rgn.inc`, part 9; SPEC.md 120.26). The row no longer copies its
   indices into the buffer's upper half first: each index is read from
   `lpBits` and ES swapped to the palette's segment for the quad's three
   reads (push/mov/pop). Both depths share one loop reading blue, green, red
   at ES:BP; the RGB565 step is `shr ah,cl / and al,0FCh / shl ax,cl / shr
   dl,cl / or al,dl` with CL = 3 hoisted (checked exhaustively in Python
   against the old `w16d_565` over every red and green and five blues: 0
   differences). The count is BX (dec/jnz) so CL stays 3; CF = 0 at the end
   comes from the OR (commented). `w16d_hdr`: the width is still in AX for
   the stride (two `mov ax, [w16_dwid]` gone) and the display test is one
   `cmp dx, 1004h`. Part 9 **-85 unpacked, -72 packed**.
4. **`w16g_getpixel`'s packed path** (`w16draw.inc`, part 3): decodes into
   the LOW nibble (`mov bl, 1`) and joins the planar path's `.lo: and al, 15`
   instead of its own `mov cl, 4 / shr al, cl`; `xchg ax, si` for `mov ax,
   si`. -5.
5. **`w16_scrpix`** (`w16bmp.inc`, part 3): the pixel count computed once
   before the packed/planar split (`push cx`/`pop cx` round the planar
   path's shift). -7.

Items 4 and 5 are -12 unpacked in part 3, which is the library part kern_mega's
arm keeps 12 bytes under its 65,024 ceiling (SPEC.md 120.19) - that room is
now 24. Their packed effect is swamped by the lz4 noise of the odd -23 shift
of the image's addresses that every part names (part 3 +39 packed with no
part-3 growth); the file total is the judge and it moved -1,408 / -1,600.

Gates run: `nice make -j1` (fast tier: 59 passed, 0 failed), `nice make -j1
mega` (everything built; red only at megaseg's base 3,394),
`tools/stkbalance.py` over the five touched files (0 unbalanced paths),
`W16_TRACE` real-mode, `W16_TRACE -DW16_TRN=128` and the kern_mega
`W16_TRACE` arm assembled and packed (the buildmatrix rows `w16trace` /
`w16tracemega` - not run as rows).

## REFUSED

- Splitting `w16x_proc` into low/high byte planes: a handler is a relocatable
  label, which nasm refuses to mask or shift; a per-part base label would make
  it possible for 17 packed bytes.
- Hoisting the `cmp byte [w16b_pl], 16` in `w16_pkrow` into BH: 10 bytes
  either way.

## DEFERRED (be generous)

1. **WIN16 font faces' offset tables** (parts 0-2, `tools/w16font.py`,
   SPEC.md 124.7.1): `off[count]` as low/high byte planes packs 16px -104,
   12px -85, 8px +17 measured on the first face alone (the dialog face in
   each part not tried). A part-format change with the reader in the image
   (`mov al,[lo+c] / mov ah,[hi+c]`); ~-150..-250 packed for a few code bytes.
   Or drop `off[]` and compute it from `adv[]` at load into bss (190 bytes of
   bss a face).
2. **Other interleaved generated tables**: `w16_pnames` (389 bytes, rows of
   module/ordinal/binding/name), `w16_fixed`, `w16v_langs` (624, word +
   pascal string) - the same column treatment, tens of bytes each.
3. **DOS** (`apps/dos/`): not reached this pass. The DOS core (`doscore.bin`,
   16,570 -> 14,310, 86%) is in BOTH `DOS.O88` and `WIN16.O88`, so every byte
   there counts twice; `dos_int21` (3,350 with its handlers) is already
   table-dispatched. HANDOFF-APPS-SIZE-P2's structural items (the core inline
   in part 0 via `kerndos/`, box-drawing glyphs generated at launch in
   `apps/os88cp437.inc` - p-sdk's) stand as recorded there; DOS.O88 on
   `os8088-360.img` (LZB, 49,816) needs -168 to drop a 512-byte cluster.
4. `w16g_setdib`'s three `cmp byte [w16_dbpp], 8` (5 bytes each) could be one
   test and a register or flag byte held across the band loop: ~-8.
5. Re-test the lz4 parse per part after p-sdk's packer work: part 3 moved
   +39 packed with no growth of its own, which is the address-noise this
   pass cannot steer.

## WANTS THE OWNER

None.

## WANTS AN ABI BREAK

None (the export columns, the decode routines and the font idea are all
WIN16-internal; `apps/os88api.inc`, the SDK and every file format untouched).

## CROSS-FILE

None edited outside `apps/win16/`, `tests/unit/t_w16xsec.py` (the export
rows' reader, rows-to-columns in the same commit) and SPEC.md 120.19, 120.26,
124.17.4, 124.19.1.

## ROWS TO RUN (named, not run)

- Export columns (every WIN16 load binds through them): `w16xsec` (passed in
  the fast tier), `w16cens`, `w16censall`, `win16ne`, `win16nedos`,
  `win16samples`, `win16dll`, `win16tasks`, `win16big`, `win16pbrush`,
  `win16mines`, `win16calc`, `win16props` (GetProcAddress), and kern_mega's
  `win16megamemdc`, `win16megamenu`, `win16megactlproc`, `win16megadgroup`,
  `win16megahugega`, `win16megabigbmp`.
- Packed-display decode (items 2, 4, 5): `win16vesa` (soak) and its
  `tests/megaport.txt` twin.
- Depth DIBs (item 3): `win16dib` (soak) and its `tests/megaport.txt` twin.
- Build matrix: `buildmatrix` rows `w16trace`, `w16tracemega`.

## DEFECTS FOUND

None.
