# vsp1 p-office: the office packages, the Sticky Apps and the unrowed ones

Size pass vsp1, PACKAGES pass (disk bytes first). Branch `vsp1-p-office`,
cut from `15e31dc81` (the brief). The judge is the packed `.o88`
(`/home/user/vc-logs/vsp1/pkgs.py`) and its clusters (`disks.py`).

## BASE AND TIP

Assembled, `nice make -j1` and `nice make -j1 mega` in this tree (fast tier
59 passed, 0 failed; `make mega` stops only at `os88megaseg`'s 3,394 against
3,382, which is the base's reading and not moved here).

| package | image base -> tip | packed base -> tip |
|---|---:|---:|
| PiXEL (kern_big disks) | 41,769 -> 41,762 (-7) | 110,026 -> **109,930 (-96)** |
| PiXEL (kern_mega arm) | 41,934 -> 41,927 (-7) | 111,098 -> **111,050 (-48)** |
| Desk Clock | 16,832 -> 16,800 (-32) | 14,047 -> **14,028 (-19)** |
| Desk Clock, `APP_SMALL` | byte-identical | byte-identical |
| Install, Setup edition (`setup*.img`) | 15,788 -> 15,785 (-3) | 10,733 -> **10,720 (-13)** |
| Install, shipped and kern_mega editions | byte-identical | byte-identical |

Every other `.o88` in `build/` and `build/megak/apps/` is byte-for-byte the
base's size. Disks: no image's cluster count moved (`disks.py` diff empty) -
`office360.img` 21 free, `setup-360.img` 10, `apps.img` 3 as at the base. No
kernel and no module is touched.

**PiXEL's -96 is more than its -7**: the image shrinks by 7, and the packed
image then lets the parts start a paragraph earlier and lz4 parse the shifted
image better - measured, not estimated.

## TAKEN

1. **Desk Clock: `dk_gpack` written in at its one call** (`dkwid.inc`,
   SPEC.md 110.14.4 updated). No register is live after it in `dk_gsample`,
   so its six push/pops, the call and the ret went; ES is still DS where the
   save returns, so the 16bpp match is `REPNE SCASW` (CX then says the place:
   15 - CX, and 0 on a miss is white, as before) and the plane store a STOSW.
   `test byte [dk_dbpp], 8|16` replaces `cmp 4 / jbe` because it leaves the
   CF the `jc .none` reads clear. Image -32, packed -19, bss 0. `APP_SMALL`
   byte-identical (`cmp`). Cold path (once a paint, packed display only).
   **Equivalence**: a unicorn harness ran the base's `dk_gpack` and the new
   arm on 20,000 random samples: 8bpp byte-identical to the base in 9,986 of
   9,986; 16bpp equal to the SPEC's model in 10,014 of 10,014 - see DEFECTS 1
   for why the base is not.
2. **PiXEL: `px_artload`'s mono test as one shift** (`pxui.inc`). The three
   `cmp dl, VID_HERC/CGA/MCGA / je` (15 bytes) are `mov cl, dl / mov al,
   PXA_MONO >> 1 / shr al, cl / jc` (8): CF is bit DL of the mask; DL = 0
   shifts nothing and leaves the CF = 0 the `jc .out` before it left; an
   assembly-time check refuses a mask with kind 0 in it. Every kind 0..255
   gives the base's answer (1, 2, 5 mono; others colour). Image -7, packed
   -96 (mega -48). The -7 also puts PiXEL's 670 later routines back at an
   EVEN shift against `33356f648` (the VESA work had left them +63, odd).
3. **Install, Setup edition: the VBE answer read by `LODSW`** (`drivers.inc`):
   SI is the proc's own (popped at `.out`), `cmp ax, imm` is 3 bytes against
   `cmp word [mem], imm`'s 6. Image -3, packed -13.

Hot paths: none touched. No disk call added or removed.

## The questions the brief asked

* **Word and Scribe "ship unpacked, image = file": they do not.** Both are
  PARTED (SPEC.md 68.10, 95.8.8): the file is a 1,694/1,678-byte parts
  LOADER (`wdload.asm`/`scload.asm`) plus the program as two lz4 PARTS
  (Word 59,392 -> 39,356 and 3,204 -> 2,702; Scribe 51,712 -> 33,505 and
  9,245 -> 7,882). `pkgs.py`'s `image_unwrap` does not unwrap parts, so it
  reports the file twice. What really ships raw is the LOADER image, because
  `os88pkg` declines: lz4 saves 120 bytes of it but the in-place layout
  needs 2,086 (Scribe 2,070) of the 2,048-byte region, so the loader would
  claim 512 bytes more at launch. See DEFERRED 2 and WANTS THE OWNER 2.
* **Scribe/Note Pad/TexPad/Word/Sheet/PiXEL +47..77: one shared cause**, the
  `OS88_PREFER_GROW` macro (`apps/os88api.inc`, SPEC.md 120.18), at one use
  in each of the six (all six are in this row). It is **58 bytes at a use,
  not the 47 its comment and SPEC.md 120.18 say** (PiXEL's `px_entry` 185
  -> 243). It is p-sdk's file and the ABI-locked one: CROSS-FILE 1.
* **Desk Clock**: taken (1). `tools/os88stik.py`'s hand-kept numbers are bss
  offsets and `DK_BSS`, none of which moved (`DK_BSS` is the DKV chain, not
  the image); `t_stik` is in the fast tier that passed.
* **Install +92** is the Setup edition's VBE probe and fifth driver row
  (`drivers.inc`); the shipped edition did not move. Taken: (3). The rest is
  strings that are padded on purpose (fixed-width rows drawn over the last).

## REFUSED

* **Sheet's all-zero `sh_pref` table into bss**: 12 image bytes, ~2-3 packed
  under lzb, against an edit of the literal `OS88_BSS 9503` and its
  assertions. Not worth the risk at that size.
* **PiXEL's `push bx / pop bx` round `OSAPI_FSX_CAPS`**: the contract lists
  AX and DL out, so BX is kept and the pair is 2 bytes - but it would undo
  (2)'s parity fix (an odd net), and the brief's "every byte" does not
  outrank keeping 670 routines where they were measured. Re-weigh with a
  second byte.

## DEFERRED (estimates, labelled)

1. **The six `OS88_PREFER_GROW` sites in package-local lean form**, if p-sdk
   cannot ship CROSS-FILE 1: each site's liveness is read (Note Pad, Word,
   Scribe: BX and CF are owed, CF is known 0 there, so `push bx ... pop bx /
   clc`; PiXEL, Sheet, TeXpad: BX only, each ends in its own `clc`). ~9-10
   image bytes a site, ~55 in all, ~40 packed (est.). Not built: six hand
   copies of an SDK macro is the "looks foreign" the brief warns about.
2. **Word's and Scribe's loader packable without a bigger region**: the
   packed loader must reach 1,536 bytes - 38 more for Word, 22 for Scribe -
   and then each file is ~160 bytes smaller (est.). Most of the loader is
   `os88parts.inc`/`os88partsbody.inc` (p-sdk's); `wdload`'s own code is
   ~60 bytes.
3. **BoraType's `tf_stext`** (C, `bt_face.c`, added by the MCGA work)
   duplicates `tf_text`'s clip test; a shared inner taking the ink would save
   ~20-30 bytes (est., C toolchain not set up here). If BoraType is p-games'
   (a typing game), it is theirs.
4. **Sheet's own code** (55,251 image) was deferred by apps size passes 1
   and 2 to its rework and was not read here beyond its entry.

## WANTS THE OWNER

1. **LZB for the PARTS of the disk-bound office packages** (`--part-compress
   lzb`, which the kernel already decodes - kdos360's DOS.O88 ships so, and
   the parts' format byte is per package). Measured on this tree's parts:

   | package | now | LZB parts | LZB parts + image | disk it relieves |
   |---|---:|---:|---:|---|
   | PiXEL | 109,930 | ~99,740 | ~95,724 (-14.3 KB) | office360 (21 free) |
   | Sheet (image already LZB) | 87,216 | 80,331 (-6,885) | - | office360, apps.img (3 free) |
   | Word | 43,758 | 38,130 (-5,628) | - | its own disk |
   | Scribe | 43,082 | 37,500 (-5,582) | - | office360 |
   | Wallpaper (WALLIMP) | 30,046 | 26,990 (-3,056) | - | 1.44MB/720/1.2 system disks, util360 |

   The price is decode time: LZB is ~4x LZ4's ~50.6 cycles a byte. Word's
   and Scribe's part 0 is the program, decoded every launch: ~+1.5 s a
   launch on a 4.77 MHz 8088 after the ~0.4 s of disk it saves (estimated,
   not measured). Sheet's, PiXEL's and Wallpaper's parts are lazy (a chart,
   a decoder, the editor): the price is on first use. The owner's LZB rule
   (Makefile `LZBPKGS`: "a package whose disks matter more than its launch",
   and it must save a cluster) covers Sheet's image and not its parts; under
   COMPRESS=lz4 the flag would have to be `$(PKGZBFMT)`.
2. **Word's and Scribe's loader packed by letting the launch region grow 512
   bytes** for the ~120 file bytes each (the loader region is freed at the
   rehome, so it is a launch-time peak, not a resident cost).

## WANTS AN ABI BREAK

* **`OS88_PREFER_GROW_NOKEEP` in `apps/os88api.inc`** (an added macro: no
  cell moves, no `PKG_FMT` bump, but `abilock --update` re-fingerprints, so it
  is frozen this pass). Keeps BX only and lets the caller own the flags:
  ~10 bytes a use x 6 uses (all six in this row), ~55-60 image bytes. Same
  item as CROSS-FILE 1.

## CROSS-FILE

1. **p-sdk, `apps/os88api.inc`'s `OS88_PREFER_GROW`**: 58 bytes at a use, not
   47 (the comment and SPEC.md 120.18 are wrong). Its `push si / pop si` are
   dead by `OSAPI_VIDEO`'s contract (SI is not an output): -2 a use, -12 over
   the six, still a change to the locked file. A NOKEEP form: above.
2. **p-sdk, the parts loader** (`os88parts*.inc`): Word's and Scribe's loader
   images are 38 and 22 packed bytes short of packing in their own region
   (DEFERRED 2); every byte off `op_load`'s common path counts there.

## ROWS TO RUN (named, not run)

* Desk Clock: `deskclock`, `stik` (`t_stik` passed in the fast tier),
  `mega-vesablitp` (its RED is the packed sample - it now samples the top
  pixel too, see DEFECTS 1), `vesafaces`/`mega-vesafaces`, and the CGA/Herc
  Desk Clock rows (`grep -n deskclok tests/suite.py`) for the planar path.
* PiXEL: `vesapx`, `pxbench`, `pixel*` rows, the MCGA/CGA/Hercules face rows
  (`grep -n "pixel\|pxart" tests/suite.py`) - `px_artload`'s mono test.
* Install: `setupwizard` and the Setup-edition rows (`grep -n setup
  tests/suite.py`), on a VBE machine (`megabank-*` / 86Box VESA profiles)
  for the VESA row's Detected state.

## DEFECTS FOUND

1. **Desk Clock on a 16bpp desktop sampled the corner's TOP pixel as colour
   0** (fixed in TAKEN 1). The base's `dk_gpack` called `.ix` twice and kept
   the first answer in AH; at 16bpp `.ix` ended `mov ax, di`, zeroing AH, so
   row 0 always read black: a dithered ground showed half its pixels black in
   the dial's corners. 8bpp was right (its path wrote AL only). The harness
   found the base wrong in 9,484 of 10,014 16bpp samples.
2. **`OS88_PREFER_GROW`'s stated cost (47) is 58** (CROSS-FILE 1).
3. **`pkgs.py` reports a parted package's file as its image** (Word, Scribe,
   wallimp, PiXEL...): `os88pkg.image_unwrap` does not unwrap parts. The
   brief's "ship UNPACKED" came from it.
