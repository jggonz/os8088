# LZSA PROOF - is there a codec near LZ4's decode speed with materially better ratio?

Independent measurement, 2026-12-09, worktree detached at `fe5fca3e`. Every number is labelled
**MEASURED** (MartyPC cycle-accurate 8088 5150 / GLaBIOS, or an exact host byte count),
**COUNTED** (derived arithmetic on measured quantities) or **ESTIMATED** (a model).

## 0. Answer

**Yes, but it is a modest point, not a big one.** LZSA1's byte-aligned format, with an optimal parse
that charges each token a fraction of a byte (lam = 1), is

* **5.6% smaller than the tree's LZ4 over everything the OS ships** (2,408,402 vs 2,550,179 bytes,
  -141,777 bytes over 291 distinct shipped streams; MEASURED byte counts), and
* **+7-10% decode time on code** (MEASURED on Note Pad, Paint, Word, a Regulus group, all with the E8
  filter), **4-6% FASTER than shipped LZ4 on the kernel image and on BEVERLY.MOD** (MEASURED),
* for **+221 resident bytes** of `.cold` (a third arm in kernel/lz.inc; MEASURED symbol span) plus ~10 of
  dispatch.

On a 360KB floppy the smaller file pays for the extra decode: the whole corpus loads **~3% faster**
(ESTIMATED, 400 ms per track-run int 13h). On a hard disk it is **~7% slower** (decode only).
It saves **6-20 clusters per 360KB disk** (14 sectors on the system disk, 9 KB on apps360; COUNTED).

Two more findings fall out of the same proof and are arguably worth more:

1. **LZSA2 is LZB's ratio at ~0.7x LZB's decode time.** Over the 51 streams the build ships LZB today,
   LZSA2 = 415,525 bytes vs LZB 415,990 (MEASURED), and decodes in 0.68-0.75x LZB's cycles (MEASURED).
   Over the whole corpus LZSA2 is 13.6% smaller than LZ4 - *better than LZB's 12.8%*. It is still
   2.2-3.1x LZ4's decode time, so it does not answer the LZ4-speed question; it answers the LZB one.
2. **The tree's LZ4 parse is size-optimal and therefore slow to decode.** The SAME format, parsed with a
   token price of one byte, decodes **3-11% faster** for **+0.1%** bytes (+2,783 bytes corpus-wide,
   1-4 clusters a disk). No decoder change, no ABI change.

What does NOT exist (MEASURED): a format within 10-25% of LZ4's decode time that gets anywhere near
LZB's ratio. LZSA2 at its fastest useful parse (lam = 2 bytes) is still +22% on Note Pad and only 1.8%
smaller than LZ4; LZSA1 at the same speed is smaller. The middle of the frontier belongs to LZSA1.

## 1. Formats (all carry os8088's container unchanged: T word, symbols, T raw bytes, `_cut` at the first peak, so in-place expansion needs no margin, and the E8 escape)

**LZSA1** (Emmanuel Marty's block format, byte for byte except that there is no EOD marker: the T-word
tail ends the symbols, as for LZ4/LZB). Token `O|LLL|MMMM`:
* `O` 0 = one offset byte (offset word FFxx: offsets 1..256), 1 = a negative 16-bit word.
* `LLL` literals 0..6; 7 = extension byte b: b < 249 -> 7+b; 249 -> 256 + next byte; 250 -> next word.
* `MMMM` match - 3 (3..17); 15 = extension byte b: b < 238 -> 18+b; 239 -> 256 + next byte; 238 -> next word.
* Order: token, literal extension, literals, offset, match extension. Offsets are stored NEGATIVE, so the
  decoder's `add ax, di` is at once the source address and lz_match's range check (CF=1 <=> offset <= DI).

**LZSA2** (field-compatible re-spelling: same field widths and length/offset classes as published,
offset bits laid out for an 8088 OR/SUB instead of the published bit order - identical ratio).
Token `XYZ|LL|MMM`; nibbles high-half first.
* `LL` literals 0..2; 3 = nibble n: n < 15 -> 3+n; 15 -> byte b: 239 -> word, else 18+b.
* `MMM` match - 2 (2..8); 7 = nibble n: n < 15 -> 9+n; 15 -> byte b: 233 -> word, else 24+b.
* `XYZ`: `00Z` 5-bit (FFE0|nib<<1|Z), `01Z` 9-bit (FE00|Z<<8|byte), `10Z` 13-bit
  ((E000|nib<<9|Z<<8|byte)-512), `110` 16-bit negative word, `111` REP (last offset).

**LZT** (this proof's variant, ratio only - no 8086 decoder written): LZSA1's bytes plus a rep-offset
mode (token bits 7-6 = 1-byte / 2-byte / rep), literal count in the low three bits. 8.3% smaller than
LZ4 corpus-wide vs LZSA1's 6.3% (MEASURED bytes). Its decoder would carry LZSA2's rep word, so its speed
sits between the two; not measured.

**Parsers** (all exact shortest-path over the same frontier match lists, so formats are compared, not
parsers): LZ4 = the tree's `os88lz.lz4_compress(tight=True)` (exact backward DP; the lam copy reproduces it
byte for byte at lam=0, checked on four files). LZSA1 = the same backward DP over sequence starts, literal-tier windows exact.
LZSA2/LZT = forward DP with 4 arrivals per position (distinct rep offsets), as lzsa's own optimiser.
LZB = `os88lz.compress` (with `deep=` where the build uses it). **lam** = extra bytes charged per token
(speed-aware parse; lam=0 is size-optimal). Every stream of every format was round-tripped on the host
(291 x 8 streams) and every MartyPC payload's output was compared byte for byte (MEASURED: 64/64 ok).

## 2. Corpus - everything the OS ships compressed (MEASURED bytes)

Built into a private tree (`make BUILD=... ` of the 16 shipped images: the 360KB set incl. small360,
win16-360, arcrel360, setup-360, plus os8088.img/apps.img) with os88lz instrumented to log every
compress call; a logged stream counts only if its exact output bytes occur in a file on a shipped image.
291 distinct streams, 4,259,636 raw bytes. Filter (E8) taken per stream exactly as the build does
(kept when shorter). The kernel's three KERNEL.SYS blocks (kern_big 2, kern_small 1) are compared as
plain tail streams for every format (the shipped blob uses an LZ4 dictionary block, which no other
format here has).

| class | # | raw | shipped | LZ4 | LZ4 lam1 | LZSA1 | LZSA1 lam.5 | LZSA1 lam1 | LZT | LZSA2 | LZB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| kernel image (KERNEL.SYS blocks, big+small) | 3 | 158,224 | 126,778 | 124,843 | 125,151 | 120,224 | 120,476 | 121,627 | 119,015 | 113,290 | 112,301 |
| packages (asm + C, incl. parts) | 161 | 3,070,327 | 1,779,497 | 1,832,428 | 1,834,807 | 1,713,872 | 1,715,185 | 1,726,481 | 1,673,357 | 1,575,296 | 1,594,052 |
| data files (MOD, MIDI, fonts, docs, wallpaper, worlds) | 48 | 274,892 | 108,961 | 108,947 | 109,063 | 99,574 | 99,635 | 99,947 | 96,891 | 91,326 | 93,471 |
| Regulus Run (module groups, text) | 25 | 269,321 | 197,273 | 199,491 | 199,740 | 188,530 | 188,667 | 189,912 | 183,969 | 172,360 | 172,374 |
| Regulus Run (package parts) | 13 | 239,645 | 95,483 | 96,866 | 97,036 | 89,606 | 89,651 | 90,345 | 88,388 | 83,076 | 84,430 |
| kernel modules (.DRV on-demand) | 21 | 127,748 | 96,693 | 96,693 | 96,850 | 92,202 | 92,274 | 92,860 | 91,063 | 86,353 | 86,452 |
| drivers | 20 | 119,479 | 86,735 | 90,911 | 91,030 | 86,636 | 86,678 | 87,230 | 85,712 | 81,289 | 81,174 |
| TOTAL | 291 | 4,259,636 | 2,491,420 | 2,550,179 | 2,553,677 | 2,390,644 | 2,392,566 | 2,408,402 | 2,338,395 | 2,202,990 | 2,224,254 |

| class | LZ4 lam1 | LZSA1 | LZSA1 lam.5 | LZSA1 lam1 | LZT | LZSA2 | LZB |
|---|---|---|---|---|---|---|---|
| kernel image (KERNEL.SYS blocks, big+small) (vs LZ4) | +0.2% | -3.7% | -3.5% | -2.6% | -4.7% | -9.3% | -10.0% |
| packages (asm + C, incl. parts) (vs LZ4) | +0.1% | -6.5% | -6.4% | -5.8% | -8.7% | -14.0% | -13.0% |
| data files (MOD, MIDI, fonts, docs, wallpaper, worlds) (vs LZ4) | +0.1% | -8.6% | -8.5% | -8.3% | -11.1% | -16.2% | -14.2% |
| Regulus Run (module groups, text) (vs LZ4) | +0.1% | -5.5% | -5.4% | -4.8% | -7.8% | -13.6% | -13.6% |
| Regulus Run (package parts) (vs LZ4) | +0.2% | -7.5% | -7.4% | -6.7% | -8.8% | -14.2% | -12.8% |
| kernel modules (.DRV on-demand) (vs LZ4) | +0.2% | -4.6% | -4.6% | -4.0% | -5.8% | -10.7% | -10.6% |
| drivers (vs LZ4) | +0.1% | -4.7% | -4.7% | -4.0% | -5.7% | -10.6% | -10.7% |
| TOTAL (vs LZ4) | +0.1% | -6.3% | -6.2% | -5.6% | -8.3% | -13.6% | -12.8% |

("shipped" mixes the LZB packages and the dictionary-blocked kernel; the comparison columns put every
stream in one format.)

## 3. Decoders (8086, NASM `cpu 8086`, `-w+error`) and their bytes (MEASURED symbol spans)

Written as two more arms of kernel/lz.inc in KHP_LZ's style (kern_big's/kern_mega's shipped arm): same
frame, BP = source checkpoint, DX = output budget, CH=0 invariant, and every slow path (budget refusal,
offset past DI, 64KB crossing of either pointer, the 16KB literal pieces, the checkpoint slides, the raw
tail, the E8 inverse, the 24-bit input door) goes through the SHARED lz_take/lz_copy/lz_match/lz_at/
lz_tail - so the contract (bounds, segment crossing, in-place tail, preset dictionary = DI > 0,
32-bit output length) is lz.inc's by construction. The 107KB and 116KB payloads cross 64KB on both
sides and decode correctly (MEASURED).

| decoder | bytes | where | note |
|---|---|---|---|
| LZ4 arm, KHP_LZ (kern_big/mega today) | 195 (175 + lz_tail 20, incl. lz_len) | .cold | from build/kernel.map |
| LZB arm, KHP_LZ | 156 | .cold | |
| lz.inc module whole, kern_big | 655 | .cold | lz_decomp_x .. lzf_decomp |
| LZ4 arm, kern_small (no KHP) | 135 (95 + tail 20 + len 20) | .cold | smallk map |
| **LZSA1 arm, speed-tuned** | **221** | .cold | measured below |
| LZSA1 arm, size-tuned | 215 | .cold | 4-6% slower (MEASURED r4.json) - not worth 6 bytes |
| LZSA2 arm | 342 | .cold | rep offset on the stack top (no register left under the bounded contract) |
| 4-format door/dispatch vs 2-format | +19 | .cold | untrimmed |
| boot blob kz_expand (LZ4, unbounded) | 66 | .boot2 (freed after boot) | |
| boot blob kzs1_expand (LZSA1, unbounded) | 82 | .boot2 | assembled, NOT run; needs the kernel-block encoder to use only the word escapes (250/238) |

Resident cost of ADDING LZSA1 (LZ4 must stay: every package already on a user's disk is LZ4):
kern_big +~231 B `.cold` (resident), kern_mega +~231 B (above 1MB, counted all the same - RAM is RAM),
kern_small ~+150-170 B (ESTIMATED: a non-KHP arm in that kernel's style was not written), os88cz.com +~231,
boot blob +16 (transient). Adding LZSA2 as well: +342 more. If a flag day ever re-packed everything,
LZSA1 REPLACING LZ4 would be +26 B net on kern_big.

## 4. Speed (MEASURED: MartyPC 5150, 4.77MHz 8088, GLaBIOS POSTed so DRAM refresh is running, IF=0,
cycles between the call and the return of lz_decomp_x, output compared byte for byte)

Load columns add an ESTIMATED read cost: one int 13h per track run, 400 ms each, 4,608 B a call on
360KB and 9,216 on 1.44MB, prorated (a file's real call count is the ceiling of that, plus alignment).

| payload (raw bytes) | codec | packed | vs LZ4 | decode cycles | c/byte | decode ms | x LZ4 | 360KB reads (calls x 400ms) | load ms 360KB | load ms 1.44MB |
|---|---|---|---|---|---|---|---|---|---|---|
| kernel.bin (106976) | LZ4 (shipped parse) | 84104 | +0.0% | 3979110 | 37.2 | 834 | 1.00 | 18.25 | 8135 | 4485 |
| kernel.bin (106976) | LZ4 lam=1 (same format) | 84339 | +0.3% | 3522060 | 32.9 | 738 | 0.89 | 18.30 | 8059 | 4399 |
| kernel.bin (106976) | LZSA1 lam=0 | 81561 | -3.0% | 6834899 | 63.9 | 1433 | 1.72 | 17.70 | 8513 | 4973 |
| kernel.bin (106976) | LZSA1 lam=0.5 | 81790 | -2.8% | 4525703 | 42.3 | 949 | 1.14 | 17.75 | 8049 | 4499 |
| kernel.bin (106976) | LZSA1 lam=1 | 82654 | -1.7% | 3800927 | 35.5 | 797 | 0.96 | 17.94 | 7972 | 4384 |
| kernel.bin (106976) | LZSA2 lam=0 | 77374 | -8.0% | 12308075 | 115.1 | 2580 | 3.09 | 16.79 | 9297 | 5939 |
| kernel.bin (106976) | LZB | 76878 | -8.6% | 18229893 | 170.4 | 3822 | 4.58 | 16.68 | 10495 | 7158 |
| notepad.bin (17995) E8 | LZ4 (shipped parse) | 14757 | +0.0% | 1054964 | 58.6 | 221 | 1.00 | 3.20 | 1502 | 862 |
| notepad.bin (17995) E8 | LZ4 lam=1 (same format) | 14782 | +0.2% | 1021183 | 56.7 | 214 | 0.97 | 3.21 | 1497 | 856 |
| notepad.bin (17995) E8 | LZSA1 lam=0 | 13963 | -5.4% | 1375480 | 76.4 | 288 | 1.30 | 3.03 | 1500 | 894 |
| notepad.bin (17995) E8 | LZSA1 lam=0.5 | 13979 | -5.3% | 1225168 | 68.1 | 257 | 1.16 | 3.03 | 1470 | 864 |
| notepad.bin (17995) E8 | LZSA1 lam=1 | 14110 | -4.4% | 1152658 | 64.1 | 242 | 1.09 | 3.06 | 1466 | 854 |
| notepad.bin (17995) E8 | LZSA2 lam=0 | 12840 | -13.0% | 2466722 | 137.1 | 517 | 2.34 | 2.79 | 1632 | 1074 |
| notepad.bin (17995) E8 | LZB | 12659 | -14.2% | 3310905 | 184.0 | 694 | 3.14 | 2.75 | 1793 | 1244 |
| paint.bin (29167) E8 | LZ4 (shipped parse) | 23093 | +0.0% | 1666001 | 57.1 | 349 | 1.00 | 5.01 | 2354 | 1352 |
| paint.bin (29167) E8 | LZ4 lam=1 (same format) | 23130 | +0.2% | 1614246 | 55.3 | 338 | 0.97 | 5.02 | 2346 | 1342 |
| paint.bin (29167) E8 | LZSA1 lam=0 | 21726 | -5.9% | 2167704 | 74.3 | 454 | 1.30 | 4.71 | 2340 | 1397 |
| paint.bin (29167) E8 | LZSA1 lam=0.5 | 21750 | -5.8% | 1916284 | 65.7 | 402 | 1.15 | 4.72 | 2290 | 1346 |
| paint.bin (29167) E8 | LZSA1 lam=1 | 21915 | -5.1% | 1817962 | 62.3 | 381 | 1.09 | 4.76 | 2283 | 1332 |
| paint.bin (29167) E8 | LZSA2 lam=0 | 19997 | -13.4% | 3808588 | 130.6 | 798 | 2.29 | 4.34 | 2534 | 1666 |
| paint.bin (29167) E8 | LZB | 19975 | -13.5% | 5195443 | 178.1 | 1089 | 3.12 | 4.33 | 2823 | 1956 |
| word.bin (53862) E8 | LZ4 (shipped parse) | 41888 | +0.0% | 3207300 | 59.5 | 672 | 1.00 | 9.09 | 4309 | 2490 |
| word.bin (53862) E8 | LZ4 lam=1 (same format) | 41929 | +0.1% | 3124702 | 58.0 | 655 | 0.97 | 9.10 | 4295 | 2475 |
| word.bin (53862) E8 | LZSA1 lam=0 | 39284 | -6.2% | 4207278 | 78.1 | 882 | 1.31 | 8.53 | 4292 | 2587 |
| word.bin (53862) E8 | LZSA1 lam=0.5 | 39339 | -6.1% | 3699850 | 68.7 | 776 | 1.15 | 8.54 | 4190 | 2483 |
| word.bin (53862) E8 | LZSA1 lam=1 | 39619 | -5.4% | 3536898 | 65.7 | 741 | 1.10 | 8.60 | 4181 | 2461 |
| word.bin (53862) E8 | LZSA2 lam=0 | 36131 | -13.7% | 7067040 | 131.2 | 1482 | 2.20 | 7.84 | 4618 | 3050 |
| word.bin (53862) E8 | LZB | 36218 | -13.5% | 9610406 | 178.4 | 2015 | 3.00 | 7.86 | 5159 | 3587 |
| rrgroup32k (32156) E8 | LZ4 (shipped parse) | 25241 | +0.0% | 1780148 | 55.4 | 373 | 1.00 | 5.48 | 2564 | 1469 |
| rrgroup32k (32156) E8 | LZ4 lam=1 (same format) | 25272 | +0.1% | 1720438 | 53.5 | 361 | 0.97 | 5.48 | 2554 | 1458 |
| rrgroup32k (32156) E8 | LZSA1 lam=0 | 23799 | -5.7% | 2223758 | 69.2 | 466 | 1.25 | 5.16 | 2532 | 1499 |
| rrgroup32k (32156) E8 | LZSA1 lam=0.5 | 23817 | -5.6% | 1986208 | 61.8 | 416 | 1.12 | 5.17 | 2484 | 1450 |
| rrgroup32k (32156) E8 | LZSA1 lam=1 | 23961 | -5.1% | 1900732 | 59.1 | 398 | 1.07 | 5.20 | 2478 | 1438 |
| rrgroup32k (32156) E8 | LZSA2 lam=0 | 21942 | -13.1% | 3933396 | 122.3 | 825 | 2.21 | 4.76 | 2729 | 1777 |
| rrgroup32k (32156) E8 | LZB | 22036 | -12.7% | 5338048 | 166.0 | 1119 | 3.00 | 4.78 | 3032 | 2076 |
| BEVERLY.MOD (116085) | LZ4 (shipped parse) | 41560 | +0.0% | 4000948 | 34.5 | 839 | 1.00 | 9.02 | 4446 | 2643 |
| BEVERLY.MOD (116085) | LZ4 lam=1 (same format) | 41651 | +0.2% | 3746562 | 32.3 | 785 | 0.94 | 9.04 | 4401 | 2593 |
| BEVERLY.MOD (116085) | LZSA1 lam=0 | 39259 | -5.5% | 4545787 | 39.2 | 953 | 1.14 | 8.52 | 4361 | 2657 |
| BEVERLY.MOD (116085) | LZSA1 lam=0.5 | 39314 | -5.4% | 3903196 | 33.6 | 818 | 0.98 | 8.53 | 4231 | 2525 |
| BEVERLY.MOD (116085) | LZSA1 lam=1 | 39480 | -5.0% | 3759888 | 32.4 | 788 | 0.94 | 8.57 | 4215 | 2502 |
| BEVERLY.MOD (116085) | LZSA2 lam=0 | 37814 | -9.0% | 6835579 | 58.9 | 1433 | 1.71 | 8.21 | 4716 | 3074 |
| BEVERLY.MOD (116085) | LZB | 37927 | -8.7% | 10121799 | 87.2 | 2122 | 2.53 | 8.23 | 5414 | 3768 |

| payload | codec | packed | decode cycles | x LZ4 lam=0 |
|---|---|---|---|---|
| notepad.bin | lz4l1.5 | 15163 (+2.8%) | 901537 | 0.85 |
| notepad.bin | lz4l2 | 15276 (+3.5%) | 879408 | 0.83 |
| notepad.bin | lz4l3 | 15906 (+7.8%) | 785759 | 0.74 |
| notepad.bin | s1l1.5 | 14705 (-0.4%) | 968466 | 0.92 |
| notepad.bin | s1l2 | 14902 (+1.0%) | 926230 | 0.88 |
| notepad.bin | s1l3 | 15688 (+6.3%) | 802142 | 0.76 |
| notepad.bin | s2l1 | 13349 (-9.5%) | 1766202 | 1.67 |
| notepad.bin | s2l2 | 14493 (-1.8%) | 1285024 | 1.22 |
| paint.bin | lz4l1.5 | 23691 (+2.6%) | 1434407 | 0.86 |
| paint.bin | lz4l2 | 23867 (+3.4%) | 1398950 | 0.84 |
| paint.bin | lz4l3 | 24771 (+7.3%) | 1262364 | 0.76 |
| paint.bin | s1l1.5 | 22786 (-1.3%) | 1545464 | 0.93 |
| paint.bin | s1l2 | 23075 (-0.1%) | 1482984 | 0.89 |
| paint.bin | s1l3 | 24255 (+5.0%) | 1296654 | 0.78 |
| paint.bin | s2l1 | 20810 (-9.9%) | 2686440 | 1.61 |
| paint.bin | s2l2 | 22352 (-3.2%) | 2042576 | 1.23 |
| word.bin | lz4l1.5 | 43043 (+2.8%) | 2770174 | 0.86 |
| word.bin | lz4l2 | 43508 (+3.9%) | 2681048 | 0.84 |
| word.bin | lz4l3 | 45691 (+9.1%) | 2360694 | 0.74 |
| word.bin | s1l1.5 | 41397 (-1.2%) | 2991358 | 0.93 |
| word.bin | s1l2 | 42110 (+0.5%) | 2841780 | 0.89 |
| word.bin | s1l3 | 44648 (+6.6%) | 2440416 | 0.76 |
| word.bin | s2l1 | 37507 (-10.5%) | 5227500 | 1.63 |
| word.bin | s2l2 | 40816 (-2.6%) | 3911730 | 1.22 |


Measured cost of the E8 inverse alone (same LZ4 stream decoded with and without the escape):
Note Pad 313,438 cycles (17.4 c/B), Paint 491,028 (16.8), Word 920,343 (17.1) - **about 30% of every
code payload's LZ4 decode**, the same for every format (MEASURED).

Why LZSA1 is not simply faster: per token it costs the same as LZ4 (~320-335 cycles a token on code,
COUNTED from the runs above: (cycles - 18 x bytes - filter) / tokens), and its size-optimal parse makes
~1.8x the tokens (min match 3, one-byte offsets). The lam parse removes the tokens that buy under a byte
each: Note Pad 2,254 -> 1,562 tokens for +147 bytes. Along the measured (size, cycles) frontier, at
EQUAL decode time LZSA1 is ~1-2.5% smaller than LZ4 on code (interpolated between measured lam points,
COUNTED), and at equal size it is ~8% faster (Note Pad: LZSA1 lam1.5 14,705 B / 968K cycles vs LZ4 lam0
14,757 B / 1,055K, MEASURED) - LZSA1's curve lies below LZ4's at every lam measured, by a little.

## 5. OS-wide (COUNTED from the corpus; decode ESTIMATED as class bytes x the measured cycles/byte of
the matching payload class)

cycles/output byte used for the corpus estimate (MEASURED on the payloads named):
  code+E8 (mean of notepad,paint,word,rr32k)   lz4 57.7 lz4l1 55.9 s1 74.5 s1l05 66.1 s1l1 62.8 s2 130.3 lzb 176.6
  kernel.bin                                   lz4 37.2 lz4l1 32.9 s1 63.9 s1l05 42.3 s1l1 35.5 s2 115.1 lzb 170.4
  BEVERLY.MOD (data)                           lz4 34.5 lz4l1 32.3 s1 39.2 s1l05 33.6 s1l1 32.4 s2 58.9 lzb 87.2

corpus-wide (ESTIMATED: class bytes x measured cycles/byte), 4259636 raw bytes:
  lz4    packed   2550179 ( 59.9%)  decode   48.3 s  | 360KB read  221.4 s  total  269.7 s | 1.44MB read  110.7 s total  159.0 s | HDD (decode only)   48.3 s
  lz4l1  packed   2553677 ( 60.0%)  decode   46.6 s  | 360KB read  221.7 s  total  268.3 s | 1.44MB read  110.8 s total  157.4 s | HDD (decode only)   46.6 s
  s1     packed   2390644 ( 56.1%)  decode   62.4 s  | 360KB read  207.5 s  total  269.9 s | 1.44MB read  103.8 s total  166.1 s | HDD (decode only)   62.4 s
  s1l05  packed   2392566 ( 56.2%)  decode   54.7 s  | 360KB read  207.7 s  total  262.4 s | 1.44MB read  103.8 s total  158.5 s | HDD (decode only)   54.7 s
  s1l1   packed   2408402 ( 56.5%)  decode   51.9 s  | 360KB read  209.1 s  total  261.0 s | 1.44MB read  104.5 s total  156.4 s | HDD (decode only)   51.9 s
  s2     packed   2202990 ( 51.7%)  decode  108.1 s  | 360KB read  191.2 s  total  299.4 s | 1.44MB read   95.6 s total  203.8 s | HDD (decode only)  108.1 s
  lzb    packed   2224254 ( 52.2%)  decode  147.9 s  | 360KB read  193.1 s  total  341.0 s | 1.44MB read   96.5 s total  244.4 s | HDD (decode only)  147.9 s

per disk, clusters SAVED (+) against LZ4 as shipped:
scenario                                 os8088-360    apps360  office360 network360   games360 games2-360     emu360    util360   media360 regulus360   small360  win16-360  arcrel360  setup-360     os8088       apps
lz4 lam=1 (same format, encoder only)            -3         -1         -1          0          0          0         -1          0          0          0          0         -1          0         -3         -4         -4
LZSA1 lam=0 for LZ4 files                        17         10         13          7         15          0         11          8         14         17         11          7         21         17         60        110
LZSA1 lam=0.5 for LZ4 files                      16         10         13          7         15          0         11          8         14         17         11          7         21         16         57        109
LZSA1 lam=1 for LZ4 files                        14          9         11          6         13          0         10          7         13         15          9          6         20         14         51         98
LZSA1 lam=1 + LZSA2 for LZB files                12          9         12          6         13          1         10          7         13         14          9          6         20         12         49        100
LZSA2 everywhere                                 36         22         31         14         29          1         25         15         30         37         21         17         37         36        129        240
LZB everywhere                                   40         22         29         13         27          0         24         15         24         35         22         17         30         40        129        215
LZT (LZSA1+rep) lam=0 for LZ4 files              19         14         19          9         18          0         15         10         22         22         11          9         28         19         71        155
(disk size, clusters)                           706        354        354        354        354        354        354        354        354        354        354        354        354        706       2847       2847
(free now, clusters)                             27         60         22        173         66        291        132        217         19         73         10        186        151         11       1203          2
(cluster bytes)                                 512       1024       1024       1024       1024       1024       1024       1024       1024       1024       1024       1024       1024        512        512        512


## 6. What adopting it would touch

* `kernel/lz.inc`: the arm (221 B), a format id `LZ_LZS1 = 2` (and 3 for LZSA2), the door `cmp al, LZ_LZB`
  -> the new top, `LZ_FILT` moves from bit 1 to bit 2 (the escape's `inc cx / inc cx` becomes `or cl, 4`),
  a two-level dispatch. `lzx.inc` in this directory is exactly that diff.
* **ABI (SPEC.md 20.2.0.1, tools/abi.lock.json)**: OSAPI_DECOMP's AL already refuses an unknown format on
  an older kernel, so the API cell needs only a new constant (no bump). The CZ header's format byte and the
  parts table's OP_T_FMT byte are whole bytes - extensible. **The package header is not**: flags bit 3 =
  compressed, bit 4 = LZ4/LZB, and all eight flag bits are allocated, so a third format for a whole
  package image needs a header field -> an os88api.inc change -> `abilock.py --update`, and a PKG_FMT
  bump if an old kernel would misread it (it would: it would take the image as LZ4 or LZB). drivers go
  through CZ (extensible).
* `tools/os88lz.py` (encoder, decoder, `in_place_margin` for the new symbol walk, `_selfcheck`), mirrors
  in t_mirror/t_lzfmt, os88pkg/os88drv/os88mod/os88wall/cz_wrap format choice, `PKGZ=` knob.
* `boot/boot2.asm` only if the kernel blob changes format (+16 B transient, and a tools/os88kz.py
  simulation); otherwise the blob stays LZ4.
* `dostools/os88cz.asm` (it %includes lz.inc, so it grows with it) and its `--fmt`.
* kern_small: a non-KHP arm (not written here) or a `LZ_HAVE_*` refusal; tests: lzfence's refusal cases
  for the new symbols, lzdec/lzship/lzmod/lzbig rows, t_lzfmt round-trips.

## 7. Verdict table

| codec (parse) | corpus size vs LZ4 | decode vs LZ4, code+E8 | kernel image | data (MOD) | decoder bytes |
|---|---|---|---|---|---|
| LZ4 (shipped, lam0) | 0 | 1.00 | 1.00 | 1.00 | 175 (+20 tail) |
| LZ4 lam1 (same format) | +0.1% | 0.97 | 0.89 | 0.94 | 0 |
| LZSA1 lam0 | -6.3% | 1.25-1.31 | 1.72 | 1.14 | 221 |
| **LZSA1 lam1** | **-5.6%** | **1.07-1.10** | **0.96** | **0.94** | **221** |
| LZT lam0 (ratio only) | -8.3% | n/m | n/m | n/m | not written |
| LZSA2 lam0 | -13.6% | 2.20-2.34 | 3.09 | 1.71 | 342 |
| LZB (shipped) | -12.8% | 3.00-3.14 | 4.58 | 2.53 | 156 |

Plainly: **a point exists inside the 10-25% band (LZSA1, lam1: +7-10% on code, faster on data and on the
kernel) and its ratio gain is real but MARGINAL - ~5.6%, about 6-20 clusters a 360KB disk, 40% of the
way from LZ4 to LZB.** It costs ~231 resident bytes on every kernel, a package-header field (ABI), and a
second LZ4-class decoder to keep forever beside LZ4. The larger, cheaper wins this proof found are the
LZ4 lam parse (free decode speed, no format change) and LZSA2 for the packages that already pay for LZB
(same bytes, ~30% less decode, +342 bytes of decoder - or replacing LZB's 156-byte arm, +186 net).

## 8. Files (this directory)

* `lzsa.py` - encoders (optimal parses, lam), host decoders, LZ4-lam copy of os88lz's parse.
* `lzx.inc` (kernel/lz.inc + the 4-format door), `lzsa_arms.inc` (the LZSA1 speed and size arms and the
  LZSA2 arm), `bench.asm` (MartyPC harness), `kzs1.inc` (boot-blob LZSA1, not run).
* `corpus.py` (shipped-stream capture), `run_corpus.py`, `stats.py`, `classes.py`, `disks.py`, `fit3.py`.
* `mbench.py`, `mkjobs2.py`, `mkjobs3.py`; results `r2.json` `r3.json` `r4.json`, `classes.json`,
  `disks.json`, `tables.txt`.
* Worktree `../wt` (detached, uncommitted): its only change is os88lz.py's logging hook (env OS88LZ_LOG).

## Appendix: the LZSA1 arm (speed-tuned, 221 bytes)

```nasm
lz_s1end:
    call lz_fsync
    call lz_at
    jb lz_lzs1.fast
    jne lz_lzs1.bad1
    jmp lz_tail

```
