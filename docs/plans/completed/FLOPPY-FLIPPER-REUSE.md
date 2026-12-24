# Floppy Flipper - what is ported, from where, and the figure it must keep

**Status: done. An inventory made by reading on 2026-12-22, before anything was
ported; everything in it that the game uses has been since, and the source names
each ancestor where it stands. Its figures are the ancestors', not this game's.**
It served
[FLOPPY-FLIPPER-PLAN.md](../FLOPPY-FLIPPER-PLAN.md) section 2.3, the owner's rule:
port proven routines with their optimisations rather than rewrite them,
because what is rewritten has to be optimised again, and something that
performs much worse than expected was usually written differently.

How to use it:

- **Before writing a hot routine, find its row.** Copy the ancestor, keep its
  shape, and change only what this game's data forces.
- **Write the ancestor's name and figure beside the port,** and what was
  changed.
- **The figure is the bar.** A port that measures much worse is a defect; diff
  it against the ancestor before redesigning anything.

Where things are:

- **Bonanza** is on the `bounce-bonanza` branch, not this one. `apps/bonanza/`
  there: `bzgame.inc` (G), `bzvideo.inc` (V), `bzwheel.inc` (W), `bzvga.asm`
  (X), `bzherc.inc` (H), `bzsound.inc` (S), `bonanza.asm` (B). Line numbers
  are that branch's at `8a2435feb`.
- **Everything else** is on this branch.
- **clk** is 4.77 MHz CPU clocks, measured on MartyPC by the game named,
  unless marked [derived].

## 1. Four findings that changed the plan

1. **An unchained 320x200 mode already ships.** The Video Player asks for
   `FSXM_MODEX` and writes mode 13h's vertical timing back (`vp_scrset`,
   `apps/video/video.asm:4612`; table `vp_vt200m`; SPEC.md 98.1.3.1.1). The
   kernel has already cleared all four planes. Port that, rather than
   unchaining mode 13h, which nothing in the tree does.
2. **MartyPC's VGA is not a timing instrument.** Its machine list calls
   `os8088_xt_vga` "a correctness instrument, never a timing one", and
   Bonanza's VGA plan records that it charges no ISA wait states. Every VGA
   cost taken there is a **floor**. CGA and Hercules costs are real. The VGA
   arm's frame rate on a real 4.77 MHz machine is therefore a prediction
   until a field run.
3. **No package animates the palette.** Every DAC writer loads a whole
   palette once; the nearest is Excitebike's one-colour flash. The palette
   wheel is new code, and its cost is a probe's to find.
4. **`pit_now` is wrong inside a fast-tick or rate bracket** (its own header
   says so). Bonanza's `bz_clk_sample` and Regulus's `rr_clock` are the
   clocks that work there.

## 2. The frame

| need | port | measured | keep | changes here |
|---|---|---|---|---|
| frame order | Bonanza G:880-1351 | - | steps, compose, entering rows, wheel, wait, start address, boxes in raster order | no columns |
| sub-tick clock | `bz_clk_sample` G:693 | about 265 clk | read under `cli`; a count that went up is one reload; **sample at least once per physics step, per row and inside the spin** - two samples over 87k clk apart lose game time | steps are locked to the refresh here, so the clock is for the wheel's deadlines and for profiling, not for stepping |
| retrace wait | `bz_vr` V:371 | 154 bytes | a tight spin of 64 status reads between clock samples; sample after the rise; the row-0 case waits for the next rise | - |
| held divisor | `bz_vstart` G:4233 | misses 410 in 1,200 fell to 50, then 27 | latch one divisor and hold it | every card holds half refresh; Bonanza's CGA and Hercules did not hold one |
| a step inside the wait | `bz_early` G:1394 | on-time frames 70.0% to 76.8% (CGA) | run a due step while 8,000 counts remain | candidate for a second ball update, if the refresh-rate ball is adopted |
| still camera | G:1183 | about 500 clk saved | no start-address write when the camera did not move | - |
| keys | `bz_exitchk`; Volt's `read_controls`, `apps/volt/volt.asm:541` | one `OSAPI_KEY_MAP` call in place of ten `OSAPI_KEY_DOWN` (about 540 clk each) | call once at entry to arm it; test bits | Shift is 2Ah and 36h; no game yet reads Shift through the map (probe P9) |
| leaving | `apps/1942/1942.asm:216-262`; `apps/os88alt.inc` | - | poll `int 16h`; F and Esc both leave; release the launch key before the mode set | - |
| rate hook, if wanted | WireBall, `apps/wireball/wblink.inc:708`, `wireball.asm:86` | - | `add [clock],ax` and nothing else that calls the kernel; 48 bytes of stack | only if a fixed-rate clock proves better than retrace counting |
| interrupts | Bonanza | - | writers run with interrupts ON; off only from the rise to the end of a row-0 box, for each wheel commit, and on VGA from the rise through the start-address write | - |

## 3. Scrolling: CGA and Hercules

| need | port | measured | keep | changes here |
|---|---|---|---|---|
| ring address | Bonanza V, section 148.2 of its contract | - | byte = (L and 1) x 2000h + (80 x (L / 2) + b) mod 8192 on CGA; four banks and 90 on Hercules. A world byte's address never depends on scroll | Hercules stride is 80 if the CRTC is narrowed to 640 (probe P5) |
| start address | `bz_flip` V:329 | - | high byte, then low; at most 2 rows a frame, more is a full write | Excitebike writes only the byte that changed (`xv_flip`) |
| order | Bonanza | - | **entering rows into the slack first, then the wait, then the start address, then boxes** | - |
| entering row | `bz_row` V:481 | 10.4k to 6.9k clk a CGA row pair; 11.2k Hercules | `movsw` per bank with `add di,bp`; split once at the ring's end; it is at the card's floor, about 12 clk a VRAM byte | source is a flat bitmap, not a block map: the per-block lookup goes, so it should be cheaper, and a row that is not must be diffed against this one |
| full rewrite | `bz_fullw` G:4406, `bz_blank` G:4429 | about 700k clk | start address first, video off, rows, lit in the next retrace | table load and a camera jump |
| Hercules set-up | V:197-215 | - | R6 and R7 only; status 3BAh bit 7 LOW is retrace | field is 640 by about 312, not Bonanza's 200 lines |

Not ported: the block-map lookup, the column writers and the sheared layout
(`bz_col`, `bz_csplit`, `bz_snew`'s column half, the occluder model). They
exist only because Bonanza scrolls sideways through a map of blocks.

## 4. The ball and boxes: CGA and Hercules

| need | port | measured | keep | changes here |
|---|---|---|---|---|
| which box | `bz_mkboxes` G:3499 | 3,786 to 2,761 clk a frame | the idle test exits at the first difference; union of old and new held in registers | one ball, so one box, always |
| compose in RAM | `bz_boxc` V:855, `bz_frun` V:1093; Excitebike `xc_comp` `apps/excitebike/cga.inc:773` | 23.5k to 11.5k a frame; box 10.3k to about 7.2k | no `mul`; an unrolled `movsw` chain entered by computed jump | the fill reads the flat RAM image |
| blit | `bz_blit` V:1142 | about 3.5k a frame | mask AND, frame OR with frames pre-ANDed; four compares prove "wholly inside" and skip the clip | frames are not locked to x here, so the shift is new work (probe P4) |
| write once | `bz_boxw` V:3349, `bz_wseg` V:3597 | 4,926 to 4,147 CGA, 4,867 to 3,842 Hercules | one unrolled block per width and card, entered through a table; ring end tested once a card row. The per-line `rep movsw` loop it replaced was 490 clk a line, about 200 of it loop | widths for a 16 by 13 and a 32 by 21 ball |
| beam | Bonanza | writer 490 clk a line against the beam's 304 | boxes written top down, the row-0 case under `cli` | - |

A second box cost Bonanza 15-17k a frame. This game never has one.

## 5. VGA

| need | port | measured (a floor) | keep | changes here |
|---|---|---|---|---|
| the mode | `vp_scrset` `apps/video/video.asm:4612`, table `vp_vt200m` | - | `FSXM_MODEX`, then the 400-line timing written back | the info block still says 240 rows; ignore it |
| start address and the edge | Bonanza X, its VGA plan 2.4 | - | write the start at least 12 scan lines before display end; wait for the EDGE under `cli`; boxes after. An IRQ0 at the rise caused one-frame shears | no pixel panning, no wrap, no split |
| card differences | Bonanza's VGA plan 2.4 and 13 | - | a real PVGA1A takes the start at vertical blanking; MartyPC and 86Box's OTI-067 at the sync rise; 86Box's PVGA1A neither pans nor wraps | vertical-only scrolling depends on none of the differing features |
| latch copy of a rectangle | `n_restore` `apps/1942/video.inc:643` | - | graphics controller `4105h` (write mode 1 with the 256-colour shift bit kept), map mask 0Fh, `rep movsb` a row, then `4005h`; the row advance is inline because a call per line is costly | prop commits from the off-screen sheet |
| narrow tall copies | `xv_chain` `apps/excitebike/vga.inc:247` | 37 clk a line, about 150 to start | a chain of `movsb / add di` entered part-way | +79 for an 80-byte stride |
| sprite from RAM | `n_sprite.plane` `apps/1942/video.inc:474` | - | one sequencer `out` per plane; opaque runs | the ball: its outline is the same in every frame, so the runs are fixed |
| fewest mask writes | `n_sprite.cached` :505; `xs_compile_v` (Excitebike) | about 85 to 45 clk a pair | group by map mask, skip an `out` when the mask is unchanged | no compiled code: it cannot run on kern_mega |
| ball over the table | Lemmings (PERFORMANCE.md Set 161, reading 11) | - | **compose in spare VRAM, then latch the finished rectangle onto the glass**: nothing is drawn onto the glass outside a compose | replaces the plan's save-under. With one visible copy of the table, erase-then-draw would flash; composing the union of old and new boxes off-screen and copying it once does not |
| dots, 4 pixels a write | `px_gput_mx` `apps/pixelstein/pxhud.inc:932`; `wv_rect.modex` `apps/wireball/wbvideo.inc:562` | about 600 to 250 clk a glyph byte (estimated there) | a nibble-to-mask table | the display's 2-pixel dots, two passes a row |
| blanking | Bonanza `bz_blank` | - | SR01 bit 5 | table load |

Do not copy `mx_fill` (`apps/missile/missile.asm:6985`) or `wv_glyph.modex`:
each does one sequencer `out` per column.

## 6. The palette

Nothing to port for animation; these are the pieces to build from.

| need | nearest | note |
|---|---|---|
| a sparse list of colours | `.dac` `apps/vbattle/vbattle.asm:4648` | (index, R, G, B) records: the right data shape for a palette wheel |
| one colour changed live | `xb_banner` `apps/excitebike/video.inc:667` | preloads R, G and B in registers so the three writes are back to back; waits on 3DAh **bit 0**, because "clone VGAs sparkle on that" |
| whole palette | `n_palette` `apps/1942/video.inc:43`; `vp_dac` `apps/video/video.asm:4515` | the plain loop, no wait |
| a dimmed bank | `px_modex_pal` `apps/pixelstein/pxrast.inc:762` | computed at 60% brightness: the nearest thing to a mood |

- [derived] The plain loop is about 37 clk a byte, 110-125 a colour. Unrolled
  `lodsb / out` is about 20-25 a byte, 65-75 a colour.
- [derived] `FSXW_VSYNC` returns when sync begins, which in the 400-line mode
  leaves about 37 lines, roughly 5,600 clk: 45 colours by the loop, about 75
  unrolled, before any ball work. Probe P3 measures it.

## 7. The wheel

| need | port | measured | keep | changes here |
|---|---|---|---|---|
| lane tables | `bz_pread` W:339, tables W:191-292 | 41 bytes a lane | parallel tables filled once | the rect is in pixels, not blocks |
| calibration | `bz_wcalib` W:2421 | CGA: 290 / 2,248 / 891 counts; about 0.17M clk once | time the REAL commit path at three sizes, once a launch | - |
| the deadline test | W:1777, 1927-2065 | - | deadline = rise + refresh - margin; AHEAD of the beam or BEHIND it; test and commit are one critical section; the trim (-12 on an overrun, +1 on a fit) | - |
| the price includes the path | `BZ_WPATH` | 0.9-1.5% overruns before | count the test's own path in the cost | - |
| pose from the clock | `bz_ltrue` W:679 | - | pose = ((n + seed) and (P - 1)) >> shift: a late lane lands on the true pose | - |
| commit | `bz_wprect` W:1282 | rotor 12.2k to 8.9k CGA | one column-major pass | reads a pose sheet, not block numbers |
| the walk | `bz_props` W:2819 | 4,735 to 1.8-2.6k a frame | a quiet walk is not repeated until a wake; range by rows; marked lanes only | - |
| the model holds the drawn pose | Bonanza's map | - | a commit writes the pose into the background model, so entering rows and the ball's box draw it with no special case | the model is the RAM image on CGA and Hercules, and VRAM itself on VGA |

## 8. Sound, loading and the shell

| need | port | measured | keep |
|---|---|---|---|
| sequencer | `bzs_frame` S; `tools/bbmusic.py` | speaker 3,319 clk mean, 13,446 worst; AdLib 6,433 and 29,909 | notes are two time stamps; only dirty voices; one batch a frame capped at 8 registers; physics bumps a counter and never calls sound |
| speaker | `bzs_spk` S:1532 | - | call `OSAPI_SND_TONE` only when the pitch or note changes |
| load-time code as a part | `bzload.asm`, `bz_lget` B:3278 | 2,605 segment bytes bought | fetched once, far-called through thunks, own tables read through CS and never written |
| silent fetch in the bracket | Wire Arena `wa_loadarena` `apps/wirearena/wirearena.asm:7097` | - | `OP_HUSH`; fetch font glyphs and anything that may toast before the mode set |
| launch | Excitebike `xb_launch` `apps/excitebike/video.inc:14`; 1942 `n_launch` `apps/1942/front.inc:562` | - | pick the display, check the heap on the desktop, pin the claim, run, un-pin |
| windowed pages | Clear Skies `apps/skies/skies.asm`; Wire Arena `apps/wirearena/wasetup.inc` | - | title, settings, then the bracket; redraw only what changed |
| settings and scores | `apps/skies/csset.inc:123-137`, `:208-214` | later saves are one sector | check the magic, clamp each byte, skip an unchanged save |
| About | `OS88_CLASS` with `ABOUT, proc` (`apps/1942/1942.asm:335`) | - | `OSAPI_ABOUT_SET` no longer exists |
| movable region | `OS88_REGION_MOVABLE` after `WM_CREATE` (`apps/skies/skies.asm:748`) | - | - |
| kern_mega arm | Volt `apps/volt/volt.asm:150-215`; `apps/os88mega.inc` | - | mega-only code under `PKG_MEGA`; no write through CS in a frame |
| display decoder | `vd_native` `apps/video/vdec.inc:348` | skip-segment set-up about 228 clk; an empty list about 50 | DS:SI lists, ES surface, BP origin |
| changed cells only | WireBall `wv_hud` `apps/wireball/wbvideo.inc:624`; Excitebike | 6.8k to 5.3k a frame | compare a small state signature before building anything; list the changed cells rather than scanning flags |

## 9. Lessons, each with what it cost someone

From Bonanza (its plan, diary and contract):

1. **No clock sample in the step loop:** VGA lost 16% of its steps and the
   music slowed. One sample a step.
2. **A rule's step walked every prop:** about 10k clk a step, 8,761 down to
   1,897 once walks were ranged and listed per family.
3. **Polling every timer each step:** replaced by a wake step per family.
4. **Benchmarking with the instruments on:** +4.7k a frame and misses
   overstated four to six times. Measure through a replay.
5. **A second box:** +15-17k a frame.
6. **A whole column written before the ball's box:** the box landed a refresh
   late. Write in raster order.
7. **A commit priced without its own test's path:** overruns. Price the path.
8. **AdLib drum re-patched on every hit:** about 14k. Two drum channels, and
   the chip's own vibrato.
9. **Sound moved into the wait, or spinning for a step nearly due:** no gain.
   "A miss is total work."
10. **Editing a shared macro for one user** broke the wheel. Private copies.
11. **A slow camera trickle reads as jerky.** Rest, or move fast.
12. **Smoothness is a constant step, not a small one.** 0, 1, 0, 1 is
    stutter.
13. **`[bp]` addresses SS, and SS is not DS here.** Write `ds:`.

From the other games (PERFORMANCE.md):

14. **Measure VRAM words; do not assume them.** Excitebike's plan assumed 36
    clk for a CGA word in its box loop and measured about 86 (Set 148).
15. **Two clock samples must be under one sub-tick apart,** or the game runs
    at half speed (Set 150).
16. **Sound goes in idle time; a memory operand is about 30 clk** (Set 151).
17. **Do not draw an overlap twice** (Set 152).
18. **The call is the cost, not the port write:** Lemmings went from ten
    sequencer writes to two a pixel and gained 6% (Set 161).
19. **Quote a mean over several phases.** One run is not repeatable
    (Set 160).
20. **The 8088 runs at max(clocks, 4.34 x instruction bytes).** A shorter
    encoding can beat a cheaper instruction (PERFORMANCE.md Part 2).

## 10. Testing, as the earlier games do it

- **Rows to copy:** `wireballvideo` (`tests/wireball.py`) and
  `excitebikeperf` (`tests/excitebike_perf.py`).
- **Machines:** `os8088_xt_vga`, `os8088_5150_cga_gla`,
  `os8088_5150_herc_gla`.
- **Cycles between two labels at no guest cost:** `bp_trace` in
  `tools/os88marty.py`.
- **A throwaway probe:** the `page0d` rule in the Makefile and
  `tests/page0d/page0d.asm`. MartyPC reads only the 360KB disk.
- **A counted bench:** `tests/benchlib.inc` with `tests/pxsbench`.
- MartyPC cannot tell 200 lines from 240 by its picture; check CRTC register
  12h reads 8Fh.
