# vsp1 agent "p-video" - Video, Tracker, XTMP3, WaveRack, MIDIRack, MODPlug, Audio

Size pass vsp1 (PACKAGES pass: disk bytes first), branch `vsp1-p-video`, cut
from `15e31dc81` (the brief; base `5a9028e81`). Scope (BRIEF.md 2):
`apps/video/`, `apps/tracker/`, `apps/modplug/`, `apps/audio/`,
`apps/xtmp3/`, `apps/waverack/`, `apps/midirack/`. TAKEN outside those
directories, free files: `tools/os88wrart.py` (WaveRack's art generator,
writes only WaveRack's `build/wrart.inc`) and `tools/os88x3art.py` (XTMP3's,
writes only `build/x3art.inc`/`x3art.bin`).

No kernel, module, driver, shared include or ABI byte moved. Commits:
`dbb309cf3` (Tracker, WaveRack, XTMP3), `e42ea17d2` (Video's cold part, the
parity pads).

## BASE AND TIP

Every figure assembled and packed in this tree (`pkgs.py`, `disks.py`;
base = `/home/user/vc-logs/vsp1/base-*.txt`). Packed = the `.o88` file.

**Packages, shipped build** (`build/`):

| package | image base -> tip | bss base -> tip | packed base -> tip | 512 B clusters |
|---|---:|---:|---:|---:|
| VIDEO.O88 | 61,728 (unchanged; cold part 1,072 -> 1,064) | 2,621 | 49,125 -> **49,117 (-8)** | 96 -> 96 |
| TRACKER.O88 | 32,091 -> 32,077 (-14) | 11,200 | 26,112 -> **26,091 (-21)** | 51 -> 51 |
| WAVERACK.O88 | 43,986 -> 42,936 (-1,050) | 7,779 -> 8,982 (+1,203) | 33,924 -> **33,722 (-202)** | **67 -> 66** |
| XTMP3.O88 | primary 45,352 -> 45,484 (+132); art part 12,985 -> 13,024 (+39) | 14,360 | 96,047 -> **95,663 (-384)** | **188 -> 187** |
| MIDIRACK, AUDIO, MODPLUG | unchanged | | 30,131 / 9,151 / (not shipped) | |

**kern_mega's arms** (`build/megak/apps/`, `make mega`'s `-DPKG_MEGA`):

| package | image base -> tip | packed base -> tip | 512 B clusters |
|---|---:|---:|---:|
| VIDEO.O88 | 62,299 (unchanged; cold part 1,471 -> 1,463) | 53,565 -> **53,557 (-8)** | 105 -> 105 |
| TRACKER.O88 | 33,145 -> 33,131 (-14) | 26,642 -> **26,617 (-25)** | **53 -> 52** |
| WAVERACK.O88 | 44,183 -> 43,133 (-1,050); bss +1,203 | 34,132 -> **33,984 (-148)** | 67 -> 67 |
| XTMP3.O88 | primary 46,880 -> 47,012 (+132); art part +39 | 97,128 -> **96,760 (-368)** | **190 -> 189** |

**Disks** (`disks.py`, every other image identical in count):

| disk | base free | tip free |
|---|---:|---:|
| `apps.img` | 3 | **5** (WaveRack -1, XTMP3 -1) |
| `apps120.img` | 12 | **13** (WaveRack -1) |
| `megaapps.img` / `megaapps120.img` | 375 / 112 | **376 / 113** (Tracker -1) |
| `megaxtmp3.img` / `megaxtmp3-120.img` | 2,356 / 1,880 | **2,357 / 1,881** (XTMP3 -1) |

The 1 KB-cluster disks (`apps360`, `apps720`, `media360`, `more720`) move by
no cluster: XTMP3 on `media360` is 94 clusters at 95,663 (93 needs 95,232),
WaveRack is not on them.

**Heap (image + bss, the second measure).** Tracker -14, Video's cold part
-8 on both arms. WaveRack **+153** (image -1,050, bss +1,203: the twelve
made digits of the set in use, 1,200 bytes, plus 3 of key). XTMP3 **+171**
(primary +132 of code; the art part +39 = -1,793 of digits it no longer
stores, +1,832 of zero caches). Both are the price of making the digits
once rather than at every draw (REFUSED 2 is the other shape, and it is
slower); disk is this pass's first measure, and the claims are said here.

Kernels: not built differently by anything here (`make` rebuilds them for
the build number only).

## TAKEN

1. **Tracker: `tui_track`'s centring and `tui_fsclr`** (the VESA full-screen
   layout's added code, SPEC.md 45.6). The centring pushed and popped CX and
   DX round arithmetic whose result it then overwrote (`mov cx, 640` /
   `mov dx, 480`): -4. `tui_fsclr` had one caller (`tui_draw_all`), which
   reloads every register it takes right after it, so it is written in at
   the call without its four push/pop pairs, its call/ret, or TSETC's
   push/pop of AX: -12. One never-run `nop` (after `tui_draw_all`'s
   `jmp .about`) keeps the 541 routines after it at the even shift they had
   (os88rdiff: 0 at an odd shift, both arms). Net image -14, packed -21
   shipped / -25 arm: **megaapps and megaapps120 one cluster each**. Faster
   on the full redraw it touches (16 fewer stack operations a paint).
2. **WaveRack: the digit sets as their seven segments** (SPEC.md 123.11
   updated). A seven-segment digit is the OR of its segments, each drawn
   alone at the digit's whole size (`fill_poly` only sets pixels), so
   `tools/os88wrart.py` now emits each set as seven segment pictures
   (`wrart_<set>_s0..s6`, `wrart_<set>_tab` their records) plus
   `wrart_dsegm`'s twelve masks, and PROVES at every generation that every
   digit of every set is the OR of its segments, bit for bit (it exits
   otherwise). `wd_dmake` (wrdraw.inc, 104 bytes) ORs them into the twelve
   digits in the bss (`wd_dig`, 12 x `WRART_DSLOT` = 1,200; `wd_dset` the set
   held, `wd_dsz` a record's bytes) the first time a set is drawn and again
   only when the layout's set changes; `wd_bdigs` calls it (a compare when
   current) and takes the made record by index. Image -1,050, packed -202
   (arm -148): **apps.img and apps120 one cluster each**. Drawing a digit
   costs exactly what it did (one `wd_bor` of a full record); the one-off
   making is 12 digits x ~5 segments of an unshifted byte OR, about 0.1 s on
   a 4.77 MHz XT for FULL's set, once per layout change. Equivalence: a
   unicorn harness against the built image (`wd_dmake` run for each of the
   three sets, every record compared with the generator's own digit, every
   register and SP checked) - ok; RED with one mask bit flipped in
   `wrart_dsegm` (three sets' '3' reported).
3. **XTMP3: the same, in its art part** (SPEC.md 121.8 updated). Six digit
   sets (`tf tm tc nf nm nc`) emitted by `tools/os88x3art.py` as seven
   segments each plus `x3art_dsegm`, the union proved at generation. The
   made digits cannot live in the primary's bss, because `x3d_bor`, the
   band compositor, reads every source through ES = `[x3_artseg]`; so the
   generator appends two runs of ZEROS to the art part - `x3art_dct` (the
   time sets', 4 + 12 x 112) and `x3art_dcn` (the thin sets', 4 + 12 x 40),
   each led by the set it holds and the records' stride - which LZ4 packs to
   a few bytes, and `x3d_dmake` (x3draw.inc) makes a set into its cache
   once, keyed by the set record. The set record gains `X3DS_BUF` (its
   cache; xtmp3.asm's `X3DSET`, package-internal). Nothing else of the
   compositor changes. The art part is eager and in the carve, which moves
   with its contents (SPEC.md 121.10.1); a part read again would be zeros
   with key 0, so the cache remakes itself. One never-run `nop` after
   `x3d_dmake` keeps the 941 routines after it at an even shift (both
   arms). Packed -384 (arm -368): **apps.img one cluster, megaxtmp3 and
   megaxtmp3-120 one each** (the arm with 8 bytes to spare under 189).
   Equivalence: a unicorn harness with the built primary and the built art
   part, every set made and compared with the generator's digit, the
   registers, DS/ES and SP checked, and a SECOND call checked to write
   nothing (the cache) - ok on both arms; RED with one `x3art_dsegm` bit
   flipped.
4. **Video: `vp_v8deep`** (the cold part's 16bpp Preview poster, SPEC.md
   120.23; `apps/video/vcold.asm`, both builds). It worked a row's pixel
   count out of `[vp_pwb]` on every row (`mov bp, [vp_pwb]` + three
   shifts) and again at the end for `vp_pbw`/`vp_ppx`: once, at the top,
   into BP (`vp_plset`, the only call between, keeps every register; the
   trampoline touches none). Part -8 raw, packed **-8 both arms**, faster
   per row. The player's image is byte-identical, so `rdiffhot.txt`'s 391
   hot routines are untouched.

## REFUSED

1. **Tracker: TSETC as per-colour entry points** (`tui_scbg: push ax; mov
   al, TC_BG; jmp short tui_setcol.ax`, the sites a 3-byte call where the
   macro is 7). Image -91 and 12 cycles a use FASTER, but LZ4+E8 had been
   packing the repeated `push ax / mov al, imm / call` for ~3 bytes a site:
   packed **+16 shipped, +38 on the arm** with all seven multi-use colours,
   and +1 / +36 with TC_BG's alone. The packed file is the judge.
2. **WaveRack: digits composed at DRAW time** from the segments (no cache,
   no bss): packed -257 (55 more than TAKEN 2) and bss +0, but every digit
   becomes ~4.9 `wd_bor` passes instead of one - the big time's six digits
   go from ~78k to ~380k cycles, ~64 ms more per time update on a 4.77 MHz
   XT while recording or playing. THE SPEED RULE refuses it.
3. **XTMP3: the cache's key and stride BEFORE the label** (records at the
   label, `[es:si-2]` / `[es:bx-4]`): image -4 more but packed +16 on the
   arm, which crossed back over the 189-cluster line. Measured, reverted.

## DEFERRED (estimated, labelled - the next pass's list)

1. **Video, the shipped image: 27 bytes from a 512-byte cluster's edge the
   wrong way** - 96 clusters needs -485 packed and the arm's 105 needs
   -317. The owner's standing rule for Video (HANDOFF-APPS-SIZE-P2 4.5:
   speed and stability outrank size; play-path routines keep base address
   PARITY) leaves the cold UI code: est. -10 to -40 a sweep of
   `vp_canp1`'s MCGA arm (`jmp .say` is near now; a shared `.say` tail),
   `vp_deepq`'s BX save (its one caller, `vp_psize`, re-reads BX? check),
   every change before `vp_rsfirst` paired or padded to an even shift
   (`os88rdiff ... --hot-file apps/video/rdiffhot.txt` after each).
2. **Video's cold part, `vp_v8deep`'s plane loop** duplicates the
   image's `vp_mpset` in the shipped build (~10 bytes); calling it is a far
   trampoline (`VPC`), which costs most of what it saves - est. -4.
3. **WaveRack, the logo at 2x** (`wrart_logo`, `scale(b, 2, 2)` of a 10-row
   word): stored at 1x and doubled when the static parts are drawn - est.
   -40 to -70 packed net of a doubling op in `wf_deco`; needs a new op kind
   or a one-off bss copy (RAM +300).
4. **WaveRack and XTMP3, the CGA pictures** (`h_*`, `rows_every`/`rows_or`
   of the 13-row ones to 7): derivable at draw time from the 13-row picture
   by OR-ing row groups - est. -60 to -100 packed each, a row-group OR in
   the picture put. Not on a hot path.
5. **WaveRack's arm: 192 packed from a cluster** (33,984; 66 clusters needs
   33,792) - items 3-4 together might reach it.
6. **XTMP3 on `media360`** (1 KB clusters): 431 more packed for 93.
7. **MIDIRack** (30,131; -435 for a cluster on every disk it rides): its
   tables are already second differences expanded at entry (`mrt_unz`,
   SPEC.md 105.6.1); the colour face is a part. Not swept this pass.
8. **Audio** (LZB, 9,151; -447 for apps.img's 17 clusters, -959 for the
   360 KB disks' 8) and **MODPlug** (on-demand, ships on no disk): not
   swept.

## WANTS THE OWNER

- The heap trade of TAKEN 2 and 3: WaveRack +153 bytes of image+bss and
  XTMP3 +171 (+39 of them in its art part's claim) for -202 and -384 packed
  and three clusters on the 512-byte apps disks. Taken under "disk bytes
  first"; the shape that costs no RAM is REFUSED 2 (slower).

## WANTS AN ABI BREAK

None.

## CROSS-FILE

- **CDRack** (`tools/os88cdart.py`, `apps/cdrack/`; no row of BRIEF.md 2,
  so p-office's): its five digit sets (`dl cb cs cb2 cs2`) are, measured
  here, exactly the OR of their segments too - 3,672 bytes of digits that
  pack to 758 in isolation; as segments 2,142 bytes packing to 332. The
  WaveRack shape (a `*_dmake` into the bss, once a set) is est. **-300
  packed** net of ~110 bytes of code, +~150 heap.
- Any other retro-face package with seven-segment art (`tools/os88*art.py`
  grep `SEGS`): the same test, the same shape.

## ROWS TO RUN (named, not run)

- **Tracker** (the VESA full-screen path and every full redraw):
  `vesatrk`, `trktxsurf`, `trkcompact` (and its `tests/megaport.txt`
  port), `trkclick`, `trkscrl`, `trklcd`, `trkface`, `trackmove` (mega
  port), `ringmove-tracker`.
- **WaveRack** (the digits of the big time, every layout): `waverack`,
  `waverackplay`, `waverackedit`, `waverackdisk`, `waverackrec`,
  `waverackmega`, `waverackhuge`; `wrsim` (`tests/unit/t_wrsim.py`, which
  also runs the art's `--selfcheck`).
- **XTMP3** (the time and total digits, the art part's caches moving with
  the carve): `xtmp3live`, `xtmp3xt`, `xtmp3move`, `x3mega`, `x3huge`,
  `x3live386`.
- **Video** (`vp_v8deep`, the 16bpp poster, both arms): `videodepth`,
  `mega-videodepth`; `videomcga` (the same part).
- Fast tier and `make mega` ran green here (to the base's `megaseg` 3,394,
  which is not this branch's).

## DEFECTS FOUND

None in the code swept. One measuring trap, for whoever sizes a generated
art include next: `os88rdiff` builds BOTH sides with the working tree's
`build/wrart.inc`, so its base `.text` for WaveRack (42,828) is not the base
package's (43,986) - compare the packed files, as this note does.
