# PERFORMANCE.md — the machine this is for, and why your emulator lies about it

**Read this before you change anything that draws, lays out, or loops.** It
is required reading alongside [SPEC.md](SPEC.md) (what the kernel *is*),
[CLAUDE.md](CLAUDE.md) (how to work on it) and
[docs/TESTING.md](docs/TESTING.md) (where a test can run at all). This one
is about the target machine, which is not the one you are looking at.

**A bare `§` here means SPEC.md**, as it does everywhere else in this repo.
This document's own divisions are called **Part 1**..**Part 9**, so the two
can never be confused.

os8088 targets an **IBM PC/XT: an Intel 8088 at 4.77 MHz**, 4,772,727 cycles
a second, an 8-bit bus, no cache, no multiplier worth the name, and a
framebuffer on the far side of ISA. Every agent that has worked on this
project has tested it on QEMU under a container that is roughly **three
orders of magnitude faster**. QEMU is not a slow-machine simulator; it runs
the guest at host speed and models no 8086 timing whatsoever.

That gap has cost this project defect after defect — a drawing primitive nine
times slower than the one it replaced while measuring identical (Part 3), a
window operation costing two whole-screen repaints per click (§26.2), a
keystroke that flashed its line blank on every press (§27.2), a benchmark
whose own counters lapped on the machine they were written for (Part 6,
rule 3). Not one of them was visible in a screendump. Every one was found
either on real hardware or by *counting* rather than looking.

Two sentences carry the whole document:

> **QEMU is exact about how much work the guest does, and useless about how
> long that work takes.** So count work, never time it — and for the three
> defects it cannot show at all (Parts 1 and 3), the judgement is made on
> hardware.

### ...and MartyPC changes the first sentence, but not the third

**`make marty` is now the first tool to reach for** when the thing under test
runs on an 8088 with a CGA or a Hercules (docs/TESTING.md carries the
ordering, docs/MARTYPC-DEBUG.md the recipe). It is **cycle-accurate**: Set 11
put it within 0–4% of the 5150 on 45 of 47 `gfxbench` rows, which is the
closest agreement any emulator has managed here, so on the CPU and on drawing
you may finally *time* work rather than only count it. The debugger attached
to it costs the guest no cycles at all, so measuring does not change the
measurement.

**It was cycle-accurate and NOT disk-accurate, and that half has now been
fixed — read Set 35 before quoting the old ratio.** MartyPC models instruction
timing, the prefetch queue and bus contention; upstream it modelled **no
platter, no seek and no interleave at all**, which is where these came from:

| | real 5150 | MartyPC, upstream |
|---|---|---|
| read 16 KB, cold motor | **8.07 s** | **0.27 s** — 30x fast |
| boot | **38,886 ms** | **2,306 ms** — 17x fast |

`tools/martypc/patches/04-floppy-disk-timing.patch` gives the drive a platter,
a data rate, a seek and a configurable interleave (Set 35, docs/MARTYPC-DEBUG.md),
and Set 37 then found the one number that had been *assumed* — that the field
machine's 360KB media was 2:1, which it never was — and the doubled head
settle sitting behind it. On the IBM ROM the boot is **188 ticks against the
field's 205**, and `tests/sysbench`'s whole raw floppy block reproduces the
field machine's own report to the measurement quantum, seven of thirteen
rows exactly. The error went **4.4x fast → 1.17x slow → 0.92x**, and every change
of sign on that road was worth as much as the size. So the rule is now:

> **A disk TIMING figure from MartyPC is worth having, and is still checked on
> the 5150 before it lands here.** Part 9's disk rows come off the 5150.
>
> **A disk CORRECTNESS question moved half way**: what the *ROM* does is
> MartyPC's, because MartyPC runs the ROM — §18.91's `AL` bug reproduces
> there (Set 35). What the *chip and the drive* do is still the emulator
> author's belief, and still the 5150's question.

**The correctness half is the one that changed, and this document said the
opposite for two sets.** §18.91's `AL` bug is the case: the BIOS moved nine
sectors and answered `AL = 1`, the kernel believed `AL`, and re-read the rest
one sector at a time — 148 sectors in 34 `int 13h` calls for a 32-sector file
on the 5150, while **the same binary on the same image under QEMU moved 34
sectors in 6 calls**. Correct, fast, and silent. QEMU missed it because
SeaBIOS is a different BIOS, not because emulation cannot see it: `make
DISKAL=1` on `os8088_5150_herc` boots in **893 ticks against 188** and shows
**870 sectors in 183 reads against 183 in 24** — 4.75x the traffic, against
the field's measured 4.6x. What no emulator here invents is what a real 765
puts in ST1, or whether a real drive ever returns short.

---

## Part 1 — The vocabulary — say what you actually saw

The prose in this repo has historically called every visible drawing defect
"flicker". On a 4.77 MHz machine they are three different things with three
different causes and three different fixes, and calling them all flicker is
how one gets fixed and the other two get shipped. Use these names.

### Visible redraw — *not* a flicker

A window's whole content, or the whole screen, being painted again. On real
hardware **you watch it happen**: the fill sweeps, then the text lands, row
by row. It is not a flash you half-notice, it is a wait you sit through.
Heavy applications — Paint, the Task Manager, a Disk window full of files —
take **seconds** of it. A fractal frame is ~115 s and a full repaint used to
throw it away (REDRAW-SPEC.md).

If a change makes any operation call `wm_paint_all`, or makes a window
repaint its whole content where it used to repaint a band, that is this
defect. It will look instantaneous in a screendump and it is the single
most expensive mistake available in this codebase.

**It is measurable now** — Part 3.1. A Disk window's full repaint
(`fm_repaint`) is **11 frames, 183 ms** on CGA and 9 frames, 150 ms on VGA:
the number of displayed frames between the first change and the settled
state, times the frame period. That is not an estimate from a call count, it
is the count of frames a person would have watched go by.

### Double-draw flash — the pixel written twice

Anything that draws a region and then draws over it: the classic is the
**erase-and-letter pair** — `gfx_fill` the rect white, then `font_char` the
glyphs into it. Between the two the region is *blank*, and on an XT that gap
is tens of milliseconds, several display frames. The area is smaller than a
full redraw, so it reads as a flash rather than a wait — **but it is still
very plainly visible**, on every keystroke, on every update.

It is invisible in QEMU at any frame rate a screendump can sample, and **no
timing column reports it**, because the two methods take comparable *time* and
differ only in what is on screen during it. §6.1 is the fix (`font_run`, one
store per cell, old content straight to final); §27.2 and §11.94 are the two
consumers converted for the flash rather than for the 10.7%.

**There is a column for it now, and it is a count of pixels.** Part 3.1 is the
method; the short version is that a frame-by-frame capture of the *rendered*
framebuffer answers "which pixels ended up exactly as they started, but showed
something else in between", and those pixels are this defect by definition.
Measured: that same `fm_repaint` flashes **1,963 pixels for 10 frames — 166 ms**
on CGA. A Note Pad keystroke flashes **nothing at all in the text**, which is
§6.1 working, verified rather than asserted.

The same defect wearing other clothes: a background fill under an icon that
is then drawn; `wm_grow_paint` filling its 13×13 square before framing it,
which survived as a flashing corner after Note Pad's rows were fixed; a
pattern strip erased then re-lettered every scroll row (§45.11).

#### The standing rule: do not blank and then redraw

**Treat every blank-then-redraw as a defect until it has been shown to be the
cheaper of two evils, and assume it is visible on every adapter — VGA
included — on real hardware.** It is not a mono problem and it is not a
slow-machine problem; it is a *two-writes-to-one-pixel* problem, and the eye
samples between them at 50–70Hz whatever the card is.

What makes this rule necessary rather than obvious is that the defect **does
not appear in any timing column** — blanking first is usually the same amount
of work — and does not appear in a *screenshot* either, since a capture taken
after the operation shows the correct final pixels.

**It is not invisible to this harness, and do not write that it is.**
MartyPC measures it and Part 3.1 is the method: sample the rendered
framebuffer once per displayed frame and count the pixels whose before and
after agree while something else was on the glass between them. That count
*is* this defect. Reach for it before concluding anything about a flash, and
read the BBOX with the number. QEMU is the one that cannot show it, and QEMU
is the fallback for 286+/VGA and a short list besides.

Two sampling mistakes, because both look like an absence: **screendumps over
a socket are not frames** — a shot every ~50 ms straddles a 40 ms window and
reports a clean picture on both sides of it — and the instrument's floor is
**3 frames**, so an event of one or two needs the capture window slid across
it rather than aimed at it.

The one exception is written up under *What it does not cover*: a flash that
**spans a mode change** has no before/after pair for `transient` to compare,
and wants the lit-pixel count of the first frames in the new mode instead.

What is left for a person on a real machine is narrower than the above makes
it sound, but it is not nothing: whether the flash is *objectionable* at the
size and position it occupies; anything decided by **the machine's own ROM**
rather than by this kernel (§39.6's CGA mode set is the worked example — the
emulated ROM does not produce the flash the IBM one does); and the analogue
consequences a framebuffer has no field for, the beam-current swing an IBM
5151 answers with an audible pop among them.

What the fix looks like, in order of preference:

1. **One opaque write per cell** — `font_run` (§6.1) for text, an image blit
   for pictures. Old content straight to final; nothing in between exists.
   Padding a run with spaces out to the band *is* the erase.
2. **Draw only what changed.** A caption that changed does not owe the
   header, the rows and the buttons a repaint (§52.10.6); a scroll owes the
   rows and not the chrome (§22.11); a lamp owes a lamp (§56.12).
3. **Invert rather than repaint.** XOR is its own inverse, so moving a
   selection is two inversions and no glyph is re-lettered (§22.2, §27.8.2).

The exceptions worth knowing, both structural rather than lazy: a **frame
cannot be drawn opaquely**, so a control whose border changes from solid to
dithered has to have its rect cleared first (§52.10.6) — keep that rect as
small as the control; and **`wm_draw_win`'s content fill** is the one blank a
window is *entitled* to, because a window being shown had no pixels there at
all.

### Stall and input overrun

The machine stops answering. A held gfx lock across a long render freezes
the cursor (§20.6 rule 3 forbids it). A redraw slower than the key repeat
loses keystrokes to a full BIOS buffer. A pattern view that costs more than
the frame budget reads as a *hung* display rather than a slow one — which is
exactly why the tracker stops animating its grid on a tier-0 machine
(§45.9.1).

Whether a human can outpace the redraw is a property of the real machine's
speed against a real person's hands, and *that* cannot be measured here. What
can: **how long the machine is not answering**, which is the other half of it.
Part 3.1's capture gives the span of any operation in milliseconds of guest
time on a cycle-accurate 8088, so "this redraw takes 183 ms" is a number, and
comparing it against the ~9-tick (500 ms) typematic delay or a 55 ms tick is
arithmetic rather than a guess. The part still reserved for a person is
whether *their* hands outpace it.

---

## Part 2 — Calibration — estimate without a machine

**Everything in the first table was measured on an IBM 5150 — 8088 at 4.77
MHz, 640KB — with a Hercules card and again with a CGA, by `gfxbench` and
`sysbench` (Part 9).** Where the two adapters differ, both are given. Nothing
here is an estimate; the estimates are in the second table, and they are
labelled.

### The three numbers that price almost everything

| | Hercules | CGA |
|---|---|---|
| **Any `gfx_*` drawing call — the fixed part** | **756 us** | 756 us |
| **One 8×8 glyph cell** | **901 us** | 909 us |
| **One 78-cell row of text** | **71.4 ms** | 72.7 ms |

The first is the one to internalise, because it is the one nothing in this
project believed. `GFX_PIXEL` and `GFX_HLINE 8px` measured **765.64 and
764.82 us on Hercules and 765.70 and 764.80 on CGA** — two different
routines, two physically different cards whose framebuffers are 13% apart,
agreeing to one part in ten thousand. Almost the whole cost of a small
drawing call is fixed setup, about **3,600 CPU clocks**, and it is CPU-side:
the card barely shows through.

> **A redraw is priced by how many primitive calls it makes, not by how many
> pixels it covers.** Everything below is a consequence of that sentence.

**That floor has since been taken apart and cut by about a fifth, and this
table has NOT been re-measured** (rule 8: a figure carries its machine and
its build). Part 9 Set 3 is the teardown — one `gfx_pixel` is 196 guest
instructions across eleven routines, a third of them push/pops and near
call/rets — and the work it prompted is SPEC.md §5.7. Under `-icount` the
pixel path came down 19.6% and every `gfx_*` row with it. Until somebody
runs `gfxbench` on the 5150 again, **estimate with the 756 us above**: it is
the number that was measured, the improvement is measured in a different
unit, and an inferred figure must not quietly replace a field one.

**And it is a FIXED PART, not "what a `gfx_*` call costs".** Set 89 timed the
calls a title bar actually makes, on the current build under MartyPC:
`gfx_hline` **3,235 cycles for 6 pixels and 4,112 for 312** (678 → 862 us),
`gfx_frame` 16,402 for an 11x11 box, `gfx_fill` anywhere from 3,106 to 41,323
over one window raise. Consistent with the row above — a small call really is
almost all setup, and §5.7 took ~20% off since — but **do not quote "756 us"
as the cost of a call, or as a floor a design has to beat.** It is the fixed
part of a small one. Measure the call you mean; Set 89 is the worked example
of what happens when a design is argued from the aggregate instead.

### Measured — drawing

| quantity | Hercules | CGA |
|---|---|---|
| `gfx_fill`, per scan line | 177 us | 182 us |
| `gfx_fill`, per pixel | 0.28 us | 0.33 us |
| `gfx_hline`, per pixel past the fixed cost | 1.16 us | 1.20 us |
| `GFX_FILL 64x64` | 12.4 ms | 13.0 ms |
| `GFX_FILL 256x128` | 31.7 ms | 33.9 ms |
| `font_run`, per cell of a ten-cell run | 905 us | 918 us |
| `font_run` aligned vs. the skewed hand-written pair | 1.24× | 1.24× |
| `WM_TITLE` strip (§11.92) | 43.2 ms | 44.4 ms |
| A full text page (78 cells × 34 / 16 rows) | **2.50 s** | 1.24 s |
| One vertical retrace period | ~20 ms (50 Hz) | ~16.6 ms (60 Hz) |

A fill spends **91% of a 64-pixel-wide row on arriving**: 177 us of setup
against 18 us of pixels. The per-pixel half is already at the bus (0.28 us/px
is 2.2 us per framebuffer byte against the 3.6-4.0 a raw `rep stosb` costs), so
there is nothing in the inner loop and most of an order of magnitude in the
row setup.

### Measured — the machine

| quantity | value |
|---|---|
| CPU, from `MUL` and `DIV` independently | **4.64 and 4.68 MHz** (nominal 4.7727) |
| **8088 instruction floor** | **4.34 clocks per instruction BYTE** — see below |
| A segment override | +3.78 clocks (one extra instruction byte), *not* the book's 2 |
| API far-call cell (`OSAPI_*`) | 46.7 us |
| Near `call` + `ret` | 11.0–11.5 us |
| `OSAPI_TASK_YIELD` (a full switch) | 693 us |
| RAM `rep stosw` | 1.76 us/byte |
| RAM byte read-modify-write (a 5-instruction loop) | 15.3 us/byte = 72.8 clocks |
| **Framebuffer byte read-modify-write** | **16.7 us/byte = 79.6 clocks** (CGA 81.0) |
| Framebuffer vs. RAM, word write | 1.57× (CGA 1.78×) |
| Framebuffer vs. RAM, read-modify-write | 1.09× (CGA 1.11×) |
| An ISA status-port `in` | 8.7 us |
| The kernel's own tick + mouse + scheduler | **1–3%** of a busy CPU |
| Floppy throughput, os8088's own `FILE_READ` | **21,307 bytes/second** warm (**Set 24**; Set 22 says 19,883 on the same machine, and it was 7,457 at Set 17 and 2,100 before it) |
| …cold motor | **12,969 B/s** (16 KB in 1.263 s — Set 24) |
| The BIOS's own best: a whole track in one `int 13h` | **11,570 B/s** (Set 24; 11,984 at Set 14) — **os8088 is now 1.84x THIS**, see below |
| Floppy, raw `int 13h`, ONE sector | **199 ms** — one 300 RPM revolution exactly (Set 22) |
| Floppy, raw `int 13h`, a 9-sector TRACK | **384 ms** — 1.92 revolutions (Sets 14/22). A call costs 1–2 revolutions near enough whatever it moves, so **calls are the unit to estimate a disk change in** |
| Floppy, per 512 bytes DELIVERED by `FILE_READ` | **24 ms** (Set 24) — and read the note below before using it |
| **Floppy WRITE throughput** | **7,020 bytes/second** — 32 KB created in 4.67 s (Set 24). **A write is 3.0x dearer than a read** and the tree carried one "floppy throughput" row for both until Set 24 split them; price a save with THIS |
| Floppy, per 512 bytes WRITTEN | **73 ms** (Set 24) |
| Floppy, the same bytes appended in 8 KB chunks | **2.36x** the one-call create (Set 24) — each chunk is a whole §18.4 commit |
| Floppy, open and read a one-sector file | 796–810 ms — **Set 17, and NOT re-measured since §18.95's cache landed.** Treat as an upper bound |
| System tick | 18.2065 Hz; **65,536 PIT counts, measured exactly** |
| Serial mouse | 1200 baud |

**The framebuffer read-modify-write was quoted at "~30 cycles" here and in
§39.5 for years. It is 79.6, and only about 7 of those are the bus** — the
rest is five 8088 instructions. The figure was low, and it was attributed to
the wrong thing.

**AND THE FLOPPY ROWS WENT STALE A SECOND TIME, IN THIS TABLE, UNDER THE
PARAGRAPH THAT WARNS ABOUT IT.** They read `7,457 B/s / 65 ms a sector` — Set
17's — for the whole of Sets 22 and 24, which took the same read to 19,883 and
then 21,307 B/s. Nothing was wrong with any measurement; the summary table
simply was not edited when Part 9 moved, and every consumer of it inherited a
figure **2.9x too pessimistic**. It reached docs/FIELD-MACHINES.md's machine
register, `sysbench`'s own report text, `trklog.inc`, and a whole plan document
(docs/plans/completed/NET-PLAN.md) that concluded a parallel cable would be *faster* than the
floppy partly on the strength of it.

**So every row in the table above now names the Set it came from**, and that
is the rule rather than a tidy-up: a figure with no provenance cannot be
checked for staleness by reading, only by re-deriving it, and nobody
re-derives a number that looks settled. **When Part 9 gains a set that moves a
row, the row moves in the same commit.** Part 6 rule 8 says every figure
carries its machine; this is the same rule pointed at time instead of hardware.

The two big consequences of the correction, because they invert conclusions
this document had drawn:

- **os8088 is no longer slower than the BIOS — it is 1.84x faster.** Set 17's
  standing residual, *"1.55x still on the table against the ROM's 11,570"*,
  is spent and reversed: a `dsk_xfer` run spans the track boundary with the
  multi-track bit set, so it gets more than one track's sectors per
  revolution where the ROM's single call stops at EOT, and §18.95's cache
  answers a repeat with no revolution at all. Any text still framing the
  floppy as *approaching* the BIOS figure is pre-Set-22.
- **The sector has stopped being a meaningful unit**, which is the older
  lesson taken one step further. §18.95's cache means some of a file's
  sectors are not read at all — Set 22 measured a 16 KB read as **18 sectors
  in 2 `int 13h`** where the file is 32 sectors — so "per sector" now
  measures a mixture of a transfer and a cache hit. The 24 ms row above is
  bytes DELIVERED, not sectors moved, and the honest units are the two raw
  `int 13h` rows and the throughput.

**The first time these rows went stale it was the bug rather than the
measurement.** `238 ms per sector` and
`2,100 bytes/second` were measured honestly and then outlived their cause:
they are SPEC.md §18.91's `AL` bug, where the BIOS moved nine sectors,
answered `AL = 1`, and the kernel re-asked for the other eight one at a time
— a revolution each. Set 17 fixed it and the same 16 KB read went 8.29 s →
2.09 s, so **every estimate made from 238 ms is 3.9x too pessimistic**, and
every conclusion that "we must not spend sectors at boot" needs re-deriving
before it is quoted again. Set 18 then took the boot itself from 39.88 s to
**9.94 s** on the same machine.

**And the sector was always the wrong unit — the call is the right one.**
Set 14 timed a whole 9-sector track in ONE `int 13h` at **384 ms**, 1.92
revolutions, and Set 17's residual is read off the same figure: *"32 sectors
in ~4 calls of ~400 ms is 1.6 s, and we measure 2.09 — about two extra
calls' worth."* A call costs one to two revolutions almost regardless of how
much it moves, so **`int 13h` calls, not sectors, are what a disk change
should be costed in** — which is exactly why §18.94's counters report both
and why a mount is quoted as `12 sectors / 4 calls`. The per-sector row is
kept because it is the right unit inside one long coalesced run, and that is
the only place it means anything.

The Compaq Portable III (Set 18) is the second data point and it moves with
the drive rather than the CPU: 360 RPM, so a revolution is 166.7 ms and the
same read is **11,047 B/s / 46 ms a sector**.

#### THREE quantities, all different, and one number was doing all three

This is Set 11's lesson again — a walk step's arrival, a one-pixel block and
a marginal pixel turned out to be three figures where the tree had one — and
the disk had the same disease for longer. Estimate with the row that matches
the ACCESS SHAPE:

| shape | cost | how known |
|---|---|---|
| 512 bytes **delivered by a warm `FILE_READ`** | **24 ms** (5150) | measured, **Set 24**. NOT a sector transferred — §18.95's cache means some are never read |
| a sector **inside a coalesced run**, pre-cache | 65 ms (5150), 46 ms (Compaq III) | measured, Sets 17/18 — **superseded by the row above for any estimate made today**, and kept because pre-Set-22 reasoning all over this tree is derived from it |
| an **`int 13h` call** in such a run | **199 ms** for one sector, **384 ms** for a 9-sector track — 1 to 1.92 revolutions, near enough whatever it moves | measured, Sets 14/22 |
| an **isolated single-sector access** — a boot sector at LBA 0, a lone directory sector | **~150–200 ms once the motor is up**, and most of a second if it is not | **MODELLED, NOT MEASURED** (docs/plans/completed/ASSOC-PLAN.md): ~100 ms average rotational latency + ~80 ms average seek across 40 tracks at a 6 ms step + ~15 ms settle |

**A fourth quantity has since split off the first**, which is why the table
grew a row rather than having one edited: §18.95's cache made *bytes
delivered* and *sectors transferred* different things, and the throughput row
in the summary table measures the first. A change that saves REVOLUTIONS is
costed with the `int 13h` rows; a change that saves BYTES is costed with the
24 ms row; and a change that saves cache MISSES is costed with neither until
somebody measures it.

The isolated-access row is the one that keeps getting confused with the
others, and it is the one that matters for anything re-reading track 0: **an
isolated first-sector read is not a streamed 24 ms, because it is a seek**. A
read of LBA 0 from wherever the heads were is up to a full 39-track stroke, so
the ~80 ms in that model is an *average* and the worst case is dearer.

**`238 ms` is none of the three.** It is the AL bug — a revolution burned per
sector because the kernel re-asked for eight of every nine — and it happened
to sit near the isolated-access figure, which is exactly what let it survive
as a plausible per-sector cost for so long. **Anything derived from it is
wrong, and derivations from it are annotated as pre-fix throughout this
tree rather than deleted**, so the reasoning that produced a decision is
still readable next to the number that has since moved.

### The 8088 instruction floor — what replaced "add 20–40%"

This document used to end Part 2 with "8086-nominal cycle counts under-report
an 8088 by 20–40%", from a plan document. The measured ratio runs from **1.01
to 4.34**, and reading it against instruction *bytes* explains all of it:

| instruction | bytes | measured clk | 8086 book | ratio |
|---|---|---|---|---|
| `nop` / `inc r16` / `xchg ax,r16` | 1 | **4.34** | 3 / 2 / 3 | 1.44 / 2.17 / 1.44 |
| `mov r16,r16` / `add` / `cmp` / `shl r16,1` | 2 | **8.69** | 2 / 3 / 3 / 2 | up to **4.34** |
| `jmp short`, taken | 2 | 18.19 | 15 | 1.21 |
| `mov ax,[disp16]` | 3 | 21.61 | 14 | 1.54 |
| `call near` + `ret` | 4 | 52.13 | 27 | 1.93 |
| `mul r16` (with its reload) | 5 | 132.53 | 129 | **1.02** |
| `div r16` (with its reloads) | 7 | 162.85 | 160 | **1.01** |

> **An 8088 costs `max(execution clocks, 4.34 × instruction bytes)`**, plus
> about 4 clocks per byte of memory operand, plus a queue refill after every
> taken branch.

It is a floor, not a tax. `MUL` and `DIV` measure at 1.01–1.02 because the
sequencer stays busy long enough to hide every fetch; a run of
register-to-register moves measures at 4.34× because nothing hides anything.
**A shorter encoding beats a cheaper instruction** — `xchg ax,bx` (one byte)
is twice as fast as `mov ax,bx` (two) although the book prices them at 3 and
2. So the question is never "what percentage do I add"; it is whether the
code is fetch-bound or execution-bound.

### Still written down rather than measured — treat as estimates

These are readings of the instruction stream that no field set has confirmed.
The floor above says most of them are **optimistic**, because a written-down
count is an 8086 count.

| quantity | value | source |
|---|---|---|
| `repe scasb` run scan | ~15 clocks/byte | `kernel/vga12.inc` |
| Naive per-pixel decode (shift by CL) | 75–90 clocks/pixel | ibid — the pre-coalescer `gfx_blit4`, Part 3 |
| Note Pad layout walk iteration | ~500 8086 cycles | §27.4 |
| ArtfulType `at_getb` | ~32 clocks/character | `apps/artful/atdoc.inc` — 9 bytes of instruction, so ≥39 by the floor |

Multiply and say that you did. "~500 cycles per iteration × 404 iterations
≈ 42 ms" is a reading of the instruction stream presented honestly; quoting
404 as if it were a duration is not.

---

## Part 3 — What QEMU cannot show at all

Not "shows inaccurately" — **cannot show**.

**MartyPC shows the first two, and Part 3.1 is how.** That is most of why it
now comes first. A cycle-accurate 8088 spends a visible redraw's seconds, so
a repaint that should not be happening shows up in the cycle count rather than
only on somebody's desk — and because the emulated card rasterises real
frames, the *glass* can be sampled at the rate an eye samples it. The third is
half a person and half a number now; the fourth — a lost optimisation that
kept its shape — is unchanged, because it is a failure of the *question*, not
of the emulator.

1. **Visible redraw.** A full window repaint is microseconds under QEMU and
   seconds on the target. Nothing in a screendump, a timing column or a QMP
   script distinguishes a window that repaints from one that does not.
   **MartyPC prices it in frames** (Part 3.1).
2. **Double-draw flash.** Both methods take comparable time; they differ in
   what is on the glass during it, and no timing column has a place to put
   that. **MartyPC counts the pixels** (Part 3.1).
3. **Perceived latency and input overrun.** How long the machine fails to
   answer is measurable (Part 3.1's span). Whether a particular person's
   hands outpace it is not.

And one that is worse than invisible, because it looks like a *success*:

4. **A lost optimisation that kept its shape.** It has happened twice.
   §48.10 is the second: `mc_blob` replaced 39 one-row fills with 6 nested
   rects, which is 6.5× fewer *calls* and 4.7× more *scan lines*, because
   nested rects overlap — 37.1 ms against the 36.4 it replaced. It measured
   as a win in every counter anyone had, and only a field log from the target
   machine said otherwise. And `gfx_blit4`'s first version
   emitted one call per run exactly as designed, and decoded every pixel
   individually inside the scan instead of comparing byte pairs. **Under QEMU
   it measured as exactly as fast**, because QEMU does not model 8086 timing —
   so every screendump was right and every test passed. This is why the cycle
   counts in `kernel/vga12.inc` are *written down* rather than measured.

   The three figures this entry used to carry — "nine times slower on
   hardware", "a quarter of a second", "over two" — were all derived from
   those same written-down counts and none was ever measured. They are gone
   rather than corrected, because the field set prices the primitive a
   different way entirely and it should be the one quoted.

   What the field set adds, and what a caller of the fixed primitive needs:
   **`gfx_blit4` emits one `gfx_hline` per coalesced run, and a `gfx_hline`
   costs ~0.5 ms whatever its length.** Measured, 64×64 pixels either way:
   one run per row (64 calls) is **28 ms**; sixteen runs per row (1,024
   calls) is **561 ms**. Twenty times, for the same pixels. So the cost of a
   blit is `runs × 0.5 ms`, the pixel count barely enters it, and *how flat
   the picture is* is the whole performance story.

---

## Part 3.1 — Measuring flicker: one sample per displayed frame

This part of the document said for years that the double-draw flash could not
be observed anywhere but on somebody's desk. That was true of QEMU and it is
not true of MartyPC, and the reason is worth stating precisely rather than as
a capability list.

### Why frames are the unit

**A CRT shows whatever the raster read on its last pass.** So "what a person
saw" is not a continuous thing — it is a *sequence of completed frames*, and
anything that happens entirely between two of them was never on the glass at
all. MartyPC rasterises into a front/back pair, and `display_buf()` is the
front one: the last frame the card actually finished. Step the machine until
`frame_count()` increments, grab that buffer, repeat — and you have sampled
the screen exactly as often as an eye does, no oftener and no seldomer.

Measured frame periods, from the capture itself rather than from a datasheet:

| adapter | cycles/frame | period | rate |
|---|---|---|---|
| CGA 640x200 | **79,574** | **16.67 ms** | 60.0 Hz |
| VGA mode 12h | ~77,500 | **16.23 ms** | 61.6 Hz |

Both are on a 4.77 MHz 8088, so a frame is **about 79,000 cycles** and any
defect shorter than that is, by construction, invisible — to this instrument
and to the user alike. That is a feature and it is also the boundary: this
measures *visibility*, never *work*. Part 4's counters and `gfxbench` are what
price work, and a change can be right on one and wrong on the other.

### The metric

    transient(k) = |{ p : first[p] == last[p]  AND  frame_k[p] != first[p] }|

**A pixel whose value before the operation and after it are the same, but
which showed something else in between, was written twice for no reason and
the user could see it.** That is the double-draw flash stated as arithmetic,
and three properties make it the right definition:

- **It needs no notion of "background".** An erase-and-letter pair is caught
  because the cell goes to the fill colour and comes back to the same glyph —
  not because the fill colour is special.
- **It cannot fire on an honest change.** A caret moving, a digit
  incrementing, a window's contents genuinely changing: there
  `first[p] != last[p]`, so the pixel is excluded before anything is counted.
  Every pixel it counts is one the operation did not, in the end, need to
  touch.
- **It is conservative.** An operation that changes most of what it draws has
  most of its pixels excluded, so the number that comes back is a floor.

`changed` — the ordinary frame-to-frame delta — is the other half, and prices
the **visible redraw**: frames between the first change and the settled state,
times the frame period, is how long the user watched it happen.

### The protocol

```sh
python3 tools/os88marty.py 127.0.0.1:9001 flicker -n 90 --click
```

or, driving it properly, in three steps that are all load-bearing:

```python
m.run(); pointer.goto(x, y)      # 1. get into position WITH THE MACHINE RUNNING
m.pause(); m.mouse(0,0,l=True)   # 2. inject while PAUSED - the packet queues
r = m.flicker(frames=90)         # 3. capture; the action lands inside the window
```

1. **Position first, with the machine running.** A mouse packet is decoded by
   the guest's own ISR over several frames; moving during the capture measures
   the move, not the click.
2. **Inject while paused.** The packet or keystroke sits in the device queue
   and is delivered as the capture runs, so the action is *inside* the window
   rather than racing it.
3. **Check `settled`.** It reports whether the last three frames are
   identical. If they are not, `last` is not an end state, every `transient`
   above was measured against a moving target, and the answer is more frames —
   not a smaller number.

### The anchors

Measured on `os8088_5150_cga`, CGA, 640x200, one boot, reproducible to the
pixel across repeats and in both directions:

| operation | visible redraw | flash | worst frame | where |
|---|---|---|---|---|
| idle desktop | 0 frames | 0 frames | 0 px | — |
| pointer move, no click | 0 frames | 0 frames | **0 px** | — |
| Note Pad keystroke | 3 frames, 50 ms | 1 frame, 17 ms | 42 px | *the mouse pointer* |
| Disk window repaint (`fm_repaint`) | 11 frames, **183 ms** | 10 frames, **166 ms** | **1,963 px** | the content rect |
| ...the same on VGA mode 12h | 9 frames, 150 ms | 8 frames, 133 ms | 2,201 px | the content rect |

Three of those five rows are the validation, and they are worth reading as
such rather than as results:

- **Idle is zero.** The instrument does not manufacture a defect out of a
  quiet machine, a blinking caret or the menu-bar clock.
- **A pointer move is zero**, which is an independent confirmation of SPEC.md
  §7.1.2 from a different direction entirely. That change made a cursor move
  write every byte exactly once, and was verified by diffing framebuffers
  against a known-broken build; here a completely separate instrument, asking
  a different question, agrees that nothing on the glass is ever disturbed.
- **`fm_repaint` is large**, and it must be: §22.3 describes it as one big
  fill plus ~40 `font_str`s, which is the erase-and-letter pair at window
  scale. A metric that did not fire here would be measuring nothing.

And the negative control is the sharpest of them. **A Note Pad keystroke
flashes nothing in the text** — §6.1's `font_run` and §27.2's "the padding IS
the erase" working, measured rather than asserted. The 42 pixels it does
report are somewhere else entirely.

### The trap: a count without a location misattributes

Those 42 pixels were first read as "small, therefore the text still flashes a
little". They are the **mouse pointer**, blinking off for one frame while the
gfx lock is held (SPEC.md §7.1.4), and the way that was established is the
lesson: the count barely moves when the pointer moves — 40 against 42 — because
an arrow is the same size wherever it sits, and only the clipped edge differs.
Comparing counts said "not the cursor" and was wrong. The **bounding box**
settled it in one run:

| pointer parked at | worst | bbox |
|---|---|---|
| (600, 190) | 40 px | `[600, 190, 606, 199]` |
| (400, 150) | 42 px | `[400, 150, 406, 160]` |
| (180, 111) | 42 px | `[180, 111, 186, 121]` |

A 7x11 box at the pointer, three times. **Always ask where.** `flicker`
returns a bbox per frame for exactly this reason, and a number quoted without
one is a number that has not been attributed.

### What it does not cover

- **Hercules.** MartyPC's MDA does not rasterise Hercules graphics mode: the
  rendered framebuffer is **0 lit pixels of 252,000** and never changes, and
  `frame_count()` never advances, so a capture times out rather than
  answering. Nothing said so, because `shot`'s VRAM route reads *guest memory*
  and works perfectly there — which is why this went unnoticed until something
  asked the card instead of the kernel. Measure the flash on **CGA** and reason
  across: §39.5 is one parameterised 1bpp renderer for both adapters and the
  drawing code is identical, so what differs is the geometry (1.9x the pixels)
  and the frame rate, not whether a cell is blanked before it is lettered.
- **Anything shorter than a frame**, as above. Correct by construction and
  worth restating: a defect the raster never catches is a defect nobody saw.
- **Anything that spans a MODE CHANGE**, and this one is a property of the
  metric rather than of the emulator. `transient` counts pixels that *ended as
  they started* while showing something else in between — and across a mode
  set there is no such pixel, because the before picture is a text raster and
  the after picture is a bitmap. Nothing ends as it started, so the count is
  ~0 however bad the flash. The measurement that does work there is cruder and
  direct: step frames and count **lit pixels in the first few frames after the
  card reports the new mode**. A cleared framebuffer is ~0; the previous text
  page reinterpreted as 640x200 is not. SPEC.md §39.6 is the worked example,
  and its result is worth carrying: on `os8088_5150_cga` — **the real IBM 5150
  ROM**, which every `os8088_5150_*` machine runs — the first graphics frame is
  **1–2 lit pixels of 128,000 with the fix and without it**, and the text frame
  before it is 0–16. A null result, and the reason is the next bullet.
- **Powered-up video RAM.** A real card comes up with static in it; MartyPC
  comes up with zeros. So any defect whose *material* is uninitialised VRAM —
  SPEC.md §39.6's flash before the progress bar is the standing example — has
  nothing to work with here and cannot be reproduced however finely you
  sample. PCem models it as noise. This is a short list, but it is the one
  place where "the emulator cannot show it" is still literally true, so do not
  read the rest of this section as saying no such class exists.
- **Work.** A change can cut the flash and cost more cycles, or the reverse.
  Part 4 and Part 9 price work; this prices what the work looked like.
- **The disk.** Unchanged and absolute — an operation with a disk in it has
  the wrong *span* here by more than an order of magnitude, so `flicker`'s
  millisecond figures are only meaningful for operations that touch no floppy.
  The frame *counts* are still real; it is the wall time they represent that
  is wrong.

---

## Part 3.2 — Measuring smoothness: pacing is variance, not rate

Part 3.1 asks what a single operation looked like. This asks what a
**continuously animating** one looks like over time, and they are different
defects with different fixes. A scrolling pattern grid, a bouncing ball or a
game loop can be entirely free of double-draw flash and still look bad.

**What the eye objects to is not the cost of a frame, it is the variance
between them.** A step that lands 2 frames after the last one and then 7
frames after that reads as judder even when the average rate is exactly right
— and "exactly right" is not a figure of speech here, as the worked example
below shows. So the number that matters is the **spread** of the update
intervals, and the one that does not is the mean.

`pace` records, once per displayed frame, how many pixels differ from the
frame before. That series is everything: the gaps between non-zero entries are
the intervals, and their standard deviation is the judder. It keeps two frames
server-side rather than all of them — unlike `flicker`, which needs every
frame to compare against a settled end state — so it runs for thousands of
frames, which is what a pacing question needs.

```sh
python3 tools/os88marty.py 127.0.0.1:9001 pace -n 500
```

**Evenness = sd / mean** is the headline. 0.00 is a metronome; past ~0.5 the
irregularity is what you notice rather than the rate.

### The worked example: Tracker's fullscreen text mode

SPEC.md §45.13's `FSXM_TEXT80` screen, playing a MOD at BPM 125 / Speed 7 on
a 5150 with a Sound Blaster, 500 frames at 59.9 Hz. **This is a before-and-
after**: the numbers immediately below are the version this instrument was
first pointed at, and §45.15's smoothness work is measured against them at the
end of the section.

Before:

```
  updates      : 131 in 500 frames (26.2% of frames move)
  interval     : mean 3.79 fr (63.3 ms) -> 15.8 updates/s
  JITTER       : sd 2.41 fr (40.2 ms), min 1, max 7 fr (117 ms)
  evenness     : 0.63
  intervals    : 1fr x53  3fr x2  4fr x3  5fr x21  6fr x40  7fr x11
```

**The interval histogram is bimodal, and that is the whole diagnosis.** 53
intervals of one frame and 72 of five to seven, with almost nothing between.
A bimodal histogram means **two things are updating on two different rhythms**
and the summary line is their interleaving — a "mean of 3.79 frames"
describing nothing that is actually on the screen. Splitting by update size
separates them:

| | n | mean | sd | evenness | intervals |
|---|---|---|---|---|---|
| **big** (the grid) | 61 | 8.28 fr (**138.2 ms**) | 4.91 | 0.59 | 1fr x13, 6fr x12, 7fr x6, **13fr x20** |
| small (the counters) | 63 | 7.69 fr (128.4 ms) | 3.38 | 0.44 | 5fr x14, 6fr x11, 7fr x13, 8fr x12 |

Repeated on a from-scratch build the whole picture comes back: evenness 0.61,
big-update mean 8.23 fr (137.4 ms), sd 4.73, and the same `1fr` / `13fr`
clustering. The split is done by `report_pace` automatically, on a threshold
of a quarter of the largest update — there is nothing to tune.

And now the result that makes the measurement trustworthy: **a MOD row at
BPM 125 / Speed 7 lasts exactly 140 ms** — ticks-per-row 7 at a tick rate of
`BPM x 2 / 5` = 50 Hz. The measured mean interval of the big update is
**138.2 ms across two runs (137.4 and 138.2), an error of 1.3-1.9%.** The
instrument is measuring the music, from pixels, with no instrumentation in the
guest at all.

So **the rate is right and the delivery is not**: the correct number of
screen updates arrive at the wrong times, clustering at intervals of one
frame and thirteen instead of a steady eight. That is what "visibly not
smooth" is, and it is now a number that a change can be held against.

What this does *not* establish is the cause. A pair of big writes one frame
apart is the shape you would expect from §45.13's "the frame is a `rep movsw`"
followed by "the band is an attribute, relit after the blit" — two writes, one
row apart in time — but the measurement says nothing about which code did
what, and a hypothesis with an obvious mechanism is exactly the kind that gets
believed without checking. The way to settle it is a counter or a breakpoint
on the two write paths, not another reading of this table.

### The same screen after §45.15/§45.16's smoothness work

Identical protocol, identical module, identical machine — the interpolated
play model (§45.15.1/§45.15.2), the pattern-window scroll and the **measured
frame clock** (§45.16, which takes the text screen off the 18.2 Hz system tick
and onto the retrace) merged in:

| | before | after |
|---|---|---|
| updates in 500 frames | 125–131 | **226–229** |
| mean interval | 3.79–3.99 fr | 2.16–2.21 fr |
| **jitter (sd)** | 2.41–2.44 fr (**40.2–40.7 ms**) | 1.28–1.33 fr (**21.4–22.2 ms**) |
| evenness | 0.61–0.63 | 0.60 |
| interval histogram | `1fr x48  5fr x14  6fr x50  7fr x10` | `1fr x90  2fr x64  3fr x25  4fr x29  5fr x15  6fr x1  7fr x1` |
| big-update stalls | **`13fr x20`** — a third of them | *gone* |

**It is substantially smoother, and it lands where SPEC.md said it would.**
§45.16 predicts, from the field constants and without any of this, that the
retrace clock *"takes the jitter to ±18 ms"*. Measured here, from pixels, with
nothing in the guest: **sd 21.4–22.2 ms, down from 40.2–40.7.** Two independent
routes to the same number is the strongest evidence in this document that
either of them is right.

The histogram says the rest more clearly than any summary line. The absolute
timing scatter **halved**, 40.7 ms to 21.4 ms. The distribution stopped being bimodal — one decaying cluster where
there were two — which means the two rhythms were merged into one. The long
tail collapsed: 61 gaps of six or seven frames became **two**. And the
`13fr x20` cluster that dominated the big updates, twenty stalls of 217 ms
each, is gone entirely. Updates nearly doubled at about a fifth the size:
the work is spread rather than delivered in bursts.

**What has not changed is the evenness ratio, and that is the remaining
issue.** 0.60 against 0.61–0.63, because the mean and the sd both halved.
The raw gap sequence says what it is:

```
4 1 1 4 1 3 4 2 1 2 4 2 4 1 2 1 1 4 1 4 2 4 1 2 4 1 1 5 2 1 1 2 2 8 1 1 1 1 1 1 4 2 ...
```

**39% of the gaps are exactly one frame, in ~34 separate runs** — updates
still arrive in *bursts of consecutive frames* separated by quiet periods of
four to eight. The bursts are much shorter than the old stalls, which is why
it looks better, but the delivery is still clumped rather than even. And the
rate is 25.4 updates/s against a MOD tick rate of **50/s** at this tempo, so
it is not simply one update per tick either.

What that is *caused by* is not established here, and the mechanism is not
obvious enough to guess at safely — 50 Hz of ticks against a 59.9 Hz raster
cannot divide evenly, so some beat is inherent, but nothing in these numbers
separates an inherent beat from a burst the app could pace better.

### The mouse cursor contaminates it, and the contamination FLATTERS

**In any graphics-mode capture with the pointer on screen, some of what `pace`
reports is the arrow.** `gfx_lock` erases it and `gfx_unlock` puts it back
(SPEC.md §7.1.4), so a locked draw can produce a *second* changed-frame a frame
or two later, at the pointer and nowhere else. Measured on a windowed Tracker
with the pointer parked at (300,120): **15–18% of all update events had a bbox
lying entirely inside the arrow cell, and every one of them was exactly 44
pixels** — the 8x12 arrow's lit-pixel count.

The damage is not that it adds noise. It is that **it subdivides genuine
stalls**: a blink landing in the middle of an 18-frame gap reads as two shorter
gaps, so the histogram, the mean and the max-gap all come out better than the
truth. Three runs, same scene, with and without the arrow:

| | updates | mean interval | **max gap** |
|---|---|---|---|
| run 1 as measured | 83 | 4.82 fr | 20 fr (334 ms) |
| run 1 cursor excluded | 74 | 5.29 fr | **22 fr (367 ms)** |
| run 2 as measured | 98 | 3.95 fr | 17 fr (284 ms) |
| run 2 cursor excluded | 87 | 4.51 fr | **18 fr (300 ms)** |
| run 3 as measured | 82 | 4.70 fr | 22 fr (367 ms) |
| run 3 cursor excluded | 63 | 6.34 fr | **25 fr (417 ms)** |

Every column moves the same way: the count is inflated by 11–23%, the mean
interval is short, and the worst stall is understated by up to 50 ms. An
instrument whose error is in the flattering direction is the one to distrust
most — it is the same shape as the disk figure at the top of this document.

**Two workarounds, and they answer slightly different questions.**

```sh
os88marty.py <addr> pace -n 400 --no-cursor              # detected from the data
os88marty.py <addr> pace -n 400 --ignore 300,120,307,131 # exact, if you know it
```

`--no-cursor` finds the most frequent bbox no larger than 8x12 and drops the
update events that are entirely it — **no kernel offsets, survives a rebuild**,
and it says what it excluded. `--ignore` excludes a rect server-side, before
the pixels are counted at all, so it also removes the arrow's contribution from
frames where the app changed *too*. On the same scene they agree on what
matters — 61 updates and a 22-frame max gap either way, mean 6.32 against
6.35 frames — and differ only in the pixel-count columns, which pacing does
not use.

Reproduced on a from-scratch build against the Task Manager, where it is
starker still: **24 updates become 16** — a third of them were the arrow —
and the max gap goes 31 to 32 frames.

**Two different cursors, and `video` only knows about one of them.** Its
`cursor` field is the **CRTC text cursor**, which the card draws itself; in a
graphics mode it correctly answers `visible: false` *even while the mouse
arrow is plainly on screen*, because the arrow is pixels the KERNEL wrote and
the card has no idea it is a cursor. So `video.cursor` is the check for a
blinking hardware cursor in a text mode and is **not** a check for the mouse.
For the arrow, use `--no-cursor`, or nothing at all if the pointer is
somewhere you do not care about — it contaminates only where it sits.

**And a text mode has no drawn arrow at all**, which is why the before/after
above needed no correction: Tracker's `FSXM_TEXT80` fullscreen has the gfx
lock held for the whole bracket (so the kernel's arrow is off) and §45.13
hides the CRTC cursor with `int 10h`, and `video` confirms `visible: false`.
Check rather than assume — a text screen that *left* its hardware cursor on
would blink it at a fraction of the field rate, a periodic contaminant with no
relation to anything the guest is animating.
### …and what the evenness ratio was hiding: 28.8% of the machine in a poll

The question two sections up — *what causes the clumping* — got its answer
from a **different instrument**, and the reason it had to is worth the
paragraph: `pace` reads pixels, so it can say the scroll is uneven and can
never say why. The complaint that reopened it was audible rather than visible
— *"the music plays smoothly for the first 10–20 s of fullscreen, then has
dropouts"* — and the two turned out to be one defect seen from either side.

Everything below is the `FSXM_TEXT80` fullscreen, so the cursor correction the
section above establishes does not apply to any of it: the bracket holds the
gfx lock throughout (no kernel arrow) and §45.13 hides the CRTC cursor. The
before and the after were taken the same way, on the same scene, with the same
build of the tool.

**The instrument was a sampling profiler with no code in the guest**: ask
MartyPC for CS:IP a few thousand times and bin it by the nearest symbol out
of a NASM listing. Tracker on the §45.13 text screen, MartyPC's
cycle-accurate 5150 with a Sound Blaster, `BEVERLY.MOD` in XT mode:

| | windowed | fullscreen, retrace clock | fullscreen, `FSXW_FRAME` |
|---|---|---|---|
| `mp_mixch_xt` — the mixer | 47.2% | **35.0%** | **51.4%** |
| `fsx_insync` + `fsx_wait` — the poll | — | **28.8%** | *absent* |
| `task_yield` | — | — | 0.8% |
| bytes/second reaching the card | 5,533 | **4,808** | **5,520** |
| ring lead, halves of 2,048 | 7.0–8.0 | **1.0**–8.0 | **5.0**–8.0 |

`fsx_wait`'s retrace path is a **busy-wait**, and to a round-robin scheduler a
busy-wait is work: the drawing task took its half of the machine whether it
needed it or not, and the half it did not need was the mixer's. The mixer
needs ~55% of a 4.77MHz 8088 to hold 5,500 Hz; it was getting 35%. 4,808
against 5,533 is **13% of the audio never played** — the DSP pausing, which is
what `SBL_ST_UNDER` does by design rather than loop stale samples — and the
ring's eight halves are ~3 seconds of cushion, which is exactly why it sounds
perfect for the first half-minute and then does not. §53.5.1 is the fix: a
frame clock that waits on `[sch_subs]` and **yields**, so the frame time the
app does not spend goes to its worker instead of to a port.

**The scroll, measured the `pace` way, over the same change** — BIG-update
class, which is the pattern-grid blit:

| | retrace clock | `FSXW_FRAME` | + the `[tui_fpt]` fix |
|---|---|---|---|
| mean interval | 8.88 fr (148.2 ms) | 8.20 fr (136.9 ms) | 8.12 fr (135.4 ms) |
| **jitter (sd)** | **5.60 fr** | 1.57 fr | 1.57 fr |
| evenness | **0.63** — judder | **0.19** | **0.19** |
| intervals ≤ 6 fr or ≥ 10 fr | scattered, 1–13 fr | 22 of 110 | **5 of 148** |

The ideal is 8.39 CRT frames (140 ms at this tempo). After both changes
**96% of row intervals are 7, 8 or 9 CRT frames**, which is what a 54.6 Hz
display of a 7.14 Hz row stream quantizes to and is therefore the floor: a
row change can only be shown on a frame, so 128 ms and 146 ms alternating is
the best a 54.6 Hz clock can do, and nothing short of more frames improves
it.

The third column is a second, independent defect the first fix exposed
(§45.15.2): `[tui_fcnt]` is reset *by* the frame standing on the tick edge, so
it ends a tick holding the frames **inside** the tick — two, not three. The
sub-tick interpolation divided by two and then capped, so the position froze
for the last third of every tick and jumped half a tick. It measured as
`[tui_fpt]` = 2 on a machine measured at three frames a tick; that
disagreement *is* the bug, and it had been invisible while the frame count
was a wobbling 1.81.

**And the earlier open question is answered in passing**: the "39% of gaps are
exactly one frame, in bursts" reading was the *small*-update class — the VU
needles and the status line — not the scroll, which the BIG class isolates.
The scroll's own clumping was the starvation.

### The trap that cost two wrong answers: the guest's own counters

The music's tempo is the ground truth this measurement leans on, and reading
it off the screen is where it goes wrong. `Pos x 64 + Row` looks like a row
index and **is not one**: an order position does not always span 64 rows (a
pattern break ends one early) and an order list may revisit a pattern, so the
arithmetic silently under- or over-counts across a boundary. Measured that
way, three windows of the same playback gave **+2.4%, +10.4% and +28.1%**
against the 140 ms row — and the obvious reading, *the tempo is drifting*, is
wrong.

Measure **inside one pattern** instead — `Ptn` unchanged and `Row` advancing,
so no multiplication is involved — and take the **ratio of sums** rather than
the mean of per-window ratios, because a short window holds three to five rows
and `ms/row` quantises to `window/integer`. Done that way the same playback
reads **141.54 ms/row against 140.00, +1.1%**, with individual windows
138.5–145.9. The tempo was correct the whole time.

Both errors produced *plausible* numbers with no warning, which is the theme:
`+26%` and a quantised histogram of exactly three values both look like
findings.

### Using it

- **Pick the run length from the thing you are watching.** 500 frames is 8.3
  seconds; a defect with a period longer than the capture reads as a single
  interval or none at all. The desktop's menu-bar clock shows `HH:MM`, so it
  updates **once a minute** — 3,594 frames — and a 600-frame capture of an
  idle desktop correctly reports *nothing is animating* rather than a rate.
- **Read the histogram before the summary.** One mode means one rhythm and the
  mean is meaningful. Two modes mean the mean is an artefact.
- **`--min` raises the pixel threshold for "an update"**, which is the cheap
  way to ignore a caret or a counter and watch only the thing that moves.
- Everything Part 3.1 says about the **disk** applies unchanged: an animation
  that pauses for I/O has the wrong gap here by more than an order of
  magnitude.
- It needs a rasterising card — and **Hercules is one, which Part 3.1's note
  said it was not.** MartyPC's MDA does rasterise HGC graphics: 250-frame
  captures there run to completion and reproduce, and the rate they report
  agrees with the guest's own frame counter to 1% (below). What is *not* true
  on Hercules is that the rendered buffer is byte-exact — it disagrees with
  the VRAM route on **2.8% of pixels on a paused machine**, spread evenly
  across x mod 8 and x mod 9 and concentrated at horizontal edges, so it is a
  raster alignment rather than a decode. That costs `pace` nothing, because it
  compares rendered frames with rendered frames; it is why a **"0 differing
  pixels" check on Hercules must stay on the VRAM route** (`shot --kind herc`).

### Missile Command: what the exclusive bracket buys is evenness, not rate

SPEC.md §48.13's same-mode bracket (§53.7) takes the `gfx_lock`/`gfx_unlock`
pair out of every frame — Part 9 Set 4 priced that pair at **21.8% of a
77-second session** with no pixel of the game in it. What that is worth was
never measured on the axis the complaint was about. On MartyPC's Hercules at
50.9 Hz (19.66 ms/frame), a wave descending with no player input, mode
certified `M_PLAY` and the wave number unchanged across the capture, and both
arms entered at the same point in the wave:

| 250 frames | windowed | bracket (`F`) |
|---|---|---|
| paint-to-paint | 3.15 / 3.04 fr (62.0 / 59.7 ms) | 2.78 / 2.95 fr (54.7 / 58.1 ms) |
| **jitter (sd)** | 1.17 / 1.20 fr (22.9 / 23.6 ms) | **0.41 / 0.90 fr (8.1 / 17.7 ms)** |
| **evenness** | **0.37 / 0.40** | **0.15 / 0.30** |
| histogram | `2fr x12 3fr x59 5fr x3 6fr x1 8fr x3` | `2fr x19 3fr x69` |
| | `2fr x15 3fr x62 5fr x1 6fr x1 8fr x1 11fr x1` | `2fr x19 3fr x59 4fr x2 5fr x1 6fr x2 8fr x1` |

**The rate is identical and the delivery is not.** Both are one frame per PIT
tick; the bracket's best run is `2fr x19 3fr x69` **and nothing else**, which
is not merely even but *exactly* at the floor — a 54.925 ms tick on a 19.66 ms
display is 2.794 frames, so a metronome here **must** emit 2s and 3s in the
ratio 0.206 : 0.794, giving sd 0.405 and **evenness 0.145**. Measured: 0.148.
There is no smoothness left to win in that run. Windowed, the same 2/3 cadence
carries a tail of 5, 6, 8 and 11-frame gaps that is not there in the bracket.

Two things make the number trustworthy. **The game's own deadline counter is
the ground truth**: `[mc_due]` advances once per `mc_worker` iteration, and
sampled against MartyPC's cycle count it reads **18.19 and 18.37 fps** against
a PIT tick of 18.2065 — so windowed Missile Command keeps its deadline exactly,
and the jitter above is *delivery*, not dropped frames. (It reads 0 inside the
bracket, correctly: `mc_fsx_main` has a loop of its own and never touches it.)

**And the game itself, measured at the source, is a metronome — which `pace`
alone could not have told you.** A breakpoint on `mc_worker`'s
`call mc_render` stops the machine once per game frame, cycle-exact, with no
code in the guest; MartyPC pauses while it is stopped, so guest time does not
advance and nothing is perturbed. Windowed, a wave descending, no input:
**199 consecutive frames at 54.92 ms mean, sd 1.28 ms**, against a PIT tick of
54.925 — and diffing the framebuffer at each frame boundary, **0 of 199 frames
drew nothing**. Under sustained fire (fire injected every 10th frame from the
harness, so the load pattern is identical between arms) it is 18.21 fps with
sd 5.43–6.44 ms, and only **~5% of frames are off-tick at all**.

That is the instrument to reach for when `pace` reports a tail: it separates
*the game delivered late* from *the display sampled it at an awkward phase*,
and here it was the second. It also priced the one pacing change worth making —
`MC_LAGMAX` 4 → 0, SPEC.md §48.20: **sd 5.43/6.44 → 4.43/4.76 ms, worst short
frame 29 → 36 ms, worst long frame 98 → 81 ms, and 18.21 fps in all four
runs.** Chasing a missed deadline is what the judder *is* when motion is
per-frame, and stopping costs no frames.

**`pace`'s own interval statistic had to be adapted too, for a reason that
generalises.** Tracker's grid arrives as one blit on an otherwise-static
screen, so one changed frame is one update. Missile Command *paints* for
1.5–2.0 displayed frames per game frame — a 4.77MHz machine cannot fill a
615x171 content box inside 19.66 ms — so the card catches it mid-paint and one
game frame contributes several consecutive changed frames. Counting gaps
between changed frames then splits every frame in two and reports ~28
updates/s for an 18.2 fps game. **Grouping consecutive changed frames into one
paint** is the fix, and it is validated rather than assumed: it recovers
16.1–16.7 fps against the counter's 18.2. The rule of thumb is that `pace`'s
raw intervals mean what they say only while a paint fits inside one displayed
frame.

---

## Part 4 — What QEMU is exact about: work

The guest does the identical amount of work on both machines, and QEMU will
report it precisely. So when the question is "is this slow because it does
too much?", **instrument a counter and read it over QMP** — do not reach for
86Box, and do not guess.

**On MartyPC the counter is often unnecessary**: `step` returns real cycles,
so work and time are the same question there and `tools/os88marty.py` reads
any variable by name out of a `nasm -l` listing without one being added. The
counter idiom below is still the QEMU answer, still correct, and still the
only route when the thing you are counting is not on an 8088.

```nasm
; kernel/font.inc, in .text so the offset is fixed
dbg_cells:  dw 0
...
font_run_cell:
    inc word [cs:dbg_cells]
```

```sh
nasm ... -l /tmp/k.lst   &&  grep dbg_cells /tmp/k.lst     # -> 0x1E78
python3 tools/qmp.py build/qmp.sock 'xp /2xh 0x2478'       # KERNEL_SEG*16 + off
```

`h` is a word; HMP's `w` is four bytes. **Editing any include before the one
holding the counter moves the offset**, so re-derive it after every rebuild.

A **package** can write the same counter — `mov ax, KERNEL_SEG / mov es, ax /
inc word [es:0x1E7E]` — which is how a walk inside an app is counted without
knowing the segment its region was claimed at.

This is what settled the Note Pad question (§27.4). A user reported typing
getting slower as a note grew and inferred that more than one character was
being redrawn. The cell counter said **2 cells per keystroke** at every note
length and every window width — the drawing was already right — and a counter
in the layout walk said 404 iterations, growing linearly. The cost was in a
place no screenshot could show and no wall clock here could measure.

### Instructions, when you want a number rather than a count

Both benchmarks time against counter 0 of the 8253 read directly (a 55 ms
tick cannot resolve a 3 ms row). Under QEMU that counts *host* speed and is
worthless, so run them with `-icount` and the PIT counts guest
**instructions** instead — deterministic, ±1 count across runs, and the same
on any host:

```sh
make bench
make test TESTAPPS=build/bench.img QEMU="qemu-system-i386 -icount shift=3,sleep=off"
```

Reproducible and machine-independent, but **not time**. And it *understates*
the mono win, because what alignment removes is disproportionately memory
traffic. `build/bench360.img` on a real 4.77 MHz 8088 (or 86Box) is where the
PIT is a wall clock and the microsecond column means microseconds.

#### Turning an icount run into milliseconds

An icount PIT count is instructions, and one conversion factor makes it a
duration. It was derived by pinning `fontbench`'s Hercules row against the
10.09 ms that same row costs on hardware:

| | |
|---|---|
| one `-icount shift=3` PIT count | **0.359 ms** of real XT ≈ 105 guest instructions |
| implied 8088 clocks per instruction | **~16.4** |

**The field set cross-checks both and they hold.** 16.4 clocks for an average
instruction is what the instruction floor predicts once memory operands and
taken branches are added to `max(exec, 4.34 × bytes)` — a 2–3 byte
instruction is 8.7–13 clocks of fetch floor before either. And the figure
`§48.8` derived through this route, **~1.16 ms for one mono `gfx_fill` of a
~27px row** (3.11 PIT counts ≈ 337 instructions), lands inside the measured
model: 756 µs fixed + 177 µs for the row + 27 × 0.28 µs of pixels ≈ 0.94 ms,
and the measured `GFX_FILL 8x8` is 1.13 ms. So the conversion is sound within
about 25%, which is the right precision to quote it at.

Use it for a row a field set does not cover. Where Part 2 has the quantity
measured, prefer Part 2 — a derivation through two anchors cannot beat a
direct reading.

### The two harnesses that produce a document rather than a screen

`fontbench` and `typebench` each answer one question and fit on a screen.
`gfxbench` and `sysbench` answer forty each, so they page — and they **save
the whole report to a text file** on the current volume (`S`, or the Bench
menu). That file is the point: it is meant to be carried off the machine and
pasted into Part 9 below.

- **`gfxbench`** prices every `gfx_*` and `font_*` slot on whichever adapter
  it booted on, most of them at **two sizes** so the per-call term and the
  per-pixel term come apart, plus the raw RAM and framebuffer bandwidth
  underneath them. One package for Hercules AND CGA deliberately: both are
  the same 1bpp software renderer over four different numbers (§39.3), which
  it reads from `OSAPI_VIDEO` at run time, so the two columns are the same
  measurement rather than two sources that can drift. `GFXHERC.TXT` /
  `GFXCGA.TXT` / `GFXVGA.TXT`.
- **`sysbench`** prices the machine underneath: **8086-nominal clocks against
  a real 8088 per instruction class** (the number the last line of Part 2 has
  been quoting from memory), RAM bandwidth, the clock ladder, the API's
  far-call floor, what the kernel's own interrupts cost per second of
  ordinary work, and the floppy. `SYSBENCH.TXT`.

Both are timed the same way, and it is a deliberate departure from
`fontbench`: the `cli` window is **one iteration, not one row**, so the tick,
the mouse and any sound refill are serviced *between* iterations and land in
no measurement at all — where `fontbench`'s whole-row `cli` let one unlucky
row absorb another task's slice and move by more than the effect. Rows too
long for a 55 ms PIT wrap fall back to tick timing and are flagged `t`; a row
whose worst iteration came within a third of the wrap is flagged `!`.

Read the caution block at the top of either report before quoting anything
from a QEMU run. Two rows there are worse than noise on an emulator and say
so themselves: the retrace period (QEMU's status port toggles on every read,
so a poll always terminates) and the VRAM rows under a `HERCSEG=` kernel
(B0000 is unmapped, so they measure plain RAM and the bus ratio reads 100).

**Instructions are the better proxy, not framebuffer traffic**, and Part 9
settles it beyond argument. §6.1.1 originally predicted the opposite and was
corrected once by measurement: the XT came in at the *instruction* figure
(1.30×, independently 1.24× on the second harness), not the 3.6× traffic
figure. The field set then proved the general case — the same two primitives
measured **0.01% apart on a Hercules and a CGA whose framebuffers are 13%
apart at the bus**. Per-call and per-row setup dominate the byte-writes they
guard, on every adapter. Traffic remains the right *explanation* of where the
writes went; it is not the right predictor of time.

---

## Part 5 — The standing budget — what is already cheap, and must stay cheap

Nearly every expensive path in this system has already been made cheap once,
by somebody who measured it. **A change that reintroduces a full repaint is a
regression against a documented number, not a neutral refactor.** This is the
list to check yourself against.

| operation | was | is | contract |
|---|---|---|---|
| Show / raise a window | whole-screen repaint: dither, drive icons, dock, bar, every window's frame and `W_PAINT` | the bar, the dock, the outgoing title bar, this window | §11.90 |
| **VESA: a window-sized fill** (624x200 at 1024x768x16, 86Box 486DX2/66 + CL-GD5428) | - | **23.3 ms**, one `rep stosw` to each 64 KB window edge: 10.7 MB/s, the VL bus's write rate, 0.187 us a pixel. The seven `int 10h 4F05h` switches it makes are 7 us each, **0.2%** - the BIOS call is not the cost and the direct `dispi` register was not taken (docs/reports/VESA-BENCH-486-2026-10-22.md) | §120.8 |
| **VESA: a block at depth** (`OSAPI_GFX_BLITD`, 32 rows of 624 at 16bpp) | 7.9 ms: a word and a window-edge test a pixel | **3.4 ms**: one `rep movsw` to the edge, the next window, the rest (`vx_rowcopy`) - the fill's rate. The restore (every menu close) takes the same copy | §120.7, §120.8 |
| **VESA: the same block as nibbles** (`OSAPI_GFX_BLIT4` on a packed display) | - | **18.0 ms**, a pixel decoded a nibble at a time: 5.3x the depth blit, which is what a package buys by drawing at depth (PiXEL, §106.27) | §120.7 |
| **VESA: a 78-cell text row** (`OSAPI_FONT_RUN` at 16bpp) | - | **5.5 ms**, 71 us a cell, against ~900 on the XT's VGA (Part 2) | §120.3.1 |
| Raise an already-frontmost window | a screen | **no window at all** | §11.90 |
| Click a background window's title bar | two full screen redraws (raise + drag release) | two title bars | §11.90, `ui_drag` |
| Hide / destroy / drag a window | a screen | the damage rect, and only the windows in it | §11.91 |
| The desktop dither inside a damage rect | the WHOLE rect, and then every window overlapping it drawn on top — so every pixel under a window was dithered and then painted over. Measured on CGA: dragging a window flashes **4,819 px** worst, dragging it back **5,222** | `wm_dmg_gray` — the rect minus every visible window, through the region machinery `wm_clip_set` already had, so `gfx_fill_gray`'s one clipped call paints only what is genuinely uncovered: **609** and **1,413** | §11.91.1 |
| Double-click a title bar to zoom | `wm_paint_all` both ways: a screen's dither, every drive zone, both strips, every window's `W_PAINT`. Worst transient **23,842 px**, 445 ms of flashing | out: nothing is revealed, so `wm_draw_win` and the chrome — **1,540 px**. Back: the union through `wm_paint_dmg`, with the dither clipped — **1,161 px**, a 20x drop | §11.95.1, §11.91.1 |
| Retitle a window | full frame repaint | one `TITLE_H` strip | §11.92 |
| Repaint the whole desktop (`wm_paint_all`): leaving a fullscreen bracket, the saver's wake, a fullscreen window put down, hibernation's resume, the first desktop | a layered walk: the dither, every zone, both strips, then every window back to front WHOLE - deskbench's fullscreen exit wrote **7.03 / 8.01 / 7.65 transient pixels per changed one** (CGA / Hercules / VGA) and took **781 / 984 / 1,203 ms**, entry to return (docs/plans/khp1/wm.md) | the damage pass over the whole desktop, each pixel written about once: **629 / 727 / 706 ms** measured on kern_mega's `blk_relit` (with §11.96.4.1) while it was that kernel's alone; on kern_big and kern_small the same path, **PREDICTED** the same against the walk - not re-measured there; kern_big's pass alone, deskbench's four windows forced through `[cp_dirty]` on the 5150/CGA, is **536.5 ms** (bar and strip not forced). A fullscreen window up costs one region pass per window under it: **measured ~5.8 ms for three windows** (1.0-1.9 ms each, plus a 1.5 ms marking pass) on a **313-462 ms** repaint (§11.91.7) | §11.91.7 |
| A load that draws no window (an entry proc refuses, a document's program is missing or will not start) | `files_refresh`: the whole desktop, every window back to front | **nothing** - a refusing package's windows go through `wm_destroy`'s own damage pass | §22.17.1 |
| Shut Down... → Cancel | `wm_paint_all` | the panel's **320 × 96** rect through `wm_paint_dmg`, like any window closing | §12.3.2 |
| Mount / unmount a volume | `wm_paint_all` | the zone grid — measured **371 glyphs → 182** | §26.3 |
| Select a covered drive icon | **two** whole-screen repaints per click | `kern_small`: one XOR strip, zero repaints; byte-identical output. `kern_big`: the old and new cells repainted through `desk_zones_paint`, each drawn once and only where it shows - nothing flashes, but it is a reveal pass a cell, **47-52 ms** each in place on a 4.77 MHz 8088 (§26.9.9's `cell` row), so about 100 ms a click | §26.2, §26.9.9 |
| Select a file row (Disk window) | ~130 glyphs + a dozen fills | two XOR bands; **zero** `font_char`, **zero** `gfx_fill` for most cases | §22.2 |
| Scroll a Disk window one row | `fm_repaint`: header, both buttons, every visible row, the whole scroll bar and the status line. Measured on CGA with `os88marty.py flicker` — **16 frames of visible redraw = 262 ms, 15 of them flashing = 246 ms, worst 2,772 transient pixels**, bounding box the whole window content | one `gfx_scroll`, the row it exposed, two XOR bands and the thumb: **5 frames = 83 ms, 2 flashing = 33 ms, worst 320 px** — and the bounding box is one row and the bar. Framebuffer **byte-identical** to the full repaint on CGA (both byte phases), Hercules and VGA mode 12h, 25 frames each | §22.11 |
| Scroll the Browser one line, deep in a page | the tier test read the old scroll POSITION rather than the delta, so past one windowful every scroll repainted the whole band, on every page, for the rest of the document. Measured on a cycle-accurate 5150/CGA in a 15-row band, one Down key: **15 `font_run`s and no `gfx_scroll` at all**, **19 frames of visible redraw = 317 ms** | one `gfx_scroll` and the row it exposed, at every depth: **1 `font_run` and 1 `gfx_scroll`**, **5 frames = 83 ms**. Framebuffer **0 differing pixels** against the band repaint on CGA (15 rows) and Hercules (27), 55 scroll steps each | §71.10 |
| Scroll a Disk window that is already at an end stop | a full repaint to show the same pixels — **266 ms** | **nothing at all**, 0 frames | §22.11 |
| Type into the file dialog's name box | ~120 glyphs + a 298×151 fill | `font_char` **972 → 36**, scanlines **7,600 → 184** (8 chars) | §38.8 |
| Word: a Left or Right arrow | `wd_fastcm` parked `[wd_mvbot]` at the 0x7FFF sentinel - they do not go through `wd_move`, which is what sets a real bound - so pass 1 laid out the whole view. Right **186.3 ms** (walk 142.8), Left **216.6** (walk 164.8), against Down's 116.5 (walk 4.3) | §27.4.1's two-row rule applied to them as well, `ckpr + 1`: Right **67.3 ms** (walk 23.8), Left **96.2** (walk 42.2) | §27.4.4 |
| Word: typing a character mid-line | pass 1 laid out every row from the caret to the bottom of the view, every keystroke, to be told nothing below had changed. On `WELCOME.DOC` in the shipped window (`vrows` = 6): **205.6 ms** at caret row 1, of which `wd_walk` **149.2 ms** | `wd_eoutck` stops the walk where the row indices reconverge - one compare a row, exact, height-agnostic: **80.4 ms**, of which `wd_walk` **29.6 ms** (2.6x and 5.0x). At caret row 3, 224.9 -> **142.8 ms** | §27.4.3 |
| Word: moving the caret at all | `wd_redraw` is two walks - pass 1 finds the rows whose signatures moved and pass 2 draws them - and the split is there for a REFLOW, which can change a row's height and so needs a band erased before it is lettered. A caret move reflows nothing and pays for it anyway: a Right arrow was **67.6 ms of which pass 1 is 23.5**, drawing not one pixel | `wd_rflush` runs at the row's END, one call before `wd_nextrow` folds the signature, so it asks the question itself: **47.0 ms**, ONE `wd_walk` instead of two (1.44x) | §27.4.6 |
| Word: a scroll-bar click ABOVE the thumb | A formatted note gave up the upward blit-scroll - the entering rows are above the view and in no bank - so every click above the thumb repainted the whole window, menu bar and ruler included: **622 ms** against the down click's 251 | `wd_upheight` prices those rows with a bounded measure walk instead: **307 ms**, 2.03x, and the chrome is not touched | §27.7.2.2 |
| Word: pressing Enter | `[wd_fast]` stayed 0, so the keystroke got no seed, no bound and no early-out, and every row below the split changed its y - `[wd_ymoved]` erased to the content bottom and pass 2 lettered the lot. Caret on row 1 of `WELCOME.DOC`: **448.2 ms**, of which **165 ms is a pass that draws nothing** | kind 5: §27.4.3's reconvergence one row down, then the note below it is a `gfx_scroll` rather than a repaint. **116.9 ms**; pass 1 7 rows -> 2, pass 2 6 -> 2 | §27.4.5 |
| Word: a track click on the scroll bar | the blit refused (a page is `[wd_vfit]` = 2 of 6 rows, but `[wd_rowsn]` had been left at `[wd_bd0]` = 2 by the previous scroll, so `d` = 4 > 2), and the full repaint that followed white-filled the whole content — bar and grow box with it — then drew the bar whole. **512.9 ms** | the blit is taken, and when it genuinely cannot be the fill stops at `[wd_rgt]` and only the THUMB moves: **155.0 ms**, 3.3x | §68.2.2 |
| Word: an arrow click on the scroll bar | the band rounded x2+1 up from `[wd_rgt]` and carried six of the bar's fourteen columns; the strip was blanked white and `wd_sbar` redrew all sixteen calls. 230.4 ms, and the bar's arrow cell altered in **44 of 48** samples through the click | the band is cut from the CELLS and cannot reach the bar; `wd_sbcheck` moves the thumb in three calls. **197.8 ms**, and **0 of 48** samples | §68.2.2 |
| Dismiss one of Word's own dropdowns | `wd_mrepair`, a piecewise repaint of everything the panel covered - the covered text rows erased FULL COLUMN WIDTH and re-lettered. Measured on a cycle-accurate 5150, Utilities (168x109) over `WELCOME.DOC` in a 600x136 content area: **2,488,591 cy = 521.4 ms**. `wd_mtrack` closes and reopens per title crossed, so dragging File -> Help was eight of them, ~4.97 s | the banked pixels written back: **93,940 cy = 19.7 ms**, plus **96,863 cy = 20.3 ms** to bank them on the way down. Round trip **621 -> 139.6 ms**; File -> Help ~1.12 s. `wd_mrepair` is now the refusal path only | §68.2.1, §5.3 |
| Note Pad keystroke | full content fill + a glyph per character | **2 cells**; `font_char` **8,410 → 350**, scanlines **5,020 → 1,960** (20 keystrokes, 410-char note) | §27.2 |
| Note Pad layout per keystroke | 404 walk iterations at 200 chars, growing | 35, and flat | §27.4 |
| Note Pad caret keys | Up 1,608 iterations / Home 1,608 / Left 804 | 184 / 90 / 60 | §27.5 |
| Note Pad walk below the view | 6 walks, 10,079 iterations (72% off-screen) | 2 walks, 1,015 | §27.7.1 |
| Note Pad scroll | letter 19 rows | one blit + 4 rows | §27.7.2 |
| Note Pad insert at the front | 1,600 cells ≈ most of a second | a scroll, settled later | §27.3 |
| An opaque text run | 228–336 framebuffer accesses, alignment-dependent | flat **80**; 1.30× on hardware (`fontbench`), 1.24× on a second harness and a second adapter (Part 9), and no flash | §6.1, §6.1.1 |
| Task Manager row update | 20 glyphs to change 3, twice a second | the changed chunks only | §28.2 |
| The Task Manager's QUIET pages | the memory view and the heap page repainted at `TM_INT` like the live one — and measured on a 5150/CGA with `tools/os88lockw.py`, one refresh held the gfx lock **45.1 ms** and **51.2 ms** and made **no drawing call of any kind**: the chunk cache was working and the walk to find that out was not free. Twice a second that is **102 ms of every second with the pointer hidden** (§7.1.4) buying nothing | `tm_paintdue` — every fourth interval on those two pages, tested BEFORE the lock is taken. Heap page **10.3% → 2.0%** of wall-clock holding the lock, memory view 1.9%, performance view untouched at 4.4%. The SAMPLE still runs at `TM_INT`, so the CPU gauge and its epoch are unchanged | §28.6 |
| ...and the walk that was left | §28.6 quartered the paint and the remaining refresh still held the lock **51.2 ms** to conclude nothing had changed | `tm_quiet` — the same question as three hashes over 334 bytes, **4.89 ms**, and asked BEFORE the lock is taken. The heap page sitting quiet now takes the lock **0 times in 9 seconds**; a change still reaches it on the first refresh | §28.6.1 |
| The Task Manager's GRAPH | 216 columns walked on EVERY paint whatever the damage said, at up to two `gfx_vline` each — **432 primitive calls for a 216x40 box**, which is 333.9 ms of a Hercules and 126.6 ms of a VGA. It has no key and had no band, so uncovering the ~16 ms RAM bar *underneath* it redrew the lot. 333.9/432 is **773 µs**, this file's own fixed part for a `gfx_*` call, and the 1bpp arm's floor is **2.6x** the VGA one — so the cost was the CALL and the target machine was the one it fell on | `tm_graph` — the band test the rows have had since §28.2, then the damaged COLUMNS, then neighbouring equal heights coalesced into one `gfx_fill`. The same drop is **333.9 → 30.5 ms** (Hercules) and **126.6 → 27.8 ms** (VGA), and the reported gesture — damage entirely below the graph — is 216 columns against **none**. A run of one is the same primitive on the same pixels, `gfx_vline` being a one-column `gfx_fill`, so the worst case did not move | §28.10.3 |
| Scroll the Task Manager's heap page | there was no scrolling: `TMH_ROWS` is 47, no screen shows more than 22, and `tm_row_place` refused the rest without saying so | a list repaint a click — ~20 rows × 5 chunks of changed text, **~450 ms on the target**, which is about what a page switch already costs and is why the thumb does not DRAG. §28.2's per-chunk cache is REUSED rather than cleared: the offset is spent at the source (`tm_mrow_close`), so `tm_rowck` stays indexed by the row's place on the SCREEN and a row whose text matches the one that was in that slot is not redrawn. An end stop is **nothing at all** — `tm_hscroll` compares the clamped position against the one the bar was drawn from and returns | §28.4.4 |
| Press an arrow on the Drivers page | §13.8.3's pressed look reached this page as `cp_drv_boxes` — **every** row's checkbox, on both edges of every press, and `os88ui_glyph` white-fills its box before it draws a pixel. Measured on a cycle-accurate 5150/CGA with `tests/drvscroll.py`: the press is **9 frames = 133.3 ms** of visible redraw with the flashing rect spanning the whole list, the release carries another **100 ms** in front of the scroll's own repaint, and a press on a **greyed** arrow spends **116.7 ms** twice to draw nothing at all | the one control the down state moved to or from: the press is **2 frames = 16.7 ms**, the flash is the mouse pointer's own cell and the rows are 0 differing pixels; a greyed arrow is **0 frames**; the release is the scroll's pane repaint alone, **367.1 → 267.1 ms**. A driver row's own press 133.3 → **33.6 ms**, one glyph instead of four | §31.1.2 |
| Timer digits | eight erase-and-letter pairs — 8 `gfx_fill` + 8 `font_char`, each cell blank between its two calls, **twice a second for as long as the window is open**: 320 + 320 calls in 20 s, ~24.7 ms a redraw | one `font_run` over the cells that CHANGED, byte-aligned by `WF_SNAP`: **0 fills, 0 `font_char`**, 20 runs of 22 cells in the same 20 s, and no blank interval | §14.1, §6.1 |
| Menu bar redraw | every window operation | gated on `[menu_bdirty]` | §12.05 |
| Menu bar when it IS owed | one white fill across the whole bar, then the logo's 121 `gfx_pixel` calls, the app name and every cell title put back — measured on CGA with `os88marty.py flicker`: switching application is **9 frames flashing = 149 ms, worst 534 transient pixels**, bounding box the full width of the bar | three segments, each on its own trigger. The menus are composed into `menu_bcell` and emitted as the one `font_run` span that DIFFERS: **1 frame = 17 ms, worst 37 px — and those 37 are the mouse arrow**. The logo and the rule are drawn only when something painted over the bar | §12.9 |
| The menu-bar clock | a 206px erase and ~20 glyph cells re-lettered on **every window operation**, for a string that changes once a minute | a check word: nothing at all. When it does change, one opaque `font_run` right-aligned in its field by leading spaces — no fill, no blank interval | §12.1, §6.1 |
| The file-activity widget finishing | `menu_force` + `menu_draw_bar`: the whole bar white-filled and the logo, the name, every title **and the clock** put back, to give an 88px strip back | two thin fills of the rows that carry no text, and the text band rewritten by the run that was already going to be emitted | §12.8, §12.9 |
| Dock redraw | every window operation | per-tile keys: a focus change is 2 tiles, a quiet desktop is 0 | §30.1 |
| A dock tile whose MARK moved (every focus change) | erased to white and rebuilt — fill, frame, two-pass masked icon blit, marks — twice, to move one 1px rectangle. On CGA: **9 frames flashing = 149 ms, worst 534 px** | one `gfx_xor_rect` or one `gfx_xor_fill`; **the icon is not touched**. Both marks are their own inverse, so old XOR new names the difference | §30.3 |
| Damage that reaches the dock strip | `dock_force`: all 640px of rule and field restored and **every** tile rebuilt, for a window that closed in one corner | the damaged span only, and the keys of just the tiles it overlaps | §30.3.1 |
| Arkanoid pause / resume | the whole content — background, both rails, every brick, paddle, ball, capsules, shots, status strip | the banner's 9-row band: `gfx_fill` **89 → 2**, `font_char` **10 → 6** | §44.1 |
| PIXELSTEIN 3D: a textured wall (SPEC.md 97.3, 97.5) | the 1992 engine's shape, mechanically: every column's wall redrawn every frame, a `spotvis` clear and a whole-view clear a frame, a far call per scaler from C — WolfensteinCGA's field figure is ~2.5–2.9 fps at 90% of this cell count on a 4.77 MHz 8088 | a compiled scaler per height (2..80 by 2, 86..116 by 6, 120) that stores every covered view row ONCE and loads a texel once per run, entered by a NEAR call from a driver the frame far-calls ONCE; a column whose six bytes (top, bot, the quantised height, mat, side, u>>3) stood is skipped whole, the ceiling and floor put back only over what the wall gave up. Measured on the cycle-exact 5150 CGA at the default (Size 64 × Rows 80 × Low res), wave 2: **98.7 ms = 10.13 fps full repaint, 88.0 ms = 11.36 turning** on scene A; the compose 41.6 ms full / 32.5 turning against Flat's 32.3 / 16.8 (a one-row ceiling or floor end — the modal end of a turn, since the generated heights step by 2 — takes `px_pix` rather than a ladder entry, −3,270 clk on the turn frame's compose); Hercules within 1.5 ms of it. **Wave 3, the same frame with the sprite pass, the weapon and the sim in the loop: 110.1 ms = 9.09 full repaint, 99.5 = 10.05 turning; the FINISHED frame (the world's simulation running) 113.7 = 8.79** — the gather 4.7 ms of it (§97.6: 9.2 before review r1 inlined its probes), the compose 47.7 / 39.9 against Flat's 38.0 / 22.6 (§97.6's `px_cwrote` stores and the weapon's sixteen posts) | §97.3, §97.6, `tests/pixelstein.py`, `docs/reports/PXS-FRAME-2026-09-21.md`, `-22.md` |
| PIXELSTEIN 3D: a Mode change or the F toggle | regenerate both scaler sets and re-transpose the byte-texture set on every entry and exit (~0.9 s of black on the 5150), and at launch before the menus for a rung the window does not start at | `px_tex_setup` rebuilds by CLASS — the phase class (CGA4 / Hercules-and-WIN1 / none) and the ink class — so Hercules ↔ its own window costs **nothing** and CGA ↔ window pays it once each way; a Size change regenerates nothing (the set does not depend on Size); and it is called by `px_apply` only when the rung in force is Textured, so the 8086's window (Flat Low res since wave 6's close; Flat Full before it) launches without it and leaves a bracket without it | §97.3 |
| PIXELSTEIN 3D: the bracket's present at any Size (SPEC.md 97.3, 97.5) | the row loop re-reading the band's first byte, its width and the row advance from memory on every one of 80 rows — five `cs:`-prefixed loads, +5,800 clk = +1.2 ms a frame on every rung and backend over wave 1's loop (107,026 clk against 101,200 on the same 64-byte band) | the band's first byte folded into the device-row table once a Size change (`px_devrows`), the width and the advance loaded into registers once a present: the loop is `mov di, [cs:bx]` / `mov cx, ax` / `rep movsw` / `add si, dx` and the counters | §97.3 |
| PIXELSTEIN 3D: the Tab map (SPEC.md 97.6, wave 6) | every cell asking its three SEEN sources (the plain mark, the transposed mark, the fold's bit) and a wall asking them again for each of four neighbours: **4,276,980 clk = 896 ms** on the 5150 for one map | three rows of SEEN FLAGS, each map row's worked out once (`px_map_row`, ~120 clk a cell at the fetch floor), and a cell one flag read — five for a wall or a door — with the cell index, the flag pointer and the player's column in registers: **1,175,579 clk = 246.3 ms** for the draw on the last build (1,171,971 before review r2 sent a door down the wall's path), **1,291,608 = 270.6 ms** for the whole Tab frame with the bar and the present, drawn once when Tab is pressed and nothing after it (the world stops under it) | §97.6, §97.15, `docs/reports/PXS-FRAME-2026-09-23.md` §9 |
| PIXELSTEIN 3D: the seen fold at the spotvis wrap (SPEC.md 97.6, wave 6) | both marks folded a byte at a time: **449,843 clk = 94.3 ms** on the frame the generation wraps, every 255 frames | eight plain cells and two transposed ones at a look (the usual cell was never crossed): **186,969 clk = 39.2 ms** once every 255 frames, ~0.15 ms a frame amortised — but paid INSIDE one live frame: with the two clears that frame reads **167.0 ms against 113.9** (+53.1), kept (§97.6 says why) | §97.6 |
| PIXELSTEIN 3D: Auto after a fight on an 8086 (SPEC.md 97.8, wave 6's close) | a step-up line of half the budget, 62.5 ms, under every frame an 8086 draws at any position: a fight's sprites stepped a 5150 down and it never climbed back, the plainer picture for the rest of the session; and a ladder through Flat Full, which is DEARER than the Textured Low res above it (164.4 ms against 113.9) | a line per position, the budget over the largest measured cost ratio between the landing rung and the one under it (111.1 ms onto Textured Low res), and an 8086 ladder that skips Flat Full both ways: two guards at the elbow step a 5150 from Textured Low res (145.2–147.6 ms, forced repaints) straight to Flat Low res, and the empty hall (98.2–152.1, median 99.4; the top is the one seen-fold frame) steps it back after 228 ticks — the 10 s hold-down and 64 frames under the line (`tests/pxsauto.py` leg f); +65 bytes of part 0 | §97.8 |
| PIXELSTEIN 3D: the finished frame, the last build (SPEC.md 97.15) | — (the standing number) | the default (Textured Low res 64 × 80) on the CGA 5150: **113.9 ms = 8.78 fps full repaint, 117.5 = 8.51 finished** on scene A (8.67 / 8.40 on B); Hercules 8.67 / 8.41; wave 6 moved no CGA row of the pinned scenes by more than 0.1 ms (Mode X's whole-retrace cells move by a field; the finished frames with sprites by ~1% between runs) | §97.15 |
| isoTron step: one column, <=22 probes, 0 redraws (SPEC.md 108.10, 108.15) | ISOTRON-PLAN 2.2's scouts: a constant table of 9 to 36 OCCLUDING CELLS redrawn a step in front of the new wall, on blocks several pixels wide - and wave 2's first build of the one-pixel grid, a packed nibble canvas with the grid probed in pairs, at **3,735 cycles** a Lunatic head-step | one cell owns one screen column, so the cells in front of a new wall are its own sight diagonal, and §108.10.1's proof makes the step ONE column written: at most **22 grid probes** (k* off the canvas by `repne scasb`), at most **23 rows** (`rep stosb` down a column-major byte canvas), **no previously drawn cell redrawn** - counted (`it_maxprobe`, `it_maxspan`; a span cannot leave its column, an `%error` in `itcanvas.inc`, SPEC.md 108.10.2) and held to the model's full repaint after every step. A computer head-step whole: **2,417 / 2,612 cycles** median Rookie / Lunatic, all three adapters; with the full-screen span written straight into video memory **3,983 / 4,534 / 3,280** (CGA / Hercules / VGA 0Dh, Rookie). `isotronperf` fails a line 1.25 x over its pin | §108.10, §108.15.1, `tests/isotron.py --bound/--perf` |
| Missile Command explosion (1bpp / 8088) | a full disc **every** frame for 27 frames plus 12 ring erases — ~750 fills a burst, 124 ms a frame in a busy wave | three drawn states, five-rect discs — 22 fills a burst, 7.9 ms | §48.8 |
| Missile Command terrain repair | `[mc_gdirty]`, one byte: the whole ground band, six cities and three bases — **143 ms**, five times in 86 frames | a damage **span**: 16.5 ms, byte-identical to a full repaint | §48.9 |
| Missile Command score strip | the whole strip blanked and re-lettered on every kill | three `font_run` fields, space-padded — no blank interval | §48.9, §6.1 |
| Missile Command missile trails | an app-side Bresenham emitting one `gfx_hline` per **row** — a whole-trail erase was 267 fills, ~310 ms, a five-tick stall | one `gfx_line`: 59 ms worst frame, and the busy frame whole went 190 ms → **43.5 ms**. **Since §48.16.1 it is an app-side walk committed through `OSAPI_GFX_POINTS`** — `gfx_line` is retired (§5.12.7) — which is 165.96 µs a point against a flat ~986 a call, so a per-frame segment of one to three pixels is ~1.6× cheaper still and the ERASE is an exact replay rather than §5.6.5's dilation. The 43.5 ms figure has not been re-taken | §5.6, §48.8.3, §48.16.1 |
| Missile Command fullscreen | the §11.2 fullscreen WINDOW — still in the z-order, still pre-empted, so **6.2 ms of `gfx_lock`+`wm_clip_set` and 5.7 ms of `gfx_unlock` on every frame**, 21.8% of a session | §53.7's same-mode bracket: `lok` and `unl` measured at **0**, and the double cursor goes with them | §48.13 |
| ~~A dilated STEEP line~~ | three Bresenham walks over the same pixels — 37.8 ms of a 73.5 ms Missile Command frame | one walk writing a three-bit mask: **1.91×**, measured in guest instructions by `gfxbench`'s transposed pair after `linetest`'s host-time 1.3–1.9× settled nothing. **RETIRED with the primitive** (§5.12.7): dilation existed because a draw and an erase were two different Bresenhams that disagree by a pixel, and an app-side walk erases by REPLAYING the draw, which is exact. The row is kept because 1.91× is what the workaround was worth, and a reader meeting `[mc_lfat]` in an old set needs it | §5.6.6, §5.12.7 |
| Missile Command crosshair | 8 `gfx_xor_fill` **every frame** whether the mouse moved or not — **8.6 ms of a 55 ms tick**, idle frames included | 0 unless it moved or something drew through it; 4 signed compares per primitive otherwise, and the screen is byte-identical | §48.11 |
| Missile Command burst life | grow, peak, **collapse**, gone — 39 fills a burst, and the collapse alone is 42% of it for one visible state | grow and hold, with the life cut 27→21 frames so Σr (all a burst's lethality) is preserved to 3.3%: 25 fills, **18.3 → 12.4 ms a frame** | §48.12 |
| FTPD's Setup page, a click that moves the CARET | `FDD_PAGE`, so `fd_spend` answered a 1px bar with `fd_draw_setup`: `fd_clear_content` and every field, label, tick and help line. Measured on a cycle-accurate 5150/CGA by `tests/ftpdflick.py`, the same scripted session through both builds - within the same field **9 frames = 133.5 ms**, into another field **9 = 133.6 ms**, back onto a character **10 = 150.3 ms**, onto the page background **9 = 133.5 ms**, a tick's release with a field focused **10 = 150.3 ms** - each flashing **~4,300 transient pixels** over a rect that is the whole content box | the two cells the bar leaves and arrives at: one opaque `font_run` of the character it covered (or an 8x8 white fill past the end of the text) and one 1px `gfx_fill`. **1 frame = 0 ms, 15 px changed, 0 transient** for a caret move, and the tick's release is §77.44's box alone at **16.7 ms**. Every transient pixel left is the mouse pointer's own cell (§7.1). The window's rendered pixels after each of six gestures: **0 differing** against the old build | §77.45 |
| Solitaire stock click | 635 wasted fill runs **every click** | 0 unless the picture changed | §43.7 |
| Solitaire column redraw | every card, backs included (634 runs each) | buried backs kept; a measured move skips 246 runs | §43.7 |
| Gorillas skyline repaint | Full-width top-down bands: VGA **3.30/5.92 s**, CGA **2.90/2.34 s**, Hercules **3.00/3.00 s** (window/fullscreen) | Complete buildings left to right, native ink-pair tables, repeated rows and empty-sky fills: VGA **1.39/1.63 s**, CGA **0.36/0.32 s**, Hercules **0.46/0.51 s**. City generation separately **1.54–1.56 → 0.30–0.31 s**. MartyPC cycles at 4.77 MHz; independent pixel and clipping checks, same seeded scene. Budgets: city 400 ms, VGA paint 1800 ms, CGA/Hercules paint 600 ms | §99.4, `tests/gorillascity.py` |
| Fractal repaint | re-render from row 0 (~115 s) | replay the pass-0 cache, resume refining | §40.1 |
| Fractal's INTERIOR | escape-time gives a point that never escapes the full `FR_CAP`, so at the default Mandelbrot view **76.9% of the frame's 867,555 iterations** are spent on the 13,894 black pixels — and at zoom 3 it is **100% of 2,611,200**, six minutes to arrive at a uniformly black canvas | `fr_inset`: the main cardioid and the period-2 bulb answered in at most four multiplies instead of 144, gated by their bounding boxes so a view holding neither pays **+1.1%**. Default view **120 → 49.4 s**, zoom 3 **361 → 8.2 s**. Modelled on `tools/frref.py` at 660 execution clocks an iteration — the calibration that reproduces the ~115 s above — and the picture checked on the machine: **0 differing pixels** of 65,448 at zoom 0 and again at zoom 1, against the build before it | §40.5 |
| Fractal's MIRROR | four of the five types are symmetric and `FT_SYM` said so from the first version, unexploited: every row of the frame computed, including the 84 of 170 that are another row negated | `fr_stepv`'s passes counted from the AXIS ROW rather than row 0, so a row's twin is the row IMMEDIATELY after it and `fr_line` still holds it — no cache read, and `rc = 0` is the pre-phase order exactly. Default view **55.0 → 30.4 s**, zoom 3 **6.5 → 3.3 s**; 1.81x and not 2x because a mirrored row is still emitted and 5.2 s of that frame is drawing calls. Available only where `cy = 0` lands on a canvas row — the default, Reset and both menu zooms. On the machine: **0 differing pixels** at zoom 0 and zoom 1, and Burning Ship (which declares no symmetry) byte-identical | §40.6 |
| Fractal's CYCLE CHECK | the three types §40.5 cannot describe, and every view reached by clicking, still iterate an interior point to the full cap | a repeated state can never escape, so the orbit is compared against a reference refreshed every 8 iterations — exact by determinism rather than by sweep. Elephant valley z=3 **181.6 → 127.5 s**, Julia Rabbit **90.0 → 56.6**, Tricorn **60.7 → 49.8**, Burning Ship z=1 **290.6 → 250.4**. It costs **~5% of every iteration** and two views pay it for nothing: north tip **+4.4%**, seahorse **+3.4%** | §40.7 |
| Tracker row scroll | 30+ strips erase-then-text | 2 `gfx_scroll` + 3 strips | §45.12 |
| Tracker row scroll, LATE frame | the 1-row reach missed it, so 35 strips — and the repaint outlasted its own frame, so the next one was later still: **0.72 full repaints/s** against a module changing pattern **0.13** times a second | scroll 8n pixels and relight **2n+1** strips, n up to `TUI_SCRL_MAX` = 4. 0.13/s, and 13.1 → 15.2 frames/s | §45.12.2 |
| Tracker on a tier-0 machine | a per-position repaint it does not have | one banded line | §45.9.1 |
| Tracker's XT fullscreen | the scrolling grid in pixels: **2,567 glyph cells/s**, ~2.6 s of drawing per second of music | an 80x25 text mode: **0** glyph cells, **0** `gfx_fill` — 1,121 `rep movsw` words a row change, ~4% of the machine, and the grid scrolls again | §45.13 |
| Tracker mixing at 11 kHz | ~7.9M cycles/s against a 4.77M budget | ~2.1M at 5,500 Hz, bounds check out of the inner loop | §45.9 |
| Tracker's readouts and grid | quoted the MIXER, which `trk_feed` keeps a ring ahead of the card — **2.2–3.0 s of music** at XT mode's 5,500 Hz. Measured: press Enter, screendump 0.15 s later, the grid is on **row 21** | position stamps — the row the card is *inside*. Same screendump reads **row 00**, and the cost is one word the worker's existing status poll already had | §45.15 |
| Tracker's text frame clock | one frame per tick: a 120 ms row drawn 110, 110, 110, **165** ms after the last, and on a module past 18.2 rows/s the display never shows some rows at all | `FSXW_FRAME` — the fsx sub-tick, 54.6 Hz, and it **yields** rather than polls, so the mixer keeps the machine (the retrace clock that came between cost 28.8% of the CPU and 13% of the audio) | §45.16, §53.5.1 |
| Tracker's text shadow rebuild | all 64 rows in one frame — 256 `mp_cell2txt` + 3,776 `lodsb`/`stosw` + a 9,676-byte blank ≈ **140–330 ms, once every ~9 s**, reported from the field as the screen stopping and then jumping | `TTX_SHCHUNK` = 4 rows a frame, cursor starting at the visible window and wrapping. **Confirmed on the 5150**: 51 s of bracket, frame spacings 432 × 1 tick / 247 × 2 / 2 × 3 and nothing else, with all five pattern boundaries indistinguishable from the baseline. (§45.13.4 took the shadow to 82 rows — 328 calls, 21 chunk frames instead of 16 — which lengthens the *rebuild*, not the frame the field run measured) | §45.13.2 |
| Screen saver, sea life | a swimmer was a 4bpp block through `gfx_blit4`, which on a 1bpp adapter costs **2,863 cycles a ROW** near enough whatever the row's width - 540 µs a row at 20 px and 611 at 36 - so four large swimmers were **73.4 ms of work in a 54.9 ms tick**, and the pass was **76.2 ms, 13.1 fps** | the swimmers were 1bpp art all along: the union is composed as a BAND and put down with `OSAPI_GFX_BLIT1`, a `rep movsw` a row over five or six bytes instead of eighteen. The arrival is **10.20 → 1.26 ms** and the frame **73.4 → 32.8**, so the pass is **54.93 ms on all three adapters - one tick, flat to 54.90-54.95 over 199 frames**. Same generator, same sizes, **0 differing pixels** on CGA, Hercules and VGA | §79.5.8 |
| Paint brush stroke | width² per pixel of travel | the dab's leading edge, one `gfx_fill` per step | docs/plans/completed/PAINT-NOTES.md |
| Paint: a one-bit picture's full repaint on a 1bpp adapter, `kern_big` | `pt_ex1` expands each row to 4bpp and `gfx_blit4` decodes it back, one call a row, for any picture whose width is off the byte grid: OS8088.GIF's 110 rows **809 ms** | one `gfx_blit1` a band, `rep movsw` a row with the tail byte merged under a mask: **36.6 ms**. (`kern_small` keeps the row loop by decision — a 192-row undo there is **1,309 ms**, and a body for it measured 55 and was refused, SPEC.md §5.4.2.5) | SPEC.md §5.4.2.5, §42.23.4 |
| Paint: the tool palette, every full repaint | eight glyphs at one `gfx_hline` per run, ~30 calls each: **201 ms**, half the paint | one `OSAPI_ICON_DRAW` a glyph: **111 ms** (§42.26); then, on a 1bpp screen, a whole ROW of two buttons composed and blitted once — 24 drawing calls to 4: **33 ms** (§42.26.1). The strip beside it is the next item, 106 ms of ~35 small calls | SPEC.md §42.26, §42.26.1 |
| Paint: undo / redo | `pt_uswap_row` at 3,878 cycles a row — eight block setups for seven bytes each, and `pt_imark` once a ROW: **156 ms** of a 211 ms undo | runs of saved blocks exchanged as one loop, two words a turn, one mark a swap: **95 ms**, 2,360 a row | SPEC.md §42.8.6.2 |
| Paint undo | whole canvas | row-granular and lazy | ibid |
| Paint's canvas, redrawn | a BMP in memory, transposed into the card's four planes on every repaint - 106.9 cycles a pixel of which nearly all is the transpose, **1,148 ms** for 466x110 | the canvas IS four planes, so a repaint is a COPY: **162 ms**, 7.1x again and **44x** on the run writer this line started from. No heap: the two formats want the identical stride | §42.13, §5.4.3 |
| Paint's canvas on an UNCOVER, 1bpp | the raise cache banked the tool column and the bottom strip - 3 KB - and left the canvas to be redrawn: an uncover issues a **376x110** `gfx_blit4`, and the whole 466x110 canvas is **399 ms** on a cycle-accurate 5150/CGA (31.2 cycles a pixel in `sw_blit_row`, 1.4 in `gfx_blit4`, and §5.4.1.2 had already taken the 2x in the loop) | on a 1bpp adapter the WHOLE content is banked instead - measured **9 KB** against the band's 3, and granted - so an uncover issues **no canvas blit at all**. The reduction cannot be made cheaper (the canvas is 4bpp because it is the FILE, and §39.4 maps sixteen colours onto three classes), so it is not made at all | §11.96.11.3 |
| Paint's Copy and Paste | the clipboard was packed 4bpp whatever the canvas was, so a Copy off a four-plane canvas transposed the selection out a pixel at a time and a Paste transposed it back - a row-table lookup and a four-bit gather, or four read-modify-writes, PER PIXEL. Bracketed entry-to-return: **1,044 cycles a pixel to copy and 1,619 to paste**, which is **4.38 s and 6.79 s** for a 200x100 block at 4.77MHz - beside an Undo of the same rows that is a `rep movsw` and instant | the clipboard holds what the CANVAS holds, so a row is four byte runs and a row is four byte moves - and neither inner loop tests per byte what it can decide per operation, so a middle byte is a shift and a STORE: **96 and 145** cycles a pixel, **0.40 s and 0.61 s**, which is **10.9x and 11.2x**. Measured with the block off the byte grid at BOTH ends; on it, 56 and 102. What is left is the variable shift an unaligned phase needs, 8+4n on an 8088 | §42.13.3 |
| Paint's Copy and Paste on a 1bpp ADAPTER | the planar row above was the only byte path: a one-bit canvas (every Hercules and CGA since §42.23) and a packed one went through `pt_getpx`/`pt_setpx` a pixel at a time, and `pt_setpx` folds every pixel into the band table. Bracketed on a 5150 with Hercules, 200x100 off the grid: one bit **714 and 2,005 cycles a pixel, 2.99 s and 8.41 s**; packed 694 and 1,808, 2.91 s and 7.58 s | the three formats are ONE bitstream - packed is a plane of four bits a pixel, one bit a plane of one - so the planar grab and merge serve all three with the column counted in bits: one bit **28 and 67, 0.12 s and 0.28 s** (25x and 30x), packed **91 and 175, 0.38 s and 0.73 s**; and 10 bytes smaller | §42.13.3.1 |
| Paint's canvas going back to nibbles | `pt_topacked` was `pt_line_get` then `pt_line_put` - a planar row unpacked into one colour index a BYTE and packed again, two passes and a 736-byte buffer between them to move eight bits: **377.7 cycles a pixel**, **4,056 ms** for 466x110. On a two-card machine that is what a window dragged onto the mono monitor costs before it draws | one loop: four plane bytes of a byte column in, four packed bytes out, eight `shl`/`rcl` pairs a pixel and no buffer between. **108.4 cycles a pixel**, **1,165 ms**, 3.48x. The break-even against KEEPING the planes - 164 ms a repaint through `gfx_blitp` against 1,161 through `gfx_blit4` - goes from 4.1 repaints to 1.2. Two table designs were costed against the shift loop and both lose | §42.13.1.2 |
| Paint's GIF save, per row | `pt_line_get`'s planar loop is the writer's row reader, one call a row, and a pixel in it is eight shifts wrapped in a `cmp`/`jae`/`dec`/`jnz`: **190.3 cycles a pixel**, 18.58 ms a row, **2,044 ms** of a 466x110 save | the whole byte column unrolled, the rolled loop kept for the partial one at the end of a row: **141.1 cycles a pixel**, 13.78 ms a row, **1,516 ms**, 26% off every save. `tests/paintrow.py` calls the routine directly - nothing that draws goes near it | §42.13.1.2 |
| Paint's GIF **open**, the LZW loop | LZW hands a string back last character first, so the reader unwound it onto a character stack and emitted it in reverse - a near call per pixel into `pt_gemit`, two more around it for `pt_gpush`/`pt_gpop`, and a `pt_pmap` lookup inside the innermost one: **999 cycles a pixel**, **10.6 s** of a 466x110 picture | the stack the walk fills IS the string, backwards - so it is filled DOWNWARDS from the top of the same 4,096 bytes and comes out forwards, and a run is one `rep movsb` at 17 cycles a pixel. Row end, crop and interlace are decided once per RUN (30 pixels here), the palette once per STRING: **205 cycles a pixel**, **4.87x**, for **27 bytes** and three routines deleted. With the row packing below it, `OS8088.GIF` opens in **3,494 ms on a VGA against 12,547, and 2,687 against 12,755 on a CGA** | §42.21, `tests/paintlzw.py` |
| Paint's GIF/BMP open, per row packed - FOUR PLANES | `pt_line_put`'s planar path is the decoders' inner loop, and a pixel in it is `mov bl, [pt_line+si]` / `inc si`, eight shifts and `dec cl`/`jnz` - **25 bytes against 32 clocks**, so it was paying the 8088's FETCH floor and not its clocks: **169 cycles a pixel**, 16.53 ms a row | `lodsb` off a walking `SI` (one byte, not five) and the whole byte column straight-line: **125 cycles a pixel**, 12.21 ms a row, 1.34x, for 125 bytes. §42.13.1.2 is the same finding on the way OUT, and this is the way in | §42.13.1.4 |
| ...and per row PACKED, which is what a 5150 runs | two pixels are one byte and the loop decided PER PIXEL which nibble it held (`test si, 1`), re-derived the destination byte from the column (`mov di, si` / `shr di, 1` / `add di, bx`), and asked on every even pixel whether it was the last in the row: **185 cycles a pixel**, 18.08 ms a row | the pair is the unit - `lodsw`, one `shl`, an `or`, `stosb`, and the count decided once: **48.8 cycles a pixel**, 4.77 ms a row, **3.79x**, and **12 bytes SMALLER** than the loop it replaced. It is why the 1bpp adapters end up 4.75x on the whole decode against the VGA's 3.59x | §42.13.1.4 |
| A 4bpp canvas blit on VGA | one write per coalesced RUN, at **1,797 cycles a run whatever it covers** — so os8088.gif's 50% dither is 18,978 runs and **7,146 ms** of one `gfx_blit4`, with the pixel count barely in it | the row is priced and a detailed one is transposed into the four planes at **106.9 cycles a pixel**: **1,148 ms**, 6.23x, and 4.88x on the odd destination phase. A FLAT row keeps the run writer and pays 4.2% for the pricing | §5.4.1.3 |
| PiXEL: a full repaint of the window, the yardstick its gestures are held against | wave 1's empty window: **297** primitive calls on VGA, 293 on Hercules, 191 on CGA (~225 ms of fixed parts) | with a picture and the colour face: **279 / 220** (Hercules / VGA, `pxdraw`, 2026-10-06) - **363 / 310** while the filmstrip's seven thumbnailed cards were under the canvas, until the owner had it withdrawn (§106.21). It is not a gesture and must not become one: every row below is a fraction of it, and `pxdraw`'s identity assertion holds each gesture's glass to it pixel for pixel | §106.4, §106.15, §106.21, `tests/pxdraw.py` |
| PiXEL: an open's drawing (Revert of CITY.PCX, decode included) | drawn by REGION: the toolbar, the panel column, the filmstrip and the status bar whole at the end of the decode - **597 / 660** calls, 216 of them the buttons ringing again over buttons that had not moved | each region RECORDS what it drew and `px_usync` draws what moved: **103 / 107** with no filmstrip (§106.21, 2026-10-06); 107 / 109 with it, 125 / 141 when §106.15 measured it | §106.15, §106.21 |
| PiXEL: a status field (the free-memory sample, every 91 ticks) | one run of **14 cells** (12.6 ms of glyphs at 0.9 ms a cell) | one run of the cells that changed: **1 cell**, one `font_run` | §106.15 |
| PiXEL: a pan step (an arrow) | wave 2: **0.29 s** on the 5150/CGA, **0.56 s** on the XT/VGA | **0.29 s / 0.49 s**. A pan DOWN is one `gfx_scroll` and the exposed strip's composer bands - **5 / 6** calls; ACROSS saves and restores the strip, **47 / 72** (38 / 60 before §106.21 gave the canvas the filmstrip's rows) | §106.17, §106.15, `tests/pxbench.py` |
| PiXEL: a zoom step, the canvas covered | wave 2: **0.87 s** / **4.31 s** | **0.87 s / 3.71 s** - the CGA's is its 1bpp DDA and stood; the VGA's took the butterfly (70 → 45 cycles a pixel into planes) and the composer (62 → 54). **17 / 26** calls (14 / 22 on the shorter canvas before §106.21) | §106.17, §106.15 |
| PiXEL: Fit | wave 2: **0.52 s** / **2.41 s** | **0.46 s / 1.95 s**, **15 / 21** calls. A colour pixel through the composer is still 116-137 cycles against the plan's 25 - nine bus bytes at 1.4x, the 8088's fetch floor | §106.17, §106.15 |
| PiXEL: hide / show the panels (a panel collapse) | wave 2 (`pxpaint`'s API hits): a collapse **98**; Show Panels **120 / 140** before §106.15's records | Hide Panels **14 / 20** (the canvas's bands, nothing of the chrome); Show Panels **107 / 140** - a repaint of the regions that moved, the dearest gesture and the rarest (98 / 136 before §106.21 gave the middle band the filmstrip's rows: Image Info runs to the status bar now) | §106.14, §106.15, §106.21 |
| PiXEL: Next / Prev | — | an open each, the decode included (G8.GIF / CITY.PCX): Next **63 / 52**, Prev **116 / 114** with no filmstrip (§106.21, 2026-10-06) - **83 / 138** and **129 / 196** while the strip's two cards whose highlight moved, and their thumbnails, were drawn with them | §106.21, §106.26 |
| PiXEL: open MOUNTAIN.BMP (256x192 24-bit, the cube) | wave 2: **34.55 s** / **37.68 s** - Floyd–Steinberg's three error passes at **1,361 cycles a pixel**, and 18 reads of 8 KB | **18.23 s / 19.96 s**, first rows 3.08 / 3.18 s - the blue-noise ordered dither, **139** cycles a pixel; 10 reads of 16 KB | §106.17, `tests/pxbench.py` |
| PiXEL: open CITY.PCX (320x240 8-bit RLE, its own palette) | wave 2: **15.61 s** / **21.64 s**, first rows 3.33 / 6.99 s - PCX runs 38.7 M cycles; the VGA's 256 mixing plans **3.96 s** before its first row | **12.78 s / 16.62 s**, first rows **2.69 / 4.60 s** - a literal byte four instructions (18.4 M); the plans **2.28 s**, exact to the bit (a coarse grid would be faster and approximately right, and is not shipped) | §106.17 |
| PiXEL: BIG.BMP's first rows (640x480 8-bit, 308 KB) | **3.64 s** on the 5150 (4.05 at wave 3's base): the wake's deferral counted a row painted that the canvas clipped, so both 16 KB slots (2.5 s) were read before the first row that reached the glass. The whole open is 35.23 / 41.00 s | **1.34 s / 2.95 s** (the VGA waits for its palette's plans) - `px_onglass` asks whether the painted rows REACH the canvas | §106.22, §106.18, §106.17 |
| PiXEL: open VACATION.JPG at 1/8 (640x480 4:2:0, 87 KB) | wave 4: **31.4 s** / **34.3 s** - the loop round the fast table, a clear and walk of 64 zigzag words a block, three `mul`s a block | **23.8 s / 27.3 s**, first rows 4.6 / 4.5 s - a bit POSITION and no window, a loop per scale (1/8 runs only the skip loop, ~160 cycles a symbol), the MCU as a program of blocks. The floor: 126,227 Huffman symbols, ~4 s at EVERY scale, and 6.1 s of disk | §106.22 |
| PiXEL: open VACATION.JPG at 1/2 | wave 4: **63.2 s** / **67.4 s** | **46.1 s / 50.0 s**, first rows 2.8 / 3.9 s - dequantised as read (`imul` into place), the IDCT's multiplies by table (`(x K) >> 8` as a byte and a word lookup and an add, where `imul` was ~140 cycles). Of the 1/2 decode: IDCT 10.0 s, colour 7.5, rows out 3.2, entropy + dequantise 19.6 with the UI's disk reads inside it | §106.22 |
| PiXEL: open VACATION.JPG at 1/1 | wave 4: **151.5 s** / **154.7 s** | **116.1 s / 119.9 s**, first rows 6.2 / 6.3 s | §106.22 |
| PiXEL: VACATION.JPG by fast open (an 8088, 1/2) | a strict cover (`2^-s >= Z_fit`) took **1/1** on a 640x480 picture in this canvas - **150 s** on the 5150 | the coarsest scale the canvas shows at Fit magnified by at most 4/3, so **1/2**: wave 4 65.2 / 67.4 s, now **47.4 s / 50.0 s**, first rows 3.7 / 2.8 s. Zooming past it re-decodes finer on the worker | §106.19, §106.22 |
| PiXEL: open ROOM.JPG, progressive at 1/4 | wave 4: **127.8 s** / **131.3 s**, first rows **115.1 / 115.2 s** | **62.4 s / 66.1 s**, first rows **55.7 / 55.9 s** - a refinement scan's correction bits COUNTED a history byte at a time (a 256-byte popcount) where only 1/4's three kept positions need their value. A progressive picture's first rows are its whole store's decode | §106.22 |
| PiXEL: open CAT.GIF (320x240, 256 colours, interlaced, 70 KB) | wave 3: **31.8 s** / **35.7 s** (35.5 / - before wave 3's own pass) | **25.2 s / 29.6 s**, first rows 3.1 / 4.8 s - `os88lzw.inc`'s code reader in registers, a root code (62% of them) handled first with its one character, a run's row and screen end one compare (79.6 → 53.3 M cycles by the model) | §106.18, §106.22 |
| PiXEL: open BALLOONS.PNG (320x240, a palette, 41 KB) | wave 3: **16.7 s** / **20.6 s**; **16.43 / 20.98 s** at wave 8's head | **15.24 s / 19.78 s**, first rows 4.53 / 7.02 s (the VGA's wait is its 256 plans) | §106.22, wave 9's PNG pass, `tests/pxbench.py` |
| PiXEL: open HOUSE.PNG (320x240 RGB, 165 KB) | wave 3: **49.5 s** / **52.6 s** (65.3 before wave 3's own pass); **45.98 / 48.35 s** at wave 8's head - inflate **344.7** cycles a byte written (396 at wave 3), a literal ~230 cycles, Paeth ~250 a byte | **39.80 s / 42.20 s**, first rows 2.65 / 2.06 s - inflate **240.3 / 239.1** cycles a byte: one budget counter in the literal loop, two literals a turn, the length/distance extra bits inline, Paeth branch-light two a turn (exact over all 16,777,216 triples), word moves for the long block copies. The disk is 11-12 s of it and stays: a cylinder an `int 13h` is near the drive's floor | §106.22, wave 9's PNG pass |
| PiXEL full screen: Mode X, 320x240 in 256 (the VGA's default) | — | its colours (the DAC) **0.37 s**, the picture whole **1.85 s**, 115 cycles a pixel: a sample and a copy. A pan MOVES what stays through the latches and renders only the strip it exposed | §106.23, `tests/pxfsx.py` |
| PiXEL full screen: 13h, 320x200 in 256 | — | **0.27 s + 1.55 s**, 116 cycles a pixel; a pan moves a byte at a time and renders the exposed strip | §106.23 |
| PiXEL full screen: 12h, 640x480 in an adaptive sixteen | — | the weighted median cut and its plans **2.81 s**, the picture **26.4 s** - the diffuser's ~250 cycles a pixel plus ~95 into planes, **410**: the 8088's fetch floor on ~45 bytes of loop, not a slow path left in. Every dithered mode renders whole on a pan or a zoom (the error runs from the top-left) | §106.23 |
| PiXEL full screen: the EGA's Desktop, 640x350 in os8088's sixteen (a same-mode bracket, `OSAPI_GFX_BLITP`) | — | **no EGA under MartyPC**, so it is measured on the VGA's own 12h, the same code path at 640x480: its colours (the 256 entries' plans against the fixed sixteen) **2.65 s**, the picture **26.8 s**, **416** cycles a pixel - 12h's adaptive mode to within 2%. An EGA's 640x350 is 73% of those pixels, so **~19.6 s** by arithmetic, not by a run | §106.23 |
| PiXEL full screen: C160, 160x100 in sixteen (the CGA's default) | the plan search **3.79 s** | expanded and pruned by its penalty: **2.74 s**; the picture **1.38 s**, 410 cycles a pixel | §106.23 |
| PiXEL full screen: CGA 320x200 in four | the set chooser **7.88 s** | targets heaviest first, a candidate abandoned once past the best: **3.44 s**; the picture **5.25 s**, 390 cycles a pixel | §106.23 |
| PiXEL full screen: CGA 640x200 in two | the picture **11.4 s** - the error row a pair swapped a row, written read-modify-write | the in-place row above **9.96 s**, the two-colour arm (an `xlat` and an immediate for a plan's two lookups) **8.83 s**; its colours 0.15 s, 330 cycles a pixel | §106.23 |
| PiXEL full screen: Hercules 720x348 in two | — | **0.19 s + 16.1 s**, 310 cycles a pixel (the luma diffuser) | §106.23 |
| PiXEL: an animated GIF's frame (BOUNCE.GIF, 96x72, ten frames) | — | **2.7 / 3.8** calls a frame (2.8 / 4.5 at §106.25): the dirty rect's composer bands (16 rows a band) and nothing of the chrome, under a ceiling of 12; the stopped frame held to a repaint from nothing | §106.25 |
| PiXEL: an animated GIF's frame with a 256-entry table of its own | **~5.8 s** of `pa_mkmap` (256 x 256 distances) EVERY frame, the cancel never polled - every key waited for it | the map KEPT with its table, the picture and the palette's size, so a frame whose table repeats pays **2 ms**; a new table **3.0 s** (an entry that repeats the one before takes its map, a candidate dropped once its partial sum passes the best), and the cancel answered within an entry | §106.26 |
| PiXEL: a palette operation (Invert, Brightness/Contrast, Gamma, ...) | the 256 plans' search on the UI task: the window took **no key for ~2.3 s** on a 4bpp display | the WORKER builds them (`JOB_TABLES`) and the old picture stays until they are drawn; Invert **23 / 30** calls, its Undo an EXCHANGE with the banked palette and plans, **22 / 28** and instant. A parameter CARD going up was a full repaint, **391 / 350**, and is the card alone, **28 / 40** - and since §106.26 after a SAVE too, which had given the plans' part back so the search fell to the UI task again (the wave-7 review's F14) | §106.24, §106.26 |
| PiXEL: Blur (a 3x3 pixel operation, CITY.PCX 320x240) | — | **49 s** on the XT/VGA, the menu included (rotate or flip 9-12 s, Crop 14, Pixelate and Resize 1/2 34, Sharpen 38, Emboss 42, Edge 48): on the worker a row at a time with progress and Esc, and REFUSED BEFORE IT STARTS with the arithmetic when there is no room (`Blur needs 302K; 120K free`) | §106.24 |
| PiXEL: Save BMP / Save PNG (CITY.PCX 320x240, Save As's card and dialog included) | — | **BMP 33 s, PNG 113 s** on the XT/VGA (PIX 29, PCX 37, GIF 56): the worker encodes into the ring's two slots and the UI task writes a temporary, renamed over the name only when the last slot is down. PNG is fixed-Huffman deflate with a 16 KB window and chains of 8 | §106.24 |
| PiXEL: the longest UI-task callback with PiXEL in front | wave 5: **10.63 s** (a cache write) and 0.75-2.75 s a decode's start and end; wave 8's first build **4.32 s** (a visit and a make in one call); **2.42 s** at wave 9, a thumbnail's hidden decode ending (`pxthumb`) | **no idle engine since §106.21** (2026-10-06): the thumbnails' steps went with the filmstrip, so a PiXEL that is still runs nothing in front but the five-second free-memory look, and what is long is what the user asked for - an open's start and end, one `int 13h` at least (~0.4 s). Behind another window: **4 callbacks, 0.37 s of the UI task in 20 s, the longest 0.127 s** (`pxfolder`, the VGA XT) | §106.21, §106.25, §106.26 |
| Per-switch CPU accounting | `sch_account` on **every** `task_yield`, 500 cycles a call. On a bare desktop `sch_switch` finds nobody ready and resumes the caller, so all 1,048 of them a second charged a task and then went on running that same task: **10.9% of a 4.77 MHz 8088**, and 11% of an idle `ui_task` pass | charged at `.pick`, behind `cmp dl, [sch_cur]` — **17/s, 0.18%**, and **exact**: the timestamp is good for an interval of any length, so a skipped charge rolls into the next one and the same desktop still bills **99.6%** of the elapsed window to task 0. +10 bytes of `.text`. It buys nothing with two runnable tasks (measured: 399 of 400 switches are real changes) and that is by design | §8.1.1, `tests/schacct.py` |
| Menu save-under | 20KB claimed permanently, then 20KB per menu | sized from the rect actually dropped (~4KB VGA, ~1KB Hercules) | docs/KERNEL-MEMORY.md |
| Covered background window | skipped the frame entirely | draws its visible region | §11.3 |
| Copy a file | 5 volume switches per file | 2, one `dsk_read_chain` per chunk | §22.5 |
| FAT access across a copy | re-read on every switch | a window per volume: 45 mounts → 3 loads | §18.8.1 |
| The per-call floor itself (1bpp) | one `gfx_pixel` = **196** guest instructions of generic rect machinery | **158**; `GFX_FILL 8x8` −19.3%, `64x64` −14.5%, `GFX_BLIT4` −13.8%, output byte-identical on all three adapters | §5.7, Part 9 Set 3 |
| The pointer during a window refresh | `gfx_lock` erased the cursor for the **whole** hold, so a Task Manager refresh — twice a second, and a visible span on a 4.77 MHz machine — blinked the pointer off and on every time, most obviously with the mouse sitting still | the hide is **deferred** and `wm_clip_set` spends it only if the cursor is reachable: **30 of 31 refreshes kept it on screen**, 0 cell violations across menus, drags and a Control Panel | §7.1.4 |
| A press-and-hold on a file row | `fm_drag`'s `.wait` poll, unpaced: `gfx_unlock`/`task_yield`/`gfx_lock` as fast as the CPU allows, drawing **nothing**. **20,761 lock/unlock pairs a second** under `-icount`; on the field machine each costs ~1.9 ms, so it is the whole machine for as long as the button is down, and the pointer blinks continuously | one pair a tick, like the three sibling loops that already lingered: **21** | §7.1.3 |
| Moving the cursor | erase-then-draw, two walks, so every byte where the old and new cells overlap is written **twice** — and the value in between is the background, `ffff` on all twelve rows inside a window. ~6.5% of a 20 ms Hercules frame, on every mouse packet | each byte written **once**: pass 1 skips what pass 2 will write, pass 2 sources its background from the save buffer. No gate, no union walk, and the pair unmoved at 544 counts against 541. Kernel hot-paths pass 1: the overlap decided once as one row run, no per-byte test - **19,400 -> 11,500 cycles a move** on the 5150's CGA (MartyPC, `cur_move` entry to return), and, with `KHP_VGASAVE` (on by default on kern_mega alone), the planar save/restore the cell's own walks, **21,450 -> 15,100** on the XT's VGA - kern_big's VGA move is still the 21,450 | §7.1.2, docs/FIELD-NOTES.md 6 |
| A renderer row step | `call gfx_nextrow`: a near call plus two CS-overridden memory reads, **three times per scan line** | three register instructions, parameters hoisted out of the loop | §39.3 |
| `gfx_lock` + `gfx_unlock` — the pair every drawing burst pays | the mouse cursor over a 16x16 cell it never fills: a save, a white pass and a black pass, three walks over the same bytes, plus a restore — **17.82** guest-instruction counts a pair on Hercules, ~6.4 ms of the field machine, 11.6% of a 55 ms frame | the arrow's real 8x12 cell, no third byte, and on 1bpp **one** fused read-bank-paint-write pass: **5.41**, ~1.94 ms, 3.5% — **3.29x**, output byte-identical on all three adapters | §7.1, Part 9 Set 7 |
| Desk Calendar: an idle beat, and a minute with nothing due | - (wave 2 priced it, unmeasured) | **0 primitive calls**: one `OSAPI_CLK_GET` and a compare a beat (every 36 ticks), a scan of at most 48 records a minute. Counted by `tests/deskcalperf.py` - a breakpoint on every drawing cell, a call counted when its far return is the calendar's segment - over five beats and a minute boundary on the VGA XT, four on the 5150/CGA | §110.3 |
| Desk Calendar v1 (the titled window, v2 replaced it): its full paint | wave 2's month alone, "~22 calls"; wave 4 **54** / **28**, 159 / 106 ms, before the agenda had gaps and the boxes an inset | TALL (VGA, EGA, Hercules) **65** with three tasks - 24 runs, 36 fills (the gaps, one under each agenda line but the last, the strips between task rows, the row under each box, the column of inset left of the boxes), 4 frames (the selection and the three check boxes), the rule; COMPACT (CGA) **31** - 15 / 14 / 1 / 1. **177 ms / 117 ms** first call to last on MartyPC's 4.77 MHz XT and 5150; the About card's take-down repaints the same picture in the same count. The +11 and +3 are fills of rows that are ground - a pixel each, once - and are the price of a descender that no longer meets the next line and boxes that no longer touch (§110.9) | §110.3 |
| Desk Calendar v1: selecting another day (v2's row is below) | - | the old frame and the new, the heading, and ONE run per agenda line that was or is now occupied - plus today's field when the frame leaves it (the white frame cuts its inverse): **6 calls** from today with two appointments to an empty day, 21 / 24 ms | §110.3 |
| Desk Calendar v1: a reminder going off (v2 has no alert - its row is below) | - | **one run** of the calendar's own - its agenda line, `!` to `-` - and the alert's own paint (5 calls, OK alone); the chirp is two `OSAPI_SND_TONE` requests and the toast costs the window nothing. **And a save**: the FIRED mark owes the state file's write at the next quiet poll, ~2 s later - 3 reads and 8 writes at the drive, **~4.4 s on the lock**, landing under the alert, so an OK clicked then waits behind it (`deskcalperf` counts it at the drive) | §110.3, §110.6 |
| Desk Calendar: a boot that autostarts it | no Sticky App row: **0** disk calls after the desktop's paint (a byte compare, `[sc_nrows]`) | a SYSTEM.CFG with the row: **+0.55 s** reading the trailer before the paint, then **+3.62 s** in `stik_boot` - 7 `int 13h` reads, 44 sectors: the path, v1's 11-cluster package, the state file (**v2: the 16-cluster package, 50 sectors after the paint, `ui_task` at 19.22 s**) - and the first tick's compare-only registration after it (7 reads, ~2 s, §110.6). Measured cold, reset to `ui_task`, on the VGA XT: 14.85 s against 19.02 s (v1) and **19.22 s (v2)**. **On a day whose reminders came due before the boot** - the first boot of a working day - the missed marks owe a save at the next quiet poll - 4 reads and 8 writes, **~4.8 s more** on the lock ~2 s after the registration; the boot leg's fixture has nothing missed, so the 19.02 s leaves it out, and the UI leg counts it | §110.4, §110.6 |
| Desk Calendar v2 (the widget): its full paint | v1: 65 / 31 calls, 177 / 117 ms (the row above) | **19 calls TALL** (VGA: 12 `BLIT1`s - 11 card slabs and the tag's plate - and 7 `OSAPI_GFX_DESK`, the two ground columns, three gaps and the tag's two sides), **12 COMPACT** (CGA: 6 + 6). **265 ms / 169 ms** from the first `dc_compose` to the last call's start on MartyPC's 4.77 MHz XT and 5150 (263 / 161 after the v4 review) - **a REGRESSION against v1's 177 / 117 ms and the design's ~90-110 ms, raised for the owner** (SPEC.md 110.6): every glyph on a slab's rows is composed into the band at ~0.49 ms. The About card's take-down was the same picture through `stik_redraw`; since the v4 review it is its rows alone (`stik_redrawr`): **6 calls, 54 / 95 ms**. Every pixel written once - no `font_run`, no fill under a glyph. `tests/deskcalperf.py`, budgets <= 20 / <= 14 asserted | §110.3, §110.11 |
| Desk Calendar v2: a day select / a month / a tick | v1: 6 calls, **21 / 24 ms** a select | wave 4 **5 / 8 / 1** on TALL (88 / 136 / 17 ms), **4 / 5 / 1** on COMPACT (73 / 132 / 15 ms) - the select a ~4x **REGRESSION** against v1's time, raised for the owner (SPEC.md 110.6). After the v4 review **4 / 8 / 1** (**60** / 143 / 13 ms) and **3 / 5 / 1** (**48** / 140 / 12 ms): today's box is never redrawn (it is inverse selected or not) and a sub-rect `BLIT1` composes no string outside its bytes - still ~2.5x v1. A day is the new day's box (and the old one's when it is not today), a sub-rect `BLIT1` each, and card 2's slabs; PgDn is card 1 from the nav down and card 2; Space on a task its 11 x 11 (9 x 9, 8 x 8) box alone. A PRESS also pays the handle's reveal when it was down - one tag-row `BLIT1` of the include's, set aside here (SPEC.md 110.9). Budgets <= 5 / <= 8 / 1 asserted | §110.3 |
| Desk Calendar v2: the handle revealed / hidden, an idle beat, a reminder | - (v1 has none) | **1 / 3** calls (one plate `BLIT1`; two `OSAPI_GFX_DESK` and the plate), 0 / 4 ms; **0** calls across four beats and a minute boundary; a reminder going off is **2** - card 3's two slabs (the CGA slot's, which the ringing reminder takes), 27 / 30 ms - and the toast; no alert. Its save (with the dismiss before it) 6 reads, 14 writes at the drive; a missed launch's 2 / 1 reads and 7 writes | §11.103.7, §110.3, §110.11 |
| A widget DROPPED from under an application window | - (v1's widget had a title bar, so it was raised first and was the front window its own drop was written for) | **the widget's one `W_PAINT` AND every ordinary window over its old or new rect redrawn WHOLE** - chrome, the 15-call title bar and that package's `W_PAINT`, over pixels that were already right: `ui_drag`'s drop marks the windows over the vacated rect, and `.mbelow` the windows above the widget (§11.103.6). `deskdrag` E counts `wm_draw_win` **twice** for one Disk window over it; on a 5150 that is ~40 ms of title bar and a package's paint a drop, on the order of a second under a Note Pad window. A STANDING cost besides, for a widget left over the dock: every dock change marks it and every window above it. **Not cured** - 10-16 resident bytes kern_big does not have, the owner's (§110.9) | §11.103.3, §11.103.6 |
| A widget under a moved window: the uncover | - (v1's window was raised by a click, and an uncover repainted its whole face: 65 / 31 calls) | **10 calls TALL** (8 `BLIT1` slabs, 2 `OSAPI_GFX_DESK`), **191 ms**, and **11 COMPACT** (6 + 5), **158 ms**, on MartyPC's 4.77 MHz XT and 5150 - a Disk window over the left 154 of the frame's 178 columns, from 20 rows down, dragged clear. The widget is the backmost window and has no drag cache (§11.103.6), so what the window vacated is the widget's own `W_PAINT`, and it recomposes only the slabs that meet `OSAPI_WM_DAMAGE`: on CGA the window covered nearly the whole 146-row face and it is one call short of the full paint. `tests/deskcalperf.py`'s uncover, asserted more than 0 and no more than the first paint | §11.103, §110.11 |
| Desk Calculator: a typed key (LCD, key down, key up) and a whole card | the PR's first cut: a `ka_span` call per row of every fill (~0.5 ms each on the XT, ~400 a key row) and every key paint composing its whole row; **~700 ms** of paints a key on the VGA XT, the result on the glass **~470 ms** after it (the flash painted first); a whole card with the tape **1.94 s** | **123-161 ms** of paints a key on VGA (TALL, 4bpp), the result on the glass **52-86 ms** after `W_ONKEY`; Hercules 55-73 / 24-39 ms, CGA 50-67 / 22-36 ms (were ~330 / ~220 and ~255 / ~170). A rect and a glyph are ONE call each, a paint composes only its damage's byte columns (a key is 5 of the 20), every layer fills only what stays visible, and the LCD paints before the flash. `=` with the tape shown 0.20 s (1.0 s); a whole card 0.96 / 0.39 / 0.35 s (1.94 / 0.92 / 0.72). MartyPC cycles, breakpoints on `ka_onkey` and `ka_pcard`; composer output byte-identical to the first cut's (Unicorn, 576 states x every slab and key cut) | §110.16.2 |
| Mixer Sticky App: slider step, mute toggle, card paint & idle tick | — (new app, designed with Desk Calculator's composer: no per-row calls, column-clipped slab blits) | **Slider step**: `dm_onkey` **52.4 ms** (250,088 cyc, `dm_pcard` **42.4 ms**) on VGA TALL 4bpp, **30.1 ms** (143,636 cyc, paint **20.6 ms**) on Hercules MID 1bpp, **28.6 ms** (136,347 cyc, paint **18.2 ms**) on CGA COMPACT 1bpp. **Mute toggle**: **100.3 / 51.9 / 39.9 ms** (2 draws for Master+Mute on Full/MID; 1 draw on CGA Compact `[M]`+track). Both reactions include the gesture's `dm_sync` hardware re-read (~3.6 ms). **Whole card**: **313.1 ms** (1,494,298 cyc) VGA full / **100.9 ms** compact, **128.2 / 43.2 ms** Herc, **42.9 ms** CGA; the focus wedge costs a Full card 0.7 ms (Herc) to 1.4 ms (VGA) and leaves the step paint unchanged. A timer tick (~4,200 cyc) inside a window moves a figure ~0.9 ms between runs. **Idle `dm_tick`**: **3.62 ms** (17,264–17,266 cyc) and **0 blits** on all 3 adapters. MartyPC 4.77 MHz (`tests/deskmix.py --leg perf`); composer, slab and focus-wedge equivalence checked in 558 cases (Unicorn `tests/deskmixdraw.py`) | §110.17.6 |
| Desk CD Sticky App: repeat toggle, a playing second, a transport action, card paint & idle tick | the PR's first cut redrew the whole Full LCD (all 22 byte columns) for Repeat and for every playing second (**100.2 ms** VGA / **33.8 ms** Herc paint), and the whole card (**343.9 ms** VGA) for every Play, Stop, Prev, Next, Eject and seek | **Repeat toggle** (Full: the LCD's `R` cell only): `dk_onkey` **35.9 ms** (171,407 cyc, `dk_pcard` **31.5 ms**, 3 blits) on VGA TALL 4bpp (`176x104`), **21.1 ms** (100,481 cyc, paint **17.1 ms**, 1 blit) on Hercules MID 1bpp (`176x90`), **32.4 ms** (154,487 cyc, paint **26.7 ms**, 1 blit) on CGA COMPACT 1bpp (`176x56`). **A playing second** (`dk_draw_secs`: the `MM:SS` cells only, measured with `dk_secs` poked under NO CD DRIVER): `dk_tick` **35.8 ms** (170,835 cyc, paint **32.0 ms**, 3 blits) VGA, **20.5 ms** (paint **17.3 ms**, 1 blit) Herc, **23.8 ms** (paint **19.8 ms**, 1 blit) CGA, which is ~3.6% of the XT on VGA while a disc plays; a second where the progress fill moves adds one more narrow paint (estimate). **A transport action** (estimate, since MartyPC has no CD drive): Next/Prev is one LCD paint (`x = 8..167`, no more than the old 100.2 ms on VGA). Play/Pause is that paint plus the Play and Stop buttons, ~170 ms on VGA. **Whole card**: **343.6 ms** (1,639,699 cyc, 5 blits) VGA full / **285.6 ms** (4 blits) compact, **124.5 / 119.1 ms** Herc, **119.8 ms** (571,846 cyc, 3 blits) CGA. **Idle `dk_tick`**: **0.51 ms** (2,421–2,429 cyc) and **0 blits** on all 3 adapters. MartyPC 4.77 MHz (`tests/deskcd.py --leg perf`). Slab equivalence and change coverage (every narrow rect covers each changed pixel) are checked across 1,952 cases (Unicorn `tests/deskcddraw.py`) | §110.18.4 |

Two entries in that table are load-bearing beyond their own numbers.
**`OSAPI_WM_GROW` was called on every Note Pad keystroke** — free in the
emulator, a visible flashing corner at 33 ms a keystroke on hardware. And
**the covered-icon click cost two whole-screen repaints**, found by putting a
counter on `wm_paint_all` and watching a single click take it from 4 to 6.
Both are the same lesson: the emulator will not tell you.

### CGA window and push-button outlines

MartyPC, IBM 5150, 4.77 MHz, 640×200 CGA, kern_big. Before changing
the painter, a 153-row, one-column side of the 322×155 Disk window
took 23,114 clocks in `gfx_fill`. Two adjacent columns in that same
VRAM byte also took 23,114. Across a byte boundary they took 44,684.
That priced the placement: widen left into the two columns immediately
before the byte-aligned client and use the existing shadow at the right.
Each outline still takes four disjoint strips. Button labels, focus rings
and the number of glyph cells in a repaint stay the same.

| Forced repaint, median of three guest cycle counts | One-column base | CGA sides | Change at 4.77 MHz |
|---|---:|---:|---:|
| Disk, 322×155, `wm_draw_win.chrome` to `.shadow` (exclusive) | 61,766 | 58,563 | −0.67 ms |
| Chooser default Open, disabled, complete `os88ui_kbtn` call | 63,324 | 62,940 | −0.081 ms |
| Same button, enabled | 63,172 | 62,788 | −0.081 ms |

Execution breakpoints bracket ordinary desktop paint after setting
`cp_dirty`. Disk includes clip setup and excludes the shadow and client.
Button timing runs from entry through return to the caller and includes
its caption and default ring. A CGA drag was also
compared with a forced full repaint after release, on both the bare
desktop and over Note Pad. The vacated columns matched.

---

## Part 6 — The rules that fall out

**1. Nothing repaints more of the screen than it changed.** This is the whole
architecture, not an optimisation: §11.3's clip region, §11.90/§11.91's
damage rects, §11.92's title strip, §27.2's row signatures, §28.2's chunks,
§38.8's bodies-and-wrappers, §43.7's per-pile redraw. If your change makes
something repaint a superset of what it altered, you have spent a second of
somebody's afternoon.

**2. Nothing writes a pixel twice.** The erase-and-letter pair is the
canonical violation and `font_run` (§6.1) is the answer — one decision per
cell, on both its paths, so it cannot even produce §11.3's granularity
failure. Where a run is not available, ask whether the erase is needed at all
(`sol_covers`, `np_clean`), and if it is, whether it can be the *inside* of
the changed branch rather than in front of it (§28.2 — "what is not redrawn
must not be blanked either").

**3. Size every range from the slowest machine it will ever run on.** A
constant sized while looking at QEMU encodes the wrong range, and the
failures are structural rather than proportional:

| sized against QEMU | what a real XT did |
|---|---|
| a 16-bit elapsed counter, one subtraction start-to-end | rows are 1.5M counts; it lapped silently into a small plausible number |
| `>= 32768 means the run overran` | most legitimate rows are 32768..65535; it discarded them |
| a ratio computed from `counts >> 4` | `>> 4` is still 90,000; it overflowed the word and printed 696 for 134 |
| a per-iteration fold, guarded only *near* the wrap | a 561 ms body reported 561 mod 54.92 = 12 ms, unflagged, and made a primitive doing 20× the work look 2.4× faster (Part 9) |
| `OSAPI_WM_GROW` on every keystroke | free in the emulator; a flashing 13×13 corner at 33 ms a keystroke |

A 32-bit accumulator folded per iteration costs a few instructions and cannot
lap; a 16-bit one sized "generously" against QEMU is wrong by 20×.

**4. Measure before redesigning.** The obvious hypothesis is wrong often
enough to matter — Note Pad's drawing was already correct when a user reported
it slow, and the fix that hypothesis would have produced was a fix to working
code. Put a counter in. It costs one rebuild.

**5. A counter is not a timer.** It says how many times something ran, not
what it cost. Multiply by Part 2 and say that you did.

**6. Keeping the shape of an optimisation is not keeping the optimisation.**
`gfx_blit4` is the standing example: one call per run, exactly as designed,
and 75–90 clocks a pixel inside it. Nine times slower, and QEMU said it was
identical. When you rewrite something whose *reason* is speed, verify the
reason survived, not the structure. (The fixed primitive's own cost model is
in Part 3 item 4: **runs × 0.5 ms**, pixels almost free.)

**7. Prefer a self-checking harness to a careful one.** Three of the four in
that table were caught by **one number on screen contradicting another**, not
by inspection — `typebench`'s CHAR row does 1.33× `fontbench`'s
PAIR work, so it cannot be the smaller number, and it was. Put redundant
quantities on the screen: a raw count *and* a derived time, two rows whose
relative sizes are known in advance, a ratio you can recompute by hand from
the columns beside it. A harness that reports one number per run is one you
have to trust.

**8. Treat every number as provisional, and cite where it came from.** A
benchmark figure without a date and a machine is worth very little. The
figures in §6.1.1 have been corrected by real hardware three times — twice
because a harness was wrong, and once because the *prediction* was (traffic,
not instructions).

**9. Refusal is a normal path.** Where the floor cannot deliver, say so at
call time and in prose — the `bb_avail` idiom, three layers deep: the probe
flag gates the setter *and* the caption *and* the click (§47). Do not ship
a feature that silently costs seconds on the target; ship one that greys
itself with the reason (§47 rule 3: grey a **fact**, never a guess).

**10. Degrade by tier, and know which tier you are on.** `OSAPI_CPU_INFO`
answers `CPU_8086` for the target machine, and two apps key real behaviour
off it: the tracker pre-arms XT mode and stops animating its pattern grid
(§45.9/§45.9.1), and Note Pad enables the visual break (§27.3). That is a
**fact the code can test**, unlike a guess about speed — and it is the
honest way to spend an optimisation that only the slow machine needs.
Everything else that is sized for the floor — Missile Command's fifteen
in-flight missiles, the tracker's 3-row VU bars — is simply sized for the
floor on every machine.

---

## Part 7 — Checking a change

In rough order of cost, and you do not always need all of it.

1. **Count the work.** Put a counter at the drawing primitive your change
   touches (`font_char`, `font_run_cell`, `gfx_fill`, `wm_paint_all`) and read
   it over QMP before and after. If the count went up, stop here.
   **`font_char` and `font_run_cell` are one number and must both be
   counted**, and on a mono adapter that is not a nicety: §6.1's fast path
   letters a cell without going near `font_char`, so a counter on
   `font_char` alone read **58 cells/s** for a Tracker pattern grid that was
   drawing **2,567** (§45.13.1). A plausible small number is the failure mode
   here, exactly as in rule 3 below — and for the same reason, **sample a
   16-bit counter often enough that it cannot lap between reads** (a second
   is ample; thirty is not) and accumulate the deltas mod 65,536.
2. **Look at it on a 1bpp adapter.** `make test VIDEO=cga` and
   `make test VIDEO=herc HERCSEG=0x7000` — the two adapters a 4.77 MHz machine
   actually has, where `[bb_on]` is permanently 1 and the software renderer
   *is* the direct path. A change that is free on VGA can be the whole cost on
   mono, and vice versa. docs/HERCULES-TESTING.md, because Hercules is not
   screendumpable and the failure is silent.
3. **Price it.** Multiply the counts by Part 2's calibration and write the
   milliseconds down in the commit message.
4. **Instruction-count it** if the change is inside a primitive:
   `-icount shift=3,sleep=off` and the benchmarks (Part 4). If the change is
   to a `gfx_*` or `font_*` slot, `gfxbench` already has a row for it and a
   before/after pair of its report is a diff.
5. **Run it on period hardware** if the change is about *time* rather than
   *work* — `make xt` (4.77 MHz 8088), `make 286`, `make 386sx`, `make 386`
   for the middle of the range. Those targets launch the 86Box app; in a web
   container `python3 tools/os88box.py build` makes 86Box and
   `tools/os88box.py` runs the same profiles headless (docs/86BOX.md) - but
   86Box is not cycle-accurate, so a time off it is 86Box's model's.
6. **Watch it with your eyes** if the change is about flash or redraw. That
   judgement is made on hardware and by a person. Nothing above substitutes.
7. **A size pass that must leave the hot path alone: diff it per ROUTINE.**
   `tools/os88rdiff.py` assembles a package (or the kernel) at a base commit
   and at the working tree and reports every top-level label as `same`,
   `equ` (identical but for a layout-derived `equ` such as a segment base),
   `relaxed` (identical but for BRANCH FORM), `changed`, `new` or `gone`,
   with its size delta and its address shift and that shift's PARITY.
   Relocated fields and relative branches are resolved to `label+offset`
   against each build's own map, so a moved target is not a difference and
   a retargeted one is.

   ```
   python3 tools/os88rdiff.py apps/video/video.asm e8f9e5a1 \
           --hot 'vd_.*' --hot 'vp_(play|worker|hook|adue|frame)'   # exit 1 = moved
   python3 tools/os88rdiff.py apps/video/video.asm e8f9e5a1 -D VP_DIAG   # a knob's arm
   python3 tools/os88rdiff.py kernel HEAD~1 --show 'sch_isr'             # the kernel, one diff
   python3 tools/os88rdiff.py --selfcheck                                # the tool, planted
   ```

   **The reason it exists is that a cold-only edit is not hot-safe.** NASM
   assembles every `jz label` short when the target is in range and as
   `jnz +3 / jmp near` when it is not, and every `jmp` as EB or E9 - no
   source line says which. Delete forty bytes of cold code and some far
   branch comes into range, shrinks by one or three bytes, and everything
   after it moves by an ODD amount: the hot routines are instruction-identical
   and no longer where they were. On a 16-bit bus (an 8086, a V30, every 286
   here) a word fetch at an odd address is two bus cycles, so an odd shift
   re-prices the loop; an 8088 fetches a byte at a time and does not care.
   The first apps size pass's Video set (docs/reports/APPS-SIZE-P1-SET6-2026-10-12.md)
   found five such branches and wrote them back by hand as `jnz .x / jmp near
   .far / .x:`, which the tool reads as the five bytes nasm synthesises and
   so reports `same`. `--hot` (repeatable, or `--hot-file`) names the
   routines that must be `same` at a shift that is a multiple of `--align`
   (2); a failure names each routine, groups them by shift and says WHERE
   the alignment was lost - usually one `relaxed` routine, which is the
   branch to pin. A `--hot` pattern that matches nothing is a failure, not
   a pass.

   The include path and literal `-D`s come from the Makefile's own recipe
   at each commit; a Makefile VARIABLE (`$(VPDEF)`) is the caller's to pass
   with `-D`. A commit is exported with `git archive` - its `.asm`/`.inc`
   files only, a few MB - under `build/rdiff/`, which is removed afterwards.
   The listings are made with nasm's `-Le`, the one listing that says which
   `section` line a false `%if` threw away; every routine's listed bytes are
   checked to add up to its size in the map, and a build where they do not
   is named on stderr rather than trusted. `--lst A.lst B.lst` compares two
   listings you already have (each with its `.map` beside it).

**Under QEMU, wall clock is still a lower bound worth having.** Paint's
measured figures under `make run-640` — a full-canvas flood fill in ~4 s, a
448×280 4bpp BMP open in ~8 s, a 448×280 GIF at ~125,000 dictionary walks —
are useful precisely because they are already slow *here*. A real 8 MHz
machine is several times slower and a 4.77 MHz 8088 slower again. If it is
seconds in the emulator, it is out of reach on the target: that is how JPEG
was ruled out (tens of seconds per 448×280 frame before the dither).

---

## Part 8 — Where the numbers live

| what | where |
|---|---|
| The testing matrix, and modelling the old machine from a fast one | [docs/TESTING.md](docs/TESTING.md) |
| The real machines, whose they are, and how to take a set on one | [docs/FIELD-MACHINES.md](docs/FIELD-MACHINES.md) |
| `font_run`, and the primitive priced four ways | SPEC.md §6.1 – §6.1.4 |
| The per-call floor, taken apart, and the seven rules holding it down | SPEC.md §5.7 |
| `gfx_blit4` / `gfx_scroll`, and the cycle counts written down | SPEC.md §5.4, §5.5; `kernel/vga12.inc` |
| The clip region, and the granularity rule | SPEC.md §11.3 |
| Show / hide / drag / retitle costs | SPEC.md §11.90 – §11.92 |
| `WF_SNAP`, and the keystroke priced | SPEC.md §11.94 |
| Note Pad's redraw optimisations, seven of them | SPEC.md §27.2 – §27.7.2 |
| The Task Manager's chunks | SPEC.md §28.2 |
| The mono renderer's inner loop | SPEC.md §39.3, §39.5 |
| The fractal's restore cache | SPEC.md §40.1; [REDRAW-SPEC.md](REDRAW-SPEC.md) |
| Solitaire's incremental repaint | SPEC.md §43.7 |
| Arkanoid's pause band, and what an erase in the play area owes | SPEC.md §44.1 |
| The tracker on an 8088 | SPEC.md §45.9 – §45.12 |
| ArtfulType's performance contract | SPEC.md §46.1 |
| Greying a control honestly | SPEC.md §47 |
| Paint's design notes and what it cost | [docs/plans/completed/PAINT-NOTES.md](docs/plans/completed/PAINT-NOTES.md) |
| Per-device cycle budgets on the floor machine | [docs/history/SOUND-PLAN.md](docs/history/SOUND-PLAN.md) |
| Memory, and why there is no growth room | [docs/KERNEL-MEMORY.md](docs/KERNEL-MEMORY.md) |
| `sysbench`'s three CPU books, and the tier that picks one | Part 8.1, below |
| The benchmarks themselves | `tests/fontbench/`, `tests/typebench/`, `tests/gfxbench/`, `tests/sysbench/` (`make bench`) |
| The field measurements they produced | Part 9, below |

---

## Part 8.1 — `sysbench`'s CPU rows carry THREE books, and pick by tier

`tests/sysbench`'s CPU block measures each instruction and prints the
**book** figure beside it, so the ratio column says how far the machine is
from the manual. That book was Intel's **8086** table, unconditionally, on
every machine — which is right on the target and wrong on everything else,
and the Packard Bell Victory 286 (docs/FIELD-MACHINES.md) is where it showed:

```
est CPU MHz x100 MUL    8879        <- an 8879 on a 16MHz 286
est CPU MHz x100 DIV    9759
shl clk/bit x100 ~400     28
```

**None of those three is a measurement error.** `est CPU MHz` inverts
`MHz = 4.7727 x nominal / measured`, which is exact — with the *right*
nominal. A 286 does `mul r16` in 21 clocks and an 8086 in 125, so quoting the
8086's figure inflates the answer by exactly that ratio. Re-derived against
the 286 book, from the same report's own measured column:

| | measured x100 | 8086 book | est MHz | 286 book | est MHz |
|---|---|---|---|---|---|
| `mov ax,i + mul r16` | 693 | 12900 | **88.79** | 2300 | **15.83** |
| `xor+mov+div r16` | 782 | 16000 | **97.59** | 2600 | **15.86** |

Two independent rows landing on 15.83 and 15.86 for a machine the register
calls a **16 MHz** AMD 286 — agreeing with each other to 0.2% — is the
cross-check `sb_mhz` was written to provide, working for the first time on a
machine that is not an 8088.

**One row per instruction, three book columns, `sb_nomof` picks.** The
alternative is a table per CPU, which is three places that must agree about
what row 12 is. `sb_entof` owns the stride for the same reason: it was 8
bytes with four sites open-coding `shl bx, 3`, and an open-coded stride is a
silently wrong row rather than a build error.

**The ratio column reads differently on a fast machine and that is not a
defect.** It is measured-in-4.77MHz-units over book, so on a 16MHz machine
every execution-bound row lands near **477/1584 = 30**. The Packard Bell's
register rows duly cluster at 26–30 with the 286 book, where the 8086 book
scattered them from 4 to 29 — and the rows that do *not* join the cluster are
the interesting ones: its memory rows sit at 61–81, which is real bus cost
the 286's zero-wait-state book does not carry.

**`shl clk/bit` had to change currency, not just books.** It is a slope — the
two `shl r16,cl` rows nine bits apart, subtracted — and it was reported in
4.77MHz clock periods, so a 286's one-clock-per-bit shift measured **0.28 of
one**: true, and unreadable against any book. It is scaled by the MUL
estimate into the machine's own clocks now (`x100 * MHzx100 / 477`), which on
a 4.77MHz machine is a factor of 1 **by construction**, so tier 0's published
figure does not move. The Packard Bell reads **92** against the 286 book's
100. The book row beside it is derived from the same two table rows the
measurement subtracts — `(nom13 - nom4) / 9`, giving 400 / 100 / **0** — and
the 386's zero is the barrel shifter, which is the whole reason this row
stopped meaning anything past tier 0.

**What is validated and what is not.** The 286 column is confirmed against
field data, above. The 386 column is **book figures that have not yet met
hardware** — and its MUL and DIV are *early-out* on that part, data-dependent
in a way the 286's are not, so treat a 386 `est CPU MHz` as approximate until
a 386 report lands in Part 9. What is verified for it is the mechanism: a
tier-2 run prints `against the 80386 book` with the 386 column beside every
row and `shl clk/bit book` at 0.

---

## Part 8.2 — `sysbench` by memory REGION: ANSWERED by SPKBENCH

**Status: answered 2026-09-29, and the answer is no wait states.** SPKBENCH
(`tests/spkbench/`, SPEC.md 45.25.1) carries the per-bank row this proposed -
4 KB of `rep lodsw` in each 64 KB bank, 0 to 9 - and the owner's 5150 reads
all ten within 0.02% (74,021-74,032 PIT counts), the SixPakPlus banks
included; so do the T1100 Plus, the 286 and 86Box. The difference below was
the speaker ISR's own cost (~395 cycles a sample on iron against the 325 the
predictor assumed), not the memory. The rest of this section is the proposal
as it was written, kept for why the question came up; a `sysbench` section
remains unbuilt and is not needed for this.

**The proposal, as written (2026-09-29):** `sysbench`'s
RAM rows time ONE buffer wherever the package happens to land. The owner's
5150 (docs/FIELD-MACHINES.md) is 256 KB on the planar and 384 KB on a
SixPakPlus, and a question came up that the one buffer cannot answer:
**does the machine run the same code at the same speed in every part of its
RAM?** Every MartyPC profile here says yes by construction
(`conventional.wait_states = 0` for the whole 640 KB).

Why it came up (SPEC.md 45.25): Tracker on the PC speaker benches a 5150 at
95% of the machine on MartyPC for both BEVERLY.MOD and ELYSIUM.MOD and holds
both - and the owner's 5150 benched ELYSIUM at 101%, and BEVERLY starved
briefly in its heavy passages (a recording of the speaker line shows the
carrier exact at 5,524 Hz and the ring running dry for 2-3 ms at a time),
where MartyPC's never runs dry. A module of 100-130 KB and the speaker's
17 KB ring are claimed high in the arena, which on that machine is SixPak
RAM. The SixPakPlus is documented as adding NO wait states, so the
expectation is that this finds nothing - which is itself the useful answer,
because it moves the search to the interrupt's own cost on iron.

What the profile would be:
- the same RAM-bandwidth rows (a `rep movsw`, a `lodsb/stosb` loop, an
  `xlat` loop - the speaker ISR's and the shaper's shapes) run with the
  buffer placed at **each 64 KB bank** in turn, 0 to 9, by a claim sized to
  land there (or a far pointer the package walks);
- the speaker ISR's cost per pulse (§34.11.7.1's `CYC_SPK_PULSE`) timed
  with its RING in the low 256 KB and again above it;
- printed per bank, so a card's wait states show as a step at its base.

It is a `sysbench` section rather than a new package, and a MartyPC run is
its control: flat across the banks there, by the configuration above.

## Part 9 — The field reports

Part 2's calibration table has fifteen rows and **two of them were ever
measured on the target**; the rest are estimates from those two, or figures
carried over from a plan document. Part 9 is where that stops being true. It
holds the reports `gfxbench` and `sysbench` write, taken on real hardware,
verbatim enough that a later reader can tell a measurement from an inference.

### How to take a set

```sh
make bench                      # build/bench360.img is the 5.25" one
# write build/bench360.img to a floppy, and DO NOT write-protect it -
# the reports are saved back to that disk
# boot os8088-360.img, open Disk B, launch GFXBENCH.O88
#   R runs it (about ten seconds on a 4.77MHz machine)
#   S saves GFXHERC.TXT / GFXCGA.TXT / GFXVGA.TXT
# then SYSBENCH.O88, likewise, to SYSBENCH.TXT
```

A machine with two adapters gets two `gfxbench` sets. The probe picks one
(§39.1), so the other needs a kernel built with `VIDEO=` forcing it:

```sh
make BUILD=build/cga VIDEO=cga all      # ...into its OWN build directory,
                                        # or build/ ships a forced kernel
```

Do that in a separate `BUILD=` directory and nowhere else. A `VIDEO=`-forced
kernel that reaches `build/` is a machine that boots the wrong adapter for
everyone, and that has happened. Nothing under `build/` is committed, so it
cannot reach the repo — but it will sit on your images until a knob-free
`make` rebuilds them, and it is a release cut from one that does the damage.

### What the next set is being asked

Set 3 spent a model rather than a measurement in three places, and three rows
were added to the harnesses so the next field set settles them. Each has an
expected answer, which is the point — a row you cannot be surprised by is not
worth taking:

| row | what it settles | it should say |
|---|---|---|
| `sysbench: shl r16,cl (4)` and `(13)`, and the derived `shl clk/bit x100` | **the variable-shift model.** "8 clocks plus 4 per bit" is the 8086 book, and §5.7 traded two edge-mask shifts and `gfx_rowbase`'s `shl bx,13` for table lookups on the strength of it. One row can only report a total; the SLOPE needs two | the derived line near **400** (4.00 clocks a bit). Well under it and the tables bought less than claimed; well over and they bought more |
| `sysbench: mov al,[bx+disp16]` | **what a table lookup costs** — the other side of that trade, and the addressing mode all three kernel tables use (`gfx_inktab` and the two mask tables). There was a fourth, `vid_banktab`, and it lost to `ror bx, 3` — 25 clocks over 7 bytes against 20 over 4 — which is the case for measuring this row. Nothing measured it before | ~17 clocks by the book, so **~74 us per 1,000**; it must come in well under `shl r16,cl (13)` or the trade is a wash |
| `sysbench: mov ax,i + mul [m]` | **the `mul` §5.7 did NOT remove** from `gfx_rowbase`, on the argument that the alternative is a per-row table `KERN_BUDGET` cannot fund. Only the register form was measured | close to `mul r16` plus an EA. If it is much worse, the table is worth costing again |
| `gfxbench: GFX_FILL 256x1`, and the derived `fill ns per row` | **the per-ROW term, cleanly.** Set 1 fitted `c + a*rows + b*px` to three sizes, got a NEGATIVE per-call term and over-predicted the 8x8 by 1.27x, and said so. 256x1 against 256x128 differs by 127 rows and by nothing else | `fill ns per row` near **177,000** on Hercules / 182,000 on CGA. Where it disagrees with the two-point fit, **this one is the measurement and that one is the model** |
| `gfxbench: FULLSCREEN in+out` | **the whole-screen repaint.** Part 1 calls it a "visible redraw", Part 5's entire budget table is organised around avoiding it, and no field set has ever put a number on it — because a package cannot reach one. `wm_fullscreen`'s exit is a `wm_paint_all`, and it is the ONE composition call legal from a window callback (below) | **seconds**, and it is method T for that reason. What is in it: the desktop dither, the drive zones, the dock, the menu bar and every visible window — one of which is this report, priced separately by `whole page of rows` |
| `gfxbench: GFX_FILL 64x64 clipped` | **what §11.3's clip region costs a covered background window.** `WM_CLIP_SET+CLEAR` was measured; drawing *under* one never was. It sits next to its own unclipped row, so the gap is the answer | a little over the unclipped row plus the `SET+CLEAR` cell. Much more and `gfx_clip_run`'s re-entry is dearer than the region arithmetic it saves |
| `gfxbench:` the whole **fullscreen block** | **whether a primitive costs what it costs wherever it is drawn.** Same code, same sandbox, different place on the glass, no chrome around it. The rows carry the same labels as their windowed twins so they diff by name | the primitives to be **boring** — landing on their twins. One that does not has found something position-dependent nobody believed was |
| `sysbench: boot ticks` / `boot ms` | **how long the machine takes to boot** (§15.4) — the one thing this project could never measure, because it is over before a package can run. On a floppy machine it is mostly the 125-sector kernel read, and Sets 17/18 took it from 39.88 s to **9.94 s** by fixing §18.91's `AL` bug in both transfer loops - so 238 ms a sector is the number this row was written against and NOT the one to expect now | a number at last. Resolution is one tick, 54.925 ms, which on a boot measured in seconds is quantisation rather than noise |
| ~~`gfxbench: GFX_LSTEP x8` vs `GFX_LSTEPV x8`~~ and ~~the four `GFX_LINE` rows~~ | **RETIRED, subject and all.** SPEC.md §5.12.7 took `gfx_line` and §5.6.7's resumable walk out of both kernels, so §5.6.6's dilation and §5.6.8's batching are questions about code that no longer exists. The five derived rows that decomposed them went too — a ratio whose inputs are gone divides uninitialised memory, which is Part 6 rule 3 exactly | nothing, now. What a field set should carry in their place is below |
| `gfxbench: GFX_POINTS 8 pts` and **`24 pts`** | **what a committed POINT costs**, on the slot every app-side walker in the tree now goes through (§5.12.5). Two lengths is the whole measurement: `arrival + N × marginal` is two unknowns, so two readings determine it and any longer commit is read off the fit | an arrival near a far-call cell's **46.7 µs** plus §5.7's entry, and a marginal near Set 133's **165.96 µs** a point. A marginal much above that and a composing program should be committing a BAND instead |
| `gfxbench:` `clear mask 2048` / `mask line 127x32` / **`GFX_BLIT1 128x128`** | **the band composer end to end** (§5.9, §5.12.2) — clear, rasterise, commit, which is what `GFXE_BAND` does and what four programs plus `SAVER.DRV` draw every frame through. The rows predate the library and were written as the app-side arm of an argument against `gfx_line`; the argument is settled and the arm is now the standard path | `mask line` well under the retired `GFX_LINE shallow thin` (Set 133 fitted **24.6 µs** a pixel against 31.6), and `GFX_BLIT1 128x128 pen` to land **exactly on** its unpenned twin on both 1bpp adapters — a gap there is a bug, since a 1bpp band already means lit and unlit |
| `sysbench:` the **hard-disk block** | **§52's driver on real spinning MFM, which has never been measured** — and the first hard-disk twin of the floppy rows. Read-only by construction: it mounts, walks the FAT, reads one file and puts the volume back, because the disk it will run against is somebody's DOS 3.3 install (docs/FIELD-MACHINES.md) | anything at all — **and it has since been measured: 74,553 B/s against the floppy's 21,307, 3.5x** (Set 24). The floppy figure moved twice while this row said 7,457: check which side of Set 17 (the `AL` fix) AND of Sets 22/24 (§18.95's cache) a figure comes from before comparing anything to it. `HDD FILE_DFREE` is the one to watch — the 9-sector FAT window (§18.8) has to page across a 41-sector FAT, which is what §18.8.1 was written against |

None of them says anything on an emulator, and two say so loudly: under
`-icount` both shift rows measure identically and the derived per-bit line
reads **0**, which is correct and is the caution block in miniature.

**The two decomposed `lstep` rows were WRONG in the first field set that
carried them, and the reason outlived the rows — which is why this stays.**
`lstep arrival us x100` and `lstep pixel us x100` were computed with a raw
`sub`/`sbb`, which **underflows whenever the vector row measures larger than
the scalar one** — which is what noise does the moment the two are close, and
the whole point of the pair is that they might be. What comes out is a
nine-digit number (a sighting run printed `514229986` and `385674937`), so it
does not hide, but it is exactly Part 6 rule 3's failure: arithmetic that looks
like a measurement. Every subtraction in the derived block goes through the
floored `gb_sub`, and an inverted pair reports a term of **0** rather than four
billion.

**Both rows are gone with §5.12.7** — `gfx_lstep` and `gfx_lstepv` answer
CF = 1 now — and their three companions went with them, which is the same rule
one turn further on: *a derived row dies with its inputs.* Left in place they
would have divided uninitialised `.bss`, which is the identical failure with
nothing at all behind the number. The recovery arithmetic that stood here is
dropped because there is no set left to recover; what a decomposition of the
surviving slot looks like is the `GFX_POINTS` pair above, and it is two rows
rather than a derived one on purpose.

**Reading the fullscreen pairs had one trap, and §32's removal retired it.**
`[bb_mono]` was one-way and `bb_mono_chk` five instructions cheaper once it
had retired — so if anything drawn between the two passes used a colour that
is not 0 or 15, every fullscreen row came in slightly under its twin for a
reason that had nothing to do with fullscreen. Neither the flag nor the call
exists now; the paragraph is kept because the *shape* recurs, and because the
figures below were taken while it did. It shows as a flat
few instructions per drawing call rather than a proportional gap, and it is
visible in the QEMU sighting run: the VGA `GFX_PIXEL` pair read 408 against
389 while the **CGA pair read 456 against 456**. On the two 1bpp adapters
`bb_init` retires the flag at boot (§39.5), so the columns that matter for
the target machine are a clean A/B.

**And the drag is not there, which is an API fact rather than an omission.**
A benchmark runs inside a window callback, which holds the gfx lock, and
every call that moves or resizes a window forbids it — `OSAPI_WM_RESIZE` says
"Do NOT hold the gfx lock" in as many words, and `WM_SHOW`/`WM_HIDE`/
`WM_FRONT` take it themselves, so from a callback they are a deadlock rather
than a measurement. `wm_fullscreen` and `wm_title_set` are the two exceptions,
and `FULLSCREEN in+out` is what a drag's repaint looks like through them: the
frame changes size and position, and the screen is put back. Timing a real
`ui_drag` would mean a **worker task** doing the composition unlocked while
the UI task formats the results — possible under §20.6, and the reason it was
not done here is that a harness bug is worse than a missing row (rule 8).

### What to record with the numbers

**Every figure here is provisional and carries its machine** (Part 6 rule 8).
A report without the four lines below is worth very little — and *which*
machine, who holds it, and how a build gets onto its floppies are in
[docs/FIELD-MACHINES.md](docs/FIELD-MACHINES.md), because an agent is told
which account it is running as and forgets it, while a fork's name is in the
repo forever.

**A result is not a field result because a human handed it to you.** The 5150's
owner also tests routinely on **PCem**, which models period hardware at period
speed — so unlike a QEMU figure, a PCem one is in the right units and does not
announce itself. Do not assume a number came off the iron unless the run on it
was actually discussed; **ask**, and label the set with what it was:

| | |
|---|---|
| machine | make, CPU, clock, RAM |
| adapter | which card, and whether the kernel probed it or was forced |
| build | the commit the images were built from |
| date | when it was run |

### Set 1 — IBM 5150, 4.77 MHz 8088, 640KB, Hercules

| | |
|---|---|
| machine | IBM PC 5150, 8088 at 4.77 MHz, 640KB (256 on the board, 384 on an AST SixPakPlus), **one** 360KB floppy and a 20MB MFM hard disk, no sound card — [docs/FIELD-MACHINES.md](docs/FIELD-MACHINES.md) |
| adapter | Hercules (720x348), auto-detected. The machine also holds a CGA, permanently, on its own monitor |
| build | `62c4172` (`gfxbench`/`sysbench` in `tests/`) |
| reports | `GFXHERC.TXT`, `SYSBENCH.TXT` |

*(That machine line was recorded as "two floppies" when this set was taken and
is corrected here from the owner's own inventory: one Tandon TM100-2 and a
Seagate ST-225. Nothing in the set rests on it — the floppy rows are
per-sector on the drive that was actually used — but a provenance line that is
wrong is worth fixing where it is read rather than where it was written.)*

**Take the harness's own agreement first, because everything below rests on
it.** The two suites share no measurement code path beyond `benchlib`, and
their four common quantities land on top of each other:

| cross-check | gfxbench | sysbench | apart |
|---|---|---|---|
| RAM `rep stosw`, 2048 B | 34,313 counts | 34,317 | 0.012% |
| RAM read-modify-write | 149,090 | 149,084 | 0.004% |
| loop overhead, 400 iters | 29,701 | 29,699 | 0.007% |

And the timebase checks itself twice. `PIT counts per tick` measured **65,542
against the 65,536 the whole conversion assumes** — 0.009% — so method P and
method T really are the same unit. The CPU-speed estimate, derived
independently from the `MUL` row and the `DIV` row, came back **4.64 and 4.68
MHz** against a nominal 4.7727; the 2% shortfall is the book figure for those
two being a range (118–133 clocks for `MUL`), not a slow machine.

#### The 8088's real instruction cost is a straight line, and it is not a percentage

Part 2 has been ending on "8086-nominal cycle counts under-report an 8088 by
20–40%", from a plan document. That is not the shape of it:

| instruction | bytes | measured clk | 8086 book | ratio |
|---|---|---|---|---|
| `nop` | 1 | 4.34 | 3 | 1.44 |
| `inc r16` | 1 | 4.34 | 2 | 2.17 |
| `xchg ax,r16` | 1 | 4.34 | 3 | 1.44 |
| `mov r16,r16` | 2 | 8.69 | 2 | **4.34** |
| `add r16,r16` | 2 | 8.69 | 3 | 2.89 |
| `cmp r16,r16` | 2 | 8.69 | 3 | 2.89 |
| `shl r16,1` | 2 | 8.69 | 2 | **4.34** |
| `mov al,[si]` | 2 | 15.22 | 13 | 1.17 |
| `mov al,[es:si]` | 3 | 19.00 | 15 | 1.26 |
| `jmp short`, taken | 2 | 18.19 | 15 | 1.21 |
| `mov ax,[disp16]` | 3 | 21.61 | 14 | 1.54 |
| `mov [disp16],ax` | 3 | 24.08 | 15 | 1.60 |
| `push ax`+`pop ax` | 2 | 29.70 | 19 | 1.56 |
| `call near`+`ret` | 4 | 52.13 | 27 | 1.93 |
| `mov ax,i`+`mul r16` | 5 | 132.53 | 129 | **1.02** |
| `xor`+`mov ax,i`+`div r16` | 7 | 162.85 | 160 | **1.01** |

Read the first seven rows down the *bytes* column: **4.34 clocks per
instruction byte, identically, whatever the instruction does.** That is the
4-byte prefetch queue behind an 8-bit bus, and it is a floor, not a tax:

> **An 8088 costs `max(execution clocks, 4.34 x instruction bytes)`**, plus
> ~4 clocks per byte of memory operand, plus a queue refill (~4 clocks per
> byte of the next instructions) after every taken branch.

So the useful question is never "what percentage do I add" — it is whether the
code is execution-bound or fetch-bound. `MUL` and `DIV` measure at 1.01–1.02
because the sequencer is busy long enough to hide every fetch; a run of
register-to-register moves measures at 4.34x because nothing hides anything.
**Shorter encodings are faster than cheaper instructions.** A `shl ax,1` and a
`mov ax,bx` cost exactly the same 8.69 clocks despite the book pricing them at
2 apiece, and `xchg ax,bx` — one byte — beats both at 4.34.

#### The glyph cell: the Part 2 anchor is right

| | |
|---|---|
| `FONT_CHAR`, one cell | **901 us** |
| `FONT_RUN`, per cell of ten | 905 us |
| a whole 78x34 page, per cell | 915 us |

Three routes, three numbers within 1.6%. **Part 2's "~1 ms per 8x8 glyph
cell" is confirmed** — it is 0.90 ms on a Hercules 5150, and that is the
number to keep estimating with.

`font_run` against the hand-written erase-and-letter pair came out at
**1.24x** for the skewed case (`skewPAIR/RUN x100 = 124`). tests/fontbench,
written separately and measured on different hardware, says **1.30**
(SPEC.md §6.1.1). Two harnesses, two machines, 5% apart.

#### A mono fill is bound by its ROWS, not its pixels

This is the finding the two-size design existed to produce, and the third
size is what proved it.

```
GFX_FILL   8x8     (  8 rows,     64 px)   1,128 us
GFX_FILL  64x64    ( 64 rows,  4,096 px)  12,443 us
GFX_FILL 256x128   (128 rows, 32,768 px)  31,682 us

fit to the two large sizes:   177 us per ROW  +  0.28 us per pixel
```

177 us is **840 clocks of setup per scan line**. A 64-pixel-wide row spends
177 us arriving and 18 us drawing: **91% overhead**. The per-pixel half is at
or below what a raw store costs — 0.28 us/px works out to 2.2 us per
framebuffer byte against the 3.61 to 4.01 us/byte a raw `rep stosb` to B000
measures (both figures, two sections down; this argument is made at the LOW
end and only gets stronger at the other) — so there is nothing to win in the
inner loop and most of an order of magnitude to win in the row setup, on
every fill in the system.

**Two caveats on those coefficients, because the model does not quite fit.**
Solving all three sizes for `c + a*rows + b*px` gives a NEGATIVE per-call
term, which means the 8x8 point does not lie on the plane the other two
define; the two-point fit above over-predicts the 8x8 by 1.27x. So treat 177
and 0.28 as a decomposition of the large sizes, not as a law — the *shape*
(row-dominated, inner loop already at the bus) is solid, the coefficients
have a quarter-stop of slack in them.

And the single-slope figure this set's report printed (`fill ns per pixel =
2806`) is wrong as a model: it came from the 8x8/64x64 pair, where the row
cost dominates and is charged to the pixels. The harness prints two slopes
now, so a cost that is not linear in pixels shows itself.

#### The framebuffer is barely slower than RAM, which nothing here assumed

| 2,048 bytes, identical loops, N=48 | RAM | Hercules B000 | ratio |
|---|---|---|---|
| `rep stosw` | 3,594 us | 6,288 / 6,536 us | **1.75 / 1.82** |
| `rep stosb` | 4,918 us | 8,219 / 7,383 us | **1.67 / 1.50** |
| `rep lodsw` | 10,648 us | 13,295 / 13,656 us | 1.25 / 1.28 |
| byte read-modify-write | 31,238 us | 35,163 / 35,138 us | **1.126 / 1.125** |

**Two figures per cell, because there are two.** The pair is the same tree and
the same MartyPC 5150 booted twice, once on GLaBIOS and once on the IBM
10/27/82 ROM — nothing else differs, and every row of both runs is N=48. The
four RAM rows agree between them to **0.014%**. The VRAM rows disagree by up
to **10.2%**, and not in one direction: `rep stosb` is 11% slower under
GLaBIOS while `rep stosw` is 4% faster in the same pair of runs.

The scope of that is worth more than the cause, and it is sharp. The report's
`ISA status port in` row — an `in` from the card's own status register, which
touches no memory at all — moves **5.5%** between the same two runs. So
**everything that goes to the video card moves and nothing else does**: the
card's arbitration is the whole of it, and a mechanism that would also slow
RAM (DMA refresh, a clock divisor) is ruled out by the 0.014%. Why a BIOS
leaves the card arbitrating differently is not known and is a good question
for whoever needs the number to be one number.

**Quote the pair, and never compare a VRAM row against one taken on a
different machine** — the RAM row beside it is the only part of this table
that travels.

Three things are *not* the cause, each ruled out by a measurement:

- **The sample's duration.** Rebuilding the block at 33 rows instead of 32
  scales every row by 33/32 to within 0.02%, RAM and VRAM alike — so nothing
  is aliasing against the 19.19 ms MDA frame, which a duration change moves.
- **The card's frame timing.** One retrace period reads 19.19 ms in every run
  taken, inside 0.6%.
- **The harness.** The RAM rows share every line of it.

**N=8 is what the older figures in this section were taken at, and it is not
trustworthy.** On one kernel `rep stosb` read 6,942 us at N=8 and 8,218 at
N=48; on another it read 8,218 at both. So N=8 is not biased low, it is
*arbitrary* — one iteration is 36% of a 19.19 ms frame and eight of them do
not average a quantity the card modulates. Every VRAM figure above the ratio
1.5 was previously published as 1.57 / 1.36 / 1.09, and all three were low.
One row in this file had already been fixed for exactly this — `one retrace
period` carries the note *"biased low by up to one frame in N"* and was given
a priming call and N=12 — and the VRAM rows were left behind.

A Hercules card costs **4.5 extra clocks per bus cycle** on a
read-modify-write and **5.8 to 7.7** on a single access. On a 4.77 MHz 8088
the *instructions* are still the bottleneck and the card's wait states still
hide inside them: the read-modify-write measures **82.0 clocks per byte** end
to end — SPEC.md §39.5 quotes "~30 cycles" — and the same loop over RAM
measures 72.8, so only **9 of the 82** are the card. **The figure was low and
it was attributed to the wrong thing:** the mono renderer's inner step is
expensive because it is five 8088 instructions, not because it touches video
memory. That conclusion is what the correction was checked against, and it
survives it — the read-modify-write is also the one VRAM row the two ROMs
agree on, to 0.07%.

One trap in the harness, for whoever raises N next: the report's derived
`VRAM/RAM word x100` row divides raw COUNTS, so it means what it says only
while both rows share an N. The shipped bench holds them equal; a patch that
raises one side alone leaves that row reading 6x high.

#### What one rung of the ladder costs

**A taken near `jmp rel16` is 31 clocks — 6.5 us — not the ~18-22 the
instruction table lists.** The extra is the prefetch queue flush, which the
table does not price, and on the 8088's 8-bit bus that is most of a doubling.

It was measured as a clean A/B on the one path where a jump is the *whole*
difference. `gfx_blitp`'s 1bpp answer is a refusal (SPEC.md §5.4.3), so the
call does nothing but check its guards and return, and size pass 2 replaced
its seven-`pop` epilogue with `jmp kret_bp` (SPEC.md §15.1.2). Built both
ways, same tree, same machine, N=12:

| `GFX_BLITP`, Hercules, refusing | counts | us/call |
|---|---|---|
| seven pops written out | 3,408 | 238.02 |
| `jmp kret_bp` | 3,502 | 244.65 |

94 counts over 12 calls is 7.83 counts, and one PIT count is 838 ns.
`GFX_BLIT4` in the same pair of runs moved by one count in 642,000, so the
effect is the jump and nothing else in `.text` shifting under it.

**What it means for a size pass**: a ladder site on a routine-level exit is
free — 6.5 us against a drawing call whose fixed part alone is hundreds of
microseconds. A ladder site on something entered per RUN, per CELL or per
PIXEL is not, and 31 clocks is the number to price it at. This is also the
worked example of quoting the wrong denominator: 6.5 us read as **2.7% of
this call** and as 0.9% of the 756 us in Part 1's table, and the row was
first dismissed as unexplained because it was divided by the 756.

#### What a screenful costs

| operation | measured |
|---|---|
| one `GFX_PIXEL` / `GFX_HLINE 8px` call | 765 us |
| `GFX_FILL 8x8` | 1.13 ms |
| `GFX_FILL 64x64` | 12.4 ms |
| `GFX_FILL 256x128` | 31.7 ms |
| `GFX_SCROLL 256x128` by 8 | 48.2 ms |
| `WM_TITLE` strip (§11.92) | **43 ms** |
| full 78x34 text page | **2.50 s** |
| whole-screen fill, extrapolated | ~0.76 s |
| one vertical retrace period | 18.7 ms (53.5 Hz) |

**2.5 seconds for a page of text** is Part 1's "visible redraw" with a number
on it at last, and it is why §11.90/§11.91's incremental repaints exist. A
title strip at 43 ms is a fifth of a floppy revolution — cheap, and worth the
17 rows §11.92 bought.

The API floor is small enough to ignore and worth knowing exactly:
`GET_TICKS` through the far-call table is **46.7 us**, a near `call`+`ret` is
11.5 us, `SET_COLOR` 48 us, `WM_GEOM` 79 us, `WM_CLIP_SET`+`CLEAR` 328 us,
an ISA status-port `in` 8.7 us.

#### What a BUSY DESKTOP costs — deskbench's first table

`tests/deskbench.py` prices eleven ordinary actions against a fixed
four-window scene (Control Panel, a Disk window on A:, Note Pad on
`README.TXT` stretched to the band, Paint on `MEDIA/OS8088.GIF`). It had
never been run — `docs/plans/LAST-DROP-PERF.md` named it as a measurement that
*"has not been taken"* — so this is the first table and the point of writing
it down is that the next one can be compared against it.

Each cell is **guest ms / displayed frames / transient÷changed**. The last
of those is the scale-free one: `transient` counts pixels that changed and
changed *back* inside the span, so a composited redraw that writes every
pixel once reads 0 and **a row whose ratio approaches 1 is an outline being
XORed rather than a window being drawn**.

| operation | CGA 640x200 | Hercules 720x348 | VGA 640x480 |
|---|---|---|---|
| Paint to fullscreen | 133 / 8 / 0.03 | 393 / 20 / 0.08 | 601 / 36 / 0.04 |
| full-screen redraw (fullscreen exit) | 484 / 29 / **7.03** | 629 / 32 / **8.01** | 834 / 50 / **7.65** |
| move Paint away | 234 / 14 / 0.13 | 354 / 18 / 0.36 | 334 / 20 / 0.33 |
| move Paint back | 234 / 14 / 0.23 | 374 / 19 / 0.23 | 417 / 25 / 0.39 |
| raise Note Pad | 167 / 10 / 0.30 | 157 / 8 / 0.27 | 134 / 8 / 0.20 |
| raise Disk window | 150 / 9 / 0.03 | 40 / 2 / 0.01 ‡ | 100 / 6 / 0.00 |
| raise Control Panel | 150 / 9 / 0.39 | 177 / 9 / 0.41 | 283 / 17 / 0.26 |
| move Control Panel | 317 / 19 / 0.96 | 374 / 19 / 0.97 | 350 / 21 / **3.15** |
| move it back | 301 / 18 / 1.30 | 334 / 17 / 1.23 | 384 / 23 / **3.15** |
| menu drop (front window) | 50 / 3 / 0.06 ‡ | 39 / 2 / 0.06 ‡ | 67 / 4 / 0.04 |
| menu dismiss | 33 / 2 / 0.00 ‡ | 20 / 1 / 0.00 ‡ | 33 / 2 / 0.00 ‡ |

**‡ is fewer than four displayed frames — do not quote those.** One frame is
16.7 guest ms and Part 2 prices a single 78-cell text row at 71, so any
repaint of real size is tens of frames; a row reporting 22,151 pixels in two
of them was cut short by the threshold, not drawn quickly.

Three things fall out of it:

- **The fullscreen exit rewrites every pixel seven to eight times.** It is by
  far the largest flash in the scene and it is the same shape on all three
  adapters, so it is the composition order and not an adapter path: §11.2's
  exit repaints the desktop and then every window over it in z-order, and
  with four overlapping windows a pixel under the top one is written once per
  layer. Rule 2 says nothing writes a pixel twice; this writes it seven
  times, and it is the one operation in the scene where that is *by
  construction* rather than by accident. It is also the row a damage-driven
  exit would fix outright.
- **Moving the BOTTOM window is outline-dominated on every adapter, and on
  VGA it is three times worse.** 0.96 / 0.97 against **3.15** — the only row
  in the table where the adapters differ in kind rather than in size, and the
  mechanism `docs/plans/LAST-DROP-PERF.md` names for it is VGA-only by
  construction (three extra `gfx_xor_rect` arrivals per strip; 1bpp pays
  nothing). Moving the TOP window instead reads 0.13-0.39 everywhere, so
  what is being priced is the repaint of the three windows above rather than
  the drag.
- **Two rows are already clean and worth keeping that way** — `menu dismiss`
  reads 0.00 on all three, and `raise Disk window` 0.00-0.03.

**Two caveats on the whole table.** The scene is reproducible to about nine
lit pixels and not to the pixel — CGA reads 78,821 / 78,825 / 78,830 across
three runs of one build, because `new_window` waits on host time
 — so a few tenths of a percent is noise.
And the scene is identical to itself *per adapter*, not across adapters: the
Display page is hidden on a single-adapter machine (§39.11.1), so the Control
Panel holds record 0 on CGA and Hercules and the Display page on VGA. Compare
down a column, not across a row.

#### The floppy is one sector per revolution

| | |
|---|---|
| 16 KB read, cold motor | 7.63 s |
| 16 KB read, warm | 7.80 s |
| a one-sector file, open and read | 796 ms |
| throughput | **2,100 bytes/second** |

32 sectors in 7.63 s is **238 ms per sector** — the figure this whole tree
then quoted for years, and the one Sets 16-18 turned into 65 by fixing the
`AL` bug this very row is the symptom of — and a 360KB floppy turns once
every 200 ms — so `dsk_xfer`'s one-`int 13h`-per-sector loop (§18.4.1) catches
**one sector per revolution and misses the other eight**. Warm is not faster
than cold, which confirms it: this is rotational latency, not motor spin-up
and not bandwidth.

That prices two things that were guesses. A 116KB Tracker module is **57
seconds** — which turned out to name a specific bug rather than a general
cost: `dskw_rdata`, the body behind `OSAPI_FILE_READ`, was issuing one int 13h
per sector while its own twin on the write side coalesced runs (SPEC.md
§18.4.2). Measured after: the same load is **295 sectors in 34 calls, against
244**. And a per-track batch — nine sectors per revolution instead of one
— is worth about **9x on every load in the system**, which is the largest
single number in this document.

> **That 9x is REFUTED, and this paragraph is left standing as the thing that
> was wrong** (Set 13, docs/FIELD-NOTES.md 7). A/B'd on this machine with the
> `FLOPPY1=1` knob, the per-track batch is **13% slower on the boot and 15%
> slower on a 16KB read**. It is a model — nine sectors a revolution instead
> of one — and the model is a statement about revolutions that the drive, the
> controller or the media does not honour. Do not cost anything against it.

**Both loops have since taken it** — `dsk_xfer` in SPEC.md §18.91 and the boot
sector in §18.93 — and the *call counts* held exactly as predicted, but the
*time* did not, which is the whole of Set 13. The detour is still worth
recording: the IBM ROM's diskette parameter table says the FDC may not pass
**sector 8** (§18.92), so until both loops installed a table of their own, a
9-sector track cost two commands rather than one. Simulated exactly on the
131-sector kernel, the boot read is **131 int 13h calls → 16 (8.2x)**, so
roughly 31 s → 4–5 s. Honouring the ROM's EOT instead gave 30 calls and
6–9 s, which is what an 8-sector ceiling on a 9-sector track is worth.

#### The kernel's own interrupts cost 1–3%

The same 800-iteration workload, timed with the `cli` window excluding every
interrupt and then again with all of them included. Two runs:

```
run 1   3,430,961 excluded   3,473,408 included   1.2%   (53 ticks)
run 2   3,430,971            3,538,944            3.1%   (54 ticks)
```

The excluded halves agree to 0.001%; the included halves differ by exactly one
tick, because method T quantises to 54.92 ms and this row is only ~1.9 s long.
**So the answer is 1–3% and the method resolves to ±1.9%** — quoting the 1.2%
alone, as the first draft of this section did, was reading a difference of two
numbers to a precision neither has. The tick, the mouse poll and the scheduler
are somewhere under a twentieth of a busy 8088 either way, and there is no
headroom problem.

`TASK_YIELD` — a full switch away and back — is **693 us**. `FILE_DFREE`,
which the SDK correctly says does no disk I/O, is **40 ms**, which is a lot of
FAT walking for a "free" call and is worth a look.

### Set 2 — the same 5150, driven as a CGA, plus a second `sysbench`

| | |
|---|---|
| machine | as Set 1 |
| adapter | **CGA (640x200)**, `VIDEO=cga` forced — this machine's SW1-5/6 say mono, so §39.1's `int 11h` rung boots it on the Hercules and the set needed a kernel told otherwise. Since §39.11 that forcing is unnecessary: the Display page switches the card at run time |
| build | `62c4172` (so it carries Set 1's two bad rows too) |
| reports | `GFXCGA.TXT`, a second `SYSBENCH.TXT` |

#### The harness repeats to 0.05% across two boots

`sysbench` measures nothing adapter-dependent, so running it on both boots is a
straight reproducibility test — twelve rows, two separate power-ups, a
different video card live:

```
loop overhead 29,699 / 29,695     mul       106,029 / 106,030
nop           27,807 / 27,822     div        78,171 /  78,153
mov r16,r16   55,672 / 55,676     RAM stosw  34,317 /  34,311
TASK_YIELD   248,030 / 248,033    FILE_DFREE 2,860,360 / 2,860,368
```

**Worst disagreement: 0.054%.** `PIT counts per tick` read 65,542 the first
time and **65,536 exactly** the second. Whatever else is wrong in these
reports, the measurement is not noisy.

#### The floor is in the CPU, not the framebuffer — and this is the proof

The four RAM rows match Set 1 to 0.015%, as they must. The framebuffer rows do
not, because they are the actual card:

| 2,048 bytes, identical loops | Hercules | CGA | |
|---|---|---|---|
| `rep stosw` | 5,651 us | 6,393 us | CGA **+13%** |
| `rep stosb` | 6,668 us | 7,418 us | +11% |
| word read | 12,777 us | 13,922 us | +9% |
| read-modify-write | 34,169 us | 34,774 us | +2% |
| **VRAM/RAM, word write** | **1.57x** | **1.78x** | |

So a CGA is measurably slower to write than a Hercules — the contention every
period programmer knows about, and it is 13%, not the order of magnitude
folklore suggests, because at 4.77 MHz the 8088 cannot go fast enough to
suffer much. Now put the primitives beside it:

| | Hercules | CGA | |
|---|---|---|---|
| `GFX_PIXEL` | 765.64 us | 765.70 us | **+0.008%** |
| `GFX_HLINE 8px` | 764.82 us | 764.80 us | **-0.003%** |
| `FONT_CHAR` one cell | 901.37 us | 908.56 us | +0.8% |
| `FONT_RUN` 10 aligned | 9,049 us | 9,175 us | +1.4% |
| `GFX_FILL 64x64` | 12,443 us | 12,961 us | +4.2% |

**Two physically different video cards, 13% apart at the bus, and the two
smallest primitives agree to one part in ten thousand.** That is as clean a
proof as this project will ever get that the ~756 us floor is CPU-side setup
and not framebuffer access — and it explains the gradient down the table:
the more of a call's time is actually spent writing pixels, the more the card
shows through (0.0% for a single pixel, 4.2% for a 4,096-pixel fill).

The fill decomposition agrees across the two adapters as well: **182 us per row
+ 0.33 us per pixel** on CGA against 177 + 0.28 on Hercules — the per-row
constant, which is pure setup, is 3% apart; the per-pixel term, which is the
bus, is 16% apart.

#### And the page repaint agrees across two screen heights

| | rows | measured | per row | per cell |
|---|---|---|---|---|
| Hercules | 34 + status | 2,499 ms | 71,403 us | 915 us |
| CGA | 16 + status | 1,236 ms | 72,696 us | 932 us |

Half the screen, half the time, **1.8% apart per row** — two independent
measurements of the same quantity on the same machine. A text page costs
roughly **72 ms per 78-cell row** on a 4.77 MHz 8088 whatever it is displayed
on.

#### Three rows of these sets are wrong

Recorded here rather than quietly re-run, because Part 6 rule 8 applies to the
apparatus too:

- **`RAM repe scasb` (25.77 us) is meaningless.** `repe` repeats *while
  equal*, so scanning for a byte that is never there stops at the first
  comparison. It should be `repne`. Fixed after this set; the row is junk in
  this one.
- **`one full-width row` (14.5 ms) is not a row of text.** It draws ten
  glyphs and 68 spaces, and a space cell is ~5x cheaper than a glyph on
  `font_run`'s fast path — 186 us/cell against the 915 us/cell a real page
  measures. That is exactly why the report prints `page predicted` beside
  `page measured`: they came out 0.49 s and 2.50 s, the check fired, and the
  fault was in the predictor. Fixed after this set; **the 2.50 s measurement
  is the good one**.
- **`one retrace period` is biased low by up to one frame in N.** The body
  waits for the retrace bit to fall and then rise, so it *leaves* the phase at
  a rising edge and every later iteration is a whole frame — but the first
  starts wherever the suite happened to be and can return almost at once. At
  N = 4 that is a quarter of the answer: the CGA read **80.6 Hz** where three
  of its four iterations were a clean **60.4 Hz**, and Hercules read 53.5 Hz
  against a card that runs at 50. Fixed after these sets with an untimed
  priming call and N = 12; **treat both retrace figures here as ~1 frame low.**
- **`GFX_BLIT4`'s striped row LAPPED THE COUNTER TEN TIMES**, on both adapters
  (Hercules 12.0 ms, CGA 13.2 ms reported; both ~10 laps short of ~20x their
  solid row). Everything that looked wrong about the blit was that. See below.

#### The blit anomaly was a lapped counter, and settling it produced the real finding

As published, the set said `GFX_BLIT4` was **2.36x slower with a solid source
than with 4-pixel runs** — 28.2 ms against 12.0 ms for the same 4,096 pixels.
That is backwards: a long run is the coalescer's best case, and the same
package measures 13-20x the *other* way on every adapter under QEMU.

Reading `gfx_blit4` cleared the primitive: the scanner is right, and
`gfx_blit_run` emits exactly one `gfx_hline` per coalesced run — so the solid
source makes 64 calls of 64 px and the striped one makes 1,024 calls of 4 px.
The striped source therefore does about **20x the work**, which is exactly what
the emulator says. The arithmetic then falls out:

```
reported striped         12.0 ms
+ 10 PIT laps (54.92 ms) 549.2 ms
= true                  561.2 ms   -> 19.87x the solid row
QEMU/Hercules work ratio             20.3x
```

**`bl_fold`'s modular subtraction is correct and its `!` guard is not enough.**
The guard flags an iteration *approaching* the wrap; an iteration that laps
reports its remainder, which is small, plausible, and unflagged. A 561 ms body
published itself as 12 ms.

The harness now brackets every method-P row with the tick counter and re-runs
it under method T when they contradict each other (flag `w`). One subtlety cost
a debugging round and is worth repeating: **ticks cannot measure a lapping row,
only detect one.** With IF = 0 the 8259 latches a single pending IRQ0 however
many the PIT raises, so a body that laps ten times still yields one tick — the
tick count under-reports by the lap factor. The usable test is `ticks >= N`,
which says *every* iteration crossed a tick boundary and contradicts any PIT
total claiming they were shorter than 54.92 ms. Verified by injecting a body
that laps deliberately: unflagged and 5x low before, flagged and correct after,
with no false positive anywhere else in the suite.

#### And so: a `gfx_hline` costs ~0.5 ms whatever its length

With the blit row corrected, the number that looked like a contradiction
becomes the corroboration:

| route to one `gfx_hline` | per call |
|---|---|
| solid blit, 64 calls in 28.2 ms | 441 us |
| striped blit, 1,024 calls in 561 ms | 548 us |
| `GFX_HLINE 8px` through the API | 765 us |

`GFX_PIXEL` measured 765.64 us and `GFX_HLINE 8px` 764.82 us — two different
routines agreeing to 0.1% — and fitting the two hline sizes gives **756 us
fixed + 1.16 us per pixel**. So the cost of a small drawing call is almost
entirely a fixed **~3,600 clocks**, three independent routes agree on it to
within the difference between a 4-, 8- and 64-pixel line, and the API far-call
cell is not it (`GET_TICKS` through the same table is 46.7 us).

**That is the largest single lever in the graphics system, and it is the same
lever the fill block found from the other side.** A fill costs ~177 us per
scan line with the pixels nearly free; an hline costs ~756 us with the pixels
nearly free. Both say the per-call and per-row setup in the mono renderer
dwarfs the drawing, and both say the inner loops are already at the bus. A
redraw is priced by **how many primitive calls it makes**, not by how many
pixels it covers — which is the opposite of the assumption every estimate in
Part 2 was built on.

### Set 3 — the floor taken apart, and a fifth of it removed

| | |
|---|---|
| machine | **not a machine** — QEMU with `-icount shift=3,sleep=off`, so the PIT counts guest INSTRUCTIONS (Part 4). Reproducible, machine-independent, **not time** |
| adapter | CGA 640x200 (`VIDEO=cga`) for the mono renderer; VGA 640x480 for the planar one; Hercules for the pixel check only |
| build | `dc92330` against the same tree plus the §5.7 changes |
| date | 2026-08-06 |

Set 1 and Set 2 said the floor was CPU-side setup but not **which** setup, so
the first thing done here was to count it rather than guess (rule 4). One
`gfx_pixel` on the 1bpp renderer is **196 guest instructions**, and the
static path agrees: they are spread over eleven routines with no hot spot
anywhere — the API far-call cell, `gfx_pixel`'s rect marshalling, §11.3's
clip test, `bb_mono_chk`, the `[bb_on]` dispatch, `vga_rect_setup`,   <!-- pre-§32-removal -->
`gfx_rowbase`, `bb_dirty_rect`, `sw_ink`, `sw_plane_op`, `sw_col`. **About a
third of it was register discipline and call structure** — 13 push/pop pairs
at Part 2's measured 29.7 clocks and ~10 near call/rets at 52.1 — and none
of it was drawing. SPEC.md §5.7 lists the seven changes and why each is a
rule rather than a tidy-up.

The mono renderer, before and after, in PIT counts over N iterations:

| row | N | before | after | repeat | per call |
|---|---|---|---|---|---|
| `GFX_PIXEL` | 300 | 560 | 451 | 449 | **−19.6%** |
| `GFX_FILL 8x8` | 200 | 531 | 430 | 427 | −19.3% |
| `GFX_VLINE 8px` | 200 | 538 | 437 | 435 | −18.9% |
| `GFX_FRAME 64x64` | 24 | 573 | 468 | — | −18.3% |
| `GFX_HLINE 8px` | 200 | 375 | 314 | 310 | −16.8% |
| `GFX_FILL 64x64` | 24 | 688 | 588 | 587 | −14.6% |
| `GFX_BLIT4 4px runs` | 6 | 15,930 | 13,713 | 13,711 | −13.9% |
| `GFX_FILL_GRAY 64x64` | 24 | 680 | 586 | 585 | −13.9% |
| `GFX_BLIT4 solid` | 12 | 2,637 | 2,276 | 2,275 | −13.7% |
| `GFX_XOR_FILL 64x64` | 24 | 710 | 616 | 614 | −13.4% |
| `WM_TITLE strip` (§11.92) | 4 | 420 | 368 | 367 | −12.4% |
| `GFX_FILL 256x128` | 6 | 419 | 372 | — | −11.2% |

**The control rows are the point of the table, not an afterthought** (rule
7): `GFX_FILL_PAT 64x64` (806 → 802), `GFX_SCROLL 256x128` (1,351 → 1,354)
and `one full-width row` of text (2,220 → 2,219) are the three drawing paths
none of these changes touch, and all three sat still. A harness that had
moved them would have been measuring itself.

The same suite on **VGA**, where the planar VRAM bodies run and `sw_col`
never does, so only the shared coordinate core changed: `GFX_PIXEL` 424 →
404 (−4.7%), `GFX_FILL 8x8` 338 → 317 (−6.2%), `GFX_BLIT4 4px runs` 13,110
→ 12,192 (−7.0%), `GFX_FILL 64x64` and `GFX_SCROLL` unmoved. Nothing on
either adapter got worse.

**Two honest limits.** First, a repeat run of the whole suite on the
unchanged kernel puts the noise floor where you would expect: rows in the
hundreds of counts repeat to under 1% (`GFX_BLIT4 solid` to 0.04%), and rows
in single digits — `GET_TICKS`, `MOUSE`, `ISA status port in`, `GFX_HLINE
256px` — swing by more than the effect and **must not be quoted from this
set at all**. Second and more important, **icount counts instructions and
the question was clocks**. Three of the seven changes remove clocks without
removing instructions: two variable shifts (8 clocks plus 4 per bit), a
`shl bx,13` (60), and push/pop pairs (one instruction, 15 clocks each). A
hand model over the changed sequences, priced from Set 1's own measured
per-class table, puts the pixel path at about **−620 clocks of 3,600, −17%**
— which agrees with the −19.6% instruction figure to within the precision
either deserves. **What would settle it is `gfxbench` on the 5150 again**,
and until that happens Part 2's 756 us stands as the number to estimate
with.

Rendering was verified byte-for-byte rather than by eye, on all three
adapters and both renderers, over a fixture of desktop dither, window
frames, a file listing, an XOR selection band, a pull-down menu and its
save-under restore: **CGA pixel-identical** bar the menu-bar clock's last
glyph cell, **VGA pixel-identical**, and
**Hercules** differing by 10 pixels of menu bar — against 17 between
two boots of the *same* kernel, so below that fixture's own reproducibility.

#### What is left, and what it would cost

Priced from the same teardown, for whoever comes next:

| still on the floor | worth | why it was not taken |
|---|---|---|
| `gfx_rowbase`'s `mul` by the stride | ~145 clocks, 4% | a per-row table is 2 bytes x `[vid_h]` — 960 on VGA, and `KERN_BUDGET` has 1,536 left |
| `sw_rect`'s eight push/pop pairs | ~240 clocks, 7% | it is `gfx_fill`'s "clobbers flags" contract, which every caller in the tree leans on |
| the API far-call cell | ~223 clocks, 6% | the package ABI (§20.1) |
| a dedicated 1-row body for `gfx_hline`/`gfx_pixel` | maybe 25% of what remains | a second implementation of the same pixels, ~100 bytes, and Part 3 item 4's exact failure mode |
| a one-entry memo on `gfx_rowbase` | ~4% of a text row (78 cells share a y) | it is a *loss* on the single-call case this section is about — the wrong trade for the headline number, the right one for text |

### Set 4 — MartyPC, and the first log that could be trusted against another

| | |
|---|---|
| machine | **MartyPC**, a cycle-accurate IBM 5150 emulator, 4.77 MHz 8088, Hercules |
| adapter | Hercules 720x348, content 628x247 (fullscreen window), CPU tier 0, coarse explosion on |
| build | `523cff1` plus the debug frame logger (never committed — `tools`-side script) |
| date | 2026-08-07 |
| run | 77 seconds of Missile Command, fullscreen, heavy play — 1,233 frames, **mean 16.0 fps against the 18 the tick allows** |

Sets 1–3 were taken by a harness that runs once and reports. This one is
different in kind: it is a **77-second log of a real application**, one row a
second, with the frame split into stages — and it is the first that carries
its own **calibration**, which is what makes it comparable to the next one.

Two earlier logs from a different machine could not be compared at all, and
nothing in either said so: between them `lok` went 5.24 → 6.09 ms and `unl`
4.79 → 5.81 ms, which is kernel code neither run touched. So a run now times
a fixed, known quantity of work at each end and prints it.

| CAL | cpu | call | rows |
|---|---|---|---|
| start | 48,227 | 61,303 | 175,991 |
| end | 48,223 | 51,461 | 164,983 |
| drift | **0.01%** | −16.1% | −6.3% |

**The CPU number agreeing to one part in ten thousand is the whole point**:
the machine did not move under the measurement, so every row between the two
is comparable to every other. And the two fill references disagreeing is not
noise — it is a measurement nobody set out to take. The `start` sample runs
inside `mc_render` with a **clip region armed** (§11.3) and the `end` one from
a menu callback with none, so the 16% is **what arming the clip costs a
`gfx_fill` call**. The per-scan-line figure, which the clip does not touch,
agrees to 1% across the pair.

| this machine | | Part 2's 5150 |
|---|---|---|
| per-call floor | **1,078 µs** unclipped, **1,284 µs** clipped | 756 µs |
| per scan line | **126 µs** (150.9 and 149.4 counts) | 177 µs |

The per-call figures are **not** `gfxbench`'s number: they are a fill as an
*application* issues one, so they carry the API far call, `mc_fillc`'s clamp
and its overlay hook. The per-scan-line figure is inside the kernel loop and
is comparable — and it is **lower** than Part 2's.

#### Where 77 seconds went

| stage | seconds | of wall |
|---|---|---|
| `lok` — gfx lock + `mc_track` + `wm_clip_set` | 9.68 | **12.6%** |
| `mov` — drawing this frame's trail segments | 9.07 | 11.8% |
| `wip` — erasing dead missiles' trails | 7.90 | 10.3% |
| `crs` — the crosshair overlay | 7.29 | 9.5% |
| `unl` — gfx unlock | 7.08 | **9.2%** |
| `exp` — the explosions | 5.85 | 7.6% |
| `upd` — all game logic | 5.25 | 6.8% |
| `rst` — terrain, status, banner | 3.84 | 5.0% |

**`lok` + `unl` is 21.8% of the session — the largest item in the game, and
neither draws a single pixel of it.** 6.2 ms and 5.7 ms are paid on *every*
frame, including ones whose content is unchanged; on a 55 ms tick that is a
fifth of the machine spent entering and leaving the drawing critical section.
It is also the one item here that is entirely kernel-side, so whatever is in
it is being paid by every application on every machine.

#### A line pixel costs more than a fill ROW

The sharpest number in the set, and it is a kernel one rather than a game one:

| | |
|---|---|
| dilated trail erases in the run | 82, of which **31 steep (38%)** |
| trail pixels walked | 15,807 |
| per erase | **96 ms** over 193 pixels — nearly two whole ticks for one dead missile |
| **per trail pixel** | **500 µs** |
| a `gfx_fill` scan line, same machine | **126 µs** |

A dilated line pixel costs **4× what a whole 64-pixel fill row costs**, and
even undilated it would be ~167 µs — still more than a fill row. §5.6.1 puts
the `gfx_line`/`gfx_fill` crossover at "~27px" and that was an estimate; the
measured ratio says the walk is far dearer per pixel than it assumed, and the
crossover wants re-deriving from these two numbers rather than from the old
one.

Two caveats, both worth carrying: 38% steep means §5.6.6's one-walk path
fires on a **minority** of these erases (a QEMU count said 53% — the real
machine's play says 38%), and the 500 µs does not fully decompose into three
Bresenham passes at the instruction floor, so something in `mc_wipe_trails`
beyond the walk is unaccounted for and has not been found yet.

### Set 5/6 — the trail work, after §48.14 and §48.15

| | |
|---|---|
| machine | a 5150-class emulator, Hercules, CPU tier 0, coarse explosion on |
| adapter | Hercules 720x348, content 628x247, **surface 5** — the §53.7 same-mode exclusive bracket |
| build | `444e87d` plus the debug frame logger (never committed) |
| date | 2026-08-07 |
| run | 71 seconds of Missile Command, heavy play — 62 usable rows |

**`lok` and `unl` are 0 on every row**, which is §48.13's bracket confirmed
in the field: entering and leaving the drawing critical section, which Set 4
priced at 21.8% of the machine, now costs nothing at all. `all` is 0 too — no
stray full repaints.

The run splits cleanly in two, and the split is the finding:

| stage | stuttering (13 s, 14.2 fps) | keeping up (49 s, 17.8 fps) |
|---|---|---|
| frame (`upd`+`ren`) | **46.24 ms** | 21.26 ms |
| `exp` explosions | 10.50 | 2.36 |
| `mov` trail draw | 10.20 | 6.52 |
| `drn` drain | 9.11 | 1.92 |
| `upd` update | 6.14 | 2.43 |
| `rst` terrain/status | 3.99 | 2.21 |
| `crs` crosshair | 3.60 | 3.26 |
| `wip` teardown | 1.03 | 0.67 |
| drained pixels a frame | 46.6 (cap 64) | 8.4 |

**A stuttering second's MEAN frame is under the tick.** 46.2 ms against
54.9 — it is the tail that crosses, and that is why this reads as a stutter
rather than the freezes Set 4 carried.

#### The pixel is honest; the arrival is not

| | |
|---|---|
| `drn`: 46.6 px a frame for 9.11 ms | **~160 µs a walked pixel** |
| `mov`: ~19 px a frame for 10.20 ms | **~570 µs a walked pixel** |

The same operation, three and a half times apart. `gfx_lstep_mono` and
`gfx_line_mono` are the *same loop*, so §48.14 did not make a pixel dearer —
it stopped drawing each one three times, and 160 µs is Set 4's 500 µs divided
by the three passes it removed, to within the noise. What separates the two
rows is **how many times the caller arrived**: `mov` was one far call per
live missile per frame (seven or eight of them, §5.7's ~756 µs floor each, to
move two or three pixels), while the drain already handed several trails over
per call.

That is §5.6.8 and §48.16: ten calls a frame become three. The remainder —
`exp` at 10.5 ms with 8.8 fills and 34.6 scan lines a frame — is at the
structural floor §48.12 left it at and is priced entirely by §5.7.

#### The calibration disagreed with itself, and the reason is known

`CAL start 48299 51523 140563` against `CAL end 49682 44255 135015`: cpu 2.9%
apart, **call 14%**, rows 3.9%. That is not the machine moving. `start` runs
with a clip region armed and `end` does not, and the gap is the clip's
per-call cost — the same 16% Set 4 saw. Use the **end** figures for a
per-call floor (44255/40 = 1,106 counts = **927 µs**) and treat the start ones
as the clipped price of the same call.
### Set 7 — the lock and unlock, which turned out to be the cursor

| | |
|---|---|
| machine | **not a machine** — QEMU with `-icount shift=3,sleep=off`, so the PIT counts guest INSTRUCTIONS (Part 4). Reproducible, machine-independent, **not time** |
| adapter | all three: Hercules 720x348 (`VIDEO=herc`), CGA 640x200 (`VIDEO=cga`), VGA 640x480 |
| build | `079d9a8` against the same tree plus the §7.1 changes |
| date | 2026-08-07 |

Set 4 said `lok` + `unl` was **21.8% of a 77-second session** with no pixel
of the game in it, and that it was the one item in that table entirely inside
the kernel — so every application on every machine was paying it. It did not
say what was in it, because a stage-level frame log cannot: `lok` there is
`gfx_lock` *plus* `mc_track` *plus* `wm_clip_set`.

**Set 5/6 above and this one answer different questions, and both answers
stand.** §48.13 took Missile Command *out* of the pair — a same-mode
exclusive bracket never unlocks, so `lok` and `unl` are 0 on every row of
that log, and for that one app on that one surface there is nothing left to
optimise. But a bracket is what a full-screen arcade game can do, not what
the Disk window, Note Pad, the Task Manager, Paint, the Control Panel or any
ordinary windowed app can: they take and drop the lock on every redraw, by
design, and Set 4's 21.8% is what that costs them. Set 5/6 is the escape
hatch measured; this is the toll booth made cheaper for everyone still
driving through it.

So the first thing done here was to give the pair a row of its own.
`gfxbench`'s `GFX_UNLOCK+LOCK pair` is that row, and it is measured
**backwards** — `OSAPI_GFX_LOCK` from a callback that already holds the lock
is a deadlock, but unlock-then-lock is the same two routines in the other
order, and `fm_drag` already uses that idiom inside a callback. The two
halves cannot be separated from a package because they must alternate.

**The mutex is not what it costs.** `gfx_lock_flag` is one byte and six
instructions; everything else in those two routines is the **mouse cursor** —
the lock erases it, the unlock saves what it will cover and draws it again.
SPEC.md §7.1 is what was done about it; the short version is that the arrow
is 8x12 inside 16x16 tables nobody had ever measured against, that its width
makes the cell's third framebuffer byte unreachable, and that on a 1bpp
adapter the save and the two draw passes are the same bytes in the same order
and compose into one.

| adapter | before | repeat | after | repeat | per pair, after | ratio |
|---|---|---|---|---|---|---|
| Hercules | 1,782 | — | **541** | 541 | 5.41 counts | **3.29x** |
| CGA | 1,798 | — | **547** | — | 5.47 | **3.29x** |
| VGA | 2,300 | 2,296 | **1,626** | 1,633 | 16.26 | **1.41x** |
| VGA, draw fused too | 2,300 | 2,296 | **1,495** | — | 14.95 | **1.54x** |

100 iterations a row. The two mono columns agreeing to 1.1% before and 1.1%
after is the harness checking itself: they are the same renderer over four
different numbers, so a gap between them would be a finding about `gfxbench`
rather than about the cursor. VGA gains least and should — its save is four
planes through Read Map Select and its draw is Set/Reset through the Bit
Mask, so there is no single byte to fuse and all it gets is the 8x12 cell and
the retired third byte.

Through Part 4's conversion (one icount count ≈ 0.359 ms of real XT), the
pair on the field machine goes from **~6.4 ms to ~1.94 ms**, and a 55 ms
frame that spent 11.6% of itself entering and leaving the critical section
now spends 3.5%.

**The output is byte-identical**, which for a save-under is the only thing
worth asserting: the framebuffer was captured with the cursor parked at five
places — over the Disk window's glyphs byte-aligned and at shift 3, against
the right screen edge where the second byte is clipped away, against the
bottom edge where the arrow is cut short, and on the bare desktop — on all
three adapters, before and after. **0 differing pixels** every time. The
same capture, taken again after moving the cursor away and back, is also 0,
which is the erase checking itself within one run.

#### The control rows, and the one that needed a second look

Every other row in the three reports tracks the **loop-overhead baseline**,
which is re-measured per run and is not perfectly stable: it moved 55 → 66
counts over `BL_BASE_N` = 400 on VGA between the two runs, and every method-P
row is reported net of `ovhx x N / 256`. So a row at N = 300 comes in about 8
counts lower for that reason alone and nothing else. Read the small-N rows
against that number before reading anything into them:

| VGA row | N | before | after | baseline explains | left over |
|---|---|---|---|---|---|
| `GFX_PIXEL` | 300 | 407 | 396 | 8.3 | −2.7 |
| `GFX_HLINE 8px` | 200 | 273 | 267 | 5.5 | −0.5 |
| `GFX_VLINE 8px` | 200 | 332 | 330 | 5.5 | +3.5 |
| `GFX_FILL 64x64` | 24 | 370 | 370 | 0.7 | +0.7 |
| `GFX_FILL 256x1` | 100 | 22,085 | 22,083 | 2.8 | +0.8 |

`GFX_FILL 8x8` looked like the exception on the first pass — 340 → 316, where
the baseline explains only 5.5 — and it is worth the paragraph because the
**wrong** conclusion was available and attractive: a 7% win on a primitive
this change never touched. Two things said not to take it. A row that reads
*below* `GFX_VLINE 8px` is not a small win but an impossible one, since a
vline is a single-byte rect and an 8x8 fill is the same rect eight pixels
wide. And `GFX_PIXEL` reaches `gfx_fill` through the identical path, so any
per-call saving there would have shown up in it, and did not (−2.7 against a
predicted −14 if `bb_mono_chk` had been the mechanism).

So both kernels were re-run. **They agree: 317 after, 317 before.** The 340
was a one-off excursion in a single baseline run and the change did nothing
to VGA's fill at all. `GFX_UNLOCK+LOCK pair` itself repeats to within 0.4% on
both kernels and both adapters, which is what makes it quotable.

**One row moving on its own, in the direction you were hoping for, is the
thing to re-run** — Part 6 rule 7, and the reason Set 3 carries a repeat
column.

#### How much is left: the pair is almost never needed

The same run instrumented the *other* question — not what the pair costs but
how often it is earned. `gfx_lock` snapshots the 8x12 cell after the erase
and `gfx_unlock` compares it before the redraw, so "did anything write there
during this hold" is answered by the pixels rather than by a hook, which
catches paths no hook could. Over one session (boot, two folders, a window
drag, two package loads, 26 keystrokes, idle): **5,020 pairs, 7 of them
(0.14%) with anything written into the cursor cell**, 40 with the mouse
moving, 0.7 drawing calls per hold. Note Pad's 26 keystrokes were 25 pairs,
none dirty; an idle desktop is 0.

The sharpest case is not a frame loop but a **press-and-hold**: `fm_drag`'s
wait loop is `gfx_unlock` / `task_yield` / `gfx_lock` per iteration and draws
nothing, so on the field machine holding the button over a file turns the
pair over about 500 times a second — which is a *blink*, not just a bill.
`ui_task` already says as much where it gates the clock's lock: "taking the
gfx lock blinks the cursor, and that blink IS the flicker the
seconds-in-menu-bar setting exists to remove."

SPEC.md §7.1.1 has the economics and the nine ways a lazy hide could miss —
**and why it was measured a second time and then dropped.** About 4,900 of
those 5,020 holds were `fm_drag`'s unpaced `.wait` loop spinning the lock
while a button was held, not application drawing. Pacing that loop (§7.1.3)
makes the identical session **120 holds**, of which 46 either drew into the
cursor cell or moved the mouse — so a lazy hide would now save ~74 x 1.94 ms
= **144 ms across several minutes**, for a check at every framebuffer-writing
path, a permanent-smear failure mode, and a new package ABI contract to cover
the one path that cannot be hooked. Re-measure before building an
optimisation whose justification predates its neighbours' fixes.

### Set 9 — MartyPC, and the first log with a working MAX line

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150, 4.77 MHz 8088, Hercules |
| adapter | Hercules 720x348, content 628x247, surface 5 (§53.7 same-mode bracket) |
| build | `c39eb93` plus the debug frame logger (never committed) |
| date | 2026-08-07 |
| run | 60 usable seconds, mean **15.63 fps** |

**Sets 6-8 were PCem and this one is MartyPC**, which the reporter did not
know at the time and the **calibration caught anyway** — which is the whole
reason it is in the log (§docs/FIELD-MACHINES.md: *a number is not a field
number because a human handed it to you*):

| | cpu | per-call | per-scan-line |
|---|---|---|---|
| PCem, Sets 7-8 | 48,300-48,544 | 1,072 counts (899 µs) | 121 counts (102 µs) |
| MartyPC, Set 9 | 49,788 | **1,246 counts (1,044 µs)** | **149 counts (125 µs)** |
| the real 5150 (Part 2) | — | ~900 counts (756 µs) | ~211 counts (177 µs) |

The **CPU agrees to 0.7%** and the *drawing* does not: MartyPC prices a call
16% dearer and a scan line 21% dearer. That is the shape you would expect
from cycle-accurate bus modelling — framebuffer writes on an 8088 are
bus-bound and PCem is optimistic about them — and it means **no absolute
figure from Sets 6-8 may be compared with one from Set 9**, only ratios
within a set.

#### The MAX line: a per-second mean cannot describe a per-frame spike

One row a second gives the worst *single* frame's stage split in raw counts.
It is the only instrument in this investigation that answered the question
asked, and the previous three logs could not have:

| | |
|---|---|
| seconds whose worst frame exceeded one tick (54.9 ms) | **33 of 60** |
| of those, biggest stage `exp` | **20** |
| ...`rst` | 8 |
| ...`mov` / `all` / `upd` | 3 / 1 / 1 |
| worst three frames | 126.5, 111.3, 107.8 ms |
| `exp` in those three | **76.1, 65.8, 74.0 ms** |
| fills on a worst frame (mean) | **34.8**, against those seconds' mean of 19.1 |

So the stutter is a **spike, not a load** — a second whose stages average
60 ms containing one frame of 126 — and the two things that spike are a
salvo's explosions redrawing on the same frame and the status strip
re-lettering 29 cells to change one digit. §48.17 is both.

The instrument itself had to be fixed first, and the bug is worth recording:
the frame-start snapshot was taken in the worker's `.frame:` hook, and the
**catch-up path runs a frame without passing it** — the same catch-up the
reporter had noticed as trails "playing in fast motion" after a file save. So
across a second boundary the snapshot went stale under a reset, the delta came
out small and *negative*, and an unsigned comparison read −303 as four billion
and latched it for the whole second. The tell is `3599181` repeated across a
row, which is 2³² counts in milliseconds. It is banked at frame *end* now.

### Set 10 — the first valid before/after, and both fixes missed

| | |
|---|---|
| machine | MartyPC again — **per-call floor 1,247 counts against Set 9's 1,246, 0.15% apart** |
| build | `1156e3c` plus the logger |
| run | 71 seconds, mean 15.97 fps (Set 9: 15.63) |

This is the first pair in the whole investigation that may be compared
number for number, and it says §48.17's two changes did nothing at the frame
level:

| worst-frame stage | Set 9 median | Set 10 median | Set 9 p90 | Set 10 p90 |
|---|---|---|---|---|
| `exp` | 19.0 | 16.6 | 39.4 | 39.9 |
| `rst` | 7.1 | 9.6 | 28.4 | 27.7 |
| seconds with a frame over one tick | 55% | 55% | | |

Both hypotheses were wrong. The salvo was never synchronised — an ICBM is
intercepted as a blast radius *grows*, so a cluster's detonations already
spread over several frames. And `rst`'s 20-49 ms was not the status strip:
the inference rested on "only eleven fills in that frame, so it must be
text", and **the fill counter cannot see a glyph**, so that was never
evidence either way. The strip fix is kept because it is strictly less work
for byte-identical output; the ramp jitter is dropped because it costs
lethality and buys nothing (§48.10's rule).

#### What the same numbers say when the arithmetic is done properly

| | |
|---|---|
| a worst frame | **34.8 fills, 172.6 scan lines** |
| priced at this run's own calibration | 34.8×1,247 + 137.8×151 = **53.8 ms** |
| the median worst frame | **63.4 ms** |
| the ARRIVING alone | 34.8×1,096 = **36.4 ms — 57% of the frame** |

**~85% of a worst frame is `gfx_fill`.** One blob is 7-11 rects (simulated
against `mc_blob`'s own band logic), so `exp` at 40-76 ms is three to six
blobs and nothing else. §48.18 is the three changes that cut the count.

#### The negative result: a vector gfx_fill recovers ~4%

Costed before building, against this run's floor. A batch removes the API
cell, the `GFXCLIP` test, the `bb_mono_chk` call and the `bb_on` dispatch —   <!-- pre-§32-removal -->
about **170 of ~4,381 clocks**. It cannot remove eight push/pop pairs,
`vga_rect_setup`'s twenty-odd memory accesses, `gfx_rowbase`, the dirty-rect
and mode round-trips, the plane loop or `sw_ink`, because those are per
*rect* and not per *call*.

That is the difference from §5.6.8, which did pay: a walk step's fixed cost
was block staging and `gfx_ink` — genuinely per call — while a fill's is
geometry. Shortening *that* is §5.7's problem: diffuse, no hot spot, already
worth 20% once, and wanting a dedicated pass with `tests/gfxbench` as the
gate rather than a new API slot.

### Set 11 — the 5150 again, and four more machines beside it

**Five machines, eight reports, and the provenance matters more than usual**
— three of them are real iron and two are emulators, and the two emulators
were run *to be a delta against the 5150*, not to price anything. Nothing
below treats a PCem or MartyPC figure as a measurement of os8088.

| set | machine | adapter | notes |
|---|---|---|---|
| **11a** | IBM 5150, 4.77 MHz 8088, 640KB | Hercules GB101 | the calibration machine (docs/FIELD-MACHINES.md) |
| **11b** | ...the same 5150 | IBM CGA, `VIDEO=cga` build | both cards are permanent; the build ignores the Hercules |
| **11c** | Toshiba T1100 Plus | CGA (LCD) | tier 0, and the instruction table says **16-bit bus at ~7.1 MHz** |
| **11d** | PCem, MartyPC | both adapters, both | claim a 4.77 MHz 8088; **delta only** |

Build: `16844dd` field disks. PCem's two columns are the same machine with the
video config changed and agree everywhere outside the video block, as expected.

**A fifth set was taken and is deliberately DISCARDED**, on the owner's
instruction and for a reason worth writing down rather than deleting: a
Packard Bell Victory 286 (16 MHz AMD, 4MB, onboard **Paradise PVGA1A**). It is
a VGA machine, its files were hand-renamed `GFXVGA.TXT`, and the reports
self-identify as `CGA 640x200 mono` — because the field disk is a `VIDEO=cga`
build, so what was measured is **a Paradise VGA driven through the CGA
framebuffer path on a 286**. That is a fourth thing, not a data point on any
of the three the project supports, and two of its derived rows are actively
misleading: `est CPU MHz x100` read **8866** and `shl clk/bit x100` read
**29**, both because they are computed against 8088 instruction timings that a
286 does not have. Keeping the numbers would cost a future reader more than it
gives them. The machine itself is in docs/FIELD-MACHINES.md; what it needs
before it is worth running again is a **VGA** field disk, which does not exist.

#### MartyPC is the real thing on the CPU and not on the disk

> **The disk half of that heading expired at Set 37.** The `read 16K, cold
> motor` row below — 0.27 s against the 5150's 8.07 — is upstream MartyPC
> with no platter in it. Sets 35 and 37 gave it one; the same row now reads
> 1.15–1.65 s against the field's 1.59 (Set 38, and it is an N = 1 row). The
> CPU half stands unchanged.

Against 11a, row for row, **MartyPC lands within 0–4% on 45 of 47 gfxbench
rows** — the closest agreement any emulator has managed here, and enough that
its "cycle accurate" claim survives contact with a 5150. PCem is uniformly
**10–20% fast**. Three rows are the exceptions and each says something:

| row | 5150 | PCem | MartyPC |
|---|---|---|---|
| `one retrace period` | **19,473 µs** (51.4 Hz, right for Hercules) | 9,533 | 9,501 |
| `VRAM write word` | 5,647 µs | 2,529 (**no VRAM cost at all**) | 6,082 |
| `read 16K, cold motor` | **8.07 s** | 1.10 s | **0.27 s** |
| `boot ms` | **38,886** | 5,108 | 2,306 |

So: **neither emulator models floppy rotational latency**, which is the one
thing the last two disk optimisations were aimed at, and PCem additionally
gives Hercules VRAM the speed of RAM. Use MartyPC for CPU and drawing work,
and neither for anything with a disk in it.

#### The two disk optimisations bought nothing on the iron

This is the finding of the set, and it is a **regression against a
prediction, not against a measurement**. Same machine, same test, same
media, kernel before and after both §18.4.2's run coalescing and §18.91's
per-track batching:

| | Set 1 (before) | Set 11a (after) |
|---|---|---|
| 16 KB read, cold motor | 7.63 s | **8.07 s** |
| 16 KB read, warm | 7.80 s | **8.18 s** |
| a one-sector file | 796 ms | 796 ms |
| throughput | 2,100 B/s | **2,001 B/s** |

Set 1 priced the per-track batch at "about **9x** on every load in the
system, which is the largest single number in this document". Measured: it
is **1.0x**, and if anything 6% the wrong way. The boot agrees — 138 kernel
sectors at the unbatched 238 ms is 32.8 s, and `boot ticks` says **708
(38.9 s)** against a predicted 4–5.

Two things rule out the obvious explanations. The file is **contiguous** —
every file on the field image is `runs=1`, so the coalescer hands `dsk_xfer`
one 32-sector run — and the T1100 Plus, a *different* real machine with a
different drive, reads at **2,161 B/s**, the same wall — and its maintenance
manual gives that drive as **300 RPM, 250 kbit/s, 100 ms average latency**,
the same revolution the 5150's 360KB Tandon turns at, which is exactly where
two different machines would land if a sector still costs one. The two emulators
disagree loudly and cannot arbitrate, because neither models the latency.
What is left is either that the multi-sector `int 13h` is not being issued on
that hardware, or that it is and the drive/media does not reward it; **the
`FLOPPY1=1` A/B disk is what separates those**, and that knob exists for
exactly this (SPEC.md §18.91).

A third real machine did read **4.5x faster**, and it is the discarded
Packard Bell 286 — a different CPU, a different controller and an unknown
drive/media pairing, so it says only that the wall is not universal.

#### What the set was asked, and what it answered

| question | answer |
|---|---|
| `shl clk/bit x100`, the variable-shift model | **400** — the 8086 book's 4.00 clocks a bit, exactly. §5.7's mask and bank tables are justified |
| `mov al,[bx+disp16]`, what a table lookup costs | **24.09 clocks** against `shl r16,cl (13)`'s **60.37**. The trade is 2.5x, not a wash |
| `mov ax,i + mul [m]` | **154.98** against `mul r16`'s 132.54 — the memory form costs 17%, so the `mul` left in `gfx_rowbase` is not the thing to remove |
| `GFX_FILL 256x1` and `fill ns per row` | **void — harness bug**, below |
| `FULLSCREEN in+out` | **6.17 s** on Hercules, **3.50 s** on CGA. Part 1's "visible redraw", priced |
| `GFX_FILL 64x64 clipped` | 8,750 µs against 8,221 unclipped: **+528 µs** to draw under an armed region, against a 328 µs `SET+CLEAR`. The region arithmetic is cheaper than re-entering the primitive |
| the whole **fullscreen block** | **boring, as hoped**: `GFX_PIXEL` 640.87 vs 641.32 (0.07%), `GFX_FILL 64x64` 8,221.20 vs 8,225.77 (0.06%), `FONT_CHAR` 890.02 vs 887.92 (0.24%), `FONT_RUN` 8,996 vs 9,008 (0.13%). A primitive costs what it costs wherever it is drawn |
| `boot ticks` / `boot ms` | **708 / 38,886** (Hercules), 700 / 38,447 (CGA) |
| the **hard disk** | it works, and it is **50,904 B/s** — **25x the floppy**. `HDD FILE_DFREE` 402 ms across a 41-sector FAT through a 9-sector window; mount and back 1.79 s |

#### §5.6.8 is settled, and the instruction count was right

`LSTEP8/LSTEPV8` reads **116** on the 5150 against **118** in guest
instructions under `-icount`. The decomposition is what makes it useful:

| | |
|---|---|
| a walk step's **arrival** | **128.7 µs** |
| a walk step's **pixel** | **655.0 µs** |

The pixel dominates the arrival **5:1**, so batching cannot be where the cost
is, and §5.6.8's field-inferred **356** is refuted — by the machine those
field figures came off. The open gap the row was written to close closes in
favour of the cheap measurement, which is the outcome that was least
expected and the reason the row exists.

**One caution on reading the second number, because three quantities are in
play and only two have names.** `gb_b_lstepv8` steps eight *separate blocks*
of one pixel each, so its per-pixel term is a whole one-pixel **block** —
staged in, `gfx_ls_box`, `gfx_ls_addr` through `gfx_rowbase`, the pixel,
staged back out. It is not the marginal pixel inside a multi-pixel step. The
tell is that **655.0 µs lands within 2% of this machine's own `GFX_PIXEL`
(640.87)**: a one-pixel walk costs what a pixel costs, because it is one.
Missile Command's drain, which steps tens of pixels on a single block,
measured the marginal pixel at **160-195 µs** (Sets 9-12). So:

| | |
|---|---|
| arrival — what a batch removes | **128.7 µs** |
| block setup + first pixel — what it does not | **655.0 µs** |
| each further pixel on the same block | **~175 µs** |

The row's conclusion survives that intact and is if anything sharpened: for a
caller stepping N blocks two or three pixels each, the batch saves (N−1) ×
128.7 µs — about 0.9 ms a frame at Missile Command's eight live missiles,
against the ~6 ms §48.16 inferred — while the **per-block setup**, ~3.8 ms a
frame, is the term that actually dominates and that neither candidate named.

`gfx_line`'s pair came out **better** than claimed: `line steep fat/thin` is
**135** against a predicted 156 (CGA 134), with the shallow control at
**309** (CGA 297) where three walks say ~300. The two *thin* rows were meant
to match and are **10% apart** — steep 21,184 µs, shallow 19,245 (CGA 21,403
/ 19,245) — so a y-major line costs a tenth more than the same line
transposed, which is `gfx_rowbase` per step against a pointer add.

#### The one row nobody can explain: `GFX_UNLOCK+LOCK`

| 5150 Herc | 5150 CGA | T1100 Plus | PCem | MartyPC |
|---|---|---|---|---|
| **2,241 µs** | **2,402 µs** | 119 µs | 223 µs | 246 µs |

As a fraction of that machine's own `GFX_PIXEL`, the 5150 is **3.49** and
every other machine is **0.16–0.38** — a 9x outlier on the one machine that
agrees with MartyPC everywhere else. It is also **the only row in either
harness that cannot be measured with interrupts off** (`gfx_lock` ends with
`sti` by contract), and the only variable work inside it is
`cur_lazyend` → `cur_move`, which runs when the mouse has moved since the
cursor was drawn. Not reproduced under QEMU: with the pointer in the middle
of the screen and again parked in a corner, the pair is **0.5 instructions an
iteration** either way — with the mouse *idle*, which is the whole question.

SPEC.md §7.1.4.1, found separately and after these runs, measured that
mechanism firing: under a flood of mouse packets, **279 `cur_move` calls in
972 unlocks**, about 29%. So a moving pointer plausibly explains the whole
gap, and the row would then be measuring unlock+lock **while the mouse
moves** — arguably the number that matters, since a Missile Command player
never stops moving it. Open until somebody says whether they had a hand on
the mouse. docs/FIELD-NOTES.md 8.

#### The harness bug: two fill rows measured a line-step for four commits

`GFX_FILL 256x128` and `GFX_FILL 256x1` are **void in every report in this
set**. `bl_body` is a module word and the fill block set it once and reused
it across three rectangle sizes — correct until the `GFX_LINE` and
`GFX_LSTEP` blocks were inserted between the 64x64 fill and the 256x128 one,
after which both rows timed `gb_b_lstepv8`. It could not be seen from the
report: a fill and a vector walk-step happen to cost about the same, so the
two rows agreed with each other to **0.4%** (6,410 and 6,432 counts against
the lstepv row's 6,406) and the two derived rows they feed printed a tidy
**0**.

`tools/benchlint.py` refuses it now — every `call bl_run` must set
`[bl_body]` since the previous one, so repeating a body is allowed and
*carrying* one is not, which is what an insertion cannot silently break. Run
by `make bench`. Four sites were carrying legitimately and now say so.

Everything else in the set stands: the bug is two raw rows and two derived
ones out of about sixty.

### Set 12 — the three trades, measured; and the one that was reverted

| | |
|---|---|
| machine | MartyPC, per-call floor **1,287 counts** against Set 10's 1,247 — 3.2% dearer, so these gains are if anything understated |
| build | `7f010ec` plus the logger |
| run | 54 usable seconds, mean 15.98 fps |

|  | Set 9 | Set 10 | **Set 12** |
|---|---|---|---|
| median worst frame | 57.9 | 63.0 | **52.4 ms** |
| worst frames over a tick | 54% | 54% | **49%** |
| `exp` median / p90 / max | 19.0 / 39.4 / 76.1 | 16.6 / 39.9 / 73.8 | **15.7 / 32.1 / 47.1** |
| `crs` median | 6.8 | 6.9 | **4.4** |
| fills on a worst frame (mean) | 20.3 | 22.4 | **17.2** |

**The median worst frame went under the tick for the first time in the
investigation** (52.4 against 54.9), and `exp`'s *maximum* — the thing that
actually reads as a stutter — fell 36%.

Attribution, and the reason the band change did not survive:

- **The crosshair is 6.9 → 4.4 ms**, exactly the two-of-four-calls the change
  predicted, and it is paid on every frame the mouse moves. Kept on looks as
  well as on cost.
- **Two drawn states** removes one blob draw in three and shortens a burst
  from 21 frames to 15, so fewer are live at once. Most of `exp`'s fall.
- **The coarser bands were reverted.** Two fills out of nine per blob, about
  **4.3 ms on a worst frame** — real, and roughly the margin that took the
  median under the tick — but the burst lost its round edge for it. The
  measured middle, if it is ever wanted: **R/6 + 1 is also 7 fills** at the
  only radius two states ever draw, with a 3px step instead of 4.

### Set 13 — the floppy A/B, and two open notes closed

Three runs on the IBM 5150 in one sitting, from the `c5f404d` field disks:
`herc.img` (the shipped transfer), `cga.img`, and **`flop1.img`** — the same
kernel with `FLOPPY1=1`, one sector per `int 13h`. The operator left the mouse
alone from before `R` on the first two and moved it continuously through the
third, which is what the new `-- the run --` block was built for and what
makes two of these rows interpretable at all.

**The calibration is the tightest this project has had**, which is what
licenses everything below: against Set 11 on the same machine, `GET_TICKS` and
`GFX_BLIT4 solid` are **identical to the count**, `GFX_FILL 64x64` is 0.2%
apart and `GFX_PIXEL` 2.9%. The two runs being compared for the floppy differ
by **0.13%** on `GFX_PIXEL` and 1.5% on `read 1 sector file`.

#### The per-track batching is SLOWER on the target machine

| | batched (`herc.img`) | one sector a call (`flop1.img`) |
|---|---|---|
| 16 KB read, cold motor | 8.90 s | **7.69 s** |
| 16 KB read, warm | 8.73 s | **7.58 s** |
| a one-sector file | 961 ms | 947 ms |
| throughput | 1,875 B/s | **2,161 B/s** |
| **`boot ticks`** | **715** (39.3 s) | **621** (34.1 s) |

**−13% on the boot and −15% on the file read**, measured two independent
ways in one session. Set 1 predicted the batch at **9x faster**; SPEC.md
§18.91/§18.93 and CLAUDE.md all still carry that number.

The A/B also settles what FIELD-NOTES 7 could not: the multi-sector command
**is** reaching the hardware. If it were being silently decomposed the two
columns would be identical, and they are 94 ticks apart on the boot alone.
Something about a multi-sector `int 13h` on that drive, that controller or
that media costs more than the revolutions it saves, and the emulators cannot
see it because neither models the revolutions in the first place (Set 11).

#### What the floppy SHOULD do, and what DOS gets on the same machine

The A/B says the batching is a loss. The next question is what the *floor*
is, and the arithmetic is not close:

| | bytes/second |
|---|---|
| raw MFM bit rate (250 kbit/s — the Tandon's "32 KB/s") | 31,250 |
| **a whole 9-sector track per revolution (1:1)** | **23,040** |
| ...with a 25 ms step every cylinder | 21,685 |
| **a 2:1 interleave — two revolutions a track** | **11,520** |
| a 3:1 interleave | 7,680 |
| **one sector per revolution** | **2,560** |
| | |
| **DOS 3.3 on this machine, this drive, this media** | **~12,700** |
| os8088, `FLOPPY1=1` | 2,161 |
| os8088, batched | 1,877 |

A 360KB disk turns at 300 RPM, so a revolution is 200 ms and a track holds
4,608 data bytes. Against that, **os8088 catches 0.84 sectors per revolution
unbatched and 0.73 batched** — it is not merely missing the next sector, it
is missing whole turns — while **DOS 3.3 copying 62 KB off the same disk in
about 5 seconds is catching five**, and that figure *includes* a per-file
round trip because of how `COPY` works, so DOS's raw read rate is higher
still.

**That rules out the media and the drive.** Whatever the physical interleave
is, DOS achieves 5 sectors a revolution on it and we achieve 0.84, so the
6x is ours. Set 13's finding that batching makes it *worse* is a second
symptom of the same thing rather than a separate puzzle: if a multi-sector
command were streaming at all, nine sectors in one call could not cost more
than nine calls.

`sysbench` grew a block for exactly this — **raw `int 13h`, called by the
benchmark with no kernel code in the way**, timing one sector, a whole track
in one call, and the same track one call at a time, plus the four bytes of
the diskette parameter table the BIOS is actually using. If `int 13h track,
1 call` comes back near one revolution the hardware streams perfectly and
the fault is entirely in `dsk_xfer`; if it comes back near nine, the BIOS or
the media does not stream and nothing above it can help. Under QEMU it reads
correctly and measures zero, which is the caution block working as intended.

The parameter table is worth a look on its own. QEMU/SeaBIOS reports **EOT
9** (so §18.92's patch is landing), head settle **15 ms**, and **motor start
8** — eighths of a second, so **one full second** before a transfer the BIOS
believes needs the motor started. DOS installs its own table with smaller
values. What that byte reads on the 5150, and whether the BIOS thinks the
motor has stopped between our calls, is now on the report.

#### `GFX_UNLOCK+LOCK` was never the mouse, and is no longer 9x

| | Set 11 (`16844dd`) | now, pointer untouched | now, pointer moved all run |
|---|---|---|---|
| `GFX_UNLOCK+LOCK pair` | **2,241 µs** | **290 µs** | **369 µs** |
| `pointer moved (samples)` | not recorded | **0 of 120** | **64 of 120** |
| `pointer x / y span` | not recorded | **0 / 0** | **706 / 332** |

So the mouse is worth **+27%**, not 9x — and with it demonstrably untouched
the row lands at 290 µs, in line with PCem's 223 and MartyPC's 246. Every
other row moved 0–4.4% between the two builds and `GET_TICKS` did not move at
all, so this is a change in the kernel and not in the machine or the
operator. Two commits between those builds touch that path — SPEC.md
§7.1.4.1 (`cur_lazyend` saving every register) and the COM1/COM2 probe
(§9.5) — and which of them did it is not established. The anomaly is closed;
if it returns, the pointer block now says whether a hand was on the mouse.

#### The per-row fill term, at last, and it lands on the model

The two rows void in Set 11 are repaired and the derived line is the one this
set was sent for:

| | measured | predicted |
|---|---|---|
| `fill ns per row`, Hercules | **176,850** | 177,000 — **0.08% out** |
| `fill ns per row`, CGA | **194,831** | 182,000 — 7% out |
| `fill ns/px 64-box`, Hercules / CGA | 526 / 589 | — |

`GFX_FILL 256x128` is 23,351 µs against `256x1`'s 888, so 127 rows cost
22,463 µs and the per-call floor is what is left. **Use 177,000 ns a scan
line on Hercules**; Part 2's older 177 µs figure was right and is now
measured against its own two-point fit rather than inferred from three sizes.

#### Two things to know before reading any of it

**The hard-disk block reported no volume**, on all three runs. That is
§51.3 working as written and not a fault: a freshly built image carries no
`SYSTEM.CFG`, so no driver is wanted, so the hard disk is never probed. Tick
**Drivers → Hard Disk** in the Control Panel and **close the panel** (§31.8 —
closing is what writes) before a set that wants those rows.

**The reports saved themselves**, which is why there are six files rather
than the three a forgotten `S` would have left.

### Set 14 — the BIOS underneath us, and the floppy question is answered

One `sysbench` run on the IBM 5150, from the `f8e40df` disks. The new block
calls `int 13h` **itself**, with no os8088 code in the path, and three rows
settle six weeks of argument:

| row | measured | revolutions | bytes/second |
|---|---|---|---|
| `int 13h 1 sector` | **199.1 ms** | **1.00** | 2,571 |
| `int 13h track, 1 call` (9 sectors) | **384.5 ms** | **1.92** | **11,985** |
| `int 13h track, 9 calls` | **2,004.8 ms** | **10.02** | 2,298 |
| | | | |
| os8088's own 16 KB read, warm | 8.57 s | 1.34 **per sector** | **1,912** |

A revolution is 200 ms, and every one of those numbers lands on a whole
number of them. Read in order:

- **One sector, repeated, costs exactly one revolution** — which is not a
  fault, it is the definition: the same sector comes round once a turn. It
  also confirms the instrument, because 1.00 is not a number you get by
  accident.
- **A whole track in ONE call costs 1.92 revolutions.** So the media is
  **2:1 interleaved** (4,608 bytes in two turns is 11,520 B/s and we measured
  11,985), and the drive, the controller and the BIOS **stream perfectly
  well** when asked for nine sectors at once.

  > **The interleave half of that is WRONG — see Set 37.** The media is 1:1
  > and the missing revolution is the IBM ROM's own head-settle delay loop,
  > 52.5 ms of `LOOP $` once per `int 13h`. The B/s agreement that seemed to
  > confirm 2:1 is bytes over the *whole call*, overhead included, so it
  > cannot tell the two apart. The rest of the bullet stands: nine sectors in
  > one command does stream.
- **The same nine sectors as nine calls costs 10.02 revolutions**, one per
  sector, because control returns to the caller and the next sector has gone
  past by the time the command is reissued.

**So the ceiling on this machine is 11,985 bytes/second and os8088 achieves
1,912 — a factor of 6.3, and every bit of it ours.** The drive is exonerated,
the controller is exonerated, the media's interleave is exonerated, and so is
the BIOS: `int 13h track, 1 call` *is* our batched read done right, and it is
six times faster than what `dsk_xfer` actually achieves.

The decisive comparison is the last two rows against each other. os8088 costs
**1.34 revolutions per sector** — worse than the 1.00 that nine separate BIOS
calls cost, and nowhere near the 0.21 that one batched call costs. Whatever
`dsk_xfer` is issuing, **it is not reaching the hardware as multi-sector
commands**; SPEC.md §18.91's batching is either not forming the runs it
believes it is, or something between it and the BIOS is decomposing them.
That is now a code question with a number attached, and the next step is to
count what `dsk_xfer` actually issues (the `DISKCNT` knob counts sectors and
would need to count *calls*).

It also explains Set 13 without needing a second mechanism: if the batched
path is issuing per-sector commands anyway, then `FLOPPY1=1` measuring 15%
*faster* is just the batched path's extra arithmetic with none of its
benefit.

#### The parameter table, and the ROM's own values

| | 5150 | QEMU/SeaBIOS |
|---|---|---|
| EOT (§18.92 patches this) | **9** | 9 |
| step rate / head unload | **00CF** | 00AF |
| head settle | **25 ms** | 15 ms |
| motor start | **8** — eighths of a second, so **one full second** | 8 |

The patch is landing. The other three are the IBM ROM's, which is what
§18.92 intends — but `head settle 25 ms` is paid per seek and DOS installs
15, and `motor start` is a **whole second** before any transfer the BIOS
believes needs the motor started. Neither can explain a 6.3x on a read that
never seeks, so they are not the bug; they are worth a look afterwards.

#### Two harness corrections this set forced

**`bios track 1 call B/s` and `bios track 9 calls B/s` read 4x low** in this
set — 2,996 and 574 against the true 11,985 and 2,298. `bl_last` is the total
count for the whole row and the derived rows divided it by *one iteration's*
bytes. Both are recomputable exactly from the `us/op` column, which is
per-iteration and correct: **4,608 / (us/op)**. Fixed.

**And the block hard-froze the machine once**, on the first run after a cold
boot, then ran normally after a reboot. docs/FIELD-NOTES.md 10: a package
cannot make an `int 13h` safe, because the BIOS runs its disk handler and its
IRQ6 nesting on whichever 384-byte task stack is current and the kernel's own
`dsk_xfer` holds `sch_lock` across every call so nothing switches underneath
one. It is kept because it answered the question and the answer was worth
6.3x; nothing shipped may copy it.

### Set 15 — 148 sectors to read 32, and the splitter was never the problem

One `sysbench` run on the 5150 from the `d5a1fc9` `dskdbg.img`, plus a DOS
cross-check on the same machine. The instrumented kernel (SPEC.md §18.94)
answers the question Set 14 left:

| one 16 KB `OSAPI_FILE_READ` | |
|---|---|
| sectors moved | **148** |
| int 13h calls | **34** |
| longest run | **9** |
| controller resets | **0** |
| sectors per call | **4.35** |

**The run splitter works.** 4.35 sectors a call with a longest run of 9 is
not one-per-call, nothing is being retried, and at 252 ms a call every one of
those transfers costs about what the raw `int 13h` rows in the same report
say the BIOS charges (199 ms for one sector, 398 ms for nine). §18.91 is
doing its job.

**We are moving 4.6x the data the file contains.** A 16 KB file is 32
sectors; the read issued 148. That single number is the whole gap:

| | |
|---|---|
| 32 sectors batched 9 to a call | ~4 calls, **1.59 s**, 10,291 B/s |
| measured | 34 calls, **8.57 s**, 1,912 B/s |
| | **5.4x** |

So the floppy problem was never the FDC, the interleave, the batching or the
BIOS — every one of those was measured and cleared — and it is not even the
*call* efficiency. **It is 116 sectors of traffic nobody asked for.**

#### The same binary, the same image, on QEMU

| | 5150 | QEMU |
|---|---|---|
| 16 KB read: sectors / calls | **148 / 34** | **34 / 6** |
| 1-sector read: sectors / calls | — | 3 / 3 |
| `disk_mount` calls in either | — | **0** |

QEMU is very nearly optimal: 32 data sectors plus 2 of directory. So the
extra 116 are **machine-dependent**, which is why no amount of reading the
source found them. The block now measures each operation on its own and
counts `disk_mount` calls inside it, so the next run says whether the
overhead is a remount, the directory walk, or something in the chain walker
that only fires on real geometry.

#### DOS confirms the ceiling, on one file this time

Set 13's DOS figure copied several small files, so it carried a directory
write, a FAT write and a fresh seek each time. Repeated with the single
170 KB contiguous file now on the field disks: **~15 seconds, about 2 of them
with the disk not spinning, and it stopped three times** (a 64 KB buffer,
copied out to the ST-225 between passes).

| | bytes/second |
|---|---|
| DOS, one 170 KB file, spinning time only | **~13,390** |
| `int 13h track, 1 call` from this report | **11,570** |
| 2:1 interleave, by arithmetic | 11,520 |
| os8088 | 1,912 |

Three independent numbers within 16% of each other, and the media is 2:1
interleaved. **11.5–13.4 KB/s is what this drive does**; that is the target.

> **Set 37 overturns the interleave line and keeps the target.** 11,570
> against 11,520 is bytes over the *whole* `int 13h` call, and a quarter of
> that call is the ROM's head-settle delay loop — so 1:1 media plus 52.5 ms
> of BIOS produces the identical figure. The media is 1:1. What the drive
> does is unchanged: 11.5–13.4 KB/s is still the target, because it is
> measured rather than derived.

#### The raw rows repeat, which is what makes them a measurement

Set 14 against Set 15, same machine, different boots:

| | Set 14 | Set 15 | revolutions |
|---|---|---|---|
| `int 13h 1 sector` | 199.106 ms | 199.106 ms | **1.00** |
| `int 13h track, 1 call` | 384.480 ms | 398.211 ms | **1.99** |
| `int 13h track, 9 calls` | 2,004.789 ms | 1,991.057 ms | **9.99** |

Tick quantisation is 54.9 ms and the rows land within one tick of each other
across boots. The two derived `bios ... B/s` rows now read correctly —
**11,570** and **2,314** — after Set 14's 4x correction.

The parameter table repeats exactly too: EOT **9**, step/head unload
**00CF**, head settle **25 ms**, motor start **8** (one second). Stable, the
ROM's, and not the bug.

### Set 16 — the BIOS moves nine sectors and says it moved one

The trace settled it in one run. `sysbench` on the 5150, one 16 KB
`OSAPI_FILE_READ`, every `int 13h` `dsk_xfer` issued, as `lba+run`:

```
    5  1      5  1    254  7    255  6    256  5    257  4    258  3
  259  2    260  1    261  9    262  8    263  7    264  6    265  5
  266  4    267  3    268  2    269  1    270  9    271  8    272  7
  273  6    274  5    275  4    276  3    277  2    278  1    279  7
  280  6    281  5    282  4    283  3    284  2    285  1
```

Two directory reads, then **the LBA advances by one while the run counts
down** — 7,6,5,4,3,2,1 then 9,8,…,1 then 9,8,…,1 then 7,…,1. Thirty-four
calls, a run sum of 148, and **thirty-three distinct LBAs**: nothing is read
twice and nothing is skipped. That shape has exactly one cause.

**`dsk_xfer` asked for nine sectors, the BIOS moved nine, and answered
`AL = 1`.** The code believed it (§18.91's short-count handling), advanced one
sector and re-asked for the other eight — then seven, then six. The data
stayed correct, because the sectors it re-read were sectors it had already
read correctly; `CF` stayed 0 so nothing retried; and the only symptom was
that **every sector cost its own revolution**.

That one fact retires the whole investigation:

| symptom | why |
|---|---|
| 148 sectors requested for a 32-sector file (Set 15) | 32 calls at descending run lengths sum to 148 |
| 1.34 revolutions a sector against the BIOS's 0.21 (Set 14) | 32 calls, each catching one sector |
| **batching measured 15% SLOWER than `FLOPPY1=1` (Set 13)** | **the same call count plus the run arithmetic, for nothing** |
| DOS 6x faster on the same drive and media (Set 13) | DOS trusts `CF` |
| QEMU perfect on the same binary and image (Set 15) | SeaBIOS returns the full count |

Set 13's inversion is the one worth dwelling on. "The batching is slower than
no batching" looked like a fact about floppy hardware and was in fact the
signature of batching that never happened — the run splitter did all its work
and then threw the result away, one sector at a time.

#### The fix is to read the contract

**`CF = 0` is the BIOS saying the whole request completed. `AL` is not.**
`dsk_xfer` now advances by `[dsk_run]`, which is what DOS does and what the
int 13h contract says. `make DISKAL=1` restores the old behaviour for an A/B
on iron.

The old reasoning was sound and is worth keeping in view: a BIOS *may*
terminate a multi-sector read early and report it, and advancing by the
request would then step past a hole and produce a file with a gap and a
shifted tail — intact first sector, so the load succeeds and the package dies
when its code is reached. That case has never been observed here, and
docs/FIELD-NOTES.md 5 already recorded that the short-count fix "changed
nothing" when it landed. It changed something now.

Because that risk is real if the reading is wrong, **`sysbench` verifies the
file it reads**. `BENCH.DAT` is filled with `(i >> 9) & 0xFF`, so every byte
of sector *n* is *n*: a skipped sector shows as a gap (sector *n* holding
*m > n*), a re-read as a repeat, and the row names the first sector that
disagrees and what it found there. A benchmark that got 6x faster and quietly
wrong is the worst available outcome, so the disk says.

#### What to expect

32 sectors in ~4 calls at ~400 ms each: **~1.6 s against 8.4 s**, so roughly
**5x on every load in the system** — the number Set 1 predicted for a
different reason and Set 13 measured as a loss. Under QEMU the change is a
no-op, which is the point: 34 sectors in 6 calls before and after, data check
OK.

### Set 17 — the fix measured: 4.1x on the floppy

One `sysbench` run on the 5150, `herc.img` from the `f9f226c` field build —
the ordinary kernel, not the instrumented one.

| | before (Set 15) | after |
|---|---|---|
| 16 KB read, cold motor | 8.29 s | **2.09 s** |
| 16 KB read, warm | 8.35 s | **2.20 s** |
| **throughput** | 1,912 B/s | **7,457 B/s** |
| | | **3.9x** |

Set 16's reading of the contract was right: `CF = 0` is the BIOS saying the
whole request completed, `AL` is not, and believing `AL` was costing a
revolution a sector. Everything else in the report is unchanged to within a
tick, so this is the transfer and nothing else — `read 1 sector file` is
810 ms both times, because a one-sector read never had a run to lose.

**It is not yet at the ceiling.** 7,457 against the BIOS's own 11,570 for a
whole track in one call is 1.55x still on the table, and the arithmetic says
where: 32 sectors in ~4 calls of ~400 ms is 1.6 s, and we measure 2.09 —
about two extra calls' worth. `dsk_read_chain`'s run coalescing tops out at
the track and the DMA page, and the file's first cluster is rarely
track-aligned, so a 32-sector read is 4 calls only when it starts on a track
boundary and 5 when it does not. That is the next thing to look at, and it is
worth about a second on every large load.

#### The check that licensed it did not run

`sb_verify` — the row that reads `BENCH.DAT` back and confirms every byte of
sector *n* is *n* — was written inside the `DISKCNT=1` instrument block. The
field run booted the **plain** kernel, so the block printed "this kernel
carries no disk instrument" and skipped, and the 4x was taken with the one
check that made it safe switched off. It is called from the floppy block now,
on every kernel, and reads `data check, 32 sectors  OK`.

**A guard that only runs on the build you are not shipping is not a guard.**
The same shape as PERFORMANCE.md Part 6's rule about harness bugs, and it
cost a round trip to a machine that is not in this room.

### Set 18 — the boot is 4x, and a second real machine

Two `sysbench` runs from the `b71f6ca` field build: the 5150 on `herc.img`,
and the **Compaq Portable III** — a new machine, and the first AT-class one
in the register whose numbers are worth keeping.

#### The boot sector's half of Set 16

| | before | after |
|---|---|---|
| **`boot ticks`** | **726** (39.88 s) | **181** (9.94 s) |
| 16 KB read | 8.29 s | 2.09 s |
| | | **4.0x on both** |

`read_run`'s `.done` believed `int 13h`'s `AL` exactly as `dsk_xfer` did, and
the boot is 140 sectors — at a revolution each that is **33 of the 40
seconds**. Set 17 fixed one loop and reported the other unchanged; this is the
other. **A cold boot of this OS on a 4.77 MHz 8088 is now ten seconds.**

And `data check, 32 sectors  OK` on **both** machines — the guard that
licenses trusting `CF` finally ran where it matters. Set 17 took its 4x with
that check switched off by a scoping mistake; it is unconditional now and it
passes on real hardware, on two different BIOSes and two different drives.

#### Compaq Portable III — 286, CGA, 1.2 MB drive

| | |
|---|---|
| `boot ticks` | **154** (8.46 s) |
| 16 KB read, warm | **1.48 s — 11,047 B/s** |
| 16 KB read, cold motor | 3.63 s |
| `read 1 sector file` | 673 ms |
| adapter | CGA 640x200 (the plasma panel) |

**11,047 B/s is 1.48x the 5150's 7,457**, and the mechanism is the drive
rather than the CPU: a 1.2 MB drive spins at **360 RPM**, so a revolution is
166.7 ms against the 5150's 200, and the 32-sector read costs 46.3 ms a
sector — **0.28 revolutions**. That is batching working properly, on media
this drive is only nominally compatible with.

The cold/warm gap is 2.4x here against the 5150's 1.05x, which is the AT
BIOS's media-type detection: a 360 KB disk in a 1.2 MB drive has to be
identified by trying data rates, and that cost is paid once.

Its mouse rows read `mouse found 0`, and that is **not** a fault: there was
no mouse plugged into it. The owner has one serial mouse and it was on the
5150. It looks like §9.5.2's cross-wired IRQ and is the same category of
misreading as taking `No volume at index 2` for a missing hard disk — ask
what was connected.

#### The disk error that would not reproduce

The previous build refused to boot this machine — `os8088: disk error`, the
boot sector's own message. `make BOOTDIAG=1` was built to name the int 13h
status in one boot instead of a three-disk bisect, and the answer was **no
error at all**: the same code on a freshly written disk booted and read
correctly, and the data check passed.

**No code change explains it**, and it is worth saying so rather than
claiming the fix. The boot sector's `.done` change alters *how many* calls
are issued, not whether they succeed, and on a BIOS that reports `AL`
honestly both readings advance correctly. What is left is the disk: **360 KB
media in a 1.2 MB drive is marginal by construction** — 48 tpi tracks under a
96 tpi head — and a rewrite is the ordinary fix. The knob stays, because the
next one may not be marginal media and one boot is cheaper than three.

### The directory sector was read twice (SPEC.md §18.4.3)

Set 18 left 1.55x on the table — 7,457 B/s against the BIOS's own 11,570 —
and §18.94's trace says where a third of it went:

```
    5  1      5  1    254  7    255  6 ...
```

**LBA 5 twice.** `dskw_find` walked the directory and recorded where the
entry was; `dskw_ent_load` then re-read the same sector to copy the 32 bytes
out. Seven call sites, all `call dskw_find` / `jc` / `call dskw_ent_load`.

A re-read of a sector that has just passed the head costs a **whole
revolution** — 199 ms — which is 9.5% of a 16 KB read and **a third of the
cost of opening a small file**, where the whole operation is three sectors.

`dskw_find` copies the entry while the buffer still holds it. Measured under
QEMU, which counts calls exactly even though it cannot time them:

| | before | after |
|---|---|---|
| 16 KB `FILE_READ` | 34 sectors / **6 calls** | 33 / **5** |
| one-sector `FILE_READ` | 3 / **3** | 2 / **2** |

Predicted on the 5150 at 199 ms a call: the 16 KB read **2.09 s → ~1.89 s**
(7,457 → ~8,670 B/s) and a small-file open **810 ms → ~540**, which is the
larger win in practice — every `SYSTEM.CFG` read, every package header check
and every double-click pays it.

What is left after this is structural rather than a bug: the first data run
is short whenever a file's first cluster is not track-aligned (5 sectors of a
9-sector track in the trace above), and a run coalesces only to the track and
the DMA page. Worth knowing before anyone goes looking for another factor of
two — there is not one there.

### Set 19 — the Compaq's disk, and why a BETTER interleave leaves MORE on the table

Two machines, same commit, same 360KB media, `DISKCNT=1` in both (SPEC.md
§18.94.1, so this is an ordinary field disk rather than a special one). The
operator's question was whether the Compaq Portable III's disk section
"paused a moment, and took longer overall than the 5150". **Half right, and
the half that is wrong is the interesting half.**

|                          | IBM 5150 | Compaq Portable III |
|---|---|---|
| drive / revolution       | 360K, 300 RPM, 200 ms | 1.2M, 360 RPM, **167 ms** |
| `int 13h` 1 sector       | 199.1 ms = **0.996 rev** | 164.8 ms = **0.989 rev** |
| `int 13h` track, 1 call  | 384.5 ms = 1.922 rev | 206.0 ms = **1.236 rev** |
| ...as bytes/second       | 11,984 | **22,368** |
| interleave that implies  | 2:1 | ~1:1 |
| 16K read, cold motor     | 1.867 s | **3.570 s** |
| 16K read, warm           | 2.032 s | **1.483 s** |
| 1-sector file open       | 0.604 s | **0.508 s** |
| `floppy bytes/sec`       | 8,062 | **11,047** |
| gap to its own ceiling   | 1.49x | **2.03x** |

**The pause is real and it is the cold-motor row**: 3.570 s against the
5150's 1.867 s, a single `N = 1` measurement that pays spin-up and the first
seek on a drive that was not turning. Everything *after* it is faster on the
Compaq — 16K warm 1.483 s against 2.032, a file open 0.508 against 0.604, and
11,047 bytes/second against 8,062. Summed, the whole disk section is **15.2 s
on the Compaq against 17.5 s on the 5150**, so "took longer overall" is the
impression rather than the measurement, and the cold-motor row is what
produced it.

**`int 13h 1 sector` = one revolution on both machines is the check that
licenses the whole table.** It comes out 0.996 rev at 300 RPM and 0.989 rev
at 360 RPM; read the Compaq against the 300 RPM scale instead and it becomes
0.82 of a revolution, which no drive can do. That is how the drive was
identified as a 360 RPM one from the report alone — and it is why
`sysbench`'s raw-int-13h header, which hard-coded "300 RPM = 200 ms a turn",
now prints both scales and says the 1-sector row is what tells you which.

**Now the finding.** The Compaq's BIOS streams a track at 22,368 B/s where
the 5150's manages 11,984 — 1.87x, because its media is close to 1:1
interleaved where the 5150's is 2:1. os8088 gets 11,047 against 8,062, only
1.37x. So **the faster disk is the one os8088 wastes more of**: 2.03x off its
ceiling against 1.49x.

> **Set 37 changes the CAUSE and not the finding.** Both machines' media is
> 1:1; what differs is the per-call BIOS overhead. Read the two track rows as
> 1.00 revolution of transfer plus the rest: the 5150 spends **0.99 rev** of
> overhead and latency, the Compaq **0.24**. That is what a 52.5 ms delay
> loop on a 4.77 MHz 8088 looks like against the same nominal 25 ms wait on a
> Compaq ROM and a 12 MHz 286 — big enough to overshoot sector 1 and cost a
> whole turn on one machine, small enough to fit the slack on the other. The
> 1.87x, the 1.37x and "the faster disk is the one os8088 wastes more of" are
> all measurements and all stand. The `interleave that implies` row does not.

The mechanism is per-call rotational latency, and both machines pay about the
same number of *milliseconds* for it. A 33-sector read is 5 `int 13h` calls
(1, 6, 9, 9, 8 — identical on both machines, as the trace confirms), and
against each machine's own streaming rate:

|                                | 5150 | Compaq |
|---|---|---|
| 33 sectors if streamed         | 7.04 rev | 4.53 rev |
| measured                       | 10.16 rev | 8.90 rev |
| excess, per call               | 0.62 rev = **124 ms** | 0.87 rev = **145 ms** |

124 ms and 145 ms — a little over half a revolution each, which is exactly
what "the sector went past while os8088 walked the FAT, so wait for it to
come round" costs. It is a **fixed cost in time**, so a drive that streams
1.87x faster loses 1.87x more of its ceiling to it. Nothing about the Compaq
is slow; its ceiling is simply further away.

**What this does and does not license.** It does *not* say there is another
factor of two available: Set 18's coda still stands, in that a run coalesces
only to the track and the DMA page and a file's first cluster is rarely
track-aligned. What it says is that the remaining gap is **per-call latency
rather than per-sector transfer**, and therefore that the lever is the call
*count* — 5 calls for a 32-sector file — and not anything inside a call. It
also warns against a tempting mistake: measuring this on the 5150 alone makes
the gap look like 1.49x and nearly closed, and the same code on a
better-interleaved disk is 2.03x. **A single calibration machine can flatter
a latency bug**, because how much a fixed delay costs depends on how fast the
thing you are delaying would otherwise have gone.

### Set 20 — Tracker's mixer was 45% of the machine, and it is BUS-bound

**How it was found, and the instrument is worth as much as the answer.**
MartyPC's `status` returns `flat_ip`, so sampling it from the host and
bucketing by the nearest preceding label out of the NASM listing **is a
profiler that costs the guest nothing** — no counters, no instrumentation, no
guest cycles, and a sample rate uncorrelated with anything the guest does
because it is driven from outside. `tools/`-side, ~150 samples a second, and
it needs the listing parsed properly: a label line in a NASM listing carries
no address (the address turns up on the next line that emits a byte), and
getting that wrong buckets everything into the nearest *data* label — the
first run of it put 41% of the guest in `mp_ntab`.

Windowed, `BEVERLY.MOD`, XT mode (5,500 Hz, 4 channels), on a cycle-accurate
4.77MHz 8088:

| | % of the whole machine |
|---|---|
| `mp_mixch_xt.addl` — the add-pass inner loop | **31.7%** |
| `mp_mixch_xt.stl` — the store-pass inner loop | **13.5%** |
| the rest of `mp_mixch_xt` (setup, run split, edges) | 6.3% |
| `mp_chupd` | 3.7% |
| everything outside the package (kernel, BIOS, idle) | 35% |

**45% of the machine is in two seven-instruction loops**, which agrees with
the independent measurement that the worker is `[trk_mixing]` for **65% of
wall time** and the windowed display gets **5.8 frames a second against 7.14
rows** (SPEC.md §45.16.5).

**Why it costs what it costs, and this is the general lesson.** The 8088 has
an **8-bit** bus: every byte fetched *or* accessed is 4 clocks, and they
serialise. So the cost of a loop is its BYTE TRAFFIC, instruction bytes and
data bytes together — not its instruction count and not its "complexity".

| | instr | data | |
|---|---|---|---|
| `mov al,[es:si]` | 3 | 1 | the sample; the `26` override is a byte |
| `xlat` | 1 | 1 | the volume table — already no multiply |
| `add [di],al` | 2 | 2 | accumulate: a read AND a write |
| `inc di` | 1 | 0 | |
| `add dx,bp` | 2 | 0 | the fractional accumulator |
| `adc si,[mp_cstepi]` | 4 | 2 | **a loop-INVARIANT memory read** |
| `loop` | 2 | 0 | |
| | **15** | **6** | = 21 bytes = **84 clocks** |

84 × 4 channels × 5,500 Hz = 1.85M clocks/s = **38.7%** of 4.77MHz, against
45.2% profiled with the setup and edges in it. The model is the machine.

**What is actually removable is 3.5 of those 21 bytes.** `adc si, imm16`
patched in place instead of a loop-invariant memory read is −2; unrolling 4x
amortises `loop` to −1.5. That is 84 → 70 clocks, **38.7% → 32.3%** — about
**6 points of the whole machine**, given back to everything, forever. That
was the PREDICTION; the next paragraph is what the machine actually did.

**Measured after: 45.2% → 29.6%, which is 16 points and not 6.** Same
machine, same module, same windowed XT mode, 60-second samples:

| | before | after |
|---|---|---|
| the add-pass inner loop | `.addl` **31.7%** | `.addq1` **20.2%** + `.addl` 0.5% |
| the store-pass inner loop | `.stl` **13.5%** | `.stq` **8.9%** + `.stl` ~0 |
| the rest of `mp_mixch_xt` | 6.3% | 4.7% + `mp_stepi_set` 0.9% |
| outside the package (kernel, BIOS, **idle**) | 42% | **49%** |

The last row is the one that says it is real: nothing else changed, so the
machine got its time back as idle.

**The byte model under-predicted by 10 points, and the reason is worth
keeping.** It priced only bus traffic, which is the right first-order model
on an 8-bit bus and is not the whole cost: `adc si, [disp16]` also pays an
effective-address calculation and the 8086's memory-operand penalty, and
`loop` is 17 clocks *taken* where the model charged it 2 bytes = 8. Both of
those are execution clocks the fetch model cannot see. **A byte-traffic model
is a floor, not an estimate** — when it says an optimisation is worth 6
points, the machine may hand back more, and it will not hand back less.

**Two bugs on the way, both of which measured as successes.** The first is
CLAUDE.md's own warning arriving in person: a stale `cmp byte [mp_first], 0 /
je .addl` left from the pre-unrolled structure sent the **add pass** — 70% of
the work — straight past the unrolled loop to the one-sample-at-a-time
remainder. It assembled, it ran, the output was correct, an amplitude-envelope
comparison against the old build matched on 90.2% of 876 windows, and the
build was 241 bytes bigger for nothing. **Only the profile could see it**, as
`.addl` 25.2% with `.addq1` at zero — the optimisation had kept its shape and
lost its substance. The second: `mp_stepi_set` as a table walk over
`mp_steppatch` profiled at **3.1% of the whole machine** on its own, because
it runs once per channel per chunk. Straight-line `mov [imm16], ax` — the
accumulator-direct form, 3 instruction bytes and a 2-byte write, and no
register but AX, so the three pushes go too — is 200 clocks against ~480, and
it profiles at 0.9%.

**Verified on the running binary rather than by reading it**, because the only
new failure mode an unrolled run split has is dropping or duplicating a
sample. Breakpoints at `mp_mixch_xt` and its `.fin`, walked in alternation:
**58 of 58 calls advanced DI by exactly `[mp_chunk]`**, 15 of them the store
pass and 43 the add pass. And the self-modifying half: **20 of 20 mixes had
all ten patched immediates equal to `[mp_cstepi]`**.

**And that is the honest ceiling: it does not fix windowed Beverly.** 5.8
frames a second becomes roughly 7, against 7.14 rows — better everywhere and
still not enough for a display that has to show every row. The only large
lever left is the SAMPLE RATE, because the work is `channels × rate` and
nothing else: 5,500 → 4,000 Hz is 27% fewer channel-samples. That is a trade
against audio quality, and it is a decision rather than an optimisation.

**That decision has been taken, and the answer is NO.** 4,000 Hz was built
onto the bench build's `K` key and listened to on the field owner's hardware:
*"4,000 Hz sounds terrible."* The option is **closed** — not deferred — so
nothing downstream should re-propose it, and the arithmetic above is kept
only to say what was on offer and what it would have cost. 5,500 Hz is XT
mode's rate and stays. The windowed display's answer is not a cheaper mixer
at all: it is **drawing less**, which is §45.16.6 — the readout is the
position alone, which the machine can always keep up with.

**Three things NOT worth doing, costed and rejected.** Moving the sample to
`DS` to drop the `26` override needs `es: xlat` instead, which is the same
byte back. Transposing the mix to per-sample-across-channels puts the
accumulator in a register and saves the read-modify-write — but four
channels' worth of position, step and table pointer cannot live in an 8086's
registers, so it buys one byte and spends four reloading state. And filling
the buffer with 0x80 to make every channel an add pass costs a whole extra
`rep stosb` pass to save the store pass's two bytes.

### Set 21 — what the sound buffers actually need, sampled from outside the guest

MartyPC, `os8088_5150_sb` (cycle-accurate 4.77MHz 8088, DSP 2.01, CGA), with
the driver's own counters read over the debug connection — **no code in the
guest**, so the measurement costs the machine nothing. `lead = [sbl_total] -
[sbl_consumed]` is the ring lead in bytes; the driver's segment comes out of
`drv_tab` row 0 and its variable offsets out of a `nasm -l` of the driver.

Beverly Hills Cop, XT mode (5,500 Hz), ~1,500 samples over 40 s each:

| Tracker build | ring | top-up target | lead min | median | max | underruns |
|---|---|---|---|---|---|---|
| shipped, windowed | 16KB (8 halves) | 7 | **6.00** | 7.00 | 8.00 | 0 |
| shipped, fullscreen (§53) | 16KB | 7 | **6.00** | 7.00 | 8.00 | 0 |
| `TRK_RING` 8KB, `TRK_PREROLL` 3 | 8KB (4 halves) | 3 | **3.00** | 3.00 | 4.00 | 0 |

Three things follow.

**The steady state needs four halves, not eight.** The worker tops the ring
up to `TRK_RING - TRK_HALF` and the card takes one half per block IRQ, so the
lead simply oscillates about the target; the deepest drain below it in either
mode was **one half**. Fullscreen measuring identical to windowed is
§53.5.1's `FSXW_FRAME` fix holding — that table's `1.0 min` was the bug.

**What sizes the ring is `TRK_PREROLL`, not the lead.** Six halves are staged
before the open, and the open refuses a ring smaller than what is staged
(`cmp cx, ax` / `.e7`), so a straight `TRK_RING` 8192 does not play at all —
it reports *Sound open failed*. Six halves came from a field report of a
hitch ~744 ms into the first play after a load (the old pre-roll of two), so
the 16KB grant is **a field bug fix expressed as a buffer size**, not slack.
The 8KB row above only exists because the pre-roll was given back to get it.

**And the harness could not price the case the cushion is for.** MartyPC was
cycle-accurate and 30x fast on disk when this was written (Set 11), and the
transient a ring absorbs is mostly floppy: one ~12-sector mount at the 5150's
~65 ms/sector is **~780 ms ≈ 2.1 halves** at the XT rate. *Set 37 changed
that half of it* — the floppy turns now and a mount costs real guest time, so
this IS reachable on an IBM-ROM machine, and re-measuring it is open work. Against a 7-half target that is
comfortable and against a 3-half one it is not. So *do not* read the third
row as a licence to shrink the ring — that is a number this instrument is not
entitled to give, and the 5150 is where it would have to come from.

**ModPlug is the divergence SPEC.md §56.1 predicted.** Same 16KB ring, same
2,048-byte halves, and a pre-roll of **two** halves — exactly what Tracker
had before the field report. Unmeasured here, and worth a run on the iron
before anything is concluded about it.

#### Set 21.1 — XT mode confirmed, and where Tracker's grant actually fails

Set 21 asserted "XT mode" from the source. Read off the card instead
(`[sbl_tc]`, the DSP time constant, `TC = 256 - 1e6/rate`): **0x4B → 5,524
Hz** on every 5150 run above, windowed and fullscreen. XT mode is armed by
`OSAPI_CPU_INFO` returning tier 0, so it is a claim about the **CPU**, not
the RAM — every 8088 gets it, the 640KB field machine included.

**A 128KB machine cannot run Tracker at all.** Its region alone is **48KB**
(measured off the claim map, not the 16,480-byte image), against a 36.5KB
heap — the launch fails with *Out of memory* before a window exists. So
"XT mode is every 128KB machine" is true of the *rate* and empty of
Tracker: the smallest machine that runs it is 256KB.

The claim map on `os8088_5150_sb_256k` (164.5KB of heap), with a 75KB module
loaded, is where the interesting failure lives:

```
CLAIM   8.0 KB  the SB DMA buffer (§34.6.1)
CLAIM  75.0 KB  the module
free   11.5 KB  <-- everything the ring grant can come out of
CLAIM  48.0 KB  Tracker's region
CLAIM   6.0 KB  SOUND.DRV's image
```

**The module loads and then Play refuses.** `TRK_RING` is a flat 16,384, the
pool tiers to 8KB out of 11.5, `sbl_grant_alloc` answers err 7, and Tracker
says *Out of memory* over a module whose title is on screen. Reproduced
deliberately: a 2.6KB module plays (largest run 63.5KB), a 98KB one is
honestly refused at load (*Too big for free memory*, ceiling ~86.5KB), and
**67–86KB is the band that loads and cannot play**.

Two fixes, and they are not alternatives:

- **Reserve before sizing.** `trk_needk` is checked against
  `OSAPI_MEM_AVAIL` with nothing held back for the ring, so the load
  succeeds into memory the Play needs. Checking against
  `avail - TRK_RING - a pool floor` moves the refusal to the load, where it
  is honest and cheap. No trade, no field risk.
- **Tier the ring.** 16,384 → 8,192 → 4,096, with `TRK_PREROLL` scaled to
  `ring/half - 1`. This is the one that widens the range rather than just
  reporting it, and it costs the **pre-roll**: 6 halves is 2.23 s at the XT
  rate, 3 halves is 1.12 s, and the field hitch that raised it from 2 landed
  at **744 ms**. 1.12 s is 1.5x a figure known to be too short, which is a
  judgement the iron has to make, not this harness.

And the units are XT mode's own argument for the small ring: 8KB at 5,500 Hz
is **1.49 s**, exactly what 16KB buys at 11,000. A tier-0 machine's rate is
half, so its ring may be half for the same seconds of cushion.

### Set 22 — the disk round on the iron: 10x on a read, and the install measured

One `sysbench` run and one install on the 5150 (`herc.img`, Hercules,
`DISKCNT=1`), after §18.9.2/§18.9.3/§18.95/§18.95.4 and §18.4.3.

#### The read is 10x, and it has passed the BIOS

| 16 KB `FILE_READ` | Set 15 | Set 17 | **now** |
|---|---|---|---|
| cold motor | 8.29 s | 2.09 s | **1.21 s** |
| warm | 8.35 s | 2.20 s | **0.82 s** |
| throughput | 1,912 B/s | 7,457 B/s | **19,883 B/s** |

**2.7x on this round and 10.4x since Set 15** — and the number that matters
more than the ratio: **19,883 B/s against the BIOS's own best**, a whole track
in one `int 13h`, of **11,984**. os8088 now reads its own files 1.66x faster
than the fastest thing the ROM can do with this drive, because §18.95's cache
answers a repeat without a revolution. Set 17's "1.55x still on the table
against 11,570" is spent and then some.

The counter block says how: **one 16 KB read is 18 sectors in 2 `int 13h`**,
both runs of 9, no mounts, no resets — against Set 15's **148 sectors in 34
calls** for the same file. Fourteen of the file's 32 sectors were already in
the cache from the rows above it, which is the feature working rather than a
measurement artefact; the two 9-sector runs are what is left.

**The calibration is unchanged, which is what licenses the comparison.** Raw
`int 13h`: one sector **199 ms** (one 300 RPM revolution exactly), a whole
track in one call **384 ms** = 1.92 revolutions = 11,984 B/s, the same nine
sectors in nine calls **2.005 s**. Set 14 measured 384 ms and 11,985 B/s on
the same machine. The drive, the controller and the interleave have not moved.

**The boot has not moved either** — 180 ticks / 9.886 s against Set 18's 181 /
9.94 s — and should not have: the boot sector's read happens before the kernel
exists, so nothing in this round can reach it.

#### §18.95.2's cursor, priced on the machine it is for

`int 13h` **in a whole 8-entry directory walk: 0**. That is §18.95.2's entire
argument, measured on the iron rather than simulated: there are no revolutions
there for a cursor to save. What is left is CPU, and the field puts it at
**112.01 us per entry skipped** — against MartyPC's 60.11, so the emulator
under-states this by 1.9x and a decision taken on its figure alone would have
been taken on half the real cost. Even so: an 8-entry walk is 37.0 ms and a
perfect cursor 29.3, so the cursor is worth **7.8 ms**, and **55.6 ms** at 32
entries. The recommendation stands.

(The walk row carries `!` — one iteration close to the 55 ms wrap — so read
37 ms as approximate. The slope, taken from two short rows, is not affected.)

#### §18.95.4's capacity is LOWER on the iron: 8, not 12

The cliff is at 10 chunks on the 5150 and at 14 on MartyPC, so the widest
working set kept free is **8** where the emulator said 12. Same compiled
`DSK_RAH_RUNS` = 14, different volume: the field disk's root has 12 entries
against the bench floppy's 7, so resolving `BIGFILE.DAT` by name walks more
directory sectors and those take more slots. The row is documented as a lower
bound on the constant and it behaves like one — **and the gap between the two
machines is the walk's metadata, which is a property of the DISK and not of
the cache.**

#### The install: 46.2 s, and three quarters of it is the floppy

**IT WORKED.** The ST-225 was partitioned, formatted and written by os8088,
and the machine then **booted from it and ran**. That is the first end-to-end
hard-disk install on the hardware SPEC.md §52 was written for, and it is worth
recording separately from the timings: every figure below is measured on an
install whose output is a working system, not on one that merely ran to
completion. It also retires the §52.11.4/§52.11.5/§52.11.6 round — those three
fences were found on an emulator, and the machine agrees.

`INSTBNCH.TXT` off the machine, onto a pristine ST-225 partition:

| | fC | fS | dC | dS | tk |
|---|---:|---:|---:|---:|---:|
| `fmt` | 0 | 0 | 118 | 118 | 43 |
| `sys` | 82 | 715 | 209 | 818 | **768** |
| `app` | 5 | 33 | 6 | 6 | 30 |
| `TOT` | 87 | 748 | 333 | 942 | **841** |

841 ticks is **46.2 s**. Priced against this machine's own measured 384 ms for
a track in one call, `sys`'s **82 floppy calls are ~31.5 s of its 42.2** —
about three quarters — leaving ~10.7 s for 209 device commands, ~51 ms each,
which is what an ST-225 seek-and-write costs.

**The floppy side is already at the ceiling per call**: 715 sectors in 82
calls is **8.72 sectors a call**, within 3% of the nine a track holds. There
is nothing left in coalescing.

**What is left is the sector COUNT**: the files that arrived on C: are about
**290 sectors** of payload and the install read **715**. That is 2.5x, which is
Set 15's shape in a new place — and unlike Set 15 it is not a contract being
misread, because the calls are properly batched. It is the next thing to look
at.

**`fmt` writes one sector per command** — 118 for 118 — which is `hd_fmt`'s
own loop handing `hd_bios_xfer` a sector at a time. On this drive that is 43
ticks, **2.4 s**, so it is real and it is small; it would be the obvious win
on a slower drive and is not the one to spend effort on here.

**`app` did nothing**, and that is the harness rather than the OS: a field disk
carries the benchmarks in its root and has no `APPS` folder, which is what
§52.10.5 keys "this is the apps disk" on. The install is the system disk's
alone, and its 46.2 s is a floor, not the whole job.

#### The correction, and how it was caught

**This set claimed a 2.5x surplus in the install's reads and there is none.**
The error was not in the measurement but in the denominator: a payload guessed
from what lands on C: rather than read off the disk being copied. The lesson
is the one Part 4 keeps restating in other words — *a ratio is only as good as
the quantity underneath it*, and the quantity here was available from one
`os88disk` line that the write-up did not go and look at.

What caught it was §18.94.3's trace, on MartyPC, at no cost to anyone's
morning: the same install there gives **118 calls / 946 sectors** against the
field's **87 / 748** — the emulator copies a second floppy the field run had
no `APPS` folder for — and the distinct-sector count is what settles the
question. That division of labour is worth stating on its own: **counts and
traces on MartyPC, seconds on the 5150**, and a claim that needs both should
not be made from either alone.

### Set 23 — the interior row walk stops banking DI (SPEC.md §5.7.1)

`tests/gfxbench` on MartyPC, all three adapters, the same kernel before and
after the change and nothing else different. Reported by a **forum reader**
(`raphlinus`) reading `gfx_fill`'s `.irow` on GitHub — the loop banked DI
around a `rep stosb` that had already advanced it — which §5.7's own pass had
walked past three times.

| `GFX_*` row, counts | CGA | Hercules | VGA (12h) |
|---|---|---|---|
| `GFX_FILL 64x64` | **−3.26%** | **−4.02%** | **−10.75%** |
| `GFX_FILL 64x64 clipped` | −3.08% | −3.79% | −9.22% |
| `GFX_FILL 256x128` | −2.57% | −2.98% | −5.21% |
| `GFX_FILL_GRAY 64x64` | −3.27% | −4.02% | **−14.75%** |
| `GFX_FILL_PAT 64x64` | −1.76% | −2.24% | −9.04% |
| `GFX_XOR_FILL 64x64` | −3.95% | −4.17% | −5.73% |
| `GFX_FILL 8x8` | **+0.00%** | +0.00% | +0.00% |
| `GFX_FILL 256x1` (ONE row) | −0.09% | −0.78% | +0.00% |
| `fill ns per row` | 187,091 → **182,109** | — | — |

**The last two rows are the result, as much as the first one.** A one-row
fill does not move, because what this removes is per scan LINE and §5.7's
~756 µs floor is per CALL — so the lever is exactly where §11.90/§11.91 said
the money is not, and it is worth having only because a fill is usually tall.
VGA gains 2–4x what the mono adapters do: its interior `rep` covers four
planes at once through Set/Reset, so the loop is short and its overhead a
larger share, where `sw_plane_op` walks a plane with `stosw` and does more
work per turn.

**Two rows moved the wrong way and neither is a regression**, which is worth
recording because both look alarming and both are the instrument. `GFX_BLIT4
4px runs` (+0.99%) and `one full-width row` (+6.67%) are exact multiples of
65,536 and carry gfxbench's own `w` flag — *an iteration LAPPED the counter,
so that row is tick-timed and coarse* — so they moved by one tick, which is
their resolution. And `GFX_UNLOCK+LOCK pair` read −3.27% on CGA and −3.20% on
Hercules against untouched code: **the same kernel measured twice moves it
+3.31%**, because it is the one row whose span cannot be interrupt-free
(`gfx_lock` ends with `sti` by contract). Every other finely-measured row
repeats inside 0.5%, which is what makes the fill column above mean anything.

**Correctness is the byte-identity, not the picture.** A seven-step scripted
session — desktop, a menu HELD open over its save-under, the item picked, a
Disk window, an XOR selection band, that band moved, and a window dragged —
captured through `vram` on the two 1bpp cards (one value per pixel, banks
resolved) and `fbuf` on VGA: **21 of 21 steps, 0 differing pixels.** The
apparatus needed one correction first, and it is Part 4's rule again: a
capture taken mid-repaint reported 31 differing pixels on Hercules, and the
OLD kernel diffed against ITSELF reported the identical 31 in the identical
box. `settle` before each grab; the control is what said which of the two
kernels was lying, and the answer was neither.

**Two more apparatus traps, both found re-running this at the merge onto
`elendilon`, and both worth knowing before trusting any framebuffer diff
here.** `vram` hands back **one value per pixel** with the banks already
resolved — it is not packed — so a bbox computed as though it were reports
an x scaled by 8 and a y eight times too large, which put a menu-bar
difference in the middle of the desktop and sent the first reading of it
looking at the wrong subsystem entirely. And **the menu bar CLOCK is a
difference the kernel is right to make**: with no RTC the fallback starts at
`Jul 04 2026 00:00`, a VGA session runs about 50 s of guest time, and a run
that crosses the minute shows `00:01` against the other's `00:00` — 93
pixels in one 8x8 cell at (624,6), reproducing exactly because it is
systematic rather than random, which is precisely what a real defect looks
like. Crop the cell and read it before believing it.

Cost: `.text` +13 bytes (the per-row saving is 2–4 bytes, the once-per-call
setup 2–9), `KERN_SIZE` unchanged.

### Set 24 — the WRITE priced on both drives, and the append penalty is real

`REPORTS9`: two `sysbench` runs on the 5150, one with `A:` current and one
with `C:` current, both booted from the **ST-225**. Same binary, same session,
so the two write columns differ only in the medium under them. Set 22's
`bl_usfield` wrap is gone from this build — the whole-microsecond field is
nine digits and the append row reads 11.04 s rather than 1.04.

**The boot is 59 ticks / 3,240 ms from the ST-225**, against 181 / 9,941 from
the floppy in the previous round: **3.07x**, and the first figure this project
has for what a hard disk is worth at boot on the target machine.

| | floppy `A:` | ST-225 `C:` |
|---|---|---|
| 16KB read, warm | 768,960 us — **21,307 B/s** | 219,703 us — **74,553 B/s** |
| 16KB read, cold motor | 1,263,292 us | 329,554 us |
| BIOS's own track, 1 call | 398,211 us — 11,570 B/s | (floppy row) |
| one cluster written | 1,263,292 us | 329,554 us |
| create | **32KB** in 4,668,686 us | **128KB** in 1,428,069 us |
| …as sectors / `int 13h` | 73 / 12 (6.08 a call) | 261 / 22 (11.86 a call) |
| replace | skipped: needs 2x free | 1,537,920 us, 265 / 25 |
| append, 8KB chunks | 11,040,070 us, 100 / 33 | 5,437,646 us, 366 / 126 |
| append ÷ create | **2.36x** | **3.81x** |

**A 16KB read is now 1.84x the BIOS's own one-call track read** (21,307 B/s
against 11,570), which is not a paradox and is worth saying plainly: a
`dsk_xfer` run spans the track boundary with the multi-track bit set, so it
gets more than one track's sectors per revolution, where the ROM's single
call stops at EOT. The figure that used to bound us is behind us.

**The append penalty is the whole finding.** The same bytes written as a run
of 8KB chunks instead of one call cost 2.36x on the floppy and 3.81x on the
hard disk, and the split says why: sectors go 73 → 100 (1.37x) and 261 → 366
(1.40x), while `int 13h` calls go 12 → 33 (**2.75x**) and 22 → 126 (**5.7x**).
The extra sectors are the FAT and the directory; the extra *calls* are that
each chunk is a whole §18.4 commit — allocate, flush the FAT, link, flush
again, write the directory sector — and a commit is four small, scattered
transfers that no coalescer can join to anything.

So the lever is **commit once per file, not once per chunk**: hold the FAT
dirty across the run and write the directory entry at the end, which is what
`dskw_write` already does for a whole-file write and what `dskw_append` cannot
do because each call is a complete operation by contract. Nothing here is
implemented; this set is the measurement that says what it would be worth —
**2.4x to 3.8x on every chunked write in the system**, which is the file
manager's copy (§22.5), the installer's big files (§52.10.11) and any package
saving something larger than its buffer.

**The ST-225's own numbers, for the record**: `FILE_DFREE` 315,823 us, a mount
and back 302,091 us, one cluster 329,554 us. And `COMMAND.COM` answers
`FERR_NOENT` — the DOS 3.3 install docs/FIELD-MACHINES.md used to warn about
is gone, overwritten by an os8088 install, so that row measures nothing now
and should be pointed at a file this OS puts there.
### Set 25 — the typeface priced: tallx against the IBM ROM face (SPEC.md §6.2)

`tests/gfxbench` on MartyPC, CGA, a **cycle-accurate 4.77MHz 8088 running the
real IBM 5150 BIOS** (`BIOS_IBM5150_27OCT82_1501476_U33.BIN`, md5
`f453eb2d…`, the ROM MartyPC knows as `ibm5150_82_v4`). Asked because tallx
looks sparser than the ROM face and a blank glyph row is the one thing
`font_char` skips whole — so the question was whether the baked typeface costs
the machine anything.

**Both faces were BAKED for the A/B.** Comparing tallx against a stock kernel
would compare two different binaries — the ROM probe is assembled in one and
not the other — so the ROM face was extracted from the U33 image at
`F000:FA6E` and built as a `.f8` too. The two kernels are **85,384 bytes each
and differ in 395 bytes, all of them inside the 760-byte glyph table**; the
guest's live `font_glyphs` confirms it (the ROM build reads **760/760
identical to the ROM**, the tallx build 365/760). Every non-text `gfxbench`
row agrees to ±10 counts in ~200,000 — 0.005%, which is the noise floor and
also the proof that nothing but the glyphs moved.

| `gfxbench` row | IBM ROM | tallx | delta |
|---|---|---|---|
| `FONT_CHAR one cell` (`'W'`) | 895.46 µs | 880.17 µs | **−1.71%** |
| `FONT_STR 10 aligned` | 8,403.00 µs | 8,297.39 µs | **−1.26%** |
| `PAIR 10 aligned` | 10,152.95 µs | 10,047.35 µs | −1.04% |
| **`FONT_RUN 10 aligned`** | 8,879.66 µs | 8,880.01 µs | **+0.00%** (+5 counts) |
| `PAIR 10 skewed 5` | 10,659.09 µs | 10,433.22 µs | −2.12% |
| `FONT_RUN 10 skewed` | 10,840.54 µs | 10,618.65 µs | −2.05% |
| `FONT_WIDTH 10` | 217.91 µs | 217.91 µs | +0.00% |
| `boot ticks` / `kernel span KB` | 60 / 94 | 60 / 94 | **identical** |

**tallx is the CHEAPER face, and the direction was the surprise** — it has
**32.0% blank rows against the ROM's 25.3%**. It is **rows and never
columns**: `or ah, ah / jz` is the renderer's only content-dependent branch,
and a row is a whole byte whatever is in it.

**`FONT_RUN` aligned at +0.00% is the result, as much as the first row.** The
fast path (SPEC.md §6.1, mono, `x & 7 == 0`) is branch-free — the cell owns
its framebuffer byte, so it *stores* every row whether the glyph set any bits
or not. A face's ink costs exactly nothing there, and that is the path every
hot incremental redraw in the tree was moved to (§12.9's menu bar, §22.11's
scroll, §27.2's Note Pad row, §11.94's `WF_SNAP` consumers). **Skewed, there
is no fast path** — `font_run` falls back to the pair — so it becomes
content-dependent again *and* picks up a second term: the low `x & 7` bits of
a row spill into a second byte, which is the one place a face's COLUMNS cost
anything and is what §6.1.4's blank column 7 is about. Predicted −0.62 spill
writes a cell at `x & 7 = 5`, measured as the skewed delta being twice the
aligned one.

**The model predicts the measurement from the glyphs alone**, which is what
makes `tools/os88fontcost.py` worth having: the bench string `'C-2 01 A0F'`
differs by 7 drawn rows, ×81.0 clocks (Part 9's five-instruction step) = 118.8
µs predicted against **105.61 µs measured**; `'W'` differs by one row, 17.0 µs
predicted against **15.29 µs**. Inverted, the measurement prices **one drawn
row at 15.09 µs** on this CGA — the same number from the other end, the gap
being that a *skipped* row still pays its own load, test and branch.

**And the honest figure for a session is HALF the bench's.** `'C-2 01 A0F'`
is uppercase-and-digit heavy, which is exactly where tallx wins: its capitals
are **6 rows against the ROM's 7**, and so are its digits. **Lowercase is a
wash** — 5.77 rows against 5.81 — because tallx spends on a 5-row x-height
what it saves on cap height. Weighted by os8088's own 29,082 characters of UI
text, which is mostly lowercase, the face is **4.557 rows/glyph against 4.815,
so −0.46% of an 840 µs cell**. Against a 2.50 s page of text that is 11 ms.

**Nothing else moved.** Identical `boot ticks`, identical `kernel span`,
identical `KERNEL.SYS` sector count — the glyph table is 760 bytes either way,
so a face costs the same disk, the same RAM and the same boot on any machine.

**What could NOT be measured, and it is worth knowing why.** An end-to-end UI
operation cannot see this at all: opening a Disk window (~40 `font_str` calls)
measured **18.29 s and 20.97 s on two trials of the SAME kernel**, a 15%
spread against a 0.5% effect — the floppy mount dominates it, and at the time
MartyPC was not disk-accurate either (Set 11; it is, since Set 37 — but a
mount dominating a 0.5% effect is a fact about the operation, not the
instrument, so the conclusion is unchanged). A per-primitive harness with the interrupts off
is the only instrument with the resolution, which is what `gfxbench` is for.

### Set 26 — `font_run`'s compose, and the blank-row skip that does not transfer (SPEC.md §6.1.5)

Asked directly, after Set 25: `font_char` skips a blank glyph row, so can
`font_run`?

**No, and the reason is what `font_run` IS.** It is *opaque* — the cell owns
its framebuffer byte, so a blank glyph row is still **painted**, with the
background. There is no write to skip. What could be skipped is the compose
arithmetic, guarded by `or al, al` + `jz`: four bytes on every row to save
eleven on the ~30% of rows that are blank, plus a taken branch's prefetch
flush, on the innermost loop of every string the slow machines draw.
Break-even at best.

**The compose itself was the thing to fix, and §6.1 had already noticed it
without the code taking it** — "which on mono reduces to the glyph or its
complement". `(glyph & ink) | (~glyph & background)` is
`(glyph & (ink ^ background)) ^ background`, both terms constant per plane; in
CL and CH a row becomes a load, an `and`, an `xor` and a store.

| `gfxbench` row, CGA | baseline | hoisted | delta |
|---|---|---|---|
| **`FONT_RUN` 10 aligned** | 8,879.59 µs | 7,898.60 µs | **−11.05%** |
| `FONT_CHAR` one cell | 895.44 | 895.27 | −0.02% |
| `FONT_STR` 10 aligned | 8,402.93 | 8,401.88 | −0.01% |
| `PAIR` 10 aligned | 10,152.88 | 10,151.83 | −0.01% |
| `FONT_RUN` 10 skewed 5 | 10,839.77 | 10,840.26 | +0.00% |
| `PAIR` 10 skewed 5 | 10,658.81 | 10,659.02 | +0.00% |
| `GFX_PIXEL` · `GFX_FILL 64x64` · `GFX_FILL 8x8` | — | — | +0.00% |

**The unmoved rows are the result as much as the first one.** Skewed is
+0.00% because an unaligned run never reaches `font_run_cell` at all (§6.1's
gate), and `FONT_CHAR`/`FONT_STR` are untouched code — so the change landed
exactly where it was aimed and nowhere else. Cost: `.text` **−12** bytes,
`.bss` **−2**.

**Byte-for-byte on both mono adapters**, a scripted desktop → chip menu →
Disk-window session through each kernel: **Hercules 0 differing pixels of
250,560 on all three screens**, CGA 0 on two.

**The third CGA screen reported 31 differing pixels and is Set 23's trap, not
a defect.** The bbox was x 624..630, y 6..12 — *one 8x8 cell*, which is the
menu bar clock: with no RTC the fallback starts at `Jul 04 2026 00:00` and a
run crossing the minute reads `00:01`. Cropped and read as pixels rather than
believed, the baseline's last digit is `0` and the other's is `1`. Masking
that field, every screen is 0 of 128,000. **A systematic, reproducible
difference in one cell looks exactly like a real bug** — read it before
reporting it.

**What is left is bigger than what was taken, and it is NOT measured.**
`font_run_cell` runs the whole prologue **per cell** — two edge compares, the
clip test, the glyph address, `gfx_rowbase`, `font_ink` *twice* (each a
further near call) and the plane setup — and across a run those all produce
the same answers, because a run shares its y and both its colours and differs
only by one byte of DI per cell. Priced against this measurement: a cell of an
aligned run is ~888 µs of which the eight-row loop is ~270, so **~70% of
`FONT_RUN` is a prologue a run could pay once**. Near `call`+`ret` alone is
11.0–11.5 µs before any body (Part 9's table), so the ceiling is real — but so
is the restructuring, and this figure is inferred rather than measured.

### Set 27 — the run pays once: `FONT_RUN` is 1.86x (SPEC.md §6.1.6)

Set 26 ended by naming what it had not taken: `font_run_cell` ran the whole
prologue **per cell**, for values a RUN shares. This is that, measured.

A run is ONE y, ONE pair of colours and a column that advances by one byte a
cell — and the cell body was calling **`gfx_rowbase`**, whose 16-bit `MUL` an
8088 charges ~120 clocks for, and **`font_ink` twice**, per cell. Ten cells
paid ten row bases and twenty ink reductions to draw one word. All of it moved
up into `font_run_x`; `DI` then holds the run's first byte and the cell loop
does `inc di`.

**The plane loop went with it** — it walked `[vid_planes]`, 4 or 1, but the
path is gated on `[vid_mono]` three instructions above the cell loop, so the
4-plane walk could never execute. With one plane there is nothing to restart,
which retires `[font_rn_si]`, `[font_rn_di]`, `[font_rn_fs]` and
`[font_rn_bs]` as well.

| `gfxbench` row, CGA | original | §6.1.5 | §6.1.6 | vs original |
|---|---|---|---|---|
| **`FONT_RUN` 10 aligned** | 8,879.59 µs | 7,898.60 | **4,785.69** | **−46.10%, 1.86x** |
| `FONT_CHAR` one cell | 895.44 | 895.27 | 895.50 | +0.01% |
| `FONT_STR` 10 aligned | 8,402.93 | 8,401.88 | 8,402.93 | +0.00% |
| `PAIR` 10 aligned | 10,152.88 | 10,151.83 | 10,152.88 | +0.00% |
| `FONT_RUN` 10 skewed 5 | 10,839.77 | 10,840.26 | 10,840.47 | +0.01% |
| `PAIR` 10 skewed 5 | 10,658.81 | 10,659.02 | 10,659.02 | +0.00% |
| `GFX_PIXEL` · `GFX_FILL` 8x8 / 64x64 · `GFX_SCROLL` | — | — | — | ±0.01% |

Cost across both changes: `.text` 54,597 → **54,540 (−57)**, `.bss` 4,736 →
**4,730 (−6)**. **Byte-for-byte identical to the ORIGINAL
kernel** — the pre-§6.1.5 one, not the intermediate — over a scripted
desktop → chip-menu → Disk-window session: CGA 0 differing pixels of 128,000
on all three screens, Hercules 0 of 250,560 on all three. (The Disk window's
31-pixel clock cell is Set 26's documented trap again.)

**One real hole was found and closed before it shipped, and it is the reason
to distrust a lockstep.** `DI` tracks x by `inc di`, and `(x+8)>>3 ==
(x>>3)+1` holds for every x **except across the 16-bit wrap** — so a run at a
NEGATIVE x (0xFFF0 = −16, which is byte-aligned and therefore takes the fast
path) skips two cells on the unsigned edge test, wraps to x = 0, and then
draws at `DI` = 0x2000 past where it belongs: a word rendered 8KB into the
framebuffer. The old code recomputed `DI` per cell and could not have it. The
guard is one compare per run — a run STARTING off screen goes per cell
(§6.1.2's path, which recomputes both) — and it costs 9.85 µs on a ten-cell
run, 0.2%. **It was found by arithmetic, not by a test**: every screen in the
pixel gate passed before and after, because nothing in this tree draws text at
a negative x today.

**What is left, and it is NOT measured.** The row loop is now ~70% of a cell,
and **44% of the row body is the banked-row advance** — `add di,
[cs:vid_rowadd]` + `test di, [cs:vid_wrapbit]` + `jz`, 12 of 27 bytes, paid 8
times per CELL. A run's cells are contiguous bytes *within* a row, so a
ROW-MAJOR walk would pay it 8 times per RUN instead, and would open `rep
stosb` for repeated glyphs — which §27.2's space-padding idiom makes common,
since there the padding IS the erase. It needs a per-run array of glyph
pointers (80 cells × 2 bytes of `.bss`) or 8x the glyph-address lookups, so it
is a real trade rather than a free one.

**docs/plans/LAST-DROP-PERF.md carries the rejected one in full** — the patch, the
figures, the price and what would have to change for the answer to flip — so
the next session that has this idea can read it instead of building it.

### Set 28 — the run is drawn a ROW at a time: `FONT_RUN` is 2.84x (SPEC.md §6.1.7)

Set 27 named what it had left: the row body was 27 bytes of which **12 were the
banked-row advance**, paid eight times per CELL. But the cells of an aligned run
are consecutive bytes *within a row*, so that advance belongs to the row.

`font_run_x` is two passes now. Pass 1 walks the string once into
`font_rn_tab` — a glyph pointer per cell, stopping at the first cell past
`[vid_cwm8]`, so the drawn cells are a *prefix* and therefore contiguous. Pass
2 runs eight times, once per glyph row, each a `lodsw`/`stosb` walk of the whole
run with `gfx_nextrow` paid **once at the end of it**.

**The table is what frees `ES`**, which is the part that is not obvious: `ES`
holds the caller's *string* right up to the end of pass 1 (`font_run` is an X
stub — the string is in the package's segment), so a cell-major loop has to
reload it per cell to reach the framebuffer. Once the string has been read,
`ES:DI` is the framebuffer for the whole run and the masks sit in `DX` for all
eight passes.

| `gfxbench` row, CGA | original | §6.1.6 | §6.1.7 | vs §6.1.6 | vs original |
|---|---|---|---|---|---|
| **`FONT_RUN` 10 aligned** | 8,879.59 µs | 4,785.69 | **3,126.81** | **−34.66%** | **−64.79%, 2.84x** |
| `FONT_CHAR` one cell | 895.44 | 895.50 | 895.27 | −0.03% | −0.02% |
| `FONT_STR` 10 aligned | 8,402.93 | 8,402.93 | 8,402.93 | +0.00% | +0.00% |
| `PAIR` 10 aligned | 10,152.88 | 10,152.88 | 10,151.83 | −0.01% | −0.01% |
| `FONT_RUN` 10 skewed 5 | 10,839.77 | 10,840.47 | 10,843.40 | +0.03% | +0.03% |
| `GFX_PIXEL` · `GFX_FILL` · `GFX_SCROLL` | — | — | — | +0.00% | ±0.00% |

**Cost, and this one is NOT free.** `.text` **+137** and `.bss` **+176** against
the pre-§6.1.5 baseline — the 180-byte table plus its count — and **the image
rung CROSSED**: `KERN_SIZE` 95,744 → 96,256, spare 2,560 → **2,048, four
steps**, which is the standard this tree keeps. That was authorised in advance
for this path specifically. The three changes together are net **+137 `.text`**
for **2.84x**.

**Three bounds hold it up and each is a correctness argument.** A **clip
region** makes cells individually refusable and one rejected in the middle
breaks the run into pieces `stosb` cannot walk — so an armed region costs one
`wm_clip_test` over the whole run and a **cut** run goes per cell (§6.1.2's
path). **Table overflow** cannot happen while `FONT_RN_MAX` = 90 covers
`vid_w / 8`, and falls back anyway. And **`BP` carries the glyph row**, so
`font_run_x` saves it — §7.1.4.1 is what forgetting costs.

**Verified against the ORIGINAL kernel**, three screens on each mono adapter,
with a partly-occluded Task Manager behind the Disk window so the clip-region
fallback is exercised too: **0 differing pixels** on four of six screens, and
on the other two the difference is **8 pixels in one cell — and it is TRUE.**
The Disk window reads `Free 248K` where the old kernel read `Free 249K`,
because a kernel 512 bytes bigger takes one more 1 KB cluster: read out of the
two images' FATs independently, 249 free clusters against 248. Set 26's clock
cell was the same lesson and this is the second instance — **a systematic
difference in one glyph cell is what BOTH a real defect and a correctly
reported fact look like.** Read the cell.

**What is left.** The inner loop is 14 bytes — `lodsw`, `xchg`, `add bx,bp`,
`mov al,[ss:bx]`, `and`, `xor`, `stosb`, `loop`. Unrolling the eight row passes
would make the row a disp8 on the glyph fetch and retire `BP` and the `add`,
taking it to ~12; it costs ~240 bytes of `.text`, which is another rung, and at
that point the fetch is nearly all of it. A `rep stosb` for a run of identical
glyph rows (a span of spaces, which §27.2's padding makes common) is the other
candidate and needs a compare per cell to find the span.

### Set 29 — Set 28's two candidates, measured: one rejected, one kept

Set 28 named two and measured neither. Both were built against the same kernel
and run on the same machine — and **`gfxbench` had to grow two rows first**,
because the existing one could not have answered the second question:
`C-2 01 A0F` has no adjacent repeat, so a span optimisation measures as exactly
nothing on it, while the text this system actually draws is padded on purpose.
`FONT_RUN 20 text` and `FONT_RUN 20 padded` are the same LENGTH and differ only
in content.

**The baseline decomposes, which is what makes the rest readable**: 10 cells at
3,131.77 µs and 20 at 5,394.84 µs, so **~872 µs is fixed per run and ~226 µs is
per cell**. And `20 text` against `20 padded` is **0.02%** — content was free
before any of this.

| `gfxbench` row, CGA | baseline | A unrolled | B span |
|---|---|---|---|
| `FONT_RUN 10 aligned` | 3,131.77 µs | **−4.74%** | +1.44% |
| `FONT_RUN 20 text` | 5,394.84 | **−4.44%** | +0.84% |
| `FONT_RUN 20 padded` | 5,393.73 | −4.44% | **−31.33%** |
| `FONT_CHAR` · `FONT_STR` · `PAIR` · skewed · every `GFX_*` | — | ±0.01% | ±0.03% |

**A — unrolling the eight row passes: REJECTED.** The bar it was given was 5%
and it returns **4.74%**, for **+267 bytes of `.text`** (against the ~240
estimated) and a CROSSED rung — spare 2,048 → 1,536, three steps, under the
four this tree keeps. Two things make it a clearer no than the headline
suggests. The disp8 saves **one** byte a cell-row, not two: `mov al,[ss:bx+r]`
is 4 bytes where `add bx,bp` + `mov al,[ss:bx]` is 5. And **it gets worse as
runs get longer**, which is the direction real text goes — solving the two rows
gives a **fixed** saving of 57.5 µs (the row counter, once a run) and **9.1 µs
a cell**, so the percentage falls as the per-cell term dominates.

**B — the trailing span as one `rep stosb`: KEPT.** +138 bytes of `.text`, +4
of `.bss`. It is a trade and both halves are real: −31.3%
on a padded run, **+1.4% on a run with no span**, which is the fixed cost of
deciding. Framebuffer **byte-identical** to the shipped kernel on both mono
adapters.

**The first version cost +3.06% on unpadded runs and the fix is the general
lesson**: it tested for a span *per row*, and a span is a property of the RUN —
so every unpadded run answered the same question eight times. Moving the branch
to `.rm` took it to +1.50%. A second refinement, gating the backward search on
the last two entries matching, took it only to +1.44% — **the diagnosis there
was wrong**: what remains is not the search but the ~45 µs of *deciding at all*,
and that is why the first fix was worth 1.5 points and the second 0.06.

**How much of a real session HAS a span, measured rather than argued.** Four
counters in a scratch kernel, two scripted sessions: **34%** of the cells
`font_run` drew were inside a span (42 of 124), and **28%** in the other (53 of
187); half the runs had one.

**The probe also produced a claim that was WRONG, and correcting it is worth
more than the original number.** In a 40-second session with the Task Manager
open, unoccluded and refreshing, `font_run` was called **four times** — from
which this entry first concluded that `FONT_RUN` is a burst cost that an idle
system barely pays. **That generalises from the single most change-gated
consumer in the tree.** §28 is the app that had `tm_rowok`, `tm_chunksum` and
the per-chunk cell walk built for it precisely so that a refresh which changes
nothing draws nothing; measuring text frequency with it is measuring how well
§28 was optimised, not how often os8088 draws text.

**The survey says the opposite.** Of fifteen shipped packages, **nine call
`OSAPI_FONT_STR` and never `FONT_RUN` at all** — Paint, ArtfulType, Solitaire,
Arkanoid, Fractal, Recorder, Piano, Minesweeper, Tamegram — so most of the
system's text does not reach this path yet, and the apps that *have* converted
are the ones that draw **long runs continuously while the user works**: Note
Pad's `np_rflush` letters a row space-padded to the whole band (§27.2),
Tracker's `tui_str` draws the FT2 screen, ModPlug composes four LCD lines an
18 Hz frame (§56.12).

So the right reading of Sets 25–28 is the reverse of the first one: **the 2.84x
lands on the paths that are least gated and longest-running**, and §6.1.8's
span is worth having for the same reason — a padded Note Pad row is exactly the
shape it collapses. The Task Manager is the one consumer that had already
solved the problem a different way.

### Set 30 — the raise cache's restore, and the sub-rect that halves it (SPEC.md §5.8/§11.96.6)

REDRAW-SPEC Part 3 left one instruction for whoever picked it up: *do not spend
the sub-rect work on the strength of the 644 → 215 ms figure — that is the
cache's win and it is already banked. Measure the restore itself first.* So this
set starts there, and the measurement is three exec breakpoints inside one
`wm_draw_win` on a cycle-accurate 5150/CGA, with `cycles` read at each.

A 318×136 Disk window content, raised with its cache live:

| span | cycles | ms |
|---|---|---|
| `wm_draw_win` → `wm_su_try` (all the chrome: frame, shadow, title bar) | 233,108 | 48.84 |
| `wm_su_try` → `gfx_restore` (`wm_su_ck` + `wm_su_edge`, the edge merge) | 86,962 | **18.22** |
| `gfx_restore` → `wm_grow_paint` (the blit) | 141,465 | **29.64** |

So the restore is **47.86 ms** against 48.84 for everything around it — the
blit is not a rounding error on a raise, and the **edge merge is 38% of it**,
which nothing had priced before.

**What the sub-rect is worth, on the case it is for.** Two Disk windows, the
front one dragged clear and then dragged *away* so it genuinely uncovers an L
(dragged the other way, §11.91.2 marks nothing at all and the whole question
does not arise). Same session, same machine, breakpoints on `gfx_restore` and
`gfx_sub_off`, which bracket the blit:

| build | rect restored | cycles | ms |
|---|---|---|---|
| whole content | (111,38,428,173) — 41 B/row × 136 | 146,212 | 30.63 |
| sub-rect | (216,80,428,173) — 27 B/row × 94 | 72,860 | **15.27** |

**2.01x**, against 2.20x predicted by the byte counts — the difference is the
per-row overhead the narrower band still pays 94 times.

**The dock strip cost 1.4x of that on its own, and finding out was the whole
lesson.** The first version folded the strip into the shared painted rect
whenever `dock_paint` had drawn, and the strip is *full width*, so every
window's owed rect became full width — including a window nowhere near the
dock. Measured: 21.28 ms rather than 15.27, a 41-byte row where 27 would do.
The marking pass one screen up had already got this right (`.mnodock` tests
each window's own `y+h`), and `wm_su_owed` follows it. **A term that is only
true of some windows does not belong in a rect they all share** — §26.3's
phantom drive-zone columns are the same mistake, and this is the second time
the answer has been "ask per window".

**What is NOT measured here, and should be next**: the 18.22 ms edge merge is
still done over the *whole* banked rect's rows even when the restore is a
94-row band, because `wm_su_edge` walks the buffer with one stride and bounding
it to the sub-rect's rows needs the two-level walk the plane skip implies. That
is the larger of the two remaining halves — bigger than what the blit has left
to give. **Set 31 is that, done.**

### Set 31 — the edge merge bounded to the rect being restored (SPEC.md §11.96.8)

Set 30 halved the blit and named what it had left alone: `wm_su_edge`, walking
the whole banked rect however small a strip the restore put back. Same machine
(cycle-accurate 5150/CGA), same session, same drag — the two Disk windows with
the front one dragged *away* so it genuinely uncovers — and the span is
`wm_su_try` → `gfx_restore`, which is `wm_su_ck` plus the merge:

| build | cycles | ms |
|---|---|---|
| the whole banked rect (136 rows, both columns) | 88,736 | 18.59 |
| bounded to the restored rect | 38,596 | **8.09** |

**2.30x**, and the blit beside it is unchanged at 15.27 ms, which is the check
that the two halves are independent. So one restore on this drag:

| | edge | blit | restore |
|---|---|---|---|
| before the round | 18.59 | 30.63 | 49.22 ms |
| after §11.96.6 | 18.59 | 15.27 | 33.86 ms |
| after §11.96.8 | **8.09** | 15.27 | **23.36 ms** |

**2.11x on the restore**, from two changes that are each provably the same
pixels.

**Two things in the 2.30x are not the row count**, and they are worth separating
because the second is free where the first is not. The rows walked drop 136 → 94
(a 1.45x), and the **left edge column is not merged at all**: this restore's
`x1` is 216, which is byte column 27 against the banked rect's 13, so there is
no overhang on that side to repair — those pixels are the window's own content,
which the pass did not paint, so the cache and the screen already agree. A
sub-rect in the middle of a window does *no* edge work whatever its height. That
is the half of the win the row bound alone would not have found, and it is why
the figure beats the 1.45x the geometry suggests.

**What is left of the restore is now the blit again**, 15.27 against 8.09 — and
there is no obvious next cut in it: it is `rep movsb` over exactly the bytes that
changed, at 27 bytes a row for 94 rows, and the per-row overhead is the row loop
the two renderers already share with the cursor.

### Set 32 — Paint's repaint with a PICTURE in it: blank was the very cheap case

Set 30's Paint figures were taken on a **blank** canvas, and that turns out to
be the wrong end of a 41x range. Same machine (cycle-accurate 5150/CGA), same
window, same cover-and-raise — the only difference is what is in the canvas. The
picture arrives by **double-clicking it**: `assoc.inc` ships `BMP` → PAINT, so
§54.5's launch-with-a-document path loads it with no file dialog to drive.

| canvas | runs/row | the canvas blit |
|---|---|---|
| blank (one run a row) | 1 | **211 ms** |
| a textured 492×133 16-colour BMP | 84.9 | **8,670 ms** |

**8.7 seconds**, and the model holds: 11,298 runs at ~0.77 ms each against
`pt_blit`'s own quoted ~0.5 ms per `gfx_hline`, the balance being the 4bpp source
scan. A picture with ~30 runs a row — an ordinary drawing rather than this
deliberately noisy one — lands near the three seconds the field reports.

**What this settles about `WF_SAVEU` for Paint, which is the opposite of the
guess on record.** "Paint is already drawing a blit, so a restore cannot be
faster" is false by two orders of magnitude, because the two are not the same
kind of operation: `gfx_blit4` costs **per RUN** (a `gfx_hline` per run, ~756 µs
of arriving each, §5.7), while `gfx_restore` is a flat `rep movsb` with no
per-run cost at all. Priced per byte off Set 30 and this set:

| | bytes moved | ms | per byte |
|---|---|---|---|
| `gfx_restore`, whole content (Set 30) | 5,576 | 30.63 | **5.5 µs** |
| `gfx_blit4`, textured canvas | ~35,600 | 8,670 | **244 µs** |

So a raise cache over Paint's content would be ~9 KB and ~50 ms on a 1bpp
adapter against 8,670 — **170x** — and ~36 KB and ~200 ms on VGA, 43x.

**The objection that survives is memory, and it is adapter-shaped.** `wm_su_kb`'s
`(bpr + 2) × rows × planes`: Paint's stock content on CGA/Hercules is ~9 KB, on
VGA ~36 KB, and a window grown to most of a 640×480 screen is ~150 KB. Paint
itself already holds canvas + undo + clipboard, ~127 KB at stock size — so on a
**256 KB machine** (heap ≈ 160 KB after the kernel) there is no room for the VGA
figure and only just room for the 1bpp one, and the claim being purgeable
(§50.6) means it is simply refused rather than damaging. The cache is therefore
a **640 KB-machine** optimisation on VGA and a marginal one on the machines this
project is calibrated against.

**Which is why drawing LESS of the canvas beats caching it, and composes with
everything.** The blit is linear in the runs it covers, so a repaint that owes
10% of the canvas costs ~10% of 8,670 ms — about **0.9 s** — at **no memory cost
at all**, on every adapter and every machine size. That is a bigger win than the
cache can give on a 256 KB machine and it stacks with the cache where the cache
fits. §11.90's unconditional white fill is what stands in front of it.

**And two smaller things this run recorded**: the repaint issues **two**
`wm_draw_win` passes for Paint's window (a 376 ms one that draws no canvas, then
the 8,670 ms one), which is the `[pt_apend]` deferred-resize path calling
`OSAPI_WM_FRONT` from inside `W_PAINT` and is worth its own look — **and that is
WRONG, see Set 40**: it is one pass, and the two hits were `pt_growbox` and
`wm_draw_win`'s own `.growbox`, the 376 ms in front of the first being the
palette, strip and divider this very table names; and the
~376 ms of palette, colour strip and divider is **small in area** — a narrow
left-hand column — so it is the part a cache would hold for about 1 KB.

### Set 33 — the white fill measured as a PICTURE, not as work (SPEC.md §11.90.1)

`wm_draw_win`'s fill is one `gfx_fill` — ~24 ms on a Disk-window-sized content —
so as *work* there is nothing here. As a *picture* it is PERFORMANCE.md Part 1's
double draw in its purest form, and the gap between its two layers is however
long `W_PAINT` takes. Sampled on a cycle-accurate 5150/CGA over a Paint raise
with Set 32's textured bitmap, an interior box of the canvas:

| | the sample box |
|---|---|
| the kernel fills (before) | **fully white from +350 ms to +2,967 ms — 2,617 ms** |
| `WF_OWNBG` (after) | **never blank**: peak whiteness 0.818, never uniform |

**The 2,617 ms is the BOX's figure and not the window's.** `pt_blit` works down
the canvas in bands, so a given row is white from the fill until the blit reaches
it: the box sampled here is in the upper middle and clears at 2.6 s, and the
bottom rows stay white for the whole 8,670 ms. Which is the shape of the defect —
the user watches their picture vanish and then wipe back down the screen.

**So the flag's value is not the 24 ms and quoting it that way would be
misleading.** It is that a repaint stops being visible as a blank-then-fill. The
same argument applies to every window whose `W_PAINT` is slow, and to none whose
`W_PAINT` is fast — which is why it is opt-in per window rather than a default
(§11.90.1).

Verified against a build that still gets the fill: **0 differing pixels** on CGA,
Hercules and VGA mode 12h across cover / raise / drag-across / re-raise
(`tools/ptcheck.py`). The gate uses a **textured** BMP deliberately: a blank
canvas is uniform white, which is precisely the colour the fill would have left,
so it is the one picture that cannot tell a kept promise from a broken one.

### Set 34 — Paint told which rect it owes (SPEC.md §11.90.2)

§11.90.1 stopped the kernel whitening Paint's content; this hands Paint
§11.96.6's accumulated damage so it blits only the part it owes. Measured on a
cycle-accurate 5150/CGA with Set 32's textured bitmap, the Disk window dragged
**off** Paint by (+70, +45) — a `wm_dmg_wins` pass, which is where a damage rect
exists at all:

| | Paint's `W_PAINT` | its canvas blit |
|---|---|---|
| the whole content | 9,024.5 ms | 8,669.8 ms |
| the damage rect | **7,114.1 ms** | **6,758.8 ms** |

**1.28x, and it is exactly proportional rather than surprising**: the damage
covered 73% of Paint's content width and the blit came in at 78% of the whole.
That is the feature working as designed — the blit is linear in the runs it
covers — and it is also the honest ceiling, because two things bound how small
the rect can get.

**A drag's damage is at least the MOVER's own rect.** `ui_drag` passes the union
of where the window was and where it is, so the saving is bounded by how much
smaller the moving window is than the one underneath: a Disk window 320 wide
dragged over a Paint 536 wide can only ever uncover so little of it, and 1.28x is
what that geometry allows. A small window dragged across a full-screen Paint
saves nearly everything; that is the same arithmetic, not a different feature.

**And a RAISE still repaints whole**, which is the bigger of the two gaps and the
obvious next step. `wm_raise` arms no damage rect — there is none to arm — so
`wm_damage` answers "whole", correctly. But what a raised window actually owes is
the part that **was covered**, which is computable: it is the complement of
§11.3's visible region taken *before* `wm_lift`. That is the case where "only 10%
of the canvas was visible" turns 8.7 s into ~0.9 s, and nothing in this set
reaches it. (**Set 35 built it and that last sentence is backwards** — 10%
visible is 90% covered and costs 7.8 s; the 0.9 s case is 10% *covered*.)

Verified with `tools/ptcheck.py` against a build that asks for nothing: **0
differing pixels** on CGA, Hercules and VGA mode 12h.

**A harness correction came out of it, and it is the second time this round that
the arrow has cost a run.** `subcheck`'s docstring argued the mouse arrow needed
no masking because both runs drive the pointer to the same derived coordinates.
True of its POSITION and silent about whether it is DRAWN — the cursor is erased
under the gfx lock and put back at the unlock (§7.1.4), so whether a capture
catches it depends on where `settle` lands relative to the last one. Measured:
**the same build captured twice differed by 45 arrow-shaped pixels** over a dock
tile. Both gates now blank a 16x16 box at the published cursor position. A gate
that fails at random is worse than no gate.

### Set 35 — MartyPC's floppy is given a platter

Not a field report: a change to the **instrument**, measured against the field
reports that already exist. `tools/martypc/patches/04-floppy-disk-timing.patch`
(`03-` when this was written; renumbered when elendilon's video-DIP patch landed),
docs/MARTYPC-DEBUG.md.

#### What was actually there

Upstream MartyPC models no floppy mechanism whatever, and the source says so
plainly once you look: `operation_read_data` calls the drive once and streams
the whole run to DMA as fast as the CPU turns; `command_seek_head` returns
`CommandComplete` in the same breath it is issued, so **a seek is free**;
`FloppyDriveMechanicalState`, with its `MotorSpinningUp` and `HeadSeeking`
arms, is an enum **nothing in the tree references**; and `media_geom`'s
sectors-per-track is hardcoded `0`, because until now no code wanted it. Set
11's 30x was not a calibration error. There was nothing to calibrate.

#### One mechanism, three rows

The patch models rotation (a head angle per drive), the MFM data rate (32 us a
byte at 250 kbit/s, so a 512-byte sector's data field is 16.384 ms), the
physical **interleave**, and a per-cylinder seek. Sets 14 and 22's three raw
`int 13h` rows then fall out of it together, which is the point — they were
never three facts:

| | field, IBM 5150 | model, 2:1 |
|---|---|---|
| one sector, re-read | 199.1 ms = **1.00 rev** | **199.106 ms = 1.00 rev** |
| a 9-sector track, one call | 384.5 ms = **1.92 rev** | **590.5 ms = 2.95 rev** |
| the same nine as nine calls | 2,004.8 ms = **10.02 rev** | **2,197.0 ms = 10.99 rev** |

**The middle row is a MISS and the right column is measured, not modelled.**
An earlier draft of this set put 1.86 rev there, which was this document's
author working the mechanism out on paper rather than reading it off the
machine — `sysbench` on MartyPC says 2.95. The single-sector row is exact to
four digits and the nine-call row is within 10%, so the per-sector arithmetic
is right; what the track row exposes is a **quantization boundary**. The model
finishes the ninth sector 28 ms before sector 1 comes round again, and its
turnaround — the real IBM ROM returning from `int 13h` and being re-entered,
which is cycle-accurate — does not fit in 28 ms, so every iteration waits a
further whole revolution. The 5150 catches that same sector. **So the media
model is sound and the miss is one of tens of milliseconds at a
revolution-sized cliff**, which is precisely the shape that makes the boot
17% slow rather than 3x, and precisely why a rotational model has to be
checked against a rotational measurement instead of against its own algebra.

**Also measured and NOT the cause**: the platter was being turned during a
transfer's byte-streaming phase as well as by the transfer's own per-sector
walk, which double-counts. Fixing it is right — the operation owns the angle —
and it is worth **2%**, not the miss above. It measured as nothing against a
7,980 ms boot transfer total and is recorded here so the next reader does not
re-derive it as the explanation.

**The interleave cannot come from the image and does not.** A raw sector image
records the LOGICAL order and says nothing about the platter, so 2:1 is a
statement in the machine config — the 5150's media is 2:1 (Set 14), the Compaq
Portable III's ~1:1 (Set 19), and that difference is exactly why the Compaq
streams a track in 1.24 revolutions where the 5150 needs 1.92.

> **The first sentence stands and the rest is wrong — Set 37.** Interleave is
> indeed a config statement and cannot be derived from an image. Neither
> machine's media is interleaved: both are 1:1, the config sets none, and what
> separates 1.24 revolutions from 1.92 is per-call BIOS overhead. Read this
> whole set with that substituted — including the `model, 2:1` column above,
> whose 2.95-revolution miss is the doubled turnaround and not a quantization
> cliff the model was entitled to.

#### Measured end to end

`boot ticks`, 360KB image, os8088's own counter:

| machine | media | before | after | field (Set 22) |
|---|---|---|---|---|
| `os8088_5150_cga_gla` (GLaBIOS) | 1:1 | 41 (2.25 s) | **130 (7.14 s)** | — |
| `os8088_5150_cga` (IBM ROM) | 2:1 | — | **210 (11.53 s)** | 180 (9.886 s) |
| `os8088_5150_herc` (IBM ROM) | 2:1 | — | **211 (11.59 s)** | **180 (9.886 s)** |

The last row is the like-for-like — the field's 180 is a Hercules boot off
`herc.img` — and **4.4x fast becomes 1.17x SLOW**. The sign matters as much as
the magnitude: the old error flattered every disk decision taken on it, and
this one costs a little instead.

**The residual is attributed rather than assumed.** Instrumenting the charge
puts the boot at **7.2 s of rotation and transfer over 161 sector waits against
0.62 s over 14 seeks** — so the seek model, the one part no row in this
document pins, is 8% of disk time and cannot be the 17%. The sector average is
44.9 ms against the 42.7 that this document's own 384 ms/9 implies, and that
5% is physical: a short run pays a full rotational latency for its first
sector and only a whole-track read amortises one. The rest is not disk.
One caveat on the comparison: the field boots a `make field` disk and this
boots the shipped one (167 sectors), so `tools/fieldsize.py`'s rung check is
what licenses putting the two side by side.

#### Two things it found

**GLaBIOS abandons a floppy operation after ~250 ms.** Measured three times
running, at 250.2 / 245.8 / 245.8 ms, after which it resets the controller and
the boot sector prints `os8088: disk error` — status **80**, read off the
screen with `make BOOTDIAG=1`, which is precisely the boot this knob exists
for. A 6-sector 2:1 run takes 305 ms, so under that BIOS it can never
complete. It is the BIOS and not the model, on three counts: the FDC presents
a correctly BUSY status register throughout, **seeks of 329 ms complete fine in
the same boot**, and **the IBM ROM boots the identical 2:1 configuration** —
which was a prediction when this was written and is now the 211 above. So 2:1
goes only on the `ibm5150_82_v4` machines, and the GLaBIOS twins keep 1:1.

> **The BIOS limit is real and the exception it forced is gone — Set 37.** No
> machine carries 2:1 any more, because the field machine's media never did,
> so no config has to distinguish the two ROMs and `os8088_5150_cga_gla`
> boots `combo.img` in 175 ticks. The ~250 ms abandon is still a fact about
> GLaBIOS and still the reason not to take a disk number off it.
>
> **CORRECTED 2026-09-24: the ~250 ms abandon was never a fact about
> GLaBIOS.** It was upstream MartyPC raising two IRQ6s for one RECALIBRATE.
> The spare one left the BDA's working-interrupt flag set, so GLaBIOS's
> 37-tick IRQ wait returned at once and its 5-tick RESULT wait (~250 ms) is
> what expired. `tools/martypc/patches/05-fdc-recal-one-interrupt.patch` raises
> one. With it GLaBIOS completes a 345 ms read first time
> (docs/MARTYPC-DEBUG.md, *GLaBIOS "gives up..."*). The IBM ROM tolerates the
> stale flag, which is why it "completed the identical reads". GLaBIOS is still
> not where a disk NUMBER comes from, for the other reason that section gives.

**And a run must be paced per SECTOR, not charged as one lump.** The first
version delayed a whole multi-sector run in one silent block, which is not what
a drive does — a controller starts DRQing as the first sector arrives and
pauses only over the inter-sector gaps. Per-sector pacing reads out of the
trace as `82.8 ms, 44.4, 44.4, …`: the first sector's rotational latency, then
two slots of 2:1 gap apiece. It did not rescue GLaBIOS, whose limit is on the
whole operation rather than on silence, but it is the honest model and the
totals are identical by construction.

#### What it does not touch

The patch changes what a disk **costs** and never what it **says**. §18.91's
`AL` bug is a claim about what a real ROM returns; an emulator returns what its
author believed, and this one still does. Correctness questions — short reads,
`int 1Eh`'s EOT, BIOS interrupt stack depth — remain the 5150's, exactly as
before. Motor spin-up, the PCjr PIO paths and Format Track are unmodelled or
uncalibrated, and the seek figures are the BIOS's own SPECIFY request rather
than anything measured: the field's three rows all read one track and never
seek, so nothing in Part 9 pins them. **Hard disks are untouched.**

#### The `AL` bug reproduces here, and that was not expected

Set 35 shipped saying MartyPC "will still not catch a disk CORRECTNESS bug".
**That is wrong, and it is wrong in the useful direction.** With the IBM ROM in
`tools/martypc/roms/`, MartyPC does not *model* the BIOS — it **executes** it,
so a bug in IBM's `int 13h` is present by construction. Same image, same
machine (`os8088_5150_herc`), shipped kernel against `make DISKAL=1`:

| | shipped (trusts `CF`) | `DISKAL=1` (trusts `AL`) |
|---|---|---|
| int 13h-level reads | 23 | **177** |
| sectors moved | 177 | **846** — 4.8x |
| **longest run** | **9** | **9** |
| `boot_ticks` | 211 | **1152** |

`longest_run` = 9 in both is Set 16's finding restated by the emulator: the
kernel asks for nine sectors, is given nine, and asks again. The 4.8x traffic
is Set 15's 4.6x. **QEMU missed this because SeaBIOS is a different BIOS**, not
because emulation cannot see it — and that distinction was never drawn here,
which is why MartyPC inherited a blindness it does not have.

The counters are the CONTROLLER's, read over the debug socket
(`os88marty.py`'s `m.disk()`), so the guest needs no `DISKCNT=1` kernel and no
test package: **§18.94's block, on a shipped image, from outside**.

So the boundary is now between the ROM and the chip. **BIOS-level** behaviour —
what `int 13h` returns, `int 1Eh`'s EOT, the ROM's own arithmetic — is
reproduced because it is IBM's code. **Controller-level** behaviour — what a
real 765 puts in ST1 on a CRC error, whether a real drive ever returns short —
remains the emulator author's belief, and remains the 5150's question.

#### Set 35.1 — the seek and the spin-up get an instrument

The model's two untested numbers now have `sysbench` blocks
(docs/TESTING.md, `make field`). Run here on `cga.img` under the IBM ROM with
2:1 media, so this is **what the model predicts, not what the drive does** —
the 5150 is what turns it into a measurement.

**The seek rows come out as a staircase, which is the design and not an
accident.** A read ends at a fixed angular position, so the seek hides inside
the wait for sector 1 to come round and the rows can only step in whole
revolutions:

| row | us/op (a pair of reads) | revolutions per read |
|---|---:|---:|
| `seek 0 cyl (baseline)` | 398,211 | **1.00** |
| `seek 1 cyl, pair` | 398,211 | 1.00 |
| `seek 5 cyl, pair` | 398,211 | 1.00 |
| `seek 10 cyl, pair` | 398,211 | 1.00 |
| `seek 20 cyl, pair` | 810,154 | **2.03** |
| `seek 39 cyl, pair` | 1,194,634 | **2.99** |

The baseline is 1.00 revolution per read to three digits, which is what says
the instrument is sound — it is the same check `int 13h 1 sector` has always
been. **The break falls between 10 and 20 cylinders**, and that is the whole
datum: at the DPT's `00CF` (SRT = 12, so 8 ms a cylinder at 250 kbit/s) plus a
25 ms settle, a 20-cylinder seek is 185 ms against the ~184 ms of rotational
slack a 1-sector read leaves — so it steps up *just*, exactly where the model
says. **If the 5150's break falls lower, its drive steps slower than the BIOS
asked for; if there is no break at all, it steps faster than 5.1 ms and the
model is overcharging every seek in the system.**

**The spin-up rows read INVERTED here, and that is the correct answer for this
machine**: cold 164,777 us against warm 219,702, with `motor status 40:3F` =
`0000` so the drive really had stopped. MartyPC models no spin-up — the header
says a cold row not slower than the warm one means none is being paid — and
the two rows are one revolution apart in either direction because N = 1 and
each catches the platter wherever it was. On the 5150 the cold row should be
**about a second longer**, that being what the DPT asks for, and the size of
the gap over and above it is the platter itself.

**One thing to check on the iron while it is running.** MartyPC's ROM reports
`DPT motor start /8 s` = **4** — half a second — where Set 14 read **8** on the
field machine off the same 27 OCT 82 ROM. One of those two readings is wrong
and the report prints the byte, so the next field run settles it.

#### ...and the report is one round from its own ceiling

`SYSBENCH.TXT` is **337 rows of 380 and 14,806 arena bytes of 16,000** — 7%
spare. That ceiling has never been visible: `bl_full` says a report
*truncated* and nothing said how close one that did not had come, which is why
the ROW ceiling was raised three times after the fact and the arena's never
was. Both figures are printed in the trailer now.

**And it cannot simply be raised.** `bl_out` is `BL_ARENA`-sized too, so every
byte costs two, and sysbench's image plus bss is already within ~5KB of the
64KB **segment** a package gets (SPEC.md §20.1): +3,456 overflows it, and the
failure is a wall of `word data exceeds bounds` at unrelated lines rather than
anything naming the constant. The next round wants a row dropped or the suite
split, and now that decision can be taken from the report rather than from a
truncated one coming back off a machine nobody can re-run cheaply.

### Set 36 — the seek measured on the iron: the model's one guess was right

One `sysbench` run on the IBM 5150 off `combo.img` built `DISKCNT=1`, Hercules
primary. The build is identified rather than assumed — `kernel span KB 97` and
`kernel image KB 83` match that build's 97.0 / 83.4, `free on it, KB 45` is its
309-of-354 clusters, and the MM58167 answering at tier 2 with
`adapters avail 0006` is docs/FIELD-MACHINES.md's machine and no emulator.

#### The head step, which nothing had ever measured

Set 35's model took its step rate from what the BIOS asks for through SPECIFY
(`00CF` → SRT 12 → 8 ms a cylinder at 250 kbit/s) and its settle from the DPT,
both on trust, because every raw row in this document reads one track and
never moves the head. In revolutions per read, against the model:

| cylinders | **5150** | MartyPC |
|---:|---:|---:|
| 0 (baseline) | **1.000** | 1.000 |
| 1 | **1.000** | 1.000 |
| 5 | **1.034** | 1.000 |
| 10 | **1.000** | 1.000 |
| 20 | **2.000** | 2.034 |
| 39 | **2.138** | 3.000 |

**The break falls between 10 and 20 cylinders, which is exactly where the
model puts it** — 10 cylinders is 105 ms and fits inside the ~184 ms of
rotational slack a 1-sector read leaves; 20 is 185 ms and does not. Read as a
slope instead, 10 → 39 cylinders costs the 5150 **7.81 ms a cylinder** against
the model's 8.00. **The guess was right to 2%, and it is no longer a guess.**

#### ...and the same rows locate what is still wrong

> **Set 37 answers this whole subsection, and the answer is not the one it
> guesses at below.** The turnaround was not too long: 2:1 media the machine
> never had was making every read too long, and the drive was being charged a
> 25 ms head settle the BIOS already spends in software. With both fixed,
> every row of the ladder below is exact except the 39-cylinder one, which is
> one tick short.

MartyPC's 39-cylinder row is **3.000 revolutions against the field's 2.138**,
a slope of 13.7 ms a cylinder against 7.8 — and the model is *not* using 13.7,
it is using 8. What that gap measures is the same defect Set 35.1 found in the
track row: **MartyPC's per-call turnaround is too long, so a read that should
just catch sector 1 misses it and waits another whole revolution.** The field's
2.138 is not a whole number and MartyPC's 3.000 is, which is the tell. One
cause, two symptoms, and it is the residual behind the boot as well.

**Boot, on the identical disk**: 205 ticks on the 5150, **222 on MartyPC** —
**1.08x**, against the 1.17x Set 35 reported off a different pair of images.

#### The spin-up rows did not answer, and say so

`1 sector, motor COLD` is **164,777 us** and warm **219,702** — cold *faster*,
with `motor status 40:3F` reading `0000`. Both are exact tick multiples (3 and
4), so at N = 1 the ±1 revolution of rotational luck is larger than the effect.

But the row is not merely noisy, it is **impossible as stated**: a read that
completes in 165 ms is **under one revolution**, and no platter starts from
rest inside one. So either the drive was still turning, or no motor-start wait
is paid on this path — and `0040:003F` is the **BIOS's belief**, not the
hardware: the DOR at 0x3F2 is write-only, so a package cannot confirm it.
That is a limit of the instrument and is recorded rather than worked around.
Raising N does not fix it either: the wait for the motor to stop would land
inside the timed region.

#### Two smaller things this settles

**`DPT motor start /8 s` is 8** on the machine — one full second, as Set 14
read. MartyPC's ROM reports **4**. Same 27 OCT 82 dump, different answer, so
something between the ROM and `int 1Eh` differs in the emulator; it is worth
knowing and it is not what the boot gap is made of.

**One 16 KB `FILE_READ` is 27 sectors in 3 `int 13h`**, runs of 9 at
contiguous LBAs 594/603/612, **no mounts and no resets** — 5 of the file's 32
sectors served from §18.95's cache, and the repeat read identical. And the
report came back at **343 rows of 380 and 14,867 arena bytes of 16,000**, 7%
spare, which is Set 35's warning arriving on the machine it was about.

### Set 37 — the media was never 2:1, and the whole floppy block now matches

Set 36 left one thing wrong and named it: MartyPC's 39-cylinder seek row read
**3.000 revolutions against the field's 2.138**, and its track read 590 ms
against 384/398 — "one cause, two symptoms, and it is the residual behind the
boot as well." That diagnosis was right about there being one cause and wrong
about what it was. The cause is **this document**, and specifically Set 14's
conclusion that the calibration 5150's 360KB media is 2:1 interleaved.

It is not. It is 1:1, like every other 360KB floppy an IBM machine ever
formatted.

#### How a wrong inference got made, and what would have caught it

Set 14 measured a whole 9-sector track in one `int 13h` at **398,211 µs** and
read it as revolutions: a 1:1 track is one revolution (200 ms) and this was
two, therefore the platter costs two turns to give up nine sectors, therefore
2:1. The corroborating number was **11,570 bytes/second**, against 11,520 for
2:1 by arithmetic — a 0.4% match, and `tests/sysbench` prints that arithmetic
in its own header.

Both numbers are real. Both have a second explanation that fits them exactly,
and it is the right one: **1:1 media plus a quarter-revolution of BIOS overhead
per `int 13h` call**, which locks the measured total to the same two
revolutions and the same 11,520 B/s. The B/s figure cannot discriminate at all
— it is bytes divided by the *whole call*, overhead included — and the
revolution count only discriminates if you already know the overhead is small.

Nobody had measured the overhead. It is not small.

#### The overhead, measured in the ROM

Sampling the guest's `CS:IP` through the debug server across the disk phase of
a boot puts **8.8%** of it at `F000:EEBF`, which disassembles to

```
EEB8  mov cx, 0x226        ; 550
EEBB  or  ah, ah
EEBD  jz  eec5
EEBF  loop eebf            ; <- 8.8% of the whole disk phase
EEC1  dec ah
EEC3  jmp short eeb8
```

— IBM's millisecond delay, called with `AH` = the diskette parameter table's
head-settle byte. The ROM's own table (`F000:EFC7`,
`CF 02 25 02 08 2A FF 50 F6 19 04`) asks for **25 ms**, and the field machine's
`sysbench` reports the same 25. What it actually costs is another matter: 550
iterations of `LOOP $` on an 8088 is ~18 clocks apiece, so IBM's "1 ms" is
**2.1 ms** and the settle is **52.5 ms**. Tracing every FDC port access
confirms it end to end — the gap between the last SENSE INTERRUPT result byte
and the first READ DATA command byte is **52.48 ms with three MSR reads in
it**, so the guest is not waiting on the controller, it is counting.

That is a quarter of a revolution, once per `int 13h`, on both machines. It is
the missing turn.

#### What the correction is worth

`interleave` set to 1 on every machine, and the drive's own `FDC_HEAD_SETTLE_US`
taken to **zero** — the settle is the BIOS's and modelling it a second time in
the drive is the same wait counted twice, which at 39 cylinders costs a whole
extra revolution. Then `tests/sysbench` on `os8088_5150_herc`, against the
field machine's own report from the identical `combo.img`:

| row | 5150 | MartyPC | quanta |
|---|---:|---:|---:|
| `int 13h 1 sector` | 199,106 | **199,106** | **0** |
| `int 13h track, 1 call` | 398,211 | 384,480 | −1 |
| `int 13h track, 9 calls` | 1,991,057 | 2,004,789 | +1 |
| `seek 0 cyl (baseline)` | 398,211 | **398,211** | **0** |
| `seek 1 cyl, pair` | 398,211 | **398,211** | **0** |
| `seek 5 cyl, pair` | 411,943 | **411,943** | **0** |
| `seek 10 cyl, pair` | 398,211 | **398,211** | **0** |
| `seek 20 cyl, pair` | 796,423 | **796,423** | **0** |
| `seek 39 cyl, pair` | 851,349 | 796,423 | −4 |
| `read 16K, warm` | 1,208,366 | 1,153,440 | −4 |
| `read 16K, cold motor` | 1,592,846 | 1,647,772 | +4 |
| `WRITE, create` | 4,668,686 | **4,668,686** | **0** |
| `WRITE, append in chunks` | 11,259,773 | 11,040,070 | −16 |

A quantum is 13,731 µs — one tick over the row's four iterations, which is
`bl_run`'s resolution and not a property of either machine. **Seven of the
thirteen are exact**, including every short seek and the one-sector read, and
two more are one quantum out. The `track, 1 call` row is the sharpest case of
what a quantum means: 384,480 is not merely close to the field's 398,211, it
is *the number the field itself reported* for that row in Set 14 — the row sits
on a quantum boundary and flips between runs.

The 39-cylinder row is the one still worth a sentence: 4 quanta (one tick)
short, where before this change it was **26 quanta** (1,208,366 against
851,349). The residual is the step-rate slope, which Set 36 put at 7.81 ms a
cylinder against the model's 8.00 and which nothing here has re-measured.

Every CPU, memory, PIT and scheduler row in the same report matches to a count
or two, as they already did.

#### Boot, and what the honest sequence was

`boot ticks` on `combo.img`, `os8088_5150_herc`, against the field's 205:

| | ticks | vs field |
|---|---:|---:|
| Set 36's build (2:1, frozen platter) | 222 | 1.08x |
| the platter turning, still 2:1 | **260** | 1.27x |
| 1:1 and no doubled settle | **188** | **0.92x** |

The middle row is the one to keep. Set 36's 222 was a *frozen* platter — the
angle only advanced during a transfer, so every read found its sector exactly
where the last one left it and no turnaround ever cost a revolution. Making
the rotation unconditional is plainly correct and made the headline number
**worse**, which is what said the error was somewhere the frozen platter had
been flattering. Two more revolutions per track is not a number a plausible
fix moves by 10%; it is a whole missing turn, and that is what sent this at
the media.

#### The rule this is an instance of

**A ratio that matches an arithmetic prediction is not evidence unless
everything the ratio divides by has been measured.** 11,570 against 11,520 is
a 0.4% agreement and it identified the wrong mechanism, because the divisor
was the whole `int 13h` call and a quarter of that call is a BIOS delay loop
nobody had looked at. The instrument that settled it was not a better
benchmark — it was `CS:IP` sampling plus the ROM's own disassembly, which is
to say: go and find out what the machine is *doing*, not just how long it took.

#### Two things it retired

**The GLaBIOS exception.** Set 35 gave 2:1 media only to the IBM-ROM machines,
because GLaBIOS abandons a floppy operation after ~250 ms and a 2:1 track read
takes up to 400 (that abandon was MartyPC's double RECALIBRATE interrupt and
not GLaBIOS, corrected in Set 37's note above). At 1:1 no machine needs the exception and every config here
carries the same disks; `os8088_5150_cga_gla` boots `combo.img` in 175 ticks.

**"MartyPC's floppy is 1.17x slow."** It is 0.92x, and the sign changed twice
on the way — 4.4x fast before Set 35, 1.17x slow after it, 1.27x slow once the
platter really turned, and 0.92x now. `make marty` remains the place to *find*
a disk regression and the 5150 remains the place a number lands, but the gap
between them on this bench is now one measurement quantum on most rows.

### Set 38 — no machine here is "the calibration", and the drive proves it

Set 37's whole result was taken on `os8088_5150_herc`, which invites two wrong
readings: that Hercules is where the disk measures right, and that the other
seventeen machines are uncalibrated. Both were worth checking rather than
answering, because the drive being modelled is one **Tandon TM100-2** and its
behaviour cannot depend on which video card is in the slot next to it.

#### The controller's own traffic, all eighteen machines, one image

`combo.img` booted on every machine, with `m.disk()` read from outside the
guest afterwards — the FDC's own counters, so no guest code is involved and
the workload is identical by construction. Grouped by traffic:

| reads | sectors | run | seeks/cyl | seek ms | resets | machines |
|---:|---:|---:|---:|---:|---:|---|
| 24 | 186 | 9 | 29/54 | 432.0 | 3 | **`_cga`, `_herc`, `_both`, `_sbonly`, `_cga_720b`, `_cga_4fdd`** |
| 26 | 199 | 9 | 31/80 | 640.0 | 3 | `_sb`, `_sb_256k` (a sound driver loads — §51.3.1) |
| 31 | 195 | 9 | 36/80 | 640.0 | 3 | `_sb_128k` (128 KB: the OS does more disk work) |
| 26 | 201 | 9 | 26/241 | 1928.0 | 6 | `_cga_gla`, `_both_gla`, `_xt_hdd` |
| 25 | 195 | 9 | 25/241 | 1928.0 | 5 | `_herc_gla`, `_both_gla_mono`, `_xt_vga` |
| 26 | 201 | 9 | 21/131 | 1048.0 | 6 | `_cga_1fd` (one drive: no B: to probe) |
| 27/28 | 208/214 | 9 | 27–28/267 | 2136.0 | 5/6 | `_xt_vga_sb`, `_xt_hdd_sb` |

**Six machines are bit-identical** — the same reads, the same sectors, the
same longest run, the same seeks, the same cylinders crossed and the same
432.0 ms of seek — across CGA, Hercules, a two-card machine, a Sound Blaster
with no OPL, a 720 KB drive as B: and a four-drive machine. **The Tandon does
not change across 5150s**, and that is now a measurement rather than an
argument from the source.

What *does* move inside that group is `transfer_ms`: 4,111.0 on CGA, 4,243.0
on Hercules, 4,228.2 on the four-drive machine — a **3.2%** spread. That is
rotational latency, not the drive: the counts are identical, so the same
sectors were asked for in the same order, and what differed is how long the
guest took between calls. A Hercules boot draws a different splash.

Everything below the first group is the **BIOS or the OS**, never the drive.
The `_sb` rows are §51.3.1's boot probe finding an OPL and loading a driver;
`_sb_128k` is os8088 working harder in 128 KB; the GLaBIOS rows are a
different ROM entirely, and the 241 cylinders against 54 is the tell.

#### `tests/sysbench`'s raw block, five machines against the iron

Same `combo.img`, driven through the UI, `int 13h` called with no kernel code
in the way:

| row | 5150 | `_cga` | `_herc` | `_sb_256k` | `_cga_gla` | `_xt_hdd` |
|---|---:|---:|---:|---:|---:|---:|
| `int 13h 1 sector` | 199,106 | **199,106** | **199,106** | 205,971 | **199,106** | **199,106** |
| `track, 1 call` | 398,211 | **398,211** | 384,480 | 384,480 | 247,166 | 247,166 |
| `track, 9 calls` | 1,991,057 | **1,991,057** | 2,004,789 | 2,004,789 | 247,166 | 247,166 |
| `seek 0 cyl` | 398,211 | **398,211** | **398,211** | **398,211** | **398,211** | **398,211** |
| `seek 1 cyl` | 398,211 | **398,211** | **398,211** | **398,211** | **398,211** | **398,211** |
| `seek 5 cyl` | 411,943 | 398,211 | **411,943** | 398,211 | 398,211 | 398,211 |
| `seek 10 cyl` | 398,211 | **398,211** | **398,211** | **398,211** | **398,211** | **398,211** |
| `seek 20 cyl` | 796,423 | 810,154 | **796,423** | **796,423** | 810,154 | 810,154 |
| `seek 39 cyl` | 851,349 | 796,423 | 796,423 | 796,423 | 796,423 | 796,423 |
| `1 sector, motor COLD` | 164,777 | **164,777** | **164,777** | **164,777** | 219,703 | **164,777** |
| `1 sector, motor warm` | 219,703 | **219,703** | 164,777 | **219,703** | 164,777 | 164,777 |
| | **exact / within 1q** | **8 / 10** | 7 / 9 | 6 / 10 | 4 / 6 | 5 / 7 |

**Which rows land exactly SHUFFLES between the three IBM machines**, and that
is the finding. `_cga` nails both track rows and misses `seek 5`; `_herc`
nails `seek 5` and misses both track rows; `_sb_256k` nails `seek 20` and
`motor warm`. Nine or ten of eleven are inside one quantum on all three. So
**the residual is phase, not model** — a row sitting on a 13,731 µs boundary
falls whichever side the guest's turnaround happens to put it — and *no single
machine is the calibration*. The right unit is the **class**: an IBM-ROM 5150,
whichever card is in it.

`_sb_256k`'s `int 13h 1 sector` at 205,971 is the one row outside that: half a
quantum, and it is the only machine of the three with a **sound driver
loaded**, so its worker is taking turns the others' do not.

#### GLaBIOS is a different instrument, and by how much is now known

`track, 1 call` is **247,166 against the IBM ROM's 398,211 — 1.61x lighter**,
and `track, 9 calls` is *the same 247,166*, which looks impossible and is not.
On 1:1 media sector *n+1* follows sector *n* immediately, so nine separate
one-sector reads cost one revolution **if the BIOS can turn a call around
inside one sector time (22 ms)**. GLaBIOS can; the IBM ROM cannot, because its
head-settle loop alone is 52.5 ms (Set 37) — so it misses every time and pays
ten revolutions for the same nine sectors. One number, both rows, and it is
the same 52.5 ms that made the media look 2:1.

That has a consequence for two figures already in SPEC.md. §18.95.3's cache
table was measured on `os8088_5150_cga_gla` and §52.10's install counts on
`os8088_xt_hdd` — **both GLaBIOS**. Their *call counts* are unaffected, a call
being a call on any BIOS, and both sections say counts are the claim. A
*timing* taken on either would be 1.61x light, and neither section says that.
Both now do.

#### So: should the other machines be "calibrated"?

**No, and there is nothing to calibrate.** The drive is one model in
`marty_core` and the first table proves it produces identical traffic wherever
it is installed; there is no per-machine constant to tune and adding one would
be inventing a difference the hardware does not have. What was actually
missing was a **statement of which machines a disk number may come off**, and
that is now in docs/MARTYPC-DEBUG.md's machine table:

- **IBM-ROM 5150** (`_cga`, `_herc`, `_both`, `_sb`, `_sbonly`, `_sb_128k`,
  `_sb_256k`, `_cga_720b`, `_cga_4fdd`) — field-comparable, ±1 quantum.
- **GLaBIOS** (`_cga_gla`, `_herc_gla`, `_both_gla`, `_both_gla_mono`,
  `_cga_1fd`, `_xt_vga`, `_xt_vga_sb`, `_xt_hdd`, `_xt_hdd_sb`) — the drive is
  the same and the BIOS is not. Counts yes, seconds no.

The 5150 is still where a number LANDS. What changed is that the gap is one
measurement quantum on a machine of the right class, and 1.61x on a machine of
the wrong one — and the second of those was invisible until it was measured.

### Set 39 — the parallel cable measured, and 90% of it was arriving

`tests/lptlink` between the **5150** (Hercules GB101's LPT at **03BC**) and
the DOS machine (**DIO-500 at 0378**), a LapLink nibble cable between them.
Two runs, the master role swapped between them. **docs/plans/completed/NET-PLAN.md step 1.**

**Neither end is os8088**, which is the point: no kernel byte is involved, so
a result here is a fact about the cable and the protocol and cannot be
anything else.

#### The link, and what it does

16,128 bytes each way per run, **zero errors in all four transfers**, and the
scan found the two machines at different addresses without being told either.

| | first build | after the fix |
|---|---|---|
| 5150 **sending** | 1,536 B/s | **3,741 B/s** |
| 5150 **receiving** | 1,595 B/s | **3,538 B/s** |
| per nibble, sending | 325 us | **133.7 us** |

**2.44x**, and the asymmetry is the confirming detail rather than noise: which
direction is faster follows **the 5150's role, not who is master**. Swapping
the master swapped the labels and left the numbers where they were, and the
receiving direction reproduced to the *exact tick* in both runs — 83, and 83.
`lp_rnib` does about six instructions more than `lp_snib` (three `shr`s, the
mask, the `[lp_lastop]` store, the reversal branch); isolated that is ~12.7 us
at Part 2's instruction-byte floor, measured it is **7.7**, and the difference
is that the two ends run concurrently so some of the receiver's extra work
happens while the sender is already waiting.

#### Why the first build was 4.2x slower than its own model

The model said 77 us a nibble and the machine said 325. **The model was not
wrong about the wire — it was wrong about everything around it.** Counted
against this Part's own constants (4.34 clocks per instruction byte, 4.77 MHz)
the prediction is **360 us, within 11% of the measurement**:

| per nibble, on the 5150 | us |
|---|---|
| `lp_wfar`, four calls | **289** |
| …of which `ticks()`, four reads | **94** |
| `lp_rnib`'s own body and frame | 71 |
| **the wire** — two `in`s and three `out`s | **~30** |

**Nine tenths of it was arriving, not working**, and the single worst item was
reading the BIOS tick counter to build a deadline **that is almost never
reached**. That deadline is *correct* — it had just replaced a poll-count
timeout that broke between machines of different speeds — and what was wrong
was paying for it on the fast path.

This is §5.7's finding in a new place, and the third time this document has
recorded it: one `gfx_pixel` was 196 guest instructions of generic rect
machinery across eleven routines with no hot spot anywhere; a walk step's
arrival, a one-pixel block and a marginal pixel were three quantities the tree
had as one; and now a nibble's transport is 30 us of wire under 300 us of
call frames. **When a measurement comes in several times its model, count the
arriving before re-examining the work.**

Four changes, none touching the protocol: the deadline is **lazy** (`ticks` is
not read until a whole `LP_SPIN` of polls has gone unanswered, which on a
working link never happens), the wait is a **macro rather than a called proc**,
the poll body is 9 bytes rather than 16 (the level is a branch, not a compare
against a variable), and `DX` walks between the two ports with `inc`/`dec`
instead of being reloaded from memory.

#### What is left, and why it was not spent

Predicted after the fix was 93 us; measured is 134. The residual is the
layering *above* the nibble — `lp_sbyte`'s frame and the benchmark's own byte
loop, ~28 us a nibble by the same count — plus the far end's response latency.

**The remaining lever is the handshake itself**: two phases instead of four
halves both the waits and the `out`s per nibble, and NET-PLAN §1.1.1 records
that it is safe *only* with the turnaround guard that four phases made
unnecessary. That is worth perhaps another 1.5x and it is **not** being spent
here, because the transport's home is a driver, where the code above it is
real file I/O rather than a benchmark loop. Tune it there, against a file
operation, or the harness gets optimised instead of the feature.

#### For the record, against this machine's own disk

| | bytes/second |
|---|---|
| floppy `FILE_READ`, warm (Set 24) | 21,307 |
| **the cable** | **3,741** |
| ST-225 (Set 24) | 74,553 |

**The cable is 5.7x slower than the machine's own floppy** — and the case for
it was never the rate. A 360 KB image crosses it in **99 seconds**; the same
image reaches this machine any other way via the seven-step path in
docs/FIELD-MACHINES.md.

### Set 40 — the network drive works, and a third of it is turnaround

**docs/plans/completed/NET-PLAN.md step 2, on the iron**: the 5150 (GB101's LPT at **03BC**)
against the DOS machine (DIO-500 at **0378**), NET.DRV loaded and
`OS88NET.COM` serving a 720KB image. The Control Panel reads **Linked, 1440
sectors** — the image's exact size — a Disk window lists `APPS`, `MEDIA` and
`NETTEST.TXT`, and **double-clicking the text file launched Note Pad and
opened it**: the file association resolved, the package loaded and the
document arrived, all across the cable. **Everything above `dsk_xfer` worked
unchanged**, which was the whole bet of doing block mode first.

**The document open took about ten seconds**, and the first decomposition of
it published here was WRONG — it is corrected below, and the correction is
worth as much as the number.

**`NOTEPAD.O88` DID NOT CROSS THE CABLE.** It was charged to the wire at 32
sectors on the reasoning that the network volume's own `APPS` folder held a
copy, so §54.4.2's rung 3 would find it there. It never got that far:
`disk_mount` calls `asc_use` on every FULL mount, which reads that volume's
`ASSOC.DAT` and stamps `assoc_drv`/`assoc_clus` for **every program it
names** — so booting from the combo disk seeded Note Pad's hint to `A:\APPS`
before the cable was touched at all, and **rung 1 is that hint**, tried first.
The 15,904 bytes came off the floppy at 21,307 B/s, in about 0.75 s. The
machine's owner spotted it from the drive light; the code says the same.

So what actually crossed for that open is the **document** (809 bytes, 2
sectors) and `assoc_back`'s **quiet mount** of the network volume — §18.9's
BPB + FAT window + cwd, no listing and no harvest, so ~11 sectors. Call it 13:

| | sectors | cost |
|---|---:|---:|
| **data**, at Set 39's 3,741 B/s | ~13 | **~1.8 s** |
| **turnaround**, 2 x 54.9 ms per SECTOR | ~13 | **~1.4 s** |
| `NOTEPAD.O88` off the FLOPPY | 32 | ~0.75 s |
| the floppy's own mounts, and the volume switched twice | | the rest |

**The turnaround conclusion survives the correction and the size of it does
not.** `lp_turn` spends one whole system tick per direction reversal —
deliberately, and Set 39's own header says why: a spin count cannot be made
to hold between a 5150 and an unknown far end, and a reversal was expected to
be *"a handful per run"*. In block mode it is **two per sector**, because
`net_blk` sent a count of **1** every time even though the protocol carries a
count byte and `dsk_xfer` hands it an already-coalesced run. Batching is worth
**~1.4 s of this open**, not the 3.7 s first claimed — and much more on
anything that actually streams off the wire, which this did not.

That is still SPEC.md §18.91's floppy batching in a new place: **a cost model
built for streaming, met by a caller that does not stream.**

**And a package launched off the wire remains UNTESTED**, which is the other
thing the correction says. The association hint makes a program on the
network volume lose to the boot disk's copy of it — which is *right*, it is
5.7x faster — so opening a document can never be the test for it. Launching
`MINES.O88` from the network Disk window is, because that is `loader_run` on
a row of that window rather than `assoc_locate`.

**The measurement that would have settled it in one glance**: `OS88NET.COM`
prints a dot per sector served, and 34 dots against 13 is not a subtle
difference. Read the DOS side's screen, not the arithmetic.

#### The write path, checked from OUTSIDE os8088

A file copied onto the network volume and the image carried back to the host.
This is the check that cannot be made from inside: the writer and the reader
are the same FAT12 code, so **both halves agreeing on the same wrong thing**
is exactly the failure a self-consistent volume hides (docs/FIELD-NOTES.md 4
is what that costs).

| check | result |
|---|---|
| `os88disk.py --verify` | **OK** — FAT12, 713 clusters, 6 files, 24 in use |
| sectors changed against the image that was sent out | **4** |
| …which ones | FAT1, FAT2, the root directory sector, data cluster 25 |
| the volume walked from the host, no os8088 code involved | clean; every pre-existing file unmoved, same clusters |
| `BENCHSML.DAT` against the source it was copied from | **byte-identical**, md5 `ad4c06ff458c1c57df65d7fe63df735a` |

Four sectors and no others: both FAT copies updated **symmetrically**, one
directory entry, one data cluster, and nothing written anywhere else on a
713-cluster volume. The commit ORDER (§18.4 rule 1 — data, FAT, then the
directory entry) cannot be seen in a finished image, but its result can, and
the result is coherent.

**This was the pre-batching build.** The framing changed with Set 40's
batching (one command per run, a fixed 512-byte frame per sector whatever the
status), so the write path is verified for the protocol as it was and owes a
second run on the protocol as it is.

### Set 41 — a RAISE puts back only what was covered (SPEC.md §11.96.10)

Set 34's own last paragraph names this as the gap it could not reach: `wm_raise`
armed no rect, so both consumers — the raise cache's restore and §11.90.2's
`OSAPI_WM_DAMAGE` — answered *whole* however little of the window had been
covered. `wm_cov_rect` computes the covered box before `wm_lift`, and
`tools/os88span.py`'s `raise` and its new `paintraise` price the two ends of what
that is worth. Cycle-accurate 5150/CGA, `pttest.img`'s textured 492×133 BMP:

| span | before | after | |
|---|---|---|---|
| **a covered Disk window raised** (`raise`) | | | |
| `wm_su_try` → `gfx_restore` (the edge merge) | 18.57 | **9.46** | 1.96x |
| `gfx_restore` → `wm_grow_paint` (the blit) | 30.72 | **29.44** | 1.04x |
| the whole `wm_draw_win` | 98.17 ms | **87.77 ms** | **1.12x** |
| **Paint raised from under a Disk window** (`paintraise`) | | | |
| the canvas blit | 8,668.7 | **5,526.2** | 1.57x |
| the whole `wm_draw_win` | 9,090.1 ms | **5,947.8 ms** | **1.53x** |

**Both rows are their own geometry and neither is a surprise, which is what says
the feature does what it claims.** `sc_raise`'s two Disk windows cascade 16 px
apart, so the covering window takes **95% of the raised one's content width and
all of its rows**: a restore is `rep movsb` per row, 95% of the bytes is 95% of
the cost, and 30.72 → 29.44 is exactly that. The merge halves for §11.96.8's
reason rather than a proportional one — *an edge column the restore does not
reach is not merged at all*, and this sub-rect's left edge is inside the window,
so one column is merged instead of two.

`paintraise` is the case the work was granted for: a 536-wide canvas with a
320-wide Disk window over part of it. The covered box is **321 of 536 columns,
59.9%**, and the blit comes in at **63.7%** of whole, `pt_blit` being linear in
the runs it covers.

**And the estimate this was costed against was the wrong way round.** Set 34 and
REDRAW-SPEC Part 3 both quote *"only 10% of the canvas was visible turns 8.7 s
into ~0.9 s"* — but 10% visible is 90% **covered**, and what a raise owes is the
covered part, so that case is 7.8 s and the one worth 0.9 s is 10% covered. The
mechanism was right and the arithmetic in front of it was not. **The win is
proportional to how much was covered and there is no single number for it**: a
window with a corner under something gains nearly everything, a window almost
entirely buried gains almost nothing. Both rows above are quoted for that reason.

**One thing the run appeared to confirm, and Set 42 took back.** Both
`paintraise` traces show two `wm_grow_paint` hits for Paint's window — one at
+402 ms with no canvas in front of it, then the real one — which this Set read
as REDRAW-SPEC Part 3's open item, `[pt_apend]`'s deferred resize re-entering
the raise. **It is not**: armed properly, there is one `wm_draw_win`, one
`W_PAINT` and no `wm_front` at all, and the two hits are `pt_growbox` and
`wm_draw_win`'s own `.growbox`. The 402 ms is the palette, the strip and the
divider. Set 42 has the trace; this paragraph is left standing because a
retracted claim is worth more than a deleted one.

Verified at **0 differing pixels** on CGA, Hercules and VGA mode 12h against
`make REDRAWFULL=1`, over all three gates — `subcheck` (11 steps), `ptcheck`
(5, the two raises among them) and `callfront` (11).

**A harness rule the run cost itself once: do not edit the tree while a capture
is running.** `os88sym` asserts its map against `build/kernel.bin` and refuses
rather than answering with a plausible wrong address, so an edit made during a
sequence of captures fails every one after it — at the first symbol lookup, which
is before any window is opened, so the run leaves nothing to look at.

**And the gate found a defect in Paint that was nowhere near it** — SPEC.md
§42.10. `ptcheck` came back with 2,218 differing pixels on VGA (655 on Hercules)
in a region **outside** the covered box entirely: 41 columns of desktop dither
inside Paint's own content, the full height of the colour strip. `pt_wfix`
rewrites `W_W`/`W_H` from `pt_track`, which runs at the *top* of `W_PAINT` after
`pt_org` has already derived `[pt_contw]`, so a window that grew laid out the
rest of that paint at the width it used to be — and under `WF_OWNBG` nobody
fills the band. **It repaired itself on any later WHOLE repaint, which is why it
had never been seen; §11.96.10 stopped raises being whole and it stopped
repairing.** The steps before the raise show it in *both* builds at 0 differing
pixels, which is what proves it pre-dates the change. One `pt_org` after
`pt_wfix` is the fix, and all three adapters then read 0.

### Set 42 — the chrome flash under a drag, and a bug that was not there

Two of the three open items in docs/plans/completed/HANDOFF-REDRAW.md, on a cycle-accurate
5150/CGA. One was real and is fixed; one was a misreading of a trace and is
retired.

#### The flash — SPEC.md §11.97

Reported from the field: *dragging a window, the one underneath shows its frame
and drop shadow for a frame or two before being painted over.* Priced with Part
3.1's instrument (`tools/chromeflick.py`) over one drag of a Disk window across
another, the release captured at 50 frames of 16.4 ms, **three runs of each
build**:

| | before | after | |
|---|---|---|---|
| visible redraw | 19–21 frames, 317–344 ms | 20 frames, 327–332 ms | — |
| frames with transient pixels | 17–18 | 18–21 | — |
| **total transient pixels** | 14,509 / 14,614 / 13,637 | 10,953 / 10,353 / 10,688 | **1.34x** |
| worst transient frame | 2,205 / 2,339 / 2,072 | 1,612 / 1,601 / 1,625 | **1.37x** |

**Two statistics agreeing at ~1.35x, and neither of the other two columns
moving — which is the honest shape of it.** The same frames still change the
same pixels; what changed is how many are written and then immediately
overwritten. What is removed is the lower window's outline and drop shadow
inside the mover's new frame: 1px black lines on a grey dither, which is the
most visible thing a redraw can flash.

**Quote the SUM, not the worst frame, and read the tool's docstring before
either.** A once-per-frame sampler catches whichever intermediate states happen
to fall on a frame boundary, so one frame's peak is partly a coin toss — here
the two statistics happen to agree because the session is stable, and that is
worth checking rather than assuming.

**What is left (10,665 of it) is the content restore and the title bar**, and
both are different pieces of work. `wm_su_try` puts back ONE rect (§5.8) where
the visible region is a list, so bounding it means one `gfx_restore` per
fragment, each paying §5.7's per-call floor and §11.96.2's edge merge — a real
trade rather than a free win. The title bar is §11.97.1's per-cell problem.

**And the first version of this measurement was of the wrong operation**, which
is the finding worth more than the number. SPEC.md §11.91.2 marks the window
underneath on the rect the mover **vacated**, so a drag has to leave ground
inside that window *and* still cover part of it afterwards. Dragged the other
way, `wm_dmg_wins` redraws **the mover alone** — a trace with `wm_draw_win`
armed says so in one line — and the flash then measured is a residue of the
desktop dither, which is small and almost entirely sampling phase: the same
binary returned worst-frame 891, 280 and 902 in three consecutive runs, and the
first before/after pair off it read as a 3.97x win that did not exist. The
corrected session is stable to ±3% on the sum and ±1% on the worst frame.
**A flicker number is only as good as the assertion that the session performs
the operation** — arm the symbol and count the calls.

#### The bug that was not there — Paint's `W_PAINT` does NOT run twice

Sets 32 and 34 both recorded *"the repaint issues two `wm_draw_win` passes for
Paint's window, a ~376 ms one that draws no canvas and then the 8,670 ms one"*,
and attributed it to `[pt_apend]`'s deferred resize calling `OSAPI_WM_FRONT`
from inside `W_PAINT`. Traced with `wm_draw_win`, `wm_front`, `wm_raise`,
`wm_paint_all`, `wm_paint_dmg`, `wm_grow_paint` and `gfx_blit4` all armed, on
both the raise and the drag-off:

```
wm_raise      1 / 1              wm_paint_dmg   -    / -
wm_draw_win     75.58   1 / 1    wm_draw_win     18.55   12 / 1
wm_grow_paint  403.72   - / 1    wm_grow_paint  384.24    - / 1
gfx_blit4       17.92   - / -    gfx_blit4        5.17    - / -
wm_grow_paint 5527.13   1 / 1    wm_grow_paint 6758.76    1 / 1
                                 wm_draw_win      0.89   12 / 0
                                 wm_grow_paint  204.51    0 / 0
```

**One `wm_draw_win` for Paint, one `W_PAINT`, and no re-entry of any kind.** The
two `wm_grow_paint` hits inside it are two different callers: `pt_draw_strip`
ends in `pt_growbox` → `OSAPI_WM_GROW` (SPEC.md §11.1 — the strip's white bed
erases the box, so every path that repaints the strip owes it), and
`wm_draw_win`'s own `.growbox` runs after `W_PAINT`. The 403 ms in front of the
first is not a pass, it is the palette, the colour strip and the divider — which
is exactly what Set 32's own table calls it. **The prose turned two hits of one
symbol into two passes, and four Sets carried it.**

`os88span.py`'s `paint` and `paintraise` scenarios arm three symbols, which is
what let this stand: `wm_grow_paint` was the last mark in both, so a second hit
of it read as a second pass. **When a trace implies a control-flow shape, arm
the symbol that shape would go through** — here `wm_draw_win` and `wm_front`,
neither of which fires.

### Set 43 — a blit run goes straight into the framebuffer (SPEC.md §5.4.1)

docs/plans/completed/HANDOFF-REDRAW.md's item B, and the largest single drawing cost in the
system. `gfx_blit4` coalesces runs of equal pixels and emits one `gfx_hline`
per run — which is one `gfx_fill`, which is §5.7's per-call floor of clip test,
display hook, adapter dispatch, `vga_rect_setup` and row-base arithmetic before
a byte is written. On a 1bpp adapter `sw_blit_span` writes the run itself
instead: the row base and the dither phase are worked out once a **row**, the
§39.4 reduction is one table read, and what is left is two masked bytes and a
`rep stosb`.

Cycle-accurate 5150/CGA, Paint raised from under a Disk window (so §11.96.10's
damage rect, ~65% of the canvas width), `tools/os88span.py paintraise`:

| the canvas | runs/row | before | after | |
|---|---|---|---|---|
| `TEXTURE.BMP`, runs of 3–8 px | 84.9 | 5,526.2 ms | **2,430.7 ms** | **2.27x** |
| `FINE.BMP`, runs of 1–2 px | 308.0 | 18,777.3 ms | **8,364.9 ms** | **2.25x** |

**The two ratios agreeing is the result, not a coincidence**: what the change
removes is a fixed cost *per run*, so it scales with the run count and the art
does not matter. Per run: ~740 µs → ~326 µs on the textured canvas and ~702 →
~313 on the fine one, so about **400 µs of arriving** goes and about **315 µs of
per-run work** stays.

The whole Paint raise is 5,947.8 → **2,851.5 ms** on the textured canvas, and
against the figure this round started from — before §11.96.10 gave a raise a
damage rect at all — **9,090.1 → 2,851.5, 3.19x**.

**Flat art gets faster too, which the plan doubted.** docs/plans/completed/PAINT-NOTES.md's
sketch was a plane-parallel decoder that "would beat this on detailed pictures
and lose to it on flat ones"; this is not that. It keeps the run scan, so a
solid row is still ONE run — it just costs less. Measured on `mkbmp`'s `flat`
art (one run a row) with the same damage rect: **132.1 ms**, which with the
84.9-runs figure fits a two-term model of the whole path —

```
run path, µs a row = 830 + 371 x runs      (830 = the scan and the row setup)
```

— reproducing all three measured densities within 3% (flat 132.1 against 132.1,
textured 2,352 against 2,430.7, fine 8,292 against 8,364.9). **That 830 µs is
the term the "45x" estimate forgot**, and it is what decides whether the byte
decoder needs a hybrid; docs/plans/completed/HANDOFF-REDRAW.md item B2 has the working.

**Merging the two routines was worth 11%** — 2,698.1 → 2,430.7 ms — and that is
the 8088 lesson rather than a tidy-up. Written as a `gfx_blit_span` that worked
out the pattern plus an `sw_span` that wrote it, the pair spent **24 stack slots
and a near call/ret** on prologue alone: about 400 of the ~1,900 clocks a run
cost. On this machine the instruction COUNT is the price and there is no work in
a push.

**What is left, and what it would take.** ~315 µs a run is ~1,500 clocks: the
run scan's three 4-bit shifts (24 clocks each on an 8088), the `repe scasb`
setup, the tail nibble decode, and `sw_blit_span`'s own forty-odd instructions.
Removing it means not working per run at all — a decoder that walks the
destination BYTE by byte, gathering eight pixels' bits regardless of runs, at
roughly 44 clocks a pixel. On `FINE.BMP`'s damage rect that is ~394 ms against
8,365, another 20x; on a flat row it is 4.5 ms against 0.3, fifteen times WORSE.
So the end state is a hybrid keyed on the row's run density, and this change is
the half of it that is unconditionally right.

**And VGA followed**, `vga_blit_span`: the four planes take their data from
Set/Reset rather than from the CPU byte, so a run is one `out` for the colour
and then the same masked-byte shape the 1bpp writer has — which is why its
interior can be a `rep stosb` of a byte whose *value* is irrelevant, exactly as
`gfx_fill`'s own interior is. Enable Set/Reset is armed **once a call** and
cleared at the end, because it is the half that does not change between runs.

| the canvas, on `os8088_xt_vga` | runs/row | before | after | |
|---|---|---|---|---|
| `TEXTURE.BMP` | 84.9 | 4,226.2 ms | **2,163.5 ms** | **1.95x** |
| `FINE.BMP` | 308.0 | 14,401.6 ms | **7,151.1 ms** | **2.01x** |

Slightly under the 1bpp figure and for the obvious reason: a run costs two to
four `out`s here against none there, and an ISA `out` is not free.

Verified **0 differing pixels** on CGA, Hercules and VGA mode 12h with
`tools/ptcheck.py` (5 steps) and `tools/subcheck.py` (11), and separately with
`PTROW=1` on CGA and on VGA — `FINE.BMP`'s 1–2 pixel runs, where every run sits
inside ONE framebuffer byte and touches neither edge of it, which is the
narrowest case §5.4.1 has and the one a picture barely exercises.

**One 25-pixel `subcheck` difference is NOT a defect and is worth knowing
about**, because it will recur on every kernel-size change that crosses a
cluster: the drive-A Disk window shows `Free ...` for the SYSTEM disk, which
carries `KERNEL.SYS`, so this commit's 174 → 175 sectors is 139 → 140 clusters
used and one kilobyte less free. It appears in exactly the five steps where that
window's status line is on screen and in none of the others, which is what
identifies it; `make`'s own `N/354 clusters` line confirms it in one command.

### Set 44 — the blit stops working per run (SPEC.md §5.4.1.1)

docs/plans/completed/HANDOFF-REDRAW.md item B2, built without its hybrid. Same session, same
damage rect, cycle-accurate 5150/CGA, three run densities:

| Paint's canvas | runs/row | pre-§5.4.1 | span writer | **decoder** |
|---|---|---|---|---|
| `FLAT.BMP` | 1.0 | — | 132.1 ms | **517.6 ms** |
| `TEXTURE.BMP` | 84.9 | 5,526.2 ms | 2,430.7 ms | **516.6 ms** |
| `FINE.BMP` | 308.0 | 18,777.3 ms | 8,364.9 ms | **517.6 ms** |

**516.6 / 517.6 / 517.6 — a 0.2% spread across a 3.6x range of run density.**
That is the result: a blit now has ONE cost, and "never price a blit on flat
art" (Set 32) stops being a rule anyone has to remember. Against the span
writer it is **4.7x** on a picture and **16.2x** on detailed art; against the
run path this round started from, 10.7x and 36.3x. The price is the flat row:
132.1 → 517.6, **3.9x worse**, on the one operation nobody waits for.

**Three things this measurement corrects, and the first is a rule.**

**The estimate was 2.9x optimistic because it counted clocks and not BYTES.**
Item B2 predicted 4.71 µs a pixel from a textbook instruction timing; measured
it is **9.56 µs**. §5.7's own floor says why — **4.34 clocks per instruction
byte on an 8088** — and the loop is ~20 instruction bytes a pair, which is 10
a pixel, which is 43 clocks, which is 9.0 µs. The 8-bit bus starves the
prefetch queue, so on this machine **the size of a loop IS its speed** and a
clock-count estimate of a tight loop will always read low. *Count bytes.*

**So the crossover is ~10 runs a row, not 1.84** — still far below anything
with content in it (textured art is 55 a row over the damage rect, fine art
201), and still above flat.

**And the next step is visible in the same arithmetic**: the per-pair count
test is 8 of the 20 bytes. An unrolled four-pairs-a-byte loop, legal whenever
`x` is even, would be about twice as fast again — ~260 ms — at the price of a
second loop body for odd `x`.

**One bug, caught by the gate and worth naming**: the dither bit is
`parity XOR 1`, not `parity`. `sw_parity`'s `0xAA` has its bit SET at x = 0 of
an even row and bit 7 is the leftmost pixel. Inverted, it changes every
dithered pixel and nothing else — 20,532 differing pixels, which reads like a
far deeper defect than a single `xor al, 1`.

Verified **0 differing pixels** with `tools/ptcheck.py` on CGA, Hercules and
VGA mode 12h, and on CGA with `PTROW=1` (`FINE.BMP`'s 1–2 pixel runs). The
`subcheck` 25-pixel difference is Set 43's known one — `KERNEL.SYS` grew a
cluster and the drive-A window reports one kilobyte less free.

**Cost: `.text` +169, `.bss` +513, and it lands exactly ON `KERN_BUDGET`.**
`KERN_BUDGET`'s eighteenth move is one step to keep the tree buildable, and it
is an **ask** rather than a grant — the constant's own comment carries the two
ways to hand it back, both costed.

### Set 45 — the aligned bodies, and the parity nobody had looked at (SPEC.md §5.4.1.2)

Set 44's own closing arithmetic, built. The per-pair count test is 8 of the 19
instruction bytes a pair costs to fetch, and the boundary it looks for arrives
every *fourth* pair — so once the first destination byte is stored and the
phase is fixed, four pairs are one whole byte and the accounting is not needed
at all. Same Paint raise, same damage rect, cycle-accurate 5150/CGA:

| canvas x | phase | §5.4.1.1 | **§5.4.1.2** | |
|---|---|---|---|---|
| **74** | even, nothing pending | 516.6 ms | **259.1 ms** | 1.99x |
| **95** | odd, one bit pending | 508.3 ms | **299.0 ms** | 1.70x |

…and the "one cost" property survives: **259.1 ms at 85 runs a row against
260.2 at 308**, 0.4%. Against the run path this round started from, **21.3x**
on a picture and **72.4x** on detailed art. Predicted 2.05x from the byte
count and measured 1.99 — Set 44's *count bytes* rule holding on the first
estimate made under it.

**The finding is the second row, and it was invisible until it was looked
for.** The even body is reachable only at an even destination x, Paint's
template lands its canvas on one, and every gate and every measurement in this
whole round had therefore priced *one half of the routine* — with the other
half a **one-pixel drag away**. `PTNUDGE` (an odd sideways drag before the
cover/raise) is now an argument to both `tools/ptcheck.py` and
`tools/os88span.py`, and it is what showed the cliff: the same picture, the
same window, one pixel over, **508.3 ms against 259.1**. The odd body is 52
bytes per eight pixels against the even one's 37, the carry epilogue being the
whole difference, and it takes the spread down to 15%.

**The crossover moved with it, and docs/plans/LAST-DROP-PERF.md 3 is re-costed**: the run
path is still `830 + 371 x runs` µs a row and the decoder is now 1,948, so the
hybrid's band is **~3 runs a row** rather than Set 44's ~10, and what it buys
on flat art is 1.96x rather than 3.9x. Same verdict, less of it.

**A harness rule falls out of it.** *A gate that never moves the thing it
tests proves the alignment it happened to start at.* This is the second time
this round — Set 42's chrome flash measured a drag that vacated nothing — and
both had the same shape: a scripted session that reads as thorough because it
has many steps, all of them at one phase of the thing under test.

**One trap in the layout, and NASM catches it**: `loop .pair` is a short jump
and cannot reach over 90 bytes of unrolled body, so the two bodies live past
the routine's `ret` and the three "no pairs left" exits trampoline through one
`.nomore`. The first attempt put them inline, which is `short jump is out of
range` and not a silent wrong answer — the one class of layout mistake in this
tree that fails loudly.

Verified **0 differing pixels** with `tools/ptcheck.py` at **both phases** on
CGA and Hercules (`PTNUDGE=21` against a reference build of the same commit
without the change), at the even phase on VGA mode 12h and on CGA with
`PTROW=1`, and with `tools/subcheck.py` on CGA — 11 steps, 0 pixels, so Set
42's known 25-pixel free-space difference is gone with the cluster count back
where it was.

**Cost: `.text` +148.** `kern_big` is left with **63 bytes** in its image
rung against 211 — 449 of that rung's 512 spent — so the next byte added to
`.text` anywhere buys a whole 512-byte step; `kern_small` crossed one
(1,536 → 1,024 spare, two steps, still inside its own budget). `KERN_BUDGET`'s nineteenth move (+2,048,
granted with the eighteenth as one piece of work) is what that slack is drawn
from.

### Set 46 — Paint's palette stops being drawn (SPEC.md §11.96.11)

docs/plans/completed/HANDOFF-REDRAW.md item C, in the half that fits. **Paint has no raise
cache at all and the reason is memory** — over its whole content that is ~9 KB
on 1bpp, ~36 KB on VGA and ~150 KB grown, on top of the ~127 KB it already
holds — while its repaint is the most expensive in the tree.

**The measurement that decided the design** breakpointed the primitives
between `wm_draw_win` and the canvas blit and bucketed each by the rect it was
handed, so no package symbols were needed. Cycle-accurate 5150/CGA, Paint
covered by a Disk window and raised:

| region | `gfx_fill` | `hline` | `vline` | `frame` | `font_char` | total |
|---|---:|---:|---:|---:|---:|---:|
| **tool palette** | 225 | 184 | 23 | 12 | 7 | **451** |
| bottom strip | 64 | 27 | 26 | 13 | 1 | 131 |
| everything else | 10 | 2 | 4 | 1 | 5 | 22 |

**604 drawing calls, 421.8 ms — and 75% of it is a 44-pixel column** of eight
wells, eight 16×16 icons and the size boxes, none of which has changed since
the window opened. That is what said a BAND is enough and a general kept region
is not worth its code (§11.96.11.1): the strip is the other 99 ms.

So a window names one band on one edge, the cache banks that alone, and
`wm_damage` hands the app the content minus it:

| | before | after | |
|---|---:|---:|---|
| chrome, up to the canvas blit | 421.8 ms | **191.9 ms** | 2.19x |
| the canvas blit | 259.1 ms | 259.1 ms | — (same damage rect) |
| **the whole Paint raise** | **680.9 ms** | **451.0 ms** | **1.51x** |

Paint's cache is ~1 KB on 1bpp and ~13 KB on VGA, and **Paint needed no drawing
change at all** — `pt_draw_pal` and `pt_fsbed`'s bed for it were already gated
on §11.90.2's damage rect. Its side of this is nine instructions: name the band,
and promise `WF_SAVEU` only if the band was taken.

**One bug, and the gate is what found it — which is the transferable part.**
Two routines destroy `wm_su_son` and its four rect words on the way through a
restore, and **both are right to**: `wm_su_srect` spends the one-shot per window
so a skipped window cannot pass its rect to the next, and `wm_su_edge` reuses
the four words as scratch *on the explicit reasoning that the one-shot has
already been spent*. Restoring only the flag left `wm_damage` intersecting the
app's half against the BAND's rect, which is empty — so Paint was told it owed
nothing and correctly drew nothing: **19,696 differing pixels, the canvas never
repainted.** A span measurement had already shown it as a *win* (the whole raise
"190.8 ms" with no `gfx_blit4` in it at all), which is exactly what a
performance number looks like when the work has gone missing rather than got
cheaper. **A timing that improves by more than the change can explain is a
correctness question, not a result.**

Verified **0 differing pixels** with `tools/ptcheck.py` on CGA, Hercules and
VGA mode 12h against `make REDRAWFULL=1` (which refuses the band, so Paint
declines the promise and the reference is exactly today's behaviour), and with
`tools/subcheck.py` on CGA — 6 pixels, one digit of drive A's free space, the
kernel having grown a cluster.

**Cost: `.text` +417, and it is the last of the small kernel's.** `kern_big`
crosses one image rung and stands at 1,024 spare (two steps); **`kern_small` is
at 0 spare, exactly on `KERN_BUDGET`** — it builds, and there is not one byte
left for the next feature. That is a decision to take with whoever asks for the
next one, not a build fix.

### Set 47 — item D measured, and not built (SPEC.md §11.91.3)

docs/plans/completed/HANDOFF-REDRAW.md item D: key §11.91's marking on each window's **redrawn
region** instead of its rect. **A negative result, and the measurement is the
deliverable** — it costs one guest run and it stops the next session spending a
budget step on it.

**It can only ever spare a window marked TRANSITIVELY**, one that does not
overlap the damage rect but does overlap a marked window below. So the question
is how often that arises, and the session was built to favour it: three windows
(Drive A, Drive B, Note Pad), Note Pad parked over the *interior* of a Disk
window and clear of its frame, then dragged off. Cycle-accurate 5150/CGA, the
damage rect read out of the guest at the `wm_dmg_wins` breakpoint:

```
damage         (127,60)-(427,199)
win 0  Disk    (110,20) 320x155   overlaps the damage
win 1  Disk    (126,20) 320x155   overlaps the damage
win 2  NotePad (127,60) 260x155   the mover - marked unconditionally
```

**Three windows drawn, zero transitive marks.** A two-window drag draws two, of
which one is again the mover. The reason is structural rather than lucky: a
drag's damage rect is the union of where the mover WAS and where it IS, so
every window it uncovered overlaps it *by construction*.

Two more things stand in the way even where the case does arise. `wm_draw_win`
writes the outline, the drop shadow and the title bar **whole** whatever the
cache did, so a transitively-marked window is genuinely damaged unless it sits
strictly inside the lower window's interior — and windows here cascade 16px and
overlap at their edges. And **the fix cannot be a bounding box**: the outline's
bbox IS the whole window rect, so no accumulation of rects comes out smaller
than today's. It needs a rect LIST with union and intersection, in the routine
where a wrong answer leaves STALE pixels rather than extra ones.

**The other half of item D is the same conclusion by another route.**
§11.96.6's accumulated bounding box means the second window drawn restores the
first window's whole rect as well as the damage — the taper its own text names.
Computed on the measured geometry: window 1 restores rows 38..173 where the
ideal is 60..173, **136 against 114 — 19% of one restore**, about 4 ms of a pass
costing over 100. Same region, same reason, same answer.

**What would flip it**: a UI with small windows floating over large ones — a
palette, a tool window, an inspector — where the transitive case is the common
one rather than the absent one. os8088 has none.

**Cost of finding out: 0 bytes and four guest runs**, against several hundred
bytes and the riskiest routine in the window manager. That ratio is the argument
for measuring the case before building the mechanism, and it is the third time
this round has paid off (§19.2.3.1 and §48.18.1 are the others in this file).

### Set 48 — the cache holds four fragments, and Paint's chrome is 4.7x (SPEC.md §11.96.11.1)

Set 46 gave a window ONE band on one edge and took Paint's tool column out of
its repaint. This gives it four, so the bottom strip goes too. Same Paint
raise, same cycle-accurate 5150/CGA:

| | before the round | one band (Set 46) | **four (Set 48)** |
|---|---:|---:|---:|
| chrome, up to the canvas blit | 421.8 ms | 191.9 ms | **90.6 ms** |
| the canvas blit | 259.1 ms | 259.1 ms | 259.1 ms |
| **the whole Paint raise** | **680.9 ms** | 451.0 ms | **350.8 ms** |

**4.7x on the chrome and 1.94x on the raise.** Paint's cache is ~3 KB on 1bpp
against ~9 KB for its whole content, which is why it could not have one at all
before Set 44. Its side of this is two `OSAPI_WM_BAND` calls: the tool column at
launch, and the strip from `pt_bands` on every paint, because the strip's height
is `content − canvas` and the size boxes move it without moving the window.

**Three bugs, and all three are the same mistake in three places**: *a routine
that was right about "the buffer" is wrong about "a fragment of it".*

- **`gfx_save` writes `span+1` bytes a row, not `span+3`.** The +3 in the old
  size arithmetic is the image *plus* §11.96.2's two edge-scratch columns.
  Charged per fragment it put every later fragment's offset past its own
  pixels — 2,943 differing pixels, read as a stripe down Paint's tool column.
- **The edge scratch has to be SHARED and past every fragment.** Derived inside
  `wm_su_edge` as "past this rect's image" it is the same address while there is
  one fragment and lands inside the next one's pixels when there are four.
- **`wm_su_edge` patches at the FRAGMENT's base, not `WSU_IMG`.** Two symptoms
  at once and they looked unrelated: the left band's overhang column came back
  stale — a one-pixel line down the *outside* of the window, 100 px — while the
  bottom strip was corrupted where the misdirected merge landed, 326 px.

**And the second and third only showed on Hercules.** CGA passed the first fix
clean and Hercules did not, on the same binary: the covered rect on the CGA
session reaches the left band and on the Hercules one does not, so the two
adapters restore a different set of fragments. *Three adapters is not
belt-and-braces here; it is the only way this class of bug appears at all.*

Verified **0 differing pixels** with `tools/ptcheck.py` on CGA, Hercules and VGA
mode 12h against `make REDRAWFULL=1`, and with `tools/subcheck.py` on CGA — 11
steps, 0 pixels, which is also the proof that a window naming NO band takes
exactly the path it always did (fragment 0 is then the whole content).

**Cost: `.text` +559 over Set 44.** Both kernels cross one image rung and stand
at **512 spare, one step** — `KERN_SMALL_BUDGET`'s twentieth move is what paid
for it, and it is spent.


### Set 49 — Solitaire fills nothing twice (SPEC.md §43.9)

The question asked was whether §11.96.11's `wm_band` is worth anything to
Solitaire. **It is not, and measuring that is what found what is.** Solitaire
has promised `WF_SAVEU` since it was written and its content banks in ~3.7 KB
on 1bpp, so the raise cache already answers every partial case — a raise from
under another window **97.5 ms**, a window dragged off it **78.7 ms**, an
un-minimize **172.1 ms**, and `W_PAINT` running in none of them. A band is for
a window whose whole-content cache is unaffordable; this one's is affordable
and installed, and Klondike has no static furniture at an edge to name.

`gfx_blit4` is what makes those three claims checkable rather than inferred:
card backs are the only thing in this window that blits (§43.3), so a capture
with none in it is a capture in which `sol_drawall` did not run.

**What is expensive is the full repaint — a New Game, a Restart, a launch,
every `wm_paint_all` — and two of its fills were the same pixels twice.**
Cycle-accurate 5150/CGA, 220x136 content, the *same deal in both builds*
(`[osapi_seed]` written from the harness, because `sol_newgame` takes its
entropy from `OSAPI_RAND` and nowhere else — two runs of one binary otherwise
deal differently and no pixel or call count is comparable):

| | before | after |
|---|---:|---:|
| New Game — the app drawing itself | 789 calls, **664.2 ms** | 777 calls, **562.6 ms** |
| a window MOVE — through `wm_draw_win` | 978 calls, **934.6 ms** | 965 calls, **809.0 ms** |

**Exactly 12 fills and exactly 13**, which is the shape that says the change did
what it claims and nothing else: twelve pile wipes on both, plus the kernel's
white fill on the one that goes through `wm_draw_win`.

- **§43.9.2, the twelve wipes.** `sol_drawall` fills the whole content with felt
  and then `sol_drawpile` fills *each pile's rect* with felt again, except where
  `sol_covers` already declined. Per call: the whole-content fill **26.45 ms**,
  seven tableau column wipes at **11.85–12.93** (a column's rect is the full
  content height), five waste/empty-foundation wipes at **3.93–4.06** —
  **102.9 ms of 681.3, 15.1%**, for pixels that were already that colour.
  Measured after: **101.6 ms**.
- **§43.9.1, `WF_OWNBG`.** Solitaire predates §11.90.1 and is its second
  consumer. One fill of **~25 ms**, and as a *picture* it is Part 1's double
  draw at maximum contrast — the felt is `CGREEN`, which §39.4 reduces to
  **black** on both mono adapters, so every kernel-driven repaint was the window
  going white, then black, then filling with cards over two-thirds of a second.

**The repaint is ~91% floor and the call count is the only lever**, which is why
both of these are worth their size: 816 calls x PERFORMANCE.md Part 2's ~756us
is 617 ms of the 681. Nothing inside those calls was touched. This is §48.18's
finding in another package.

Verified **0 differing pixels** on CGA, Hercules and VGA mode 12h — three
captures each (the deal, the same board after a MOVE, and a Restart in place)
against a build of `HEAD`'s `solitaire.asm`, by `tools/solcheck.py`. The move is
in the session because `WF_OWNBG`'s failure mode is a pixel the app does not
write showing *what was there before*, which is only another window's content
once something has moved.

**Cost: the kernel is untouched.** `solitair.o88` 5,799 -> 5,823 bytes, which is
heap while the game is open and nothing when it is closed.

### Set 50 — Solitaire's drop redraws the cards that MOVED (SPEC.md §43.10)

Set 49 priced Solitaire's FULL repaint and left §43.7's incremental path alone
on the strength of its own reasoning: a move touches two piles, so it costs two
`sol_drawpile` calls and never a whole content. That is true, and it is not the
same claim as *a drop is cheap*.

**Measured on a cycle-accurate 5150 with a Hercules card, one card dragged off
a six-card run onto another column** — the commonest move in Klondike, driven
through the UART with the drawing primitives breakpointed and the board poked
to a chosen position so the case measured is the case chosen:

| | before | after |
|---|---:|---:|
| card faces drawn | 11 | 3 |
| drawing calls | 481 | 210 |
| guest time | **332.5 ms** | **171.2 ms** |

**Eight of those eleven faces were pixel-identical to what was already on the
screen.** Cards leave and arrive at the *top* of a column, so the ones
underneath do not move — and `sol_drawpile` erased and redrew them anyway,
because §43.7's keep stopped at the face-down run. The fan was `(cfd 2, cfa 5,
cfu 14)` before the move and after it, so nothing below the change had moved by
so much as a pixel.

**The two ratios differ — 2.3x the calls, 1.94x the time — because the faces
that survive are the expensive ones**: 41 calls per face on average before, 66
after. A buried card is a sliver that skips its centre pip and its bottom edge
(§43.3), and slivers are exactly what a keep keeps; what is left to draw is the
full-height card at the bottom of the column and the one that just arrived.

**A re-fan is the case where there is nothing to win, and it is not rare.**
`sol_colfan` tightens a column that would run past the content bottom, so on
CGA's 136-row desktop a column growing from 7 cards to 10 takes the face-up
step from 12px to 10px and *every* card in it really does move. Measured, that
same drop is **309 calls before and 309 after** — the shadow keeps nothing and
is right not to. The win is on the adapters with the room for long columns,
which is Hercules and VGA, and on the field machine that is the primary card.

**What it cost: nothing the kernel can see.** `solitair.o88` 5,823 -> 5,889
bytes of image and 1,276 -> 1,451 of bss — 203 bytes of shadow against the 28
the sliver cache used — all of it inside the package's own region, which is a
heap claim (§20.1). No kernel file changed.

**And §11.96's raise cache was asked whether it covers any of this. It does
not, and it is not idle either** (§43.10.1). The question arrived as *"a drag
and drop did not seem to use this buffer — maybe this is a global issue?"*,
which is the same words §11.96.4 was written for, so it was re-asked with the
instrument rather than answered from the document. Two scenarios added to
`tools/os88span.py`, cycle-accurate 5150/Hercules:

| | | |
|---|---|---:|
| `solraise` | Solitaire covered, then called to the front | `wm_su_try` → `gfx_restore` **15.24 ms** |
| `sol` | a Disk window dragged **off** Solitaire | `wm_su_try` → `gfx_restore` **32.76 ms** |
| `dragoff` | ...and the same for two Disk windows, as a control | `wm_su_try` → `gfx_restore` **10.84 ms** |

**Zero `gfx_blit4` in any of them**, so `sol_drawall` ran in none — against
§43.9's 681 ms full repaint. The buffer works, for this package and generally.
What it cannot do is a card drop: §11.96.4's bank **drops the front window's
cache and takes everybody else's**, and the window a card is being dropped on
is by definition the front one. The two mechanisms compose — the cache for
what another window covered, the shadow for what the app moved itself — and
after this change they compose over an incremental drawing that is exact.

**One measurement here was wrong before it was right, and the reason is in
`os88span.py`'s own docstring.** A first pass with a hand-rolled probe reported
`wm_su_try` firing **zero** times on a Solitaire raise whose picture came back
perfect, which reads as "the cache is being bypassed" — the very claim under
test. It was the harness: the probe sent its press and release as back-to-back
raw packets, which the 1200-baud UART drops (`subcheck.pclick` exists for
exactly this), and armed the breakpoints before driving the input instead of
after. **Drive the input before arming and send only the last packet**, which
is what the scenarios above do and what that file has said since Set 30.

**Verified by comparison, not by argument.** `tools/solcheck.py` grew a PLAY
phase for this: fourteen real drags chosen from the guest's own board (so both
builds play the same game off the same seeded deal), including a six-card run,
a three-card run, waste plays, a foundation play that empties a column outright,
and Auto Finish — capturing after every one. The gate is that the incrementally
drawn content equals **the same position forced through a full `W_PAINT`**:
**0 differing pixels on Hercules and 0 on CGA**. That comparison needs no second
build, which is what makes it the strong one — a wrong keep is a card left
standing where a card no longer is, a real picture rather than a broken-looking
one, so nothing about the screen would say so.

**`make SOLNOKEEP=1` is the second build, and it found something that is not
this change.** It stubs `sol_keep` to 0, so every column is erased and redrawn
whole — strictly more drawing than either §43.7 or §43.10 — and its own content
then differs from *its own* full repaint by **12 pixels**: one column, one pixel
wide, twelve rows tall, at a tableau column that the move in question neither
redraws nor keeps. Two independent runs of it are byte-identical to each other
and both carry it, so it is deterministic rather than a timing or cursor
artifact; it appears at one identifiable step — a six-card drag whose outline
crosses four columns — and survives every later move, which is what a stray
pixel in a column nothing repaints does.

**It is unexplained and it is not safely a property of the knob**, because
`keep = 0` is a state the shipped build reaches too: on the first draw after
`sol_pinv`, and after any re-fan. What is established is the paragraph above —
the shipped build's own output is exact against a full repaint on both 1bpp
adapters — and not a clean cross-build diff, which this did not produce (15 of
19 captures identical, 4 differing by those same 12 pixels, with the reference
the build that disagrees with ground truth). Worth an investigation of its own;
the trace to start from is which drawing call touches that column during that
step, since neither pile being redrawn owns it.

Three things the harness had to be taught first, and each of them made a broken
build look like a passing one:

- **The listing has to be of the build that is there.** A package's bss names
  are `equ`s over `os88_image_end` with no map, so the offsets are walked out of
  the source and checked against an instruction in the listing — and the listing
  was being assembled without the knob's `-D`, so it described the other build.
  It was caught only because the two images happen to differ in size.
- **The crop has to be in guest coordinates.** `solcheck` cropped the card's
  rasterised frame, which on Hercules is 720x350 for a 720x348 screen at
  dx = -16 (`sucheck.fb` has said so for as long as it has existed). Both builds
  are offset the same way so a cross-build diff survived it; a comparison across
  a window MOVE does not.
- **Blanking the mouse cell is not enough when the two captures are different
  steps.** The pointer is somewhere else at each, so one image gets a black box
  where the other has cards — 321 pixels of difference, in BOTH builds, which is
  what said it was the harness. The arrow is parked clear of the window now and
  the blanking is belt and braces.

### Set 51 — a window MOVED replays its content (SPEC.md §11.96.12)

Set 50's question came back one level up: *"drag the whole Solitaire window by
its title and it redraws its entire screen card by card, instead of from its
last full window shadow buffer — I'm not sure if this is global or not."*

**It was global**, and `tools/winmove.py` was written to price it. Cycle-accurate
5150/Hercules, each window dragged by its own title bar:

| | drawing calls | guest time | the tell |
|---|---:|---:|---|
| a Disk window | 207 | **236.6 ms** | 71 `font_char` — the listing re-lettered |
| Solitaire | 1,016 | **914.7 ms** | 22 `gfx_blit4` — every card back again |

`wm_su_try` appeared in both traces and `gfx_restore` in neither: the dragged
window is FRONT, so §11.96.4 had dropped its cache, and `wm_su_ck` compares the
absolute content rect, which a move changes in all four numbers.

**The fix is a relabel, not a mechanism.** `wm_dc_take` banks through
`wm_su_take` at the old position and moves the claim's header by the drag's own
delta; `wm_su_ck` then agrees and the raise cache's own restore — fragments,
`wm_su_edge`, free — does the rest. The same drag through both builds
(`make DRAGCACHE=0` is the A/B), Solitaire, (231,20) → (167,20):

| | drawing calls | guest time | its cards |
|---|---:|---:|---|
| `DRAGCACHE=0` | 981 | **954.3 ms** | 22 `gfx_blit4` |
| with the cache | 210 | **462.4 ms** | **0** — one `gfx_restore` |

**4.7x the calls, 2.06x the time.** What remains is honest: the window
*underneath* is genuinely revealed and must be redrawn, which is most of the
462 ms.

**Cost: `.text` +174 bytes — and what that costs the MACHINE depends on the
base it lands on, which is worth stating because both numbers are real.** On
the branch it was written against it crossed no rung and the footprint moved
**+0**. Merged onto `elendilon`, where §2.6's cold-segment round had left the
image rung with under 200 bytes of slack, the same 174 bytes cross it:
`KERN_SIZE` 102,912 → **103,424**, `KERN_BUDGET` spare 2,048 → **1,536
(3 steps)**. That is
docs/KERNEL-MEMORY.md's accounting rule working as written — a change that
crosses no rung is not free, it has spent slack that belonged to the next
feature, and here the next feature was the merge itself.

The other half of that round is the good news: `.text+.bss` is **51,787 of
65,536** afterwards, so **13,749** are left against the ceiling that cannot be
raised — where this change's own branch had 228.

**Verified: 0 differing pixels of 250,560 on Hercules and of 128,000 on CGA**,
whole screen, against the reference build — and `gfx_restore` fires for
**Fractal**, which promises no `WF_SAVEU` and has a live worker, which is what
says every window is eligible rather than only the ones §11.96.1 marked.

Four things this cost, and every one of them made a working build look broken
or a broken one look fine:

- **The collector ate the first hit.** `burst` opened with `run`, and the guest
  is already stopped at the *first* symbol of the operation when it is entered —
  which is precisely the routine under test. `wm_dc_take` was executing all
  along and simply never appeared, which read as "the new code never runs".
- **The first honest trace then showed the bank succeeding and the restore
  refusing**, and the reason was real rather than a slip: the test drag moved
  the window's bottom *below the screen* (content `y2` 361 on a 348-row
  Hercules), which `wm_su_try` correctly refuses. `wm_dc_take` asks that
  question up front now, so the ~4 ms of claim and save is not spent on a
  window that will be drawn in full anyway.
- **782 differing pixels that were two different card games.** Solitaire seeds
  from `GET_TICKS`; the gate now pins `[osapi_seed]` and presses N, which
  `tools/solcheck.py` documents in capitals.
- **`os88sym` refused to run against the knob build at all** — correctly, since
  a map of a different kernel is a wrong answer rather than a missing one. It
  reads `$OS88_DEFINES` now, so every tool layered above it (`os88geom.word`,
  `sucheck.fb`, `Marty.sym`) can drive an A/B build without threading defines
  through each one. That trap is named in `os88span.py`'s docstring and had no
  remedy until now.

### Set 52 — VGA wants the byte boundary MORE than mono does (SPEC.md §11.94)

`WF_SNAP` was gated on `[vid_mono]` for most of its life, on the premise that
what snapping buys is `font_run`'s single-store cell path — which is genuinely
1bpp-only — and therefore that on VGA the flag is a no-op costing 8px drag
steps for nothing. **The premise measures false, and the refutation was already
printed in SPEC.md §11.94**: its `-icount` table said 2.1% on Hercules against
5.8% on VGA, sitting directly above the paragraph explaining that the flag does
nothing there. The number had been filed as a fact about `font_run` rather than
about *alignment*.

**Mode 12h is eight pixels to a byte** — four planes of one bit each — so an
unaligned 8x8 cell spills into a second framebuffer byte on VGA exactly as on a
Hercules, and `font_char`'s planar `.vram` path pays for the spill with a second
`GC8 Bit Mask` `out` and a second latched read-modify-write, once per row per
cell. Its `.no_second` early-out is taken only when `x & 7 == 0`.

Measured, `tests/typebench` (40 keystrokes, whole 40-cell line redrawn after
each — what `np_redraw` does to its dirty band), cycle-accurate 4.77MHz 8088;
Hercules on `os8088_5150_herc` with the period IBM ROM, VGA on `os8088_xt_vga`:

| adapter | CHAR aligned | CHAR skewed 5 | one `font_run` | alignment is worth |
|---|---:|---:|---:|---:|
| Hercules | 1424 ms | 1472 ms | 316 ms | **3.4%** |
| VGA | 1013 ms | 1108 ms | 996 ms | **9.4%** |

**The adapter the gate excluded gains 2.8x the one it was written for.** The
`font_run` column is the other half of the story and is why the premise was
believable: on Hercules the run is **4.5x** the CHAR pair (the single-store
path), and on VGA it is level with it (ratio 101) because a run there falls back
to `gfx_fill` + `font_str`. The fallback's *glyphs* are what come out aligned,
and that is where the 9.4% lives.

`tests/gfxbench` on `os8088_xt_vga` prices the primitive the same way:

| row | µs |
|---|---:|
| `PAIR 10 aligned` | 6984.93 |
| `PAIR 10 skewed 5` | 7855.51 |
| `FONT_RUN 10 aligned` | 7192.01 |
| `FONT_RUN 10 skewed` | 8051.55 |

**12.5%** and **12.0%** — and the report's own derived `skewPAIR/RUN x100` row
reads 109.

**The real consumer was paying it.** Note Pad on VGA opened with its content
origin at **x = 61**, which is skew 5 — the exact column typebench's skewed row
measures — read both out of the guest (`W_X` 60) and off the framebuffer. With
the gate removed it opens at 56. Timer lands at 328 and the Task Manager at 248,
both aligned, both verified by reading `wm_wins` rather than by looking.

Two things worth keeping:

- **Removing it is a no-op on mono by construction** — the deleted instructions
  are a `cmp`/`je` whose branch was never taken there — and that was checked
  rather than claimed: identical 7-step scripted sessions (boot, Disk window,
  folder, launch Note Pad, type, drag, type again) against a reference kernel
  with the gate restored are **0 differing framebuffer bytes** on Hercules and
  on CGA. The only bytes that ever differed were a **20-byte 6x6 box at
  x = w−16, y = 6..11** on both adapters — the menu bar clock's last glyph
  cell, `00:01` against `00:02`, which advances with wall time and landed on a
  different step on each adapter. A diff that lands in the same relative
  6x6 box on two different geometries is a clock, not a regression.
- **It made the kernel smaller**: `.text` −18, `.cold` −4,
  footprint unchanged. Removing a gate removes code.

The cost is real and it is the one the old comment named: **8-pixel horizontal
drag steps on VGA**, on every window carrying the flag. Verified from `W_X` 55 —
a 3px and a 5px drag land back on 55, 9px steps to 63, 14px to 71, every landing
with an aligned content origin.

### Set 53 — alignment becomes the default, and a stamp that never worked

Set 52 removed `WF_SNAP`'s `[vid_mono]` gate. This inverts the flag: `WF_NOSNAP`
(SPEC.md §11.94.1), so **every window keeps its content origin on a multiple of
8 unless it opts out**, and `wm_create`'s `mov word [bx+W_FLAGS], 1` is the whole
mechanism — no template word, nothing to remember where a window is made, and a
reused record snapped again by construction.

**The published slot did not change contract**, which is what kept the cost at
zero: `OSAPI_WM_SNAP` still means "AL non-zero = keep me aligned", so every
historical `AL = 1` caller now asks for something it already has and no `.o88`
was invalidated. What moved is only what a window that never calls gets.

**Measured, all three adapters, cycle-accurate 8088.** Windows that had never
asked and are now aligned:

| window | content origin before | after |
|---|---:|---:|
| Disk window (VGA) | 111 (≡ 7) | 104 |
| Disk window (Hercules) | — | 104 |
| Control Panel (Hercules) | — | 160 |
| About box (Hercules) | — | 168 |
| Note Pad (VGA) | 61 (≡ 5) | 56 |

**The Disk window is the case that justifies the inversion, and the scroll path
is the thing to check.** §22.11's `fm_scrollpaint` rounds its blit span INWARD
because a row's icon starts at `fm_cx + 4`, and the strip it cannot move is
`(8 − ((k+4) mod 8)) mod 8` px for a content origin `≡ k (mod 8)` — so aligned,
`k` is always 0 and the strip is always 4px, where unaligned `k = 4` came up one
position in eight and cost nothing. §22.11.1's strip pass therefore now always
runs. Against that: the ~40 `font_str`s at `fm_cx + 24` all land aligned.
Verified — three arrow-clicks of scroll, then the same state forced through a
full repaint (drag out 40px and back, which a snapped window returns from
exactly): **0 differing framebuffer bytes on VGA and on CGA**, the only diff
being the menu bar clock's last glyph cell.

**And it found a Makefile bug that has been live for most of this tree's life.**
`$(VIDSTAMP)` exists so that changing a knob rebuilds the kernel — the trap
CLAUDE.md names for `VIDEO=`, where booting the previous adapter "reads exactly
like the probe being broken". Its `rm -f` list covered `kernel.bin`, and
`kernel.bin` **is not assembled from source**: `os88mod.py` splits it, `ctrl.drv`
and `format.drv` out of `kernel-full.bin` (SPEC.md §2.8), and `kernel-full.bin`
depends on the sources alone. A knob changes the command line and no source — so
deleting only `kernel.bin` re-ran the split on the PREVIOUS knob's
`kernel-full.bin`, and `make VIDEO=cga` after a plain build shipped a
`KERNEL.SYS` and two `.drv` files with no CGA in them. Silently.

Found by accident and measured both ways: an incremental plain rebuild after
`make SNAPAUDIT=1` produced an image **39,504 bytes** different from a clean one;
with `kernel-full.bin`, `ctrl.drv` and `format.drv` added to the stamp's list it
is **0**. Every VIDDEF knob was affected — `VIDEO=`, `RTC=`, `DISKCNT=`,
`REDRAWFULL=`, `DRAGCACHE=`, `NOSPLIT=`, `FONT=`, `RAMKB=`. **Any A/B in this
tree taken by flipping a knob without `make clean` in between is suspect**, and
that includes ones whose numbers are already in this file.

**`make SNAPAUDIT=1` is the new instrument** (SPEC.md §11.94.2): a histogram of
every glyph's `x & 7`, split four ways by `wm_pkgcall`'s stacked `snap_cur` so
what a window draws inside its own callback is counted apart from the chrome
around it, and filterable to ONE window from the host. It only means anything
now that alignment is the default — with the origin on a multiple of 8, a
glyph's screen `x & 7` IS its content-relative one, so a non-zero bucket is the
app's own offset. §11.94.3 is what it and the constants together found.
**It has an unexplained artifact**: a constant 4 glyphs in bucket 7 per window
per forced repaint, so counts under about ten say nothing.

### Set 54 — snapping in Y buys nothing, and the scroll recomputes what it could add

The Y question was left open by Set 53 and `docs/plans/completed/SNAP-PLAN.md` §6. It is
answered: **a `WF_SNAP` in Y would gain nothing on any adapter**, and the
investigation redirects to something that does.

**Why text has exactly zero y-dependence.** The vertical layout is SPEC.md
§39.3's banked framebuffer — VGA 1 bank (`bmask` 0, `rowadd` +80), Hercules 4
(`bmask` 3, `rowadd` +0x2000, `wrapfix` +0x805A), CGA 2 (`bmask` 1, `wrapfix`
+0xC050) — and `gfx_nextrow` pays one extra `add` only on the step that carries
out of the last bank. **A glyph is 8 rows and 8 is a whole multiple of both 2
and 4**, so among the 8 advances an 8x8 cell makes, the number that wrap is
exactly 8/banks wherever the cell starts: among any 8 consecutive rows, exactly
4 have `y & 1 == 1` and exactly 2 have `y & 3 == 3`. Not approximately — there
is nothing to recover. On VGA there are no banks at all. This is the opposite
of the x case, where §6.1.4's arithmetic showed an unaligned cell spans two
framebuffer bytes and must read-merge-write both; there is no vertical
equivalent, because a row is a row whatever y it is.

**Fills already solved the row-step problem, and note HOW.** `sw_plane_op`
holds `gfx_nextrow`'s two parameters in registers so a row step is three
register instructions (§5.7) — by holding the increment, not by constraining y.
Measured confirmation, and it is a pleasing one: **a breakpoint on
`gfx_nextrow` during a Hercules desktop paint never fires**, because every row
loop that matters has inlined it.

**What the investigation found instead.** `gfx_scroll`'s two backends compute a
full row address PER ROW for an address that advances by a constant —
`vgas_lincopy` two `mul word [vid_stride]`, `vgas_bankcopy` two `gfx_rowbase`
calls, each a `mul` plus a variable `shr` plus a bank-table lookup plus
call/ret. Measured, cycle-accurate 4.77MHz 8088, Hercules:

| | measured |
|---|---:|
| `gfx_rowbase`, one call | **11 instructions, 319 cycles = 66.84 µs** |
| `GFX_SCROLL 256x128` | **51,229 µs** = 400 µs/row for 32 bytes |
| `GFX_FILL 256x128`, same bytes, register row step | 24,338 µs = ~185 µs/row |
| `GFX_SCROLL 256x128` on VGA | 29,096 µs = 227 µs/row |

The `gfx_rowbase` figure is a breakpoint-and-step measurement, not a model: two
of them are **134 µs of the mono scroll's 400 µs per row, a third of it**, and
the fill doing comparable per-row work costs less than half as much per row.
Estimated **~1.45x on mono** (51,229 → ~35,000 µs) and ~1.3x on VGA if the
scroll adopts the fill's shape. Cost it against §48.18.1 before building — that
one recovered 4% and was dropped — but this is per-row rather than per-call, so
it scales with the band's height.

**And this is where a vertical quantum finally earns something — `nbanks`, not
8, on the scroll DELTA rather than a window origin.** The constant-delta trick
needs `rowbase(y+dy) − rowbase(y)` equal for every row. On VGA that is
unconditional (linear: `dy × stride` for any `dy`), so the VGA backend can drop
its per-row multiplies today with no precondition at all. On the banked
adapters it holds iff **`dy ≡ 0 (mod nbanks)`** — a multiple of 2 on CGA, 4 on
Hercules. The tree's deltas already qualify (Note Pad's 32px row step, the Disk
window's 16px `FM_ROW_H`); the one exception is Note Pad's find panel, whose
29/41px shift §27.10.2 chose deliberately. Even unaligned, the general path can
halve its arithmetic by walking the destination with the register step and
paying `gfx_rowbase` for the source alone.

**So the lever is the increment, not the origin** — which is the same shape as
§5.7's answer and as `sw_plane_op`'s: on this machine you win by not
recomputing, not by constraining where things sit. An 8px vertical drag quantum
would have been the visible price of the wrong answer, and a dearer one than
the horizontal quantum: a window steps more noticeably on a 348-row screen than
on a 720-column one.

### Set 55 — the drag cache's phase snap is now a no-op, and that is the win

§11.96.13 added `ui_drag_phase` because the drag cache can only replay pixels at
a `dx` whose low three bits are 0, and a hand drops a window on an arbitrary
pixel — so seven drags in eight refused and redrew in full. It bought that with
up to 7px of horizontal drop precision "paid by every window on every adapter".

**Set 53's inversion has since made it free, and the two pieces of work were
done independently.** Alignment is the default now, so `wm_snap_ax` puts `W_X`
on `≡ 7 (mod 8)` before `ui_drag_phase` runs and `ui_origx` is on it too: every
legal x a drag moves between is one phase, so `dx` is a multiple of 8 **by
construction**. Measured at the routine's own entry with a breakpoint, a
13-pixel drag of a Disk window:

| window | `W_X` | `ui_origx` | `dx` | `dx & 7` | phase snap |
|---|---:|---:|---:|---:|---|
| default (snapped) | 111 | 103 | +8 | **0** | **moves nothing** |
| `WF_NOSNAP` poked in | 124 | 111 | +13 | 5 | moves it 5px |

Identical on `os8088_5150_herc` and `os8088_xt_vga`. The counterfactual is the
half that makes it evidence rather than a coincidence: the flag was written into
the live window record from outside the guest, and the same drag then behaved
exactly as §11.96.13 described the whole tree behaving.

So the drag cache reaches its fast path **structurally** rather than by
correcting each drop, §11.96.13's 7px is a cost no window in the tree pays, and
the routine is now the fallback for the two cases `wm_snap_ax` declines — an
opted-out window, and one too wide for the snap to fit. **Keep it**: in both,
the phase really is a coin toss. And keep `ui_drag`'s ordering, because
`ui_drag_phase` above `wm_snap_ax` would bring the coin toss back.

**Two gates, and only one of them is an alignment question.** §11.96.13 is a
horizontal byte phase and generalized snapping subsumes it. §11.96.14 — a
window's vertical extent running off the screen — has no quantum in it at all:
there is no sub-row unit vertically (Set 54), so no snapping in x, y or
otherwise moves it, and a Solitaire whose 303 rows do not fit a 305-row band is
not made to fit by aligning anything. Clipping was the only answer. Conflating
the two is easy enough that both sections now say which they are at the top.

### Set 56 — the scroll stops recomputing its row address: 1.49x and 1.52x

Set 54 found `gfx_scroll` computing a full row address for both ends of every
row when the address advances by a constant, and priced the waste with a
breakpoint: `gfx_rowbase` is 11 instructions and **319 cycles = 66.84 µs** on a
Hercules, so two calls were 134 µs of a 400 µs row. Built (SPEC.md §5.5.1).

| `GFX_SCROLL 256x128` | before | after | |
|---|---:|---:|---:|
| Hercules | 51,229.07 µs | **34,471.99 µs** | **1.49x** |
| VGA | 29,095.95 µs | **19,194.37 µs** | **1.52x** |

400 → 269 µs a row on Hercules against the 134 µs the change removes, so the
saving landed where the measurement pointed. **VGA beat its own estimate** —
~1.3x predicted, 1.52x measured — because the two `mul`s were a bigger share of
a shorter per-row cost there, and the rewrite also took `cld` and two adds out
of the loop.

**`GFX_FILL 256x128` reports byte-identical counts in both runs** — 174,235 on
Hercules, 100,611 on VGA — which is the control that makes the comparison mean
anything: the fill was not touched, so two runs agreeing on it are two runs that
can be compared on the scroll.

**`make SCROLLROW=1` is the reference build, and it reproduces the previous
kernel's image byte for byte** (md5 47074a3c…, the same image shipped at
9abacfa) — which is how the A/B proves the reference arm really is the old code
rather than something that merely resembles it.

**A scroll is a COPY, so byte identity is the whole claim**: a wrong delta shows
the wrong pixels, not no pixels, and "it looks right" is exactly what a wrong
offset also looks like. Verified against `SCROLLROW=1` on identical scripted
sessions:

| adapter | what it drives | steps | result |
|---|---|---:|---|
| VGA | Note Pad caret scroll, both directions + page jumps | 6 | **0 differing bytes** |
| Hercules | the same | 6 | identical md5 at every step |
| CGA (2 banks, not 4) | Disk window row scroll + page jumps | 5 | identical md5 at every step |
| Hercules | Note Pad's find panel — `dy` 29 then 41, **UNALIGNED** | 4 | identical but for the clock's last glyph cell |

That last row is the one that matters most for the banked fast path: it is the
tree's only scroll whose `dy` is not a whole number of banks, so it proves the
dispatch still falls to the general form instead of taking a constant delta that
does not exist there.

**One bug, and it is SPEC.md §5.7.1's rule arriving from the other side.** The
first version stepped the destination with `add di, stride` and was wrong on
every adapter — **`rep movsb` has already advanced DI by the row's byte count**,
and the reference form never had to care because it recomputed DI from scratch
each row. 14,580 differing bytes on the very first VGA capture. The fix is free
on the linear path (fold `-nb` into the increment, which is computed once) and
one `sub di, [vgas_nb]` on the banked one, where `gfx_nextrow` is
column-preserving and so has to start from the column it is preserving. **The
A/B is what caught it**: the pixels were plausible, the window looked like a
window, and nothing errored.

**Cost: `.text` +116 — but the image rung is down to 48 bytes
of slack** (164 before). The next addition to `.text` anywhere buys a whole
sector, which is the guard working rather than this change being dear.

### Set 57 — the audit's "artifact" was a window CAPTION, and the tool was right

`make SNAPAUDIT=1` carried a documented unexplained artifact: every window's
callback reported a **constant 4 glyphs in bucket 7** whatever the app, which
made any count under about ten worthless and left Piano, Arkanoid and Missile
Command unresolved in `docs/plans/completed/SNAP-PLAN.md`.

**It was `wm_draw_title`.** A caption's pen is **centred in the title bar by the
kernel** and no application can influence it, and it was being attributed to
whichever `wm_pkgcall` bracket happened to be open. The constant 4 was the
**`'APPS'` caption of the Disk window sitting behind every app under test** —
four characters, identical in every run, which is exactly why it read as an
instrument fault rather than as data. `wm_draw_title` suspends the attribution
now, keying on who *chose* the pen rather than on who is on the stack.

Measured after: the audited window reports **nothing** of its own and
`snap_kchar` grows by exactly the two captions — 151 → 165, gaining `[3:10, 7:4]`
for `'ArtfulType'` and `'APPS'`.

**What made it findable was logging the CHARACTER**, and two ways of reading a
stack produced confident nonsense on the way there:

- The caller's `AX` is at `[ss:sp+2]`, not `[ss:sp]` — the latter is the saved
  `BX`, which is **constant inside `font_str_x`'s loop** and therefore looks
  exactly like a real answer. Every logged character came out `'R'`.
- A return address must be resolved in **`KERNEL_SEG` only**: `.cold` code
  cannot near-call `font_char`, it goes through a far `cw_` shim (SPEC.md §2.6),
  so resolving against `.cold` too picks a nearer symbol by accident — it named
  `dskw_rbody.fatname`, a *disk* routine, as the thing that drew a glyph.

Both are the same shape as this session's other traps: **a wrong reading that is
stable is indistinguishable from a right one**, and only a value that had to
vary — the characters spelling `APPS` and `ArtfulType` — could tell them apart.

**Three corrections to §11.94.3's list fall out**, and they are corrections in
the direction of less work rather than more:

- **Hello is not a defect at all.** `hl_line` centres every string —
  `(HL_CONT_W - width)/2 + content_left` — so it is §3's category 2. Its earlier
  "≡ 3 for 5 of its 35 glyphs" was its caption plus that centring.
- **ArtfulType's "≡ 3 (measured)" was its own caption**, ten centred glyphs the
  kernel drew. Its literal 14 stands; re-audit before moving anything.
- **Fractal is confirmed and is the worst in the tree**: 2,801 glyphs in one
  launch, **16% aligned, 2,323 of them at bucket 2** — the status row redrawn per
  progress tick, at the `FR_X_*` constants the static pass had already named.

**And a note for whoever finishes the list: a drag no longer forces a repaint.**
§11.96.12's cache replays the content instead of calling `W_PAINT`, so a dragged
window reports nothing — which is what the first version of this survey
measured. Reset with no filter and then LAUNCH the app.

**Cost: nothing.** All of it is inside `%ifdef SNAPAUDIT`, and a plain build is
**0 differing bytes** against the same commit before this work.

### Set 58 — the Disk window and Fractal go on the grid, and one of them was not an alignment problem

Emulator: MartyPC, cycle-accurate 4.77MHz 8088, `os8088_5150_cga` /
`os8088_5150_herc` / `os8088_xt_vga`. Two items off docs/plans/completed/SNAP-PLAN.md's list,
and the second is the interesting one.

**The Disk window (SPEC.md §22.11.1.1/§22.11.2, seven constants + two): 0 bytes.**
`.text`, `.bss`, `.cold`, `.lowbss`, `.ovl` all **+0**,
`KERN_BUDGET` spare unchanged at 3,072 — every one of the nine is an
`add`/`sub reg, imm8` at both the old value and the new. What moved: the header
pen and the status line's 6 → 8 (with their truncation constants 14 → 16 and
12 → 14), the row icon 4 → 8, the row name 24 → 32, the name budget
`(cw-88)/8` → `(cw-96)/8`, `fm_scrollpaint`'s strip test 4 → 8, `FMI_CELL_W`
78 → 80 and the grid icon `fm_cellx + 31` → `+ 32`.

**Two things the numbers could not see, and one of them was in this tree's own
notes.** docs/plans/completed/SNAP-PLAN.md said an aligned content origin makes
`fm_scrollpaint`'s left strip *always* 4px wide, so §22.11.1's strip pass runs on
every scroll; that is backwards — `fm_bx1 = align_up(fm_cx)` and an aligned
`fm_cx` already is a multiple of 8, so the strip is **empty** and §11.94.1's
default had retired that pass already (it used to fire on three window positions
in eight, not one). What 4 → 8 actually buys is that `ico_pass` lands each
16-pixel icon row in a **three**-byte window at a shift of `x & 7` and at shift 0
the third byte is always zero and skipped — two latched read-modify-writes a row
instead of three, on both the mask and the data pass — plus the pass becomes
unreachable at *every* window position rather than only the aligned ones. In the
grid that argument is worth more: the columns started at 0, 78, 156 = **0, 6, 4
mod 8** and the icon's own centre was 31 = **7 mod 8**, the worst phase there is.

And moving the icon to +8 with the name still at +24 put the 16px icon cell's
right edge **exactly on the name's first letter** — `ARTFUL.O88`'s A against the
app diamond. Both numbers are multiples of 8, the kernel is 0 bytes bigger, and a
four-row scroll stayed byte-identical to a full repaint on all three adapters:
**nothing in the verification recipe could see it.** A 5x crop could. That is now
a rule in docs/plans/completed/SNAP-PLAN.md §5 — look at the pixels that moved, every item.

**Fractal (SPEC.md §40.2.1): 2,557 glyph cells → 565, 4.5x — and it was not an
alignment item.** Set 57 put it first of what was left (2,542 glyphs sampled,
12.5% aligned, 2,222 in bucket 2). The reason those glyphs existed is that
`fr_status_maybe` runs up to a hundred times a render and called the FULL strip
painter each time: a white fill plus five re-lettered fields, to move one digit.
Nothing but the percentage can change while a render runs — type, zoom and
palette all go through `fr_kick` — so a tick now draws ONE field as one opaque
`font_run` padded to `FR_PCT_CELLS`, and the five pens became multiples of 8
(`FR_X_NAME` 8, `FR_X_ZOOM` 128, `FR_X_ZNUM` 168, `FR_X_PCT` 200, `FR_X_PAL`
248).

Measured with `make SNAPAUDIT=1`, **one byte-identical kernel and two apps
images** so the package is the only variable, over one `View ▸ Redraw` render:

| | `font_char` calls | `font_run` calls | glyph **cells** | aligned |
|---|---|---|---|---|
| before | 2,542 | 3 | **2,557** | 12.5% |
| after | 50 | 103 | **565** | **100%** |

The cells column prices a `font_run` at its width (5) rather than at one call,
because the raw totals would flatter the new build by counting a five-cell run as
a single glyph. Off-grid glyphs 2,222 → **0** — not aligned, *gone*, which is the
better of the two outcomes. ~100 `gfx_fill`s a render go with them. Package
+79 bytes of heap; **0 bytes of kernel**.

**The two halves are one change.** `font_run`'s single-store cell path needs
`[vid_mono]` *and* `x & 7 == 0` (§6.1), so on the adapters this app is slowest on
the aligned pen is what makes the opaque run pay — and `snap_hrun` reported all
103 runs in bucket 0, which is what says the fast path was reached rather than
merely permitted.

**These are COUNTS, under `-icount`-equivalent conditions on a cycle-accurate
8088 — not microseconds on iron.** Part 2's ~1ms per glyph cell puts 2,557 cells
at ~2.6 s of drawing per render against ~0.57 s, and ~100 fills at ~756us each at
another ~76 ms; treat those as arithmetic from measured constants, not as field
figures. The 5150 is where they would land.

**Two harness traps, both of which produced a confident wrong answer:**

- **`m.advance()` runs a bounded amount of guest time and STOPS.** A poll loop
  that ends in one leaves the machine paused, and a paused guest processes no
  UART packets — so every later `os88mouse` call fails with "stuck at" its
  starting position, which reads exactly like a broken hit-test. One `m.run()`
  between the loop and the first click.
- **A stash-for-reference build leaves `build/` holding the REFERENCE.** Two
  scratch images copied after `git stash pop` but before the rebuild were the old
  package, and the run reported `image 3138` — the ref's size — while claiming to
  test the new one. Related and worse: `cp file backup` run twice, the second
  time after the file was already modified, captured the change the restore was
  meant to undo, which is how b3c5219 shipped half of the grid change
  undocumented. **Rebuild after the pop; never reuse a backup path.**

### Set 59 — Note Pad's panel goes on the bank quantum; Tracker is measured and left alone

Emulator: MartyPC, cycle-accurate 4.77MHz 8088, `os8088_5150_cga` /
`os8088_5150_herc` / `os8088_xt_vga`. Two more items off docs/plans/completed/SNAP-PLAN.md, and
the second is a **negative result** — the more useful of the two.

**Note Pad's find panel (SPEC.md §27.10.3): 0 bytes.** §27.10.2 makes opening or
closing it one `OSAPI_GFX_SCROLL` of the whole text band, and the delta that blit
is handed *is* the panel's height — so the height decides which of `gfx_scroll`'s
two paths runs. Set 56's constant-delta path is gated on
`dy & [vid_bmask] == 0`, and `bmask` is **3 on Hercules and 1 on the CGA**, so 29
and 41 missed it on both. `NP_FP_H` is 32 now, 44 with Replace.

SNAP-PLAN called this "one character" and it is not: `2*NP_FP_ROW +
2*NP_FP_PAD + 1` is odd for **every** value of either constant, so the correction
has to be explicit (`NP_FP_SLACK = (-NP_FP_RAW) & 3`). Verified 0 differing
pixels against a forced full repaint on CGA and Hercules.

**Tracker (SPEC.md §45.19): measured, and NOT changed.** §11.94.3 had it as the
worst offender in the tree and SNAP-PLAN ranked it near the top. `make
SNAPAUDIT=1`, one forced full repaint, histogram **filtered to Tracker's own
record**:

| adapter | glyph cells | aligned | off-grid buckets |
|---|---:|---|---|
| Hercules | 237 | 26.2% | 1:16, **5:159** |
| VGA 12h | 354 | 39.3% | 1:16, 4:40, **5:159** |

Four things the literal-pen sample could not see. Every value the playing view
updates goes through `tui_rdout`, which **already rounds its pen down to a byte
boundary when `[tui_mono]` is set** — so the frequently-drawn text is on
`font_run`'s single-store path whatever the caller's constant says.
`tui_top_cga`'s labels are already at 0/64/136/200/288. What is left is
`tui_draw_all` — **event-driven**, where this plan claimed the app "redraws
continuously while playing"; `tui_draw_dyn` draws only what changed against a
`tui_l*` shadow. And 159 of the off-grid cells are `tui_s_logo` at 149, which is
exactly `112 + (179-104)/2` — the centring of `'T R A C K E R'` in its
112..290 box, a protected kind.

Priced: alignment shaves a cell rather than removing it — Set 52's 3.4% on
Hercules, 9.4% on VGA — so all 175 off-grid Hercules cells are worth **~6 ms of a
~237 ms repaint, on an event**. Against Fractal (Set 58): 2,557 cells a hundred
times a render, where the fix *removed* 78% of the glyphs. **Two orders of
magnitude apart, and that is the whole decision.**

What the measurement does point at is costed in §45.19 and not taken:
`tui_rdout` deliberately keeps the erase-and-letter pair on colour, so VGA's
per-frame values are drawn unaligned on the adapter where alignment is worth
2.8x more — but fixing it is a refactor of that routine, not a constant.

**THE MEASUREMENT ITSELF WAS WRONG TWICE, both in the flattering direction.**
`os88snap.reset(m)` with no argument aims the filter at **every** window, so the
first census read 487 cells that included the About panel being used to force the
repaint and the Disk window behind it — an unknown share of a number reported as
Tracker's. And the caller log's first 24 glyphs spelled `'os8088 1.0'`, which is
not on the FT2 face at all: a **windowed** Tracker shows its splash card, and the
pens §11.94.3 lists are on the fullscreen face. Filtering to Tracker's own record
(`wm_wins - 0x600 + slot*28`) gave the numbers above.

**And the row-index trap cost four runs in one session**, which is enough to call
it a rule: a fixed number of `ArrowDown`s plus a fixed row opens a *different
package on every adapter*, because `[fm_fit]` is ~5 rows on a 200-line CGA and 8
on Hercules. It opened ArtfulType for Fractal, row 7 for piano, MODPLUG for Note
Pad and PAINT for Tracker — each time silently, each time looking like the app
under test was broken. Read `[fm_lscr]` and `[fm_fit]` out of the kernel and take
the row the wanted directory index is actually on.

**One more pointer fault, same family as Set 58's.** The find-panel check
reported 80 differing pixels and "MISMATCH": they were the mouse arrow in two
places — `mo.menu` releases it in the menu bar, the About close box is inside the
window — and the union of those two cells is exactly the bbox reported, which
reads precisely like a blit that moved a band of text. The reference build scored
83 in the *identical* bbox, and that is what proved it was the instrument.

### Set 60 — Tamegram's HUD goes on the grid; Paint was already there

Emulator: MartyPC, cycle-accurate 4.77MHz 8088, `os8088_5150_herc`. docs/plans/completed/SNAP-PLAN.md
listed these as "one constant table each". One of them was one constant table.
The other needed nothing at all.

**Tamegram (SPEC.md §49.5.1): 0% → 100% aligned, 0 bytes.** Its HUD columns were
4, 60, 108, 164, 116, 180 and 210 — **six of the seven at 4 mod 8**, the most
uniformly off-grid face in the tree and the cheapest to correct. They are named
constants now (`TG_HC_*`), with one `%error` that `OR`s all seven and checks a
single bit pattern, so a column added later cannot quietly miss the boundary
(proved to fire at 118).

Measured over **900 frames = 17.7 s of real play**, histogram filtered to
Tamegram's own window record:

| | glyph cells | aligned |
|---|---:|---|
| before | 109 | **0.0%** (all in bucket 4) |
| after | 109 | **100.0%** |

Same cell count, same span — only the phase moved, which is what an alignment
change should look like. **The worth is small and is stated as such**: ~6 cells a
second is 0.6% of the machine at Part 2's ~1ms a cell, and alignment saves 3.4%
of that (Set 52). Taken because it is free, because it puts the face on the same
8px margin as the rest of the tree, and because leaving the last
uniformly-fixable entry on the survey invites the next reader to re-derive the
census. §49.5 is why the time is not the reason: a PLAY frame draws **no text at
all** (four cells erased, four drawn), and the HUD is redrawn only when
`[tg_full]` is raised — measured at about once every eleven seconds at the
opening fall speed.

`LOCK` moved 210 → **208**, left by 2 rather than right by 6: right would have
ended row 1 at exactly `TG_HUD_W`, leaving the minimum-width case with no margin.
The widest row is 240 of 248 now, where it was 242. Verified by crop rather than
by count, because `tg_str` **drops** a string that would leave the content box
rather than clipping it — so a column moved too far right fails by a field being
*absent*, which a diff reports as "fewer pixels changed".

**Paint (SPEC.md §42.12): nothing to do.** Measured, a full repaint draws **62
glyph cells, 100% aligned**. `PT_PAL_X0` = 1 is not a text pen at all — it is the
tool palette's left column, and a palette is fills, frames and blitted icons, so
this plan's "drawn on every tool change" costs no glyph. The off-grid pens in the
source are real but fire only on paths a repaint does not take: `pt_draw_dims`'
`.plain` fallback (a window too short for the size boxes) and `pt_szdraw` (typing
into the canvas-size boxes).

**And that field's pen cannot be aligned — geometry, not oversight.** `PT_SEPX`
is 43, so the label and the framed field share 43 pixels; an 8px `W`/`H` label
plus `PT_SZ_BW` = 32 is 40 of them, fixing the label at 0..7 and the frame at
8..39, and the pen is 2px inside the frame by construction — 10, which is 2 mod
8. A multiple of 8 needs `PT_SZ_BX` ≡ 6, and the nearest value clearing an 8px
label is 14, whose frame ends at 45, past the rule. Moving the pen deeper inside
the frame costs the caret its column.

**One harness note.** `settle()` cannot be used past Tamegram's launch — it is a
falling-block game with a worker, so the screen never stops changing and settle
raises after its limit. `m.advance(frames=N)` is both the fix and the better
instrument: what matters is not one repaint but how much text the game draws per
second, and a fixed frame span answers exactly that. And `os88sym` refused a stale
map when `build/kernel.bin` had been rebuilt without the knob — the guard working
as designed, and the reason to `make SNAPAUDIT=1` immediately before an audit run.

### Set 61 — the survey's tail, walked in one batch: one change, six reasons not to

Emulator: MartyPC, cycle-accurate 4.77MHz 8088, `os8088_5150_herc`. The last
entries in docs/plans/completed/SNAP-PLAN.md §2 — the Task Manager, Recorder, Minesweeper, the two
HDD pages, Piano, Arkanoid, Missile Command. **One change came out of them**, and
the reasons the others did not are the useful part.

**Task Manager (SPEC.md §28.5): four pens, 0 bytes — and the plan said five.**
Three of the "five literal `+6` sites" are `add ax, 6` on **frame rects** — the CPU
graph's frame, the bar's, the RAM map's — and a rect has no glyph phase. The four
that are text pens are the memory page's XMS line and the heap page's
TOTAL/SPLIT/FRAG summaries, one `font_str` each from `tm_str`, each gated by
`tm_elchk`. They sat at 6 while `TM_PEN` is 8 and `TM_MPEN` is 16, giving this
window a third inset of its own; they are at `TM_PEN` now. `tm_rowfill` still
erases the band from `rowx+6`, and those two calls plus the `font_str` are the
only operations on it, so **what moves is two erased columns nobody letters**.

**Minesweeper: its off-grid text is CENTRING, and it is the app's densest.** The
number on every revealed cell is `add cx, 4` — an 8px glyph in a 16px cell, which
is `(16-8)/2` exactly. Aligning it would sit every number on the grid 4px
off-centre in its square. The mode text is `MN_BOARD_W/2`. A two-glyph mine
counter is all that is genuinely off-grid.

**Piano: largely not a constant.** `PN_MSG_X` is 112, already aligned. The key
letter is `key_x + 5`, and since §11.98.1 `key_x` comes from `pn_metrics` scaling
the keyboard into whatever content height the window has — so **no constant can
align it on any adapter**, and the +5 centres the glyph in a key whose width is
derived. One label at `cx, 2` on a full repaint is the whole of that row, which
means SNAP-PLAN's "Piano | 2" was stale the moment §11.98.1 landed.

**Arkanoid: four of six sites are `OSAPI_FONT_WIDTH`-centred**, a fifth is a
letter centred in a power-up body. The sixth is the score at `cx, 2`.

**Recorder** is two strings in `rc_draw_status`, whose only caller is
`rc_draw_all` — repaint-only. **The HDD pages** draw on open and on a click.
**Missile Command** computes every pen, and Set 46's `mc_srun` already reduced its
status strip to the span between the first and last differing cell.

**WHAT THE WHOLE SURVEY TURNED OUT TO BE**, across Sets 52–61. Three entries
mattered:

| item | what it really was | measured |
|---|---|---|
| Fractal (§40.2.1) | a **redraw defect wearing an alignment costume** | 2,557 cells → 565, **4.5x** |
| Disk window (§22.11.1.1/.2) | genuinely alignment — the ~40 rows that dominate `fm_repaint` | 0 bytes, 9 constants |
| Tamegram (§49.5.1) | genuinely alignment, uniformly — 6 of 7 pens at ≡ 4 | 0% → **100%** aligned |

Every other entry was one of four things, and **a literal-pen grep cannot tell any
of them from a defect**: *centring* (protected — Hello, Minesweeper's cell
numbers, Arkanoid's four, Tracker's logo, Tamegram's banner, Paint's About card),
*not a text pen at all* (three of the Task Manager's five; Paint's `PT_PAL_X0`),
*geometry derived at run time* (Piano's keys), or *a handful of cells on an event*
(Recorder, the HDD pages, Paint's size box, Tracker's whole face). That is 11 of
14 entries, and each one had to be censused to know which.

**The two rules the survey earned**, both of which cost a round before they were
written down. *Ask how often a pen is drawn before moving it* — Fractal's 78%
saving came from not drawing, not from aligning, and Tracker's 237 event-driven
cells looked identical to it in a grep. And *look at a zoomed crop*: a 0-byte,
byte-identical, fully-aligned change still made a window worse when the Disk
window's icon landed on its own label.

**One harness note.** The Task Manager cannot be driven with the pointer — it
refreshes twice a second and holds the gfx lock, so 1200-baud packets never
converge (measured: stuck 139px short, the same failure Fractal's worker
produces). Its pages cycle on a click in the content, so `[tm_view]` was written
from outside the guest instead, with the offset taken from nasm's own `[map]` via
`tests/dispapps.py` rather than counted by hand. That poke skips `tm_click`'s
erase fill, so the capture shows the outgoing page underneath — the summary lines
themselves are the evidence, and the two-pixel claim rests on `tm_rowfill`'s span
rather than on the picture.

### Set 62 — the first VGA field set, off 5150 #2

**Machine: `Elendilon/os8088`'s IBM PC 5150 #2** (docs/FIELD-MACHINES.md) —
stock 8088 at 4.77MHz, 640KB, **PVGA1A-JK VGA, 256KB**, mode 12h at 640x480x4.
Not the calibration machine and deliberately not period: its storage is a
Picomem, so **no disk row from it belongs in Part 2**. Drawing is another
matter — the CPU is a stock 8088 and the card is a real PVGA1A on a real ISA
bus, and nothing in the drawing path touches the Picomem. **These are the
first VGA numbers this project has ever had off real hardware**; every
calibrated figure in Part 2 came off Hercules and CGA.

Taken after the machine's colour fault was repaired (docs/FIELD-NOTES.md 24.1.3),
on a session with no corruption in it.

| row | 5150 #2, VGA | Part 2, mono (5150 #1) |
|---|---|---|
| `GFX_PIXEL` | **505.4 us** | ~756 us fixed per call |
| `GFX_FILL 8x8` | **593.5 us** | — |
| `GFX_FILL 64x64` | 3,922 us | — |
| `GFX_FILL 256x1` | 620.5 us | — |
| `FONT_CHAR one cell` | **620.4 us** | ~1 ms |
| `FONT_RUN 10 aligned` | 7,029 us | — |
| `FONT_RUN 10 skewed` | 7,882 us | — |
| `GFX_UNLOCK+LOCK pair` | 316.3 us | — |
| `WM_CLIP_TEST` | 71.5 us | — |
| boot | **155 ticks** (8.5 s) | 181 (Set 18) |

**The headline is that VGA is FASTER per call than the mono adapters**, which
is the opposite of the assumption a reader would carry in from Part 2's "756us
of fixed cost" and worth stating plainly. A planar write puts eight pixels
across four planes into one store through Set/Reset, where the 1bpp renderer
does a read-modify-write for anything unaligned; the per-call floor lands at
~505 us against mono's ~756, and a glyph cell at 620 us against ~1 ms.

**What this does NOT license.** Part 2's constants stay as they are: they are
the *calibration* machine's, on the *target* adapters, and SPEC.md's redraw
budgets are written against them. This set is a second column, not a
replacement — and the honest reading of it is that **the mono adapters are the
slow case and sizing against them is still right**.

**Alignment shows here too**: `FONT_RUN 10 aligned` 7,029 us against `skewed`
7,882 — **12.1%**, which is within a whisker of §11.94's `gfxbench`-under-icount
figure of 12.5% for the same pair. An independent confirmation on iron of a
number that had only ever been counted in instructions.

### Set 63 — a STRADDLED window, priced on iron, and what it costs

Same machine and session as Set 62 (5150 #2, VGA primary + Hercules extended
right), with the `gfxbench` window **across the seam** — `displays 2`,
`sandbox display 0`, **`sandbox straddles 1`**, which the report says itself.
The first measurement of SPEC.md §39.14's per-display split on real cards.

| row | VGA alone | straddled | x |
|---|---|---|---|
| `GFX_PIXEL` | 505.4 us | 930.1 us | **1.84** |
| `GFX_FILL 8x8` | 593.5 | 1,036.1 | 1.75 |
| `GFX_FILL 64x64` | 3,922.6 | 4,478.0 | 1.14 |
| `GFX_FILL 256x1` | 620.5 | 2,437.3 | **3.93** |
| `FONT_CHAR one cell` | 620.4 | 851.1 | 1.37 |
| `FONT_RUN 10 aligned` | 7,028.8 | 8,715.5 | 1.24 |
| `GFX_BLIT4 solid` | 39,498.8 | 164,777.2 | **4.17** |
| `GFX_UNLOCK+LOCK pair` | 316.3 | 322.8 | 1.02 |
| `WM_CLIP_SET+CLEAR` | 549.9 | 574.2 | 1.04 |

**The shape is the finding, not the ratios.** A straddling primitive is issued
twice — once per display, through `gfx_disp_run` — so a *small* operation pays
close to double (`GFX_PIXEL` 1.84x, `GFX_FILL 8x8` 1.75x) because it is nearly
all fixed cost, and a *large* one pays much less (`GFX_FILL 64x64` 1.14x)
because the per-scan-line work is split between the two halves rather than
duplicated. Anything that does not draw is untouched: the lock pair and
`wm_clip_set` are within 4%, which is measurement noise.

**The two outliers are the two that change SHAPE, and both are documented.**
`GFX_FILL 256x1` at 3.93x is a 256px-wide row against a 640px display: split
at the seam it becomes two fills of a few dozen pixels each, so it lands on the
per-call floor twice and loses the whole benefit of being one wide rect.
`GFX_BLIT4` at 4.17x is SPEC.md §39.14.7.1's gate doing exactly what it says —
a straddled blit gives up §5.4.1's fast path and every coalesced run becomes a
`gfx_fill`, which is the trade that section made deliberately after the
extended-desktop Paint regression.

**None of this is a number to design against**, and that is worth stating
plainly: a straddled window is a transient state a user creates by dragging,
not a configuration anything runs in. What the set is for is that the cost was
modelled in §39.14 and had never been weighed on iron; it is 1.1x–1.8x for
ordinary drawing and 4x for the two shapes that were already known to
degenerate.
### Set 64 — a composed band against the face it replaces (SPEC.md §5.4.2)

Emulator: QEMU under `-icount shift=3,sleep=off`, so the PIT counts guest
instructions; one count is **0.359 ms of real XT** (Part 2's conversion).
Harness: `tests/bandbench`, `make bench`, N=8 a row. **Every row below was taken
in one run on one adapter, including the `FONT_RUN` row it is compared with** —
the point of the harness, because the plan this gated was written against two
existing harnesses that disagreed by 23% about the same primitive.

The workload is **one line of text 624 pixels wide**, two ways: 78 cells of the
kernel's 8×8 face, and 104 proportional glyphs at a 6-px average advance — a
third more characters in the same width, which is most of what setting a
proportional line is for.

| ms on a 4.77 MHz 8088 | VGA 640×480 | CGA 640×200 | Herc 720×348 |
|---|---|---|---|
| `FONT_RUN` 78 cells, byte-aligned | 59.06 | **24.37** | **24.32** |
| `FONT_RUN` 78 cells at x+5 | 63.86 | 67.94 | 67.45 |
| compose 104 glyphs (plain loop) | 42.50 | 42.68 | 42.59 |
| `GFX_BLIT1` 624×8 | 2.87 | 2.83 | 2.83 |
| `GFX_BLIT1` 624×12 | 3.19 | 4.04 | 4.04 |
| band: plain compose + blit 624×12 | 45.73 | 46.63 | 46.63 |
| compose 104 glyphs (**pre-shifted**) | — | **21.18** | — |
| band: **pre-shifted** compose + blit | — | **25.31** | — |

**The emit is nearly free and the compose is the whole bill.** `GFX_BLIT1`'s two
heights give its line directly: 6.75 counts for 4 rows is **2.42 ms a row**, 78
bytes, **3.9 µs a byte** — which is `rep movsb` on an 8088 to the byte, and the
intercept is 1.1 counts ≈ 395 µs, under §5.7's 756 µs floor because the blit
skips almost everything a drawing call normally does. Composing is 91% of the
plain band and 84% of the pre-shifted one.

**So the pre-shifted glyph table is not an optimisation, it is the design.** A
95 × 8-phase × 8-row table of pre-shifted, pre-complemented AND masks is 12,160
bytes and takes the compose from **42.68 to 21.18 ms — 2.01×** — because the
inner loop stops being seven instructions with a `shr ax,cl` in it and becomes
three with the band's stride as an assemble-time displacement. The whole
operation then costs **25.31 ms against the aligned 8×8 row's 24.37 — 1.04×**,
for 104 proportional glyphs in a 12-row face instead of 78 fixed 8×8 cells; and
**2.68× less than the same line lettered at an unaligned x**, which is what a
proportional pen actually is.

**The two comparisons say different things and both are true.** Against the
honest status quo for text at an arbitrary pen — `font_run`'s fallback, which is
where every proportional glyph would land — the band is **2.7× faster**. Against
a byte-aligned 8×8 run, which §11.94 made the default for windows, it is **4%
dearer**. The plan this gated claimed "never slower" against a 71.4 ms bar; that
bar is the *unaligned* row, and stated against the aligned one the claim is
parity rather than a win.

**Cross-check against Part 2, and one disagreement worth writing down.** The
unaligned row is **865 µs a cell** on Hercules against Part 2's measured 905 —
4.4% apart, and the two agree. The aligned row is **312 µs a cell**, and here
`tests/fontbench`'s published 10-cell figures (§6.1.1) imply about 725. Most of
that gap is arithmetic rather than contradiction: a 10-cell run is mostly
`font_run`'s per-CALL setup — two `font_ink`s, a `gfx_rowbase` with a 16-bit
`mul` an 8088 charges ~120 clocks for — and fitting both harnesses to one line
puts that fixed cost near **4 ms**, five times §5.7's 756 µs floor, not at it.
That is a figure neither harness set out to measure and neither has pinned;
**§6.1.1's per-cell numbers should not be extrapolated to a long run until it
is.** Nothing in this set depends on it: every ratio quoted above is between
rows of the same run on the same machine.

**Correctness, and it is in the same harness on purpose.** The identity row
composes the same string at a fixed 8-px advance from the very ROM glyphs
`FONT_RUN` letters with, and blits it directly under a `FONT_RUN` of it. Read
back and compared pixel for pixel: **0 differing pixels of 624 × 8 on all three
adapters** (1,236 ink pixels on VGA, 2,602 on CGA, 1,034 on Hercules). That
covers the shift, the row walk and — on CGA and Hercules — the interleaved bank
wrap, which is the part no screenshot of a working desktop would have exercised.

### Set 65 — is there room for 11,000 Hz in XT mode? Windowed yes, fullscreen no

Set 20 ended on a question it could not answer. It took Tracker's XT mixer from
45.2% of a 4.77 MHz 8088 to 29.6%, said "the only large lever left is the SAMPLE
RATE, because the work is `channels × rate` and nothing else", and then spent
that lever *downwards* — 4,000 Hz, built onto the bench build's `K` key,
listened to on the field owner's hardware and **closed** ("4,000 Hz sounds
terrible"). This is the same lever pushed the other way: what did the 16 points
buy, and is it enough for **11,000 Hz** — double XT mode's rate, and the rate
the default mode already asks for.

Machine: `os8088_5150_sb_gla`, a cycle-accurate 4.77 MHz 8088 with a CGA and a
Sound Blaster (DSP 2.01). Module: `BEVERLY.MOD`, four channels, XT mode
**pre-armed** (`mp_xt` = 1, which is what a tier-0 machine boots into). Build:
`make trklog`, whose `K` key moves the XT rate without leaving XT mode
(docs/FIELD-NOTES.md 16). Instrument: `tools/os88rate.py`.

**THE HEADLINE NUMBER IS NOT THE PROFILE.** A profile says where the time went;
it does not say whether the music came out. So the measure is **bytes per second
reaching the card** — `d[trk_consumed]` over `d(guest cycles)` — because when
the ring cannot supply them SPEC.md §34.5's honest path takes bounded SILENCE
rather than looping stale samples, so that ratio *is* the fraction of the song
that was audible. The ring lead (`trk_total − trk_consumed`) is the same story
one step earlier.

| windowed | 5,500 Hz | 11,000 Hz | 11,000 Hz, 4.7 min |
|---|---|---|---|
| **audible** | 5,511 B/s = **100.2%** | 11,036 = **100.3%** | 11,019 = **100.2%** |
| ring lead, min / median | 14,336 / 16,384 | 6,144 / 14,336 | 2,048 / 14,336 |
| `mp_mixch_xt` + `mp_stepi_set` | 35.0% | **62.8%** | 61.1% |
| `[SOUND.DRV]` | 4.8% | 8.8% | 9.3% |
| kernel, BIOS, idle | 48.4% | 18.4% | 19.5% |

| fullscreen text (§45.13) | 5,500 Hz | 11,000 Hz | 11,000 Hz, `T` |
|---|---|---|---|
| **audible** | 5,500 B/s = **100.0%** | 9,166 = **83.3%** | 8,348 = **75.9%** |
| ring lead, min / median | 14,336 / 14,336 | 2,048 / 8,192 | 2,048 / 8,192 |
| `mp_mixch_xt` + `mp_stepi_set` | 34.4% | **52.7%** | 53.4% |
| `ttx_*` — the scrolling grid | 10.8% | 9.5% | 9.6% |
| kernel, BIOS, idle | 26.9% | 9.4% | 9.2% |

**Windowed, 11,000 Hz holds outright** — 100.2% of the music over 280 seconds of
guest time, which is most of the module rather than a sample of it. **On the
fullscreen text screen it does not: 17% of the song is never played**, and the
ring lead spends its time at one half instead of seven.

**The arithmetic between those two lines is the whole result, and it closes.**
The mixer *needs* about **62% of a 4.77 MHz 8088** to hold 11,000 Hz — windowed
it gets 62.8% and delivers 100.3%. The fullscreen text screen spends ~10 points
on the grid, so the mixer gets 52.7%, and 52.7 / 62 = **85% against 83.3%
measured**. The model is the machine, again.

**The surprise is which surface is the expensive one, and it is not the one this
tree's prose implies.** §45.13 exists because the graphics grid cost 2,567 glyph
cells a second and the text grid costs "~4% of the machine", so fullscreen text
reads as the *cheap* surface. It is the dear one — because §45.9.1 already stops
animating the **windowed** grid on a tier-0 machine while something is playing,
so windowed-while-playing draws almost nothing and fullscreen draws a scrolling
grid. Measured, that grid is **9.5–10.8%**, not 4%. At 5,500 Hz the difference
is invisible: both surfaces deliver 100% and the slack absorbs it. At 11,000 Hz
there is no slack, and the same 10 points are the entire margin.

**The frame clock is NOT the lever, and the control says so.** `T` puts the
frame clock back on the tick — 18.2 Hz instead of `FSXW_FRAME`'s 54.6 — and the
drawing cost does not move (9.6% against 9.5%), because §45.16.1 already made
the blit change-driven: it is priced per **ROW**, and rows do not slow down when
frames do. Three times fewer frames bought nothing, and delivery came out
*worse* rather than better (75.9%), which on one run each is inside what these
two conditions can be told apart by — the useful reading is that it did not
help, not that it hurt. Anything that recovers those 10 points has to stop the
grid scrolling, which is the one thing §45.13 was built to start.

**So the answer to "is there capacity" is yes, and the answer to "can it be
offered" is a decision rather than a measurement** — the shape Set 20's 4,000 Hz
question had, and it belongs where that one was settled: on hardware, by ear.
The three ways it could go, priced:

- **11 kHz windowed only**, refused on the text surface the §47 say-why-not way,
  the way `L` and `S` already are (§45.7). Costs nothing measured here and gives
  up nothing that works today.
- **11 kHz everywhere, and the fullscreen grid stops scrolling at that rate** —
  §45.9.1's argument applied to the text screen at double the rate. Buys the
  ~10 points; gives back exactly what §45.13 was built for.
- **11 kHz everywhere as it stands.** 17% of the music silently missing. Not an
  option: SPEC.md §45.8's degradations are all *honest* ones, and this is not.

**Two things this set does not prove.** Every number here is MartyPC's: the
calibration machine, 5150 #1, is period and has **no sound card at all**. A
field confirmation goes to **5150 #2** (docs/FIELD-MACHINES.md), whose Picomem
carries a Sound Blaster the rebuilt PMInit now reaches — and that machine is
worth having for this one, because what XT mode spends is CPU and its 8088 is a
stock 4.77 MHz part; only the storage, the DSP and its DMA are the card's. And
the audible question, whether 11 kHz is worth having, cannot be measured at all.
`BEVERLY.MOD` is one four-channel module, and the mixer's cost is
`channels × rate` with silent channels skipped, so a module that rests fewer
channels costs more than this one does.

**What says the instrument is not manufacturing the result**: the 5,500 Hz
windowed rows reproduce Set 20's post-fix figures on a different harness — the
two inner loops measure **29.5%** here against Set 20's **29.6%** — and both
5,500 Hz rows deliver 100.0–100.2%, which is the "nothing is wrong" reading a
starving row has to be told apart from.

**One trap, and it cost the first two runs.** A `.DRV` is a v4 package whose
image is a heap claim taken from the TOP down (SPEC.md §51), so its code sits in
HIGH memory — and a `base <= ip < base + 0x10000` package window swallows it and
buckets it into whatever the last label in the listing happens to be. This put
SOUND.DRV's block ISR into **`tlog_s_clkr`, a STRING**, at 4.8% and 8.8%; the
giveaway was that a string scaled with the sample rate. It is a bucket of its
own now, and the package window stops at the image size — which is at header
**+8**, not +4, where the link base lives and is always 0.

### Set 66 — the fullscreen ladder, and the harness was in the measurement

Set 65 said fullscreen 11 kHz delivered **83.3%** of the music and put ~10
points of that on the §45.13 text screen's drawing. Two things were wrong with
it and the second is the one worth keeping.

**Five points of that "drawing" was the LOG.** `ttx_status` calls `ttx_putn`,
and in the `TRKLOG` build it runs **every frame** — its own header says why, the
status line being live so a `[ttx_lmsg]` pointer compare cannot see digits
change inside one buffer — where the shipped build redraws it on a message
CHANGE. So the capacity run was pricing 59 characters 54.6 times a second that
`TRACKER.O88` never spends. `TTXQSTAT` takes that back, and `ttx_putn` leaves
the profile entirely.

| fullscreen text, 11,000 Hz | audible | mixer | grid |
|---|---|---|---|
| Set 65, as measured | 83.3% | 52.7% | `ttx_blit` 4.8% + `ttx_putn` 4.7% |
| `TTXQSTAT` — what the shipped build draws | **88.4%** | 50.2% | `ttx_blit` 5.2% |
| `TTXPAGE` — blit once a window, not once a row | **90.7%** | 51.5% | `ttx_blit` 1.9% |
| `TTXNODRAW` — no grid blit **at all** | **91.9%** | 52.7% | — |

**A page-flipping grid — the window jumping a page every `TTX_VIS` rows instead
of sliding a row, ~19× fewer blits — is worth 2.3 points of delivery, and
removing the blit outright is worth 3.5.** (The `TTXPAGE` row is a lower bound
on the real thing by 59 attribute writes a row, which it does not do.)

> **THE CONCLUSION THIS SET DREW FROM THAT WAS WRONG, AND SET 67 IS THE
> CORRECTION.** It read the `TTXNODRAW` row as the ceiling on *drawing* and
> concluded that no drawing change could make fullscreen 11 kHz hold.
> `TTXNODRAW` removes the grid **BLIT** and nothing else, and the blit is
> **under half** of what the text screen costs — the readouts, the VU needles,
> the shadow rebuild and `tui_sync` are the rest. The true ceiling is
> **99.8%**, so it holds. The rows below are all correct; the sentence that
> read them was not. **A knob named for what it removes is not evidence about
> the category it sits in.**

**What is actually in the way is the SCHEDULER, and it took bucketing the
kernel to see it.** "Outside the package" was 17.6% on a run that was starving,
which is already the tell: a machine that is out of cycles does not have 17%
spare. Resolved against the kernel's own symbols:

| `TTXNODRAW`, 11,000 Hz fullscreen | |
|---|---|
| `sch_switch.nowrap` | **5.2%** |
| `sch_switch.scan` | **2.2%** |
| `task_yield.save` | 1.2% |
| `osapi_table` | 1.3% |

**~8% of a 4.77 MHz 8088 inside the task switch**, because in an fsx bracket two
tasks are always runnable — the drawing side and §53.2's kept worker — and
`fsx_wait`'s `FSXW_FRAME` is a **spin on `task_yield`**, so every round trip is
two context switches. That is also why Set 65's `T` control did nothing: `T`
moves the app's frame WAIT between `FSXW_TICK` and `FSXW_FRAME`, and
`FSXW_TICK` is a `hlt` — which idles the CPU rather than handing it to the
worker, so it measured *worse*.

**Set 67 measured `FSXF_FASTTICK` and the switch count is NOT what it costs.**
Dropping the sub-tick is worth **+4.7 points** and the scheduler's own share
does not fall at all (11.4% → 12.0%). The hypothesis in this paragraph — that
three IRQ0s a tick mean three times the switch cost — is refuted by its own
A/B; what the sub-tick actually buys back is frames, and frames are what the
text screen's furniture is priced in.

**The general lesson is the one this tree keeps relearning.** The bench build is
not the shipped build, and the difference does not announce itself: it assembles,
it boots, it plays, and it charges the thing under test for the instrument's own
work. Set 65's `ttx_putn` rows were a *measurement of TRKLOG*. Every figure here
is `TTXQSTAT`, and the windowed numbers Set 65 shipped its verdict on are
unaffected — windowed, `ttx_status` had nothing to draw over and `ttx_putn` never
appeared in those profiles at all.

**The SHIPPED player was measured separately, and it had to be.** The rate pick
is behind an `%ifdef` — `trk_play` reads `tlog_xrate` under `TRKLOG` and
`trk_xhi` without it — so every figure above is evidence about the bench build
and none of it is evidence about `TRACKER.O88`. Driven through §45.9.3's own
`R` key instead of `K` (`os88rate.py --rkey`, which exists for this):
**11,019 B/s of 11,000 = 100.2%** over 234 s of guest time, windowed, mixer
57.9%, ring lead median 14,336 of 16,384. That is the number the feature ships
on. `tests/trkrate.py --shipped` is the same distinction as a gate.

**And two of the four knobs above are permanent.** `TTXQSTAT` stays because
without it no fullscreen capacity figure taken on a `TRKLOG` build means
anything; `TTXPAGE` and `TTXNODRAW` stay because the negative result is the
valuable part and the next author to propose a cheaper grid should be able to
re-run it in one command rather than rebuild the argument. All three are inside
`%ifdef` and `TRACKER.O88` is **byte-identical** with and without them.

### Set 67 — fullscreen CAN hold 11 kHz, and the grid blit was never the cost

Set 66 concluded that no change to the fullscreen text screen's drawing could
make 11 kHz hold. That was wrong, and the way it was wrong is worth more than
the number: its ceiling knob `TTXNODRAW` removes the grid **BLIT** and nothing
else, and it was read as though it removed *drawing*. The blit is **under half**
of what that screen costs.

All rows: `os8088_5150_sb_gla`, `BEVERLY.MOD`, XT mode, 11,000 Hz,
`TTXQSTAT`, ~170 s of guest time each. The last row is the shipped windowed
player at the same rate, for scale.

| fullscreen text | audible | mixer | text screen | scheduler |
|---|---|---|---|---|
| as shipped | 88.7% | 61.2% | 13.0% | 11.4% |
| `TTXPAGE` — page-flip the grid | 90.7% | — | — | — |
| `TTXNODRAW` — no grid blit | 91.9% | 52.7%\* | — | — |
| `TTXNOFAST` — no sub-tick | 93.4% | 65.0% | 11.5% | 12.0% |
| `TTXNOFAST TTXPAGE` | **96.8%** | 68.0% | 6.1% | 14.4% |
| `TTXNOFAST TTXNODRAW` | **96.8%** | 68.2% | 5.3% | 14.7% |
| **`TTXNOFAST TTXNOALL` — no text drawing at all** | **99.8%** | 68.4% | 0.2% | 19.9% |
| *(windowed, the shipped player)* | *99.8%* | *70.1%* | *0.2%* | *9.0%* |

\* Set 66's figure, taken before `TTXFSANY` existed — see the harness note.

**So it holds, and the last row says why it always could**: with nothing to
draw the bracket gives the mixer **68.4%**, within 1.7 points of what windowed
gives it. The bracket is not the problem.

**The grid blit is ~40% of the screen's cost and the furniture is the rest.**
`TTXNOFAST TTXPAGE` and `TTXNOFAST TTXNODRAW` land on the **same 96.8%** — once
the blit is gone, page-flipping has captured all of it — and the 3.2% still
missing is the readouts, the VU needles, the shadow rebuild and `tui_sync`,
which is the half no grid change touches. **A cheaper grid gets two thirds of
the way and cannot get further.**

**The sub-tick is worth +4.7 points and NOT for the reason Set 66 gave.** That
set put the bracket's cost on `FSXF_FASTTICK` tripling IRQ0 and therefore the
switch scan; the A/B refutes it — the scheduler's share does not fall when the
sub-tick goes (11.4% → 12.0%), it *rises* as the mixer gets more to do. What
the sub-tick actually costs is **frames**, and frames are the unit the
furniture is priced in. Note the scheduler at **19.9%** on the row that
delivers 99.8%: `fsx_wait`'s yield-spin is not a tax, it is idle time with a
name, and a run that reports 20% there while delivering everything asked for is
saying the machine had it to spare.

**Why windowed looked "cheaper" than a mode that owns the machine**, which is
the question that started this: it is not overhead, it is work. The bracket
*does* hand the app more — the kernel's own share falls from **10.8% to 3.1%**,
no gfx lock, no cursor, no `ui_task` — and §45.9.1 stopped animating the
**windowed** grid on a tier-0 machine while something is playing, so windowed
XT mode draws **0.2%** and fullscreen draws 13.0%. Fullscreen is dearer because
it is the mode that still shows you the music. **The 21.8% cursor-and-lock
figure that makes windowed sound expensive is Set 4's, and it is Missile
Command's** — an app that takes the lock every frame. Here `cur_shape_pass`
measures **0.6%**.

**What it would take, priced.** Not proposed, not built — the shipped feature
is windowed-only (SPEC.md §45.9.3) and this is what a later attempt would be
buying:

- **Drop `FSXF_FASTTICK` at the high rate** — +4.7. It costs the frame rate,
  54.6 → 18.2 Hz, which §45.16 measured the scroll's smoothness in.
- **Page-flip the grid** — +3.4 on top of that. §45.13.5's carry already moves
  a window rather than reformatting one, so this is a change to *when* it
  blits, and it costs the row-by-row scroll the text screen exists to give
  back.
- **The last 3.2% is the per-frame furniture** and wants §56.12's shape — an
  invalidation mask over the readouts and needles, which is a bigger change
  than either of the above and the only one that does not cost a visible
  feature.

Two of those three are giving back exactly what §45.13 was built to provide.
**That is the trade, and it is a decision rather than an optimisation.**

**A fourth, found while wiring the §45.9.3 gate: the listing pattern was
anchored on `<1>`, NASM's marker for an INCLUDED line** — so it saw every
`.inc` and none of `tracker.asm`, and no `trk_*` symbol had ever appeared in a
profile. That reads as "the app spends no time in its own main file" rather
than as a missing pattern. The first attempt at the fix was worse and is the
part worth keeping: a loose `\w+:` search anywhere in the line **harvests
English**, and it put `es` at 44.1% of the machine, `pass` at 8.7% and `DX` at
1.9% — words out of comments — while the profile still looked exactly like a
profile. Both patterns are anchored at the start of the source now and the
comment is cut off first. **A profile is a histogram of whatever you told it
the symbols were, and it never looks wrong.** Every figure in Sets 65–67
predates this and is unaffected: the mis-anchored pattern dropped
`tracker.asm`'s own labels into one fallback bucket, which measured 0.2–2.3%,
and every category quoted above comes from an `.inc` or the kernel.

**Three harness corrections, and every one of them changed a number.** The
11 kHz refusal §45.9.3 added made the fullscreen measurement **unreachable** —
`K` now also sets `trk_xhi`, so `F` was declined and a run labelled "fullscreen
text" was silently windowed, reporting **100.3%** on a screen it never reached.
`TTXFSANY` is the bench bypass, and the general rule is that **a product
refusal must not make the measurement it was decided from unrunnable.** The
`--defines` list was **prepending `TRKLOG` invisibly**, so asking for the
shipped player got a bench listing and `mp_xt` read as **254**; it is the full
list now, and `make trkrate` writes each disk's defines beside it so the tool
reads them rather than being told. And Set 66's own `ttx_status` correction is
the third — that one is in Set 66.

### Set 68 — RunCPM's row composer, priced before it was quoted (SPEC.md §74.2)

Emulator: QEMU under `-icount shift=3,sleep=off`, VGA; one count is **0.359 ms
of real XT** (Part 4). Harness: `tests/rcband` (`make rcbandbench`), N=8 a row,
one run — the `FONT_RUN` bar in the same run, per Set 64's rule. It exists
because §71.2's cost model priced `rc_band`'s compose at an unmeasured ~40 µs a
cell and every derived number rested on it (rule 4).

| ms on a 4.77 MHz 8088 (VGA) | counts/op | ms |
|---|---|---|
| `FONT_RUN` 79 cells, byte-aligned | 167 | **60.0** |
| `RC_BAND` 79 cells, **shipping** compose (drawing nothing) | 32.4 | 11.6 |
| `RC_BAND` 79 cells, the **first** loop (kept in the harness) | 67.4 | 24.2 |
| `GFX_BLIT1` 632×8, stride 80 | 8.1 | 2.9 |
| band 79 = compose + blit | 40.4 | **14.5** |
| `RC_BAND` 1 cell | 0.9 | 0.31 |
| band 1 cell = compose + blit | 2.9 | **1.03** |
| `FONT_RUN` 1 cell | 4.5 | 1.62 |
| band 11 cells = compose + blit | 7.75 | 2.78 |

**Read as lines: a band is 860 µs a call + 173 µs a cell** (the compose 145 of
it, the emit ~31 — Set 64's 395 + 31/cell for `blit1` alone holds); the first
loop was **306 µs a cell**, 7× the model's guess, and the rewrite (a constant
stride, the eight rows unrolled, the attribute bit rotated in a register —
Set 64's own lesson) halved it. **The band beats `font_run` at every width**:
1.03 ms against 1.62 for one cell on VGA, 14.5 against 60 for a row (against
Set 64's ~24 ms aligned row on CGA/Hercules the 79-cell band is 1.7× cheaper,
not 4×). **Two 1-cell bands (2.07 ms) beat one span from 8 cells up**, which
is where §71.2's same-row cursor split sits. The identity rows — the string
lettered, the same string composed and blitted under it, and a third with
every eighth cell reverse-video so the attribute byte's wrap is on the glass
— are the correctness check, by screendump.

### Set 69 — what a LINE pixel costs, decomposed (SPEC.md §5.6)

| | |
|---|---|
| machine | MartyPC, `os8088_5150_herc` and `os8088_5150_cga` — a cycle-accurate 4.77 MHz 8088 with the real IBM 5150 ROM |
| harness | `tools/os88linecost.py`, which is new and is **not** a package: the CPU is parked on a stub written into `gfx_pairtab0` (256 idle `.bss` bytes inside KERNEL_SEG) and `status()["cycles"]` is read either side, with IF = 0 |
| build | `elendilon` at the branch point, shipped kernel, no knobs |
| date | 2026-08-21 |

It exists because rule 4 was owed: §5.6.1 puts the `gfx_line`/`gfx_fill`
crossover at "~27px" from an instruction estimate, Set 4 measured a dilated
trail pixel at 500 µs and could not say what the 500 was made of, and Set 5/6
left "something in `mc_wipe_trails` beyond the walk is unaccounted for".

#### The line, as a straight line

Three lengths per geometry, fitted:

| | arrival | per pixel |
|---|---:|---:|
| steep (y-major) | 1,822 cyc = **382 µs** | 723.1 cyc = **151.5 µs** |
| shallow (x-major) | 1,905 cyc = **399 µs** | 657.1 cyc = **137.7 µs** |

The fit is exact to one cycle at the middle length, so this really is
`a + b·pixels` and not a curve. The 10% steep/shallow gap is Set 11's, still
there, still `gfx_rowbase` per step against a pointer add. **The arrival is
382 µs and not §5.7's ~756**: this calls the near kernel entry directly, so it
is the routine without the far call and without `gfx_lock`.

Cross-check against iron: Set 11's `GFX_LINE steep thin` on the field 5150 is
**21,184 µs** for the same 32×127 geometry and this reports **19,775** for it
without gfxbench's far call and wrapper — 7% apart, in the direction the
missing wrapper predicts.

**A dilated erase is 1.36× a thin draw when it is steep and 2.98× when it is
shallow** (128 px: 26,844 µs against 19,775; 53,767 against 18,023). That is
§5.6.6's one-walk path confirmed from outside: three passes would be three
times, and steep is not.

#### Where the 723 cycles go — measured, one piece at a time

Each piece run 500 times in a `loop`, net of the `loop` itself:

| piece | cyc | ins |
|---|---:|---:|
| the five per-pixel guard compares (§5.6.3's clip box + §5.6.6's `gfx_ln_wide`) | **170.0** | 10 |
| the `e2` block — `e2 = 2*err` and both Bresenham tests, through `.bss` | **298.0** | 17 |
| ...the same decision in registers | 116.0 | 9 |
| `call gfx_nextrow`, as the walk makes it | **159.0** | 6 |
| ...the same three instructions INLINE | 100.0 | 4 |

(The `e2` rows and the register row each carry one `push`/`pop` pair of
harness, ~30 cyc; the `gfx_nextrow` rows carry a `sub di,[vid_rowadd]` undo,
~25.)

So a steep line pixel is roughly **170 guard + 270 bookkeeping + 134 row step
+ 38 store + ~110 the rest**. Nothing is anomalous and nothing is missing:
Set 5/6's unaccounted remainder was the guard block and the call.

#### The finding, in one line

**40.8 instructions per pixel at 17.7 cycles each.** The cycles-per-
instruction is not the problem — a register-resident candidate measures 15.7
— and 17.7 is simply what a **direct memory operand** costs on an 8088:
`cmp si,[gfx_ln_cx1]` is 4 bytes and a word read, 15 clocks of execution, 4
more for the 8-bit bus, and 4 clocks a byte of prefetch that the queue cannot
hide across eight taken branches. Every one of `dx`, `dy`, `err`, `e2`, `sx`,
`x2`, `y2`, the four clip edges, the wide flag and the ink is a word in
`.bss`. Part 2's `max(clocks, 4.34 × bytes)` floor is the whole story and the
110-byte loop body is over it.

#### The candidate, measured on both 1bpp adapters

An octant-split walk — `d = 2dx − dy`, the major axis stepping every pixel so
it needs no test, `d` and `2dx` and `2dy` in registers, the clip spent before
the loop, the row step inline. `tools/os88linecost.py --model` proves it lays
the **identical** pixel set over 9,480 endpoint pairs, and the harness diffs
the framebuffer to prove it again on the glass.

| 128 px | Hercules | CGA |
|---|---:|---:|
| `gfx_line` | 94,383 cyc | 86,063 |
| candidate, portable row step | **19,415 (4.86×)** | **20,244 (4.69×)** |
| ...with the Hercules-only `js` wrap | 16,086 (5.87×) | *lays a different line* |
| ...with the framebuffer store removed | 11,223 | 12,894 |

Every "identical" row above is byte-for-byte identical framebuffer. The `js`
row is the reason the harness diffs at all: Hercules' `vid_wrapbit` is 0x8000
and IS the sign bit, CGA's is 0x4000, and the shortcut is silently wrong
there — 64 bytes different, no error, a plausible-looking line.

**147 cyc/px portable = 30.8 µs a pixel, against 151.5.** The store is
38 cyc/px of it (5% of the old loop, 26% of the new one).

#### What did NOT pay, and it is the interesting half

**Accumulating a framebuffer byte instead of one read-modify-write per pixel
is worth 10%, not the 8× the store count suggests** (112.1 cyc/px against
124.9 on a 127×32 line, both identical pixels). A shallow line only holds
eight pixels in one byte if it is shallow enough that `gfx_line` already sends
it to `gfx_hline` (§5.6.1); at 127×32 the row changes every fourth pixel and
the byte has to be spent then anyway. Rule 5 in miniature — the optimisation's
*shape* was right and its *reason* was not present.

`docs/plans/completed/LINE-PERF-PLAN.md` is what this would cost to build, and what has to
move with it.

### Set 70 — §5.6.4.1 built and measured, and one defect it found

| | |
|---|---|
| machine | MartyPC, `os8088_5150_herc` and `_cga`, real IBM 5150 ROM |
| harness | `tools/os88linecost.py gfx_line`, three lengths per geometry, fitted |
| build | the fast walk in the kernel, against Set 69's numbers for the same rows |
| date | 2026-08-21 |

| | Set 69 | now | |
|---|---:|---:|---|
| steep, per pixel | 723.1 cyc | **151.9** | **4.76×** |
| shallow, per pixel | 657.1 | **128.2** | **5.13×** |
| a 128 px steep line, whole | 94,382 | **22,845** | 4.13× |
| a 128 px shallow line, whole | 86,017 | **19,815** | 4.34× |
| a **dilated** shallow erase, 128 px | 256,617 | **58,011** | 4.42× |
| the arrival | 1,822 | **3,405** | 0.54× |

**The arrival nearly doubled and that is the trade.** The eligibility tests,
the interval and `gfx_ls_addr` are ~1,700 cycles where the general walk's
header was ~600, so the two cross at **2.8 pixels** — which is why `LF_MINMAJ`
refuses a line shorter than four and the change is a win at every length
rather than a win on average. A dilated **steep** erase is untouched: §5.6.6's
three-column walk is a different shape and the fast walk refuses it.

**The pixels are identical and that is checked twice**: `tests/linefast.py`
against the same kernel with the dispatch poked out, on both 1bpp adapters,
clipped and not; and `os88linecost.py candidate`, which still reports
`identical` against the independent stub Set 69 validated.

#### The defect the comparison found (SPEC.md §5.6.4.3)

The two walks disagreed on every line entering the screen **from the top**,
and the fast one was right. `gfx_line_mono` called `gfx_rowbase(y1)` with
`y1 = -5`; `gfx_rowbase` is banked, so that is bank 3 of a 16-bit product that
wrapped, and five `gfx_nextrow` steps from it land **90 bytes past row 0**
rather than at it — a line drawn **four rows low on Hercules**, silently, for
as long as the primitive has existed. The walk skipped the pixels above the
box correctly and addressed every pixel after them wrongly.

`gfx_lm_pre` steps the state to the box's top edge before any address is
computed; `gfx_ls_addr` uses `sar` so the left edge works the same way. 54
bytes, on both kernels, and it changes nothing for a line that starts on
screen — which is every line any shipped package draws today, which is why
nobody had seen it.

**Price: `.text` +686, one 512-byte image rung**, `KERN_BUDGET` spare 1,024 →
512. `kern_small` does not get it (§5.6.4.4) — it did not fit, and the guard
said so rather than anybody noticing.

### Set 71 — the frame rate of a program that only draws lines (SPEC.md §78)

| | |
|---|---|
| machine | MartyPC, `os8088_5150_herc` and `_cga`, real IBM 5150 ROM |
| harness | `tests/wirefps.py` — **the program reading its own answer** |
| build | shipped kernel and shipped `WIRE.O88`, one boot each |
| date | 2026-08-21 |

Sets 69 and 70 priced a line pixel. This is what that is worth to something
that draws lines for a living: `apps/wire` tumbles a wireframe cube with
nothing but `OSAPI_GFX_LINE` — twelve edges drawn and twelve erased a frame —
and keeps its own frame rate in `wr_fps`. The two runs are **the same boot and
the same binary**: three bytes of `gfx_line_raw` are poked to `stc`/`nop`/`nop`
and every line goes down §5.6.4's general walk instead, with nothing else
different, and then poked back.

| | general walk | fast walk | back |
|---|---:|---:|---:|
| Hercules 720×348 | 8.1 fps | **18.2** | 18.2 |
| CGA 640×200 | 11.4 | **18.2** | 17.1 |

**18.2 fps is the system tick.** On both adapters the fast walk stops being
what limits the frame rate, which is the only form of "fast enough" that means
anything here — and `View → Medium` is sized so it lands there rather than
past it.

**CGA's ratio is lower and that is the arrival, not the walk.** Its window is
clamped to a 200-row desktop, so the figure is smaller, so fewer of the
frame's cycles are pixels and more are the 24 per-call arrivals Set 70 priced
at ~713 µs each. The same change looks smaller the less drawing there is to do
— which is the honest shape of a per-pixel optimisation and worth having a
second adapter say out loud.

**The "back" column is the control.** It is the point of poking rather than
building twice: a figure that did not return would mean the two samples had
drifted apart for some other reason. 17.1 on CGA against 18.2 is one frame in
a six-second window, which is the tenth `wr_fps` is quantised to.

### Set 72 — the erase's SPREAD by angle, which is what a player sees

| | |
|---|---|
| machine | MartyPC, `os8088_5150_herc`, real IBM 5150 ROM |
| harness | `tools/os88linecost.py`'s rig, driven by hand; three configurations poked on one boot |
| geometry | **193 pixels dilated**, steep and shallow — Set 4's own measured whole-trail erase length |
| date | 2026-08-21 |

Reported from the field after Set 70 shipped: Missile Command's trails "speed
up and slow down". They do, and it is not the arrival — every `gfx_line` call
pays the same one. It is that §5.6.4.1 made the **shallow** dilated erase 4.6×
cheaper and left the **steep** one exactly where it was, because §5.6.6's wide
walk is the one shape the fast walk refuses.

| a 193 px dilated whole-trail erase | before Set 70 | after Set 70 | after §5.6.6.1 |
|---|---:|---:|---:|
| steep | 40,456 µs | 40,474 | **20,438** |
| shallow | 81,092 | 17,446 | 17,446 |
| **spread** | 40,636 | **23,028** | **2,992** |

Set 4 counted **38% of a real run's erases steep**, so after Set 70 a
whole-trail erase cost 40 ms or 17 ms depending on the angle, two frames in
five drawing the long straw. 23 ms is **42% of a 54.9 ms tick**, and a frame
budget that swings by nearly half a tick on a property of the geometry is
exactly what "speeds up and slows down" looks like.

**The absolute numbers all improved and the experience got worse**, which is
the finding worth keeping: 40/81 has a spread of 40 ms too, but both arms are
over the tick, so every frame stutters and none of them stands out. Set 70
took the common arm under the tick and left the other one over it. **Variance
against a smooth baseline is more visible than variance against a rough one**,
and a mean is not a frame rate.

Clipped against a single window rect — the way §48 actually draws — the same
three columns are 20,577 / 17,570 / 89,392, the last being what three passes
cost when the fast walk is refused and the reason `gfx_lf_wide3` asks rather
than assuming (§5.6.6.1): dropping the wide walk unconditionally would be
2.2× **worse** on exactly the lines it still serves.

### Set 73 — the flicker, as ink on the glass (SPEC.md §78.5)

| | |
|---|---|
| machine | MartyPC, `os8088_5150_herc`, real IBM 5150 ROM |
| harness | `tests/wireflick.py` — the object area sampled once per DISPLAYED frame, its ink counted |
| build | `apps/wire`, Medium, twelve edges |
| date | 2026-08-21 |

`m.flicker()` (Part 3.1) is the wrong instrument here and says so: it requires
the screen to **settle**, and the whole point of this window is that it never
does again. So the thing a person actually reacts to is measured instead —
**the figure going away** — by counting the object area's lit pixels frame by
frame.

| draw order | emptiest frame | mean ink | frames under half full | fps |
|---|---:|---:|---:|---:|
| Whole figure — erase all, then draw all | **0%** | 48% | **56%** | 17.1 |
| Edge at a time — erase old[i], draw new[i] | **72%** | 90% | **0%** | **17.1** |
| Edge, then repair — and a third pass | 53% | 92% | 0% | 12.1 |

**Erase-all-then-draw-all empties the window completely on more than half the
frames a viewer sees**, and the fix is free: the same twenty-four line calls
in a different order, plus twenty-two `SET_COLOR`s, about a millisecond. The
floor goes 0% → 72% and the blank frames go 56% → 0% for no frame rate at all.
It is the default now.

**The repair pass is dominated, and instructively.** It costs 5 fps to buy 2%
more ink — the nicks are that small — and its *emptiest* frame is **worse**,
53% against 72%, because a third walk makes the frame half again as long and a
sample is likelier to land mid-pair. **A change that improves the mean and
worsens the floor**: Set 72's lesson one round later, in a different
mechanism, and the reason both columns are reported.

#### The API this rules out

"Pair the erase with the draw in the kernel" is the obvious suggestion and it
does not work, for a reason worth recording. To leave a *shared* pixel alone
the kernel has to know it is shared, which means walking both lines in
**lockstep** — and two Bresenham states do not fit in eight registers, so they
go back to `.bss` at §5.6.4's 723 cycles a pixel. That is **4.6× what two
§5.6.4.1 walks cost** (Set 70): the flicker would be paid for by making every
line on the machine slower. A paired *call* is still worth Set 11's measured
**128.7 µs** of arrival an edge, but that is not a flicker saving — the erase
still precedes the draw inside it.

The ordering is the caller's, and one millisecond of `SET_COLOR` is what it
costs to get it right.

### Set 74 — can a wireframe be moved by writing DIFFERENCES? (SPEC.md §78.5)

| | |
|---|---|
| machine | MartyPC, `os8088_5150_herc_gla_144`, cycle-accurate 4.77 MHz 8088 |
| harness | `gfxbench`, two rows added for the candidates |
| date | 2026-08-22 |

§78.5 offers three draw orders and says none of them is free. This set asks
whether there is a fourth shape that is: **rasterise the figure into a private
1bpp mask, and commit the frame as the XOR of that mask against last frame's,
so the framebuffer is touched only where the two differ.** A pixel the two
frames share is then never written at all, which is exactly the fracture
§78.5 pays for.

**The premise it was proposed on is false, and Set 1 already said so.** The
suggestion is usually phrased as *buffer the pixels in RAM and batch the
write*, on the assumption that video memory is the expensive part. It is not:
Set 1 measured the framebuffer at **1.09× RAM** for a read-modify-write and
1.57× for `rep stosw`, because on a 4.77 MHz 8088 the instructions are the
bottleneck and the card's wait states hide inside them. Moving pixels to RAM
and back saves nothing. Any win has to come from **issuing fewer operations**,
not from where they land.

| row | N | µs/op | per pixel |
|---|---:|---:|---:|
| `GFX_LINE shallow thin` (127×32) | 24 | 4,753.23 | 37.1 µs |
| …the same, less Set 11's 714 µs arrival | | 4,039 | **31.6 µs** = 151 clocks |
| **`mask line 127x32`** — the candidate rasteriser | 24 | **3,147.90** | **24.6 µs** = 117 clocks |
| **`xordiff 128x128`** — the candidate commit | 24 | **27,690.71** | 27.0 µs a WORD |

**The rasteriser is the good news: 1.29× faster per pixel, and no arrival at
all.** What it drops is everything `gfx_line` does that a caller compositing
its own figure does not need — clipping, the ink, the dither table, the
per-row `gfx_rowbase`. Priced against the cube saver's frame, which is 24
whole lines of ~45 px:

| | |
|---|---|
| now — 24 × (714 µs arrival + 45 × 31.6 µs) | **51.3 ms** (measured whole: 56) |
| rasterise 12 edges into a mask, 540 px × 24.6 µs | **13.3 ms** |

**And the commit is the bad news, and it is the whole finding: 27.7 ms.** The
scan is priced by the box's AREA and not by its ink — 1,024 words at 27 µs
each — so on a 128×128 box it costs more than the rasteriser saves. The naive
loop is nine instructions a word and the 8088's 4.34 clocks per instruction
byte does the rest. A cube's ink is 540 pixels in 12,100; **99% of that scan
finds nothing and pays full price for it.**

So the fourth order works and the obvious implementation of it does not:
41 ms against 56, for two 2 KB buffers and a new kernel primitive — and the
next subsection is what to do instead.

**The next move looked like a hierarchy** — a 1-bit-per-word dirty summary, so
the scan is priced by ink instead of area. It was going to be measured next.
It should not be, and the reason is the row that was measured instead.

#### The diff was the wrong question: `gfx_blit1` already does the commit

§5.4.2's `OSAPI_GFX_BLIT1` puts a 1bpp band down in **one arrival**, byte-
aligned, **in final screen polarity**. For a figure on a plain ground that IS
the commit: the band *replaces* the box, so the old figure goes and the new one
arrives in the same pass, no pixel is ever read, and no pixel is ever written
twice. It was built for proportional text a package sets itself. It has been
shipped all along.

| row | N | µs/op |
|---|---:|---:|
| `xordiff 128x128` — read A, read B, write the difference | 24 | 27,698.78 |
| **`GFX_BLIT1 128x128`** — write the whole box, blind | 24 | **16,609.98** |
| `clear mask 2048` — `rep stosw`, the other half of the frame | 24 | **3,113.08** |

**Writing the whole box blind beats computing which parts of it changed, by
1.7×.** That is the shape of every read-modify-write on this machine: the diff
has to *read* both masks to find out it has nothing to do, and a read it acts
on is no cheaper than a write it did not need to think about. A hierarchy would
have been an elaborate way to make the losing option lose by less.

So the cube saver's frame, every term measured:

| | |
|---|---|
| clear the mask | 3.1 ms |
| rasterise 12 edges, 540 px × 24.6 µs | 13.3 ms |
| `gfx_blit1` the box | 16.6 ms (12.3 at the cube's real 110×110) |
| **total** | **~29 ms**, against **56** now |

...and it is **constant**, which the current frame is not: the cost is the box
and the ink, not the attitude. **No pixel is ever dark that should be lit**,
because the band carries both figures' pixels in one pass. What survives is a
horizontal shear while the band goes down — the figure a few rows behind
itself, never disconnected from itself.

**`gfx_blit1` itself had room in it, and less than the clocks said.** Its row
loop was `rep movsb`; an 8088 moves a byte in 17 clocks that way and 12.5 as
`rep movsw`, which predicted 1.36×.

| `GFX_BLIT1 128x128` | µs/op |
|---|---:|
| `rep movsb` | 16,609.98 |
| **`rep movsw`** | **15,124.87** |

**1.10×.** The prediction was high because the `rep` is not the whole row: the
loop around it — the count, the `push`/`pop di`, the band step, the row step,
the wrap test — is fixed, and at 16 bytes a row halving the iterations saves
72 clocks of about 619. It is a five-byte change that leaves `.cold` **one
byte** free, it is every `gfx_blit1` in the OS, and it was verified the only
way that means anything: Word rendering `WELCOME.DOC` produces a
**byte-identical framebuffer** before and after (sha1 `7c625283…`, 105,116 lit
pixels), which exercises the odd-bytes-per-row path a proportional glyph run
produces.

At 8.1 µs a byte before and 7.4 after, against Set 1's 2.76 for a framebuffer
`rep stosw`, most of what is left is that fixed per-row work and not the bus.

**One limit is structural.** The technique is priced by the bounding box, so it
suits a compact figure and not a sprawling one: §79.5's geometry mode has a
236×236 box, four times this row's area. That mode does not want it anyway —
it never erases and redraws, it accumulates.

#### A line drawn as byte-aligned RUNS — not for this, and possibly for a horizon

Microsoft Flight Simulator 1.0 on a 5150 manages about 5 fps at half screen,
and its lines look *stepped*: long straight runs with a visible jog between
them, where ours are even. Most of that is resolution — it is CGA 320×200 in
four colours against our 640×200 mono, so every pixel is twice as wide before
anything else is different.

But the technique the look suggests is real and we do not have it. **Draw a
shallow line as per-row horizontal RUNS and round the run boundaries to byte
edges**, and each run becomes a `stos` instead of eight read-modify-writes.
§5.6.1 already sends a sufficiently shallow line to `gfx_hline`; this is the
general case of that, and the error it introduces is where the y step *lands
along the run*, up to ±4 px — which on a near-horizontal line is a
perpendicular error of almost nothing, and on a steep one is ruinous.

**So it is the wrong answer for a wireframe** — a cube's edges would stop
meeting at its corners — and it is plausibly the right one for a **horizon, a
ground grid, or a road**, where the lines are long, nearly horizontal, and
nobody can see a step land four pixels early. Noted here rather than built:
the shape that wants it is a first-person 3D game, and there isn't one yet.

Whether Artwick's code did this is not something this note claims. The
screenshot shows a resolution and a shape; it does not show an algorithm.

### Set 75 — where a composited frame's time actually goes (SPEC.md §78.8.1)

Set 74 left `Composed` shipping as a menu entry that lost to `Edge at a time`
in a window and won on a full screen, with the difference recorded as
*unexplained* and a named guess: the size of the thing being swept. **The guess
was right and the reasoning under it was wrong**, which is this set's point.

Taken on MartyPC, `os8088_5150_cga_gla`, WIREFRAME in `Draw ▸ Composed`, with
an exec breakpoint on `wr_compose`, `wr_put` and `wr_keep`. **Every stop is
labelled by its `ip`** rather than assumed to alternate, and the three spans
sum to the frame — which is the check that the labelling is right, and the
reason the first version of this measurement is not in the table.

| span | band = 128 × 120 | band = the figure's box |
|---|---:|---:|
| `wr_compose` → `wr_put`, rasterise the mask | 17.0 ms | **15.9 ms** |
| `wr_put` → `wr_keep`, the blit | 14.3 ms | **5.3 ms** |
| idle, waiting for the tick | 23.6 ms | **33.7 ms** |
| **frame** | **54.9 ms** | **54.9 ms** |
| band, mean bytes | 1,920 | **426** |

**The entire win is the blit — 2.7x — and compose barely moves.** The band was
sized to the window and the figure to the geometry, and nothing connected the
two; sizing it to the union of this frame's bounding box and the one already on
the glass (the union, because the band erases by covering) is 4.5x fewer bytes
of glass swept. Compose does not care: `wr_mline` walks one pixel at a time
with a loop count of `max(dx, dy) + 1`, so the band never enters it, and the
1.1 ms it does drop is exactly the smaller mask clear (2,048 bytes to ~944).

**The idle column is the flicker budget.** It reads like room for a bigger
figure or a second one, and it is — but every byte added to the band moves from
the idle column into the blit column, which is the only span where the glass is
incoherent. The frame rate would not improve either: 18.2 Hz is the tick.

**Three lessons, and the third is the one that cost a wrong number.**

**Rule 4 again, sharper: a diff is not a timer.** The first instrument here
compared the glass against the mask that was supposed to be on it, and reported
**72% of samples torn**. It is a good instrument for the *mechanism* — it found
the 116 px of stale ink that is §78.8's "third shade", which no aggregate would
have shown — and a bad one for the *cost*, because during `wr_compose` the mask
is half-rebuilt while the glass holds the previous frame **complete**. That is
not a flicker and the diff counts it as one. The true figure is the blit alone:
26% of frames caught mid-sweep before, **10%** after.

**LABEL EVERY BREAKPOINT STOP, and never infer one from alternation.** The
first version of the `before` column read compose = 37.8 ms and idle = 2.8 ms,
and the conclusion drawn from it — *the app is 95% busy* — was wrong and
plausible, which is the dangerous combination. Two exec breakpoints were armed
and the stops assumed to alternate `A, B, A, B`; the run happened to begin on
`B`, so every "A → B" gap was really `B → A`, and 37.8 ms is `put → keep →
compose` (14.3 + 23.6) read as compose. The off-by-one was noticed and then
argued away: *if both pairs were offset the totals would not reconcile* — true,
and useless, because only ONE of the two pairs was offset. Both reconciled to
54.9 ms and both looked right. **The fix is one line** — read `ip` at each stop
and label it — and it is the only thing that distinguishes the two readings.
The corrected table above came from a re-run that does it; the number that
survived unchanged from the bad run is the blit, because that pair happened to
start on the right address.

**A fixed-size scratch buffer is a performance decision in disguise.** `WR_BW`
and `WR_BH` read as capacity constants — how big a mask can this package hold —
and were silently also the per-frame cost, because the whole buffer was cleared
and the whole band blitted whatever the figure needed. Nothing in the code said
so and nothing in §78.8 said so. They are now the mask's capacity and only
that; `wr_bw`/`wr_bh` carry the frame's. Worth checking wherever a package
composes into a buffer it declared once — the saver's cube (§79.5.6) has the
same shape, and there the figure genuinely does fill its band.

### Set 76 — VGA had no text fast path at all, and the card was never the reason (SPEC.md §6.1.10)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapters | `os8088_xt_vga` (mode 12h) and `os8088_5150_herc_gla` (Hercules 720×348) |
| harness | `tests/gfxbench`, report read back with `tools/os88flush.py` |
| date | 2026-08-23 |

**GLaBIOS rather than the period IBM ROM**, because this container has no
`ibm5150_82_v4` — which changes the boot and the disk and touches nothing in
this set: every row here is a drawing primitive called from inside a window
callback with no BIOS in the path.

#### The baseline: the adapter that writes pixels more cheaply drew text more slowly

| row | Hercules | VGA | VGA/Herc |
|---|---:|---:|---:|
| `RAM  write byte` (2,048 B) | 4,917.6 µs | 4,917.6 | 1.00× |
| `VRAM write byte` (2,048 B) | 8,218.9 | **4,917.6** | **0.60×** |
| `VRAM read-mod-write` | 35,162.9 | 31,237.5 | 0.89× |
| `GFX_FILL 64x64` | 8,127.0 | 3,918.7 | 0.48× |
| `GFX_PIXEL` | 629.3 | 534.0 | 0.85× |
| `FONT_CHAR one cell` | 910.4 | 654.1 | 0.72× |
| `FONT_STR 10 aligned` | 8,564.3 | 6,104.9 | 0.71× |
| `PAIR 10 aligned` | 10,316.7 | 7,190.8 | 0.70× |
| **`FONT_RUN 10 aligned`** | **3,163.7** | **7,431.2** | **2.35×** |
| `FONT_RUN 20 text` | 5,336.5 | 13,752.6 | 2.58× |
| `FONT_RUN 20 padded` | 3,798.1 | 12,941.9 | 3.41× |
| `one full-width row` | 18,156.3 | 50,348.6 | 2.77× |
| `whole page of rows` | 494,331 | 2,554,046 | 5.17× |

**Every row is below 1.00 until `FONT_RUN`, and then it triples.** A VGA
framebuffer byte write costs what a *RAM* byte write costs on this machine —
1.00× — where Hercules pays 1.67× for the same loop. So the card was never the
reason: on VGA a run fell through `font_run`'s `[vid_mono]` gate to `.slow`,
which is `gfx_fill` + `font_str`, **the pair SPEC.md §6.1 exists to replace**.

**The sharpest single number is that `FONT_RUN 10 aligned` (7,431) was 3.3%
SLOWER on VGA than `PAIR 10 aligned` (7,191)** — the pair, plus the cost of
deciding not to take a fast path that was not there. A consumer that did the
right thing and converted to `font_run` was, on VGA, paying a small penalty for
it. That is the shape of a gate written for one adapter and never re-asked.

#### After: the planes grouped once a run

SPEC.md §6.1.10 is the mechanism. Same harness, same machines, same session
shape:

| VGA row | before | after | delta | Hercules |
|---|---:|---:|---:|---:|
| `FONT_RUN 10 aligned` | 7,431.22 µs | **2,993.20** | **−59.7%, 2.48×** | 3,163.68 |
| `FONT_RUN 20 text` | 13,752.59 | **5,117.36** | **−62.8%, 2.69×** | 5,336.53 |
| `FONT_RUN 20 padded` | 12,941.87 | **3,467.21** | **−73.2%, 3.73×** | 3,798.12 |
| `one full-width row` | 50,348.57 | **17,529.28** | **−65.2%, 2.87×** | 18,156.31 |
| `whole page of rows` | 2,554,046 | **741,497** | **−71.0%, 3.44×** | 494,331 |
| `FONT_RUN 10 skewed` | 8,312.55 | 8,337.76 | +0.30% | 11,038.40 |
| **`FONT_CHAR one cell`** *(control)* | 654.09 | 654.13 | **+0.01%** | 910.40 |
| **`PAIR 10 aligned`** *(control)* | 7,190.82 | 7,190.75 | **−0.00%** | 10,316.73 |

**VGA is now faster than the Hercules on every aligned text row.** The two
control rows are the point of the table as much as the first one (rule 7):
`FONT_CHAR` and `PAIR` are untouched code and both sat still to two decimal
places. So did the raw-bandwidth rows — `RAM write word` +0.01%, `VRAM write
word` **+0.00%**, `VRAM write byte` +0.01% — which is what says the *machine*
did not move under the change either.

#### ...and the mono cost could not be measured, which is a fact about the harness

`FONT_RUN 10 aligned` on Hercules reads 3,163.68 → 3,185.61, **+0.69%**. **Do
not quote that number**, in either direction. The same matched pair of reports
says:

| Hercules row | baseline | changed | delta |
|---|---:|---:|---:|
| **`VRAM write word`** — *a loop with no kernel code in it* | 6,289.20 µs | 5,663.46 | **−9.95%** |
| **`VRAM write byte`** — *likewise* | 8,218.93 | 6,659.01 | **−18.98%** |
| `FONT_CHAR one cell` — untouched code | 910.40 | 916.02 | +0.62% |
| `PAIR 10 aligned` — untouched code | 10,316.73 | 10,339.22 | +0.22% |
| `FONT_RUN 20 padded` | 3,798.12 | 3,721.44 | **−2.02%** |
| `boot ticks` | 166 | 162 | −4 |

**A raw framebuffer write loop got 10–19% faster because the kernel grew 177
bytes.** It did not: **MDA and Hercules framebuffer accesses contend with the
CRTC**, so what that row measures is partly the phase of the session against
the video retrace, and a kernel of a different size boots in a different number
of ticks and lands on a different phase. Everything that touches VRAM inherits
some of it. `FONT_RUN 20 padded` coming out **2% faster** after a change that
can only have added instructions is the same artifact wearing the other sign.

Two facts bound it:

- **Two runs of the SAME kernel agree to ±0.05%** on every row — so this is not
  ordinary noise and re-running does not average it out. It is a per-kernel
  offset.
- **The baseline reproduces exactly across sessions** (910.40, 8,564.26,
  10,316.73 twice). So the harness is deterministic; it is *kernel-to-kernel*
  comparison on a CRTC-contended adapter that is not.

**VGA is free of it** — `VRAM write word` there is 3,594.08 µs in both reports,
identical to `RAM write word`, because that card's writes do not contend — which
is why the VGA half of this set can be quoted to two decimals and the mono half
cannot.

So the mono cost is stated as **arithmetic and labelled predicted**: the mono
prologue gains one flag store, its exit gains a test and a branch, and it
*loses* the segment load an earlier draft had put there — net **~+9 bytes and
~40 clocks a run, ≈ +8 µs, ≈ +0.27%** on a ten-cell run, less on a longer one
because the cost is fixed. **What would settle it** is `gfxbench` on the 5150
with both kernels, or a harness row that brackets `font_run` with the CRTC
parked — neither of which exists today.

#### The prize left on the table is alignment, and Stage 1 raised its value

Being off-grid used to cost almost nothing on VGA, because there was no fast
path to miss:

| | aligned | skewed 5 | penalty |
|---|---:|---:|---:|
| VGA, before | 7,431.2 µs | 8,312.6 | 1.12× |
| **VGA, after** | 3,005.5 | 8,337.1 | **2.77×** |
| Hercules | 3,192.3 | 11,056.0 | 3.46× |

docs/plans/completed/TEXT-PLAN.md §4 is the argument that the unaligned case is *also*
tractable — and that SPEC.md §6.1.4's "4 accesses per cell row, 320 per
ten-character run" is a fact about a **cell** being read as a fact about a
**run**, where the true figure is `n+3` per row and 104 for the same ten
characters.

#### Method notes, because two of them cost time

- **Read the report as a FILE.** `tests/benchlib.inc` says so and it is right;
  `os88flush.Flush(marty=m).volume(N).read("GFXVGA.TXT")` on the *shared*
  connection. A second `Marty` hangs rather than erroring.
- **`gb_onclick` runs the bench**, which is simpler than the menu and dodges
  the trap that got this session first: driving the Bench menu at a guessed x
  missed it, and the 180-second sleep that followed let the **screensaver**
  come up. A black screen with a wireframe on it reads exactly like a run that
  crashed. Click inside the content — the never-run path in `gb_onclick` starts
  it — and sleep 75 s, which is under the blanker.
- **The window origin is not `open_drive`'s return value.** It returns the
  desktop zone that was clicked; `dispcp.win_rect(m, S, dispcp.win_list(m,S)[-1])`
  is the window. Using the former put the first click at x = 661 on a 640-wide
  VGA and read as "the pointer cannot be reached".
- **A knob build needs `OS88_DEFINES`.** The theme A/B (`make THEMEDARK=2`) dies
  at the first symbol without it — correctly, since a map of a different kernel
  is a wrong answer rather than a missing one.
- **Compare a LOCATED difference, not a hash.** One Color-theme frame came back
  with a different MD5 and it was **31 pixels in one 8×8 cell at
  (624..630, 6..12)** — the menu-bar clock's last digit, the minute having
  rolled over between the two captures. Set 3 excluded that same cell for the
  same reason. A hash says *not identical* and stops; the bounding box says
  *the clock* and the check goes on.
- **The single-display fixture cannot see a two-card defect, and there was
  one.** `vid_tseg` was derived in `vid_apply` **above** the line that decides
  `vid_rseg`, so it held the *previous* display's segment — invisible on every
  one-card machine, and on `os8088_5150_both_gla` it put a 249-pixel solid run
  across a secondary that should have been nothing but 50% dither. Five
  identical framebuffers on VGA said nothing about it. `tests/dispcheck.py` is
  the row that did, and it is not in the `full` tier: run it by hand for
  anything that touches the live video block.
- **`tests/dispcheck.py` hard-coded `VID_CTX_SZ = 42`** and read the origin at
  word 18, so growing the per-display run by one word made it read display 1's
  record two bytes early, believe a garbage origin and walk the pointer to
  x = 16769 — which reports as a *pointer* defect on a two-card machine. It
  derives both from `vid_seg`/`vid_tseg` now, which `vidsel.inc` already
  asserts, so neither end can drift again.

### Set 77 — `gfx_blit1` learns a colour, and a capsule stops flashing (SPEC.md §5.4.2.2, §44.10.6)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088, `os8088_xt_vga` |
| harness | `tests/gfxbench` for the primitive; the debugger for the capsule |
| date | 2026-08-23 |

#### What the pen costs a caller that does not use one

| row | before | after | delta |
|---|---:|---:|---:|
| `GFX_BLIT1 128x128` | 12,588.15 µs | 12,666.34 | **+0.62%** |
| `FONT_CHAR one cell` *(control)* | 654.09 | 654.17 | +0.01% |
| `FONT_RUN 10 aligned` *(control)* | 2,993.41 | 2,993.41 | **0.00%** |

**A *fixed* ~78 µs a band**, not a per-byte cost: two flag clears, the pen
compare, the emit's branch and the teardown's test. It dilutes on a big band —
0.62% here, and §6.3's proportional-text line is a 624×12 band whose emit is
4.04 ms, so ~2% of the emit and well under 1% of the line — and it is most of
what a *small* band adds. Folding the two flag clears into one word store
(§6.1.10's `wm_clip_r0` trick) was worth **2 µs of the 78**, which says the
cost is the compares and not the stores; it is kept for the bytes and the rest
is left rather than chased.

#### The capsule: seven drawing calls to one

`ark_draw_pu` made **seven** calls per capsule per frame — the vacated strip,
the body, four edge strips and the mark — with up to three capsules falling on
an 18 Hz tick. It makes **one**. At §5.7's measured ~756 µs floor that is
**~15.9 ms a frame → ~2.3 ms**, of a 55 ms tick. **Predicted from the floor,
not measured**: Arkanoid never settles, so `os88marty.py flicker` — which
requires a still screen — cannot price it, and no harness in the tree times a
frame of a running game.

**The flicker claim is structural rather than timed, and that is stronger
here.** The mark used to be a transparent pass over a body drawn in that same
frame, so there was an instant every frame with a body and no letter. Now the
body and the mark are *the same write*. There is no interval in which one
exists without the other, and no measurement is needed to say so.

#### How it was checked, which is the part worth keeping

Two reads out of a running guest, and the second is what settled it:

1. **The band**, at a breakpoint on `gfx_blit1_x`, rendered as art from
   `ES:SI`. It showed the letter punched out of the body — so *compose* was
   right.
2. **The pixels**, by clearing the breakpoint, `advance(cycles=400000)` — about
   84 ms, one blit and no more — then reading `fbuf` at the destination the
   registers named. They matched the band row for row.

The first attempt used `time.sleep(0.4)` instead of `advance`, and 0.4 s is
seven frames of a falling capsule: the read landed two rows below the band and
showed five blank rows where three were expected, which reads exactly like a
composition bug. **On a moving picture, "run a bit then look" is not a
measurement** — advance by cycles and the picture holds still.

A screenshot taken earlier in the same session showed the capsule as a solid
block with no letter, and was simply cropped in the wrong place. It cost a
detour. A framebuffer read at coordinates the *guest's own registers* supplied
cannot be cropped wrong, and is what should have been done first.

### Set 78 — an unaligned run in one pass, and three ways to mismeasure it (SPEC.md §6.1.11)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapters | `os8088_xt_vga` and `os8088_5150_herc_gla` |
| harness | `tests/gfxbench` for the numbers, `tests/fontbench` for the pixels |
| date | 2026-08-23 |

#### The numbers

`FONT_RUN 10 skewed` — a ten-cell run at `x & 7 == 5`, which before this took
`gfx_fill` + `font_str`, the pair §6.1 exists to replace:

| adapter | before | after | | the pair at the same skew |
|---|---:|---:|---:|---:|
| **Hercules** | 11,038.40 µs | **5,288.62** | **−52.1%, 2.09×** | 10,784.53 |
| **VGA** | 8,337.76 | **4,989.13** | **−40.2%, 1.67×** | 8,080.12 |

**A skewed run is now 1.66× an aligned one on both adapters** — 5,288.62
against 3,194.97 and 4,989.13 against 2,997.81 — where it was 3.5× and 2.8×.
The ratio agreeing to two decimal places across two completely different
renderers is the result worth keeping: what is left is the shift and the two
edge merges, and those are the same instructions on both.

Controls: `FONT_RUN 10 aligned` +0.15% on VGA. On Hercules `FONT_STR` and
`PAIR` drifted +0.20% and −0.22%, which is Set 76's CRTC-phase term and is why
a sub-1% mono figure is not quotable here. −52% is not in that band.

**And it is not mainly a speed result.** The old answer was the erase-and-letter
pair, so every unaligned run in the system was writing every text pixel twice
and showing the gap between the passes. That included all the centred chrome.

#### Three ways to mismeasure it, all general

Getting one clean before/after picture cost more than writing the code, and
every obstacle was a property of the instrument rather than of this change:

- **`fbuf` is what the CARD rasterised, not what the guest wrote.** Halt at a
  breakpoint, read `fbuf`, and the frame predates the writes. Set 77 got away
  with it by advancing 400,000 cycles first. The fix here was to move the
  whole A/B to **Hercules and `vram`**, which is guest memory and exact — and
  which also exercises the hand-rolled edge merge, the riskier of the two arms.
- **Sampling N cycles after the run STARTS catches the pair half-drawn** — the
  fill down, five of ten glyphs on it, the rest still white. That is the
  double-draw itself, photographed, and it is not a state to compare a finished
  picture against. **Break on the exit** (`font_run_x.out`), not on a clock.
- **A breakpoint that fires mid-click strands the mouse's release packet.**
  `_edge` reports *"the release was never decoded (mouse_btn = 01)"* and it is
  telling the truth: the press ran the benchmark, the benchmark hit the
  breakpoint, and the guest was frozen with a 1200-baud packet in flight.
  `fb_onkey` runs the same benchmark and a key has no release to lose.

A fourth, cheaper one: **arming the breakpoint after the trigger misses
everything.** Under MartyPC `fontbench` finishes in about a second of wall
time, so a `sleep(1)` between the key and the arm is a whole run. Arm first.

#### What the pixels said

`tests/fontbench`'s skewed run, caught at its own entry arm (`font_run_x.rmu`
in the shipped kernel, `font_run_x.whole` under `make NOUNAL=1`), run on to
`font_run_x.out` so the picture is finished, and the whole window dumped:
**identical, on Hercules and on VGA.** That is §6.1.11's actual claim — the
pixels one pass puts down are the pixels the pair put down — and it is the one
thing a timing number could never show.

### Set 79 — the file manager's list row, and where "the padding is the erase" stops paying (SPEC.md §22.11.3)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_xt_vga`, plus a Hercules render for the pixels |
| harness | a breakpoint pair on `fm_draw_lrows`, entry to return, so no disk time is in the number |
| subject | B: root in list view, 320x200 window, fourteen rows |
| date | 2026-08-23 |

#### The numbers

| `fm_draw_lrows` | cycles | at 4.77 MHz | |
|---|---:|---:|---|
| `font_str` ×2 a row, transparent (before) | 175,352 | 36.7 ms | |
| `font_run` ×2 a row, name **padded** to `[fm_nch]` | 178,160 | 37.3 ms | **+1.6% — slower** |
| `font_run` ×2 a row, name **not** padded | **150,550** | **31.5 ms** | **−14.1%** |

The rendered window is byte-identical across all three — the whole window, the
root and a folder, dumped and diffed.

#### The finding

**Padding a run so that "the padding is the erase" (SPEC.md §27.2) only pays
when the row is exactly a glyph tall.** A list row is `FM_ROW_H` = 16 px and a
glyph is 8, so a padded run covers half the band and the eight blank scanlines
above and below it still need erasing by somebody — the band fill has to stay
whatever the run's width is, and the padding is then eleven lettered spaces a
row that nothing needed. That is the whole of the +1.6%: it is not that padding
is expensive, it is that it bought nothing and the fill it was meant to retire
could not be retired.

The Task Manager's summary lines (§28.5.1) and the Control Panel's clock fields
(§31.5.1) are 8-px rows, and there the padded run genuinely replaces the fill.
**The question to ask at a call site is "is this row a glyph tall?", not "can I
pad it?"** — and the answer decides whether §27.2's shape applies or whether
the row keeps one band fill and takes the opaque run only for its cells.

#### How it was measured

`fm_paint` is called **once** on a folder open — the directory is read before
the window is created — so the naive "click and count cycles to quiescence"
number is dominated by `int 13h` rotational latency and moved 28 million cycles
(5.9 s) between two boots of the *same* build. Entry-to-return on
`fm_draw_lrows` is stable to a few hundred cycles.

Arming the breakpoint is the awkward part: `os88mouse._edge` polls the guest's
own published `mouse_btn`, and a guest stopped at a breakpoint never answers, so
`Mouse.dblclick` cannot be used with the breakpoint already armed. The first
click is delivered and proven decoded, the breakpoint is armed, and the second
press goes in raw with `m.mouse(0, 0, l=True)` — safe because the line is idle,
which the proven first click is what establishes.

**And run the driver from the repository root.** `nasm` searches the *current
directory* first for `%include`, so a script run out of a scratch directory that
happens to hold a `font.inc` re-assembles a different kernel — `os88sym`'s
byte-identity check catches it and reports "the map describes a DIFFERENT
kernel", which reads as a stale build rather than as the wrong include path.

### Set 80 — a dropped menu's items, and the case that measured its way into SPEC.md §6.6.2

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapters | `os8088_5150_herc_gla` and `os8088_xt_vga` |
| harness | a breakpoint pair on `menu_drop` and `menu_hover` — entry to the first poll, so the number is the whole draw and none of the tracking loop |
| subject | the desktop's three menu-bar cells, pressed in turn |
| date | 2026-08-23 |

#### The numbers

`menu_drop` entry to its first `menu_hover`, cycles:

| | Hercules before | after | | VGA before | after | |
|---|---:|---:|---:|---:|---:|---:|
| chip menu | 417,618 | **297,362** | **−28.8%** | 372,342 | **298,773** | **−19.8%** |
| "Close All Windows" (one greyed item) | 112,990 | 112,990 | — | 92,559 | 92,559 | — |
| third cell | 154,026 | **126,362** | **−18.0%** | 132,495 | **115,599** | **−12.7%** |

Every drop byte-identical on both adapters, checkerboard included.

#### The finding — greying is §6.6.2 case 6

The conversion was written uniformly first: every item a `font_run_x`, greyed
ones included, with the disabled pen as the run's ink. It is correct — the drops
diffed identical — and on Hercules the all-greyed menu went **112,990 → 128,142,
+13.4%**.

`font_run`'s mono path tests `[gfx_dis]` and falls to `.slow`, which is a
`gfx_fill` and a `font_str_x`; the ground it fills is the ground `menu_drop` laid
four instructions earlier. So the uniform call site bought a **third** write of a
strip that already took two — the defect §6.6 exists to remove, arriving through
the fix for it.

**The trade is adapter-shaped.** VGA never consults the flag — `font_ink`'s
checkerboard is mono-only — so the planar prologue letters a greyed run in one
pass and the uniform version is *faster* there: the chip menu, whose separator is
a `MENU_DIS` item, measured 270,678 against the shipped 298,773. Seven and a half
points of VGA are given up to keep a third pass off the 4.77 MHz mono machine.

**It is retirable in the primitive.** The mono composition is `(glyph & xm) ^ bm`
per row; a dither folded into `xm` costs the row loop nothing, and the row loop
is where a per-row alternating mask is already free. Then greyed runs take the
fast path on both adapters and case 6 goes away — worth doing before §31's
Control Panel, which is 27 sites and full of greyed labels.

#### Driving it

The press has to be delivered raw. `os88mouse._edge` polls the guest's own
published `mouse_btn`, and a guest stopped at a breakpoint never answers — so the
breakpoint is armed and then `m.mouse(0, 0, l=True)` goes in directly, which is
safe because the previous proven release left the 1200-baud line idle.

The bar cells are read out of the guest rather than guessed: `menu_bar[]` is a
14-byte entry per cell in `.lowbss` with `MB_XL`/`MB_XR` at +6/+8, so the probe
walks it and presses each cell's midpoint. Guessing an x lands on the desktop and
reports "menu_drop never reached", which reads like a broken breakpoint.

**The chip menu's number is deterministic and the other two are not** — ±4% run
to run, from where in the CRTC's phase the press lands, which depends on host
timing through the release-move-press sequence. Two samples of each; a single one
showed the greyed cell 4.5% up and it is 0.0% on the repeat.

### Set 81 — the checkerboard folds into the run's mask, for 43 bytes (SPEC.md §6.1.12)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapters | `os8088_5150_herc_gla` and `os8088_xt_vga` |
| harness | the Set 80 probe — `menu_drop` entry to its first `menu_hover` |
| date | 2026-08-23 |

#### The numbers

`menu_drop`'s draw, against the **pre-sweep** kernel — so this row is the whole
of §12.2.1 and §6.1.12 together:

| | Hercules before | after | | VGA before | after | |
|---|---:|---:|---:|---:|---:|---:|
| chip menu (one greyed separator) | 417,618 | **244,346** | **−41.5%** | 372,342 | **271,796** | **−27.0%** |
| "Close All Windows" (every item greyed) | 112,990 | **78,078** | **−30.9%** | 92,559 | **74,161** | **−19.9%** |
| third cell | 154,026 | **127,122** | **−17.5%** | 132,495 | **121,208** | **−8.5%** |

The fold's own contribution is the difference against Set 80's shipped column:
the chip menu 297,362 → 244,346 and the greyed cell 112,990 → 78,078 on
Hercules. **It costs 43 bytes of `.text` and one byte of `.bss`**.

#### Why it is free in the loop

The mono composition is `(glyph & xm) ^ bm` per row. Masking the glyph first is
`glyph & (xm & d)` — the dither folds into `xm`, and the row loop does not
change. The two phases `xm & 0xAA` and `xm & 0x55` **partition** `xm`, so one
`xor dl, [font_rn_dt]` a row swaps them; `[font_rn_dt]` is zero for every run
that is not disabled text on a 1bpp adapter, so an ordinary run pays one memory
operand a row and no branch.

#### Three things that had to be got right, and one that was got wrong first

- **The background is never the disabled pen.** `font_ink` answers with
  `[gfx_disink]` whenever `[gfx_dis]` is set and the prologue calls it twice, so
  the flag is banked and cleared across both.
- **The vertical phase is GLYPH-relative, not screen-relative.** This is the one
  that was wrong first: seeding the mask off the run's y parity looked obviously
  right and put seven rows of the greyed item out of phase. `font_char` seeds
  from `[wm_clip_r0] & 1`, which is **0 for an unclipped cell whatever y it is
  on** — so the seed is `0xAA`, unconditionally. A pixel diff caught it; an eye
  would not have.
- **The horizontal phase IS screen-relative.** `font_char` masks the *shifted*
  bytes and §6.1.11's row walk masks the cell before shifting it, so an odd skew
  takes the other seed.
- **A clipped cell starts `r0` rows down**, so `font_run_cell` takes the other
  phase when `r0` is odd — else a clipped greyed run comes out striped.

#### What is verified, and what is not

Verified pixel-exact: every menu drop on both adapters, **byte-identical to the
pre-sweep kernel**, greyed items included; `tests/fdlggrey` still passes; and the
unaligned row walk that now shares `FONT_RN_ROWEND` is byte-identical to the pair
it replaces (`make NOUNAL=1` against the plain build, on a File Manager context
menu right-clicked at `x & 7 == 2`).

**Not verified: an unaligned or clipped GREYED run, because the tree contains
none.** Every menu-bar cell's item pen is 8-aligned by construction — measured,
not assumed: `menu_bar[]`'s `MB_XL` for all six cells with a Disk window focused
is 0/112/160/208/248/32, and the File Manager's context menus, which *are*
dropped at an arbitrary x, carry no `MENU_DIS` item at all. The skew and `r0`
adjustments are therefore reasoned rather than measured. The first caller to
grey a label at an unaligned x — §31's Control Panel is the likely one — should
diff it against `make NOUNAL=1`, which is exactly the A/B used above.

### Set 82 — the Control Panel's twenty-six labels, and where the greyed unaligned run finally exists (SPEC.md §31.11)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla`, panel opened at x = 159 (`x & 7 == 7`) |
| harness | every page walked and dumped; `font_run_x` breakpointed to read each run's pen |
| date | 2026-08-23 |

#### What changed

Twenty-six `cw_font_str` call sites — every heading, row label, caption, driver
name and status line on every page — became `cp_run`, a five-instruction near
proc that takes the ink from `[gfx_color]`, the paper from the pane, and calls
`font_run`. The page list's rows carry their own pair, because a selected row is
white on a black bar.

**`.text` +1 byte for the whole conversion.** `cp_run` is a near call inside
`ctrl.inc`'s own segment where `cw_font_str` was a far call to the shim, so
twenty-six sites gave back two bytes each and paid for the helper, the page
list's explicit pair and the one byte of initialised data it needs.

#### Verification

Every page dumped whole and diffed against the pre-conversion build:
**identical**, except six rows of the Date/Time page at columns 304–309, which
is the seconds digit ticking between two runs (`7` → `8`).

#### The greyed unaligned run — verified, at even skews

Set 81 could not verify a greyed run at an unaligned pen because the tree
contained none. It does now, and it is here: the panel's pane left is the
window's, and the Sound page greys the rows for hardware the machine has not
got. Breakpointing `font_run_x` through one Sound-page paint:

```
   run  6: x= 278 (x&7=6) y= 176  gfx_dis=0
   run  7: x= 278 (x&7=6) y= 196  gfx_dis=1      <- greyed, unaligned
   run  8: x= 278 (x&7=6) y= 216  gfx_dis=1
```

Those rows are **byte-identical to `make NOUNAL=1`**, which sends every
unaligned run back to `gfx_fill` + `font_str` — `font_char`'s own checkerboard,
drawn the old way. So §6.1.12's fold is right through §6.1.11's row walk.

**The ODD skew is still unexercised, and it is not an oversight — nothing in the
tree can produce one.** Every pen this page draws is even (166, 258, 278, 512,
432), because every `CP_*` offset is even and **a window's x snaps to 8 when it
is dragged** — the panel moved 159 → 175 for a 21-pixel drag, so `x & 7` is a
property of where a window opens and cannot be nudged. The seed flip for an odd
`k7` is therefore reasoned, not measured, and the caller that will first reach it
is a *centred* pen — `wm_draw_title`'s, which lands on the exact pixel
(docs/plans/completed/TEXT-PLAN.md §6.1) — if it ever greys.

### Set 83 — a Control Panel press edge, and what one control glyph costs (SPEC.md §31.1.3)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla` |
| harness | a breakpoint pair on `os88ui_glyph_f`, entry to its far return, through one press |
| subject | the Sound page's PC Speaker radio, pressed |
| date | 2026-08-23 |

#### What a glyph costs, and how many a press drew

| | cycles | at 4.77 MHz |
|---|---:|---:|
| glyph 1 | 160,438 | 33.6 ms |
| glyph 2 | 119,856 | 25.1 ms |
| glyph 3 | 114,836 | 24.1 ms |
| **the press edge, before** | **395,130** | **82.8 ms** |
| **the press edge, after** | **160,501** | **33.6 ms** |

**−59.4% on the press edge, and the release edge is the same shape** — one
click on one radio drew **six** glyphs and now draws two. Idle, held and
released states all byte-identical to the build before, on the Scheduler and
Sound pages; the Date/Time page differs only in the seconds digit ticking
between two runs. `tests/drvscroll` still passes every check, including the two
that assert the Drivers page redraws only the row that moved.

**+2 bytes of `.text`**.

#### The number under it: 24–34 ms for ONE 12x12 control

`os88ui_glyph` fills its 12×12 box and then plots the picture **one drawing call
per set bit** — 44 for an empty ring, 64 for a crossed box — and at
PERFORMANCE.md Part 2's ~756 µs of fixed cost per call that is the whole of the
24–34 ms. The box fill is 1 call of the 45–65; the plotting is the rest.

**That is the biggest single unclaimed number in this sweep, and it is a
primitive rather than a call site** — the same shape as SPEC.md §6.6.2's case 6.
A glyph is a 12×12 **1bpp bitmap already**, which is exactly `gfx_blit1`'s
argument, and one blit would replace 45–65 calls with one: a ~25× cut, and the
box-then-picture pair inside every control gone with it.

What stops it today is that `gfx_blit1_x` refuses an x or a width off the byte
grid (§5.4.2), so a 12-px glyph at an arbitrary x needs a byte-aligned band of
16 or 24 px — and the margin columns of that band would be painted by the blit,
where the current code paints exactly 12. Inside the Control Panel the ground
either side is the pane's white and the margins could simply carry it; but
`os88ui_glyph` is a SHARED library routine that packages call, and a caller
drawing a control on a coloured ground would see the difference. Either the
caller declares the surrounding ground, or the primitive grows a masked
variant. Not attempted here, and named so that it is picked up deliberately.

### Set 84 — one control glyph, 45–65 drawing calls down to ONE (SPEC.md §25.6)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla` |
| harness | a breakpoint pair on `os88ui_glyph_f`, entry to its far return |
| subject | the Sound page's PC Speaker radio, one 12×12 control |
| date | 2026-08-23 |

#### The number

| one 12×12 control glyph | cycles | at 4.77 MHz |
|---|---:|---:|
| a `gfx_fill` box and one drawing call per set bit | 160,501 | 33.6 ms |
| one `icon_draw` | **31,992** | **6.7 ms** |

**−80.1%, 5.0×.** And against where this window started, before the previous
commit stopped a press edge redrawing the page's whole control set: the Sound
page's press edge was **395,130 cycles, 82.8 ms**, and is **31,992, 6.7 ms** —
**−91.9%, 12.3×**.

Every Control Panel page byte-identical to the build before, on Hercules, with
the live, the **pressed** and the **disabled** states all exercised; FTPD's
checkbox — the package path, through the API — byte-identical too.

#### What it cost

`.text` +236, `.bss` +67, `.cold` +94. `kern_big` absorbed it in existing rung
slack; **`kern_small` took one 512-byte step, its twenty-third**, and by its own
rule: a redraw optimisation is worth most on the slowest machine.

#### The answer was already in the tree

`ico_core` — icons.inc's masked 1bpp pass, a mask-row underlay and a data-row
overlay, at any x, on either adapter, clipped, leaving everything outside the
mask alone — **is a sprite engine that had two colours hardcoded into it.** A
control glyph is a 12×12 shape with a mask; the mask rows are its box and the
data rows are the bitmap `os88ui_glyph` already held. What was missing was two
bytes: `icon_pen`.

The alternative considered first was a masked `gfx_blit1`, and it was the wrong
instinct. §5.4.2 refuses an x or a width off the byte grid *on purpose* — the
whole routine is `rep movsw` a row — so a 12-px shape at an arbitrary x needs
either an edge-masked emit (new code in the hottest primitive, four loop
variants once the complemented and mono paths are counted) or a caller that
declares what surrounds it (which writes up to eleven columns the caller does
not own, and breaks the first time two controls sit within 12 px of each other,
silently and only at some x). **The measurement that mattered was of the tree,
not of the machine: one grep for "who already draws a masked 1bpp shape".**

#### Two things that had to be got right

- **A 1bpp op has nowhere to put a grey.** §47's disabled stipple arrived one
  `gfx_fill` at a time and is `gfx_ink`'s 50% dither, screen-absolute in
  `(x + y)` parity. The mask pass can only OR or AND-NOT, so the *caller*
  composes the stipple into its data rows — one `and` and one `xor` a row, the
  same shape as `font_run`'s `[font_rn_dt]` (§6.1.12).
- **The API stages the record, and the staging spent CX.** `ico_pass` reads its
  rows *and* every `ico_*` variable through DS, so DS cannot be moved to the
  caller's segment the way `gfx_blit1_x` moves it to the caller's band — the
  record is copied into `[ico_stage]` first. The copy's byte count went into CX,
  which is **x**: the record staged perfectly and drew at a byte count. It cost
  a package's checkbox, which simply was not there — visible only because the
  package path was diffed against the build before it rather than reasoned about.

### Set 85 — Word's chrome, and what a menu open costs a typing application (SPEC.md §68.14)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla`, Word on `WELCOME.DOC`, window 712×303 |
| harness | breakpoints on `font_run_x` AND `font_str_x`, entry to return, summed across one menu open |
| date | 2026-08-23 |

#### The numbers

Every text call a dropped menu makes, end to end:

| one menu open | calls | cycles | at 4.77 MHz |
|---|---:|---:|---:|
| `OSAPI_FONT_STR_XPARENT` | 17 | 672,382 | 140.9 ms |
| `OSAPI_FONT_RUN` | 17 | **386,329** | **80.9 ms** |

**−42.5%**, the same seventeen calls. Two different menus diffed whole against
the build before — the idle chrome (ribbon, ruler, both combos) and the dropped
panel — **byte-identical**, including a menu whose greyed items and greyed
accelerator captions come out stippled.

#### Measuring a PACKAGE's text

A package's own painters are not in the kernel's map, so there is nothing to
breakpoint at the menu painter's entry. What *is* in the map is the other end:
every string a package draws arrives at `font_run_x` or `font_str_x`. Arming
both, timing each entry-to-return, and summing across the gesture measures the
text and nothing else — no disk, no layout, no mouse, and the two builds are
comparable call for call. It is worth reaching for whenever the subject is a
package's drawing rather than the kernel's.

#### The thing a package cannot do

`OSAPI_GFX_PEN` takes CF and sets the colour *and* `[gfx_dis]` together; there
is no `OSAPI_GET_COLOR`. So a package converting a site that inherits its pen
cannot read that pen back — it has to decide the run's ink at the same branch
that decides the CF, and keep it. Word's menu keeps it in one byte, `[wd_mink]`,
which took the place of a padding byte. The *flag* stays the pen's, so §6.1.12
folds §47's checkerboard into the run's own mask and a greyed item costs nothing
extra — which the stippled captions in the diff are the proof of.

### Set 86 — the Task Manager's captions, and a package that cannot be put in front of a breakpoint (SPEC.md §28.5.2, §40.2.2)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla` for the timings, `os8088_xt_vga` for the pixel diffs |
| harness | breakpoints on `font_run_x` AND `font_str_x`, entry to return, summed across one view-switch paint (Set 85's method) |
| date | 2026-08-23 |

#### The numbers

One click on the Task Manager's content cycles the page and repaints the whole
of it (`tm_click`). Every text call that paint makes, old build against new:

| memory page, one paint | calls | cycles | at 4.77 MHz |
|---|---:|---:|---:|
| `RAM …  HEAP …` caption, 27 cells, `font_str` at `+6` | 1 | 118,711 | 24.9 ms |
| …as `font_run` at `TM_PEN` | 1 | **40,056** | **8.4 ms** |
| `tm_s_mhdr` heading, 25 cells, `font_str` | 1 | 100,607 | 21.1 ms |
| …as `font_run`, same pen | 1 | **31,069** | **6.5 ms** |
| the 19 rows' chunks — **unchanged**, opaque runs in both | 96 | 969,955 / 966,897 | 203.2 / 202.6 ms |
| **whole page** | 98 | **1,189,273 → 1,038,037** | **249.2 → 217.5 ms** |

**−66.3% and −69.1% on the two converted lines, −12.7% on the page.** The 96
unchanged calls landing within **0.3%** of each other across two boots is what
says the two figures above are the change and not the weather.

**Read the two differently.** The heading's pen is 8-aligned in both builds, so
**−69.1% is what opacity alone is worth** on a long constant caption. The RAM
line moved from `+6` to `TM_PEN` in the same commit, so its −66.3% is opacity
*and* alignment together — `+6` is 6 mod 8 and every cell of it straddled two
bytes (§11.94.3). Its `gfx_fill` is gone on top, a flat 756 µs.

#### A per-cell number confirmed from outside

100,607 cycles for 25 transparent cells is **4,024 cycles — 0.84 ms — a cell**,
against the **~900 µs** Part 2 has costed a glyph cell at since the first field
set. The opaque run is **1,243 cycles a cell**, call overhead included. Two
independent routes to the same figure, five years of this file apart.

#### The harness finding: a package that letters CONTINUOUSLY cannot be driven

`apps/fractal`'s strip was to have been measured the same way and could not be,
and the reason generalises. `os88mouse` works by **polling the guest's own
published cursor** — that is the whole reason it is preferred over dead
reckoning — and a guest stopped at a breakpoint never moves its cursor. That is
fine for a subject that letters only when something happens: park the pointer
first with the breakpoints disarmed, then arm them and put ONE raw packet in,
which is what Set 85 and the table above both do.

Fractal letters **on every progress tick**, for minutes. So:

- the breakpoints fire continuously, the guest is stopped most of the time, and
  no `mo.to` / `mo.drag` can complete;
- raw packets injected between measurements are the only way to gesture, and
  three of them (press, move, release) need pacing the loop has to supply;
- a window-level bracket is swamped anyway — 83 `fr_status_pct` calls landed
  inside one attempt, at a steady **10,628–10,666 cycles** each for the padded
  4-cell percentage field.

A drag *was* eventually delivered this way — `fr_ox` moved and the ticks came
back at the new x, which is the proof — and **`fr_status` still did not draw**:
its opening `OSAPI_WM_CLIP_TEST` covers the whole strip and refuses the lot when
an edge cuts it (§40.2), which a window being moved is. The measurable trigger
left is the package's own menu, which is a press, a move and a release again.

**So the strip is verified by PIXELS and priced from §28.5.2**, and this
paragraph is here so the next person spends the four emulator runs on something
else. *Before arming a breakpoint pair on a package, ask whether that package
ever stops drawing.*

#### What the pixels say

Old build against new, VGA, cropped to each window and compared byte for byte:

| | |
|---|---|
| Fractal's status strip | **byte-identical**, three captures a full render apart |
| Task Manager, process page | identical but for the RAM line, moved **+2 px** to `TM_PEN` — the same glyphs, shifted |
| Task Manager, memory page | identical but for that line's band: text +2 px, claim swatch +3 px (`TMM_HSQ_X` 105 → 108, centring it in the gap exactly, measured 109–116 in the crop against 106–113) |
| Task Manager, heap page | **byte-identical** — the one differing region resolved to the mouse pointer sitting somewhere else |

`taskmgr.o88` **6,974 → 6,915 bytes** (`tm_lfill` deleted with its last caller);
`fractal.o88` **3,245 → 3,260**. Net **−44 bytes** across the two.

### Set 87 — the tail: forty-odd sites, and what a conversion has to prove when there is no number to take (SPEC.md §6.6.5)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_xt_vga`, old build against new, each window cropped and compared byte for byte |
| date | 2026-08-23 |

#### There is no headline number here, and that is the honest report

This batch converted the **tail** of docs/plans/completed/TEXT-PLAN.md's Stage 4 — forty-odd
sites one and two at a time across twenty-five files. Not one of them is on a
path anybody would put a stopwatch to: an About box is drawn once when it
opens, a driver's Control Panel page when you click its row, a Find panel when
you press Ctrl-F. **Set 86's figures are the price of the change** and they do
not need retaking: a transparent cell is **4,024 cycles** and an opaque one
**1,243**, so every site here is between −66% and −69% of what it was, on a
surface a user sees once.

What this batch owed instead was **proof it changed nothing**, because forty
conversions across twenty-five files is forty chances to get a ground wrong.

#### The four windows that were checked, and why those four

| window | what it covers | result |
|---|---|---|
| the kernel's **About** | `app_about_center`, four centred lines | **byte-identical** |
| **Paint**, whole window | all eight `pt_ctext` sites: the dimensions line, the size strip's labels and its two framed value boxes, the scale digit in its well | **byte-identical** |
| **Word**, whole window | `wd_btn12`'s six ribbon letters, the ruler, both strips | **byte-identical** |
| **Word**, Ctrl-F Search dialog | `wd_dgpaint`'s title, `wd_dgctl`'s labels, check boxes, radios, group box and edit box — nine of the ten dialog sites | **byte-identical** |
| **Tamegram**, the HUD band | eight `tg_run` fields on a `[tg_hudbg]` band, plus `tg_num`'s two values | identical rendering; see below |

Those five were chosen because they are where the **grounds were inferred
rather than read off the line above**. Paint's eight sites all letter onto a
`[pt_pen] = CWHITE` fill made somewhere else in the routine; Word's dialog
controls inherit a pen that a package cannot read back, so the ink had to be
re-derived at the branch that sets §47's flag. If either reasoning were wrong,
these are the two windows that would show it.

**Tamegram's HUD is the one that is not a hash match, and reading it is the
point.** Two boots of a live game are not the same game: the crop differs in
exactly one place, rows 20–26 at columns 64–86, which is `TG_HC_LV` on the
VECTOR row. Decoded, one build reads **NORTH** and the other **SOUTH** — the
gravity vector the game happened to be showing. Everything else about the band
matches to the pixel, colours included: white ink (255,255,255) on `CDGRAY`
(85,85,85), which is what says the eight fields still name both halves of
their pair. A hash is not always the answer; sometimes the answer is to
decode the glyphs.

#### What is NOT covered, said plainly

- **`wd_dpen`'s disabled arm.** The Search dialog's controls are all live, so
  the capture exercised `CBLACK` and not `CDGRAY`. The flag logic is the
  original's (`add al, 0xFF` sets CF for a non-zero mask, and `or al, al` /
  `stc` does the same), and the ink matches `[wd_mink]`'s established value —
  but it is reasoned, not seen. The same gap SPEC.md §46.10.1 records for
  ArtfulType, for the same reason: nothing this session could drive puts a
  greyed control on that dialog.
- **The seven driver Control Panel pages**, `rp_pen` among them. Each needs its
  driver installed and its page selected; `tests/hddcp.py` is the pattern and
  there is no equivalent for RAM disk, Ethernet, Net, Saver or Debug.
- **The thirteen unshipped harnesses.** Thirty-eight sites, converted
  mechanically and built by `make bench`. Nobody ships them and nobody sees
  them flash, which is why they were the last thing in the registry and why
  assembling is the whole of the bar.
- **The other twelve shipped surfaces** — the About boxes in Browser,
  Calculator, Telnet and Missile Command, Hello, Frotz's splash, Notepad's
  Find panel, Recorder's status lines, ModPlug's VU numbers and About card,
  the Tracker's channel numbers, and cword's dropped menu. Each is one of the
  four shapes above with a ground read off a fill a few instructions earlier,
  and each was checked the other way instead: **every converted site in the
  tree was re-read for whether AX is live across the call, and for whether
  anything below a removed pen store still reads the pen.** That audit is what
  found the two bugs below; it is not a substitute for pixels and it is what
  there was room for.

#### Two bugs the sweep made and caught before it built

Both are worth the paragraph because neither would have failed to assemble.

**A pen store is not dead just because the text stopped reading it.** Notepad's
Find panel sets `CBLACK` and then draws a label *and* the box frame under it.
Removing the store — the mechanical thing to do once the label carries its own
pair — would have drawn every field's frame in whatever colour was left over.
The store stays wherever anything below it is a `GFX_FRAME`, a `GFX_HLINE` or a
fill, which is four of the eleven helpers this batch touched.

**AL is not inherited across a `mov ax, [something]`.** Tamegram's HUD letters
eight fields and loads `[tg_score]` and `[tg_purges]` into AX between them. A
run that took its ink from "the pen the caller just set" would have lettered
three of the eight in the low byte of the score — a colour index, so on VGA
three HUD labels in an arbitrary colour and on mono three that are simply
wrong. Every field names both halves of its pair outright.

*The general form: a conversion that takes an argument where there used to be
global state inherits every liveness question that state used to hide.*

### Set 88 — what a title bar costs, and a composer that is not yet worth it (SPEC.md §5.9, §11.101)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla` and `os8088_xt_vga`, two Disk windows, the back one raised by a press on its title |
| harness | a breakpoint pair on `wm_draw_title`, entry to return, both bars of one raise |
| date | 2026-08-23 |

#### The baseline, which nobody had ever taken

| one window raise | deactivating bar | activating bar | total |
|---|---:|---:|---:|
| **Hercules** | 12.10 ms | **29.78 ms** | **41.9 ms** |
| VGA | 9.76 ms | 19.50 ms | 29.3 ms |

**Hercules is the worse case here, which is the opposite of §6.1.10's text-only
finding** — a title bar is mostly *fills*, and VGA fills faster than it letters.
Worth knowing before optimising the wrong adapter.

#### The composer, four measurements deep

| build | Hercules, one raise | against baseline |
|---|---:|---:|
| baseline, 15 primitive calls | 41.9 ms | — |
| composed, first working version | 167.1 ms | **+299%** |
| …`bnd_span`'s middle as a store, not a `call` a byte | 105.4 ms | +152% |
| …ground fill dropped, gap fill made active-only, one `mul` a cell | 73.3 ms | +75% |
| …`bnd_put` inlined | **71.1 ms** | **+70%** |

Each step is a real saving and the last one is nearly nothing, which is where
guessing stopped and the profile started.

#### The profile, and the answer it gave

Entry-to-return per band op, one raise, six chunks:

| op | calls | cycles | ms | per call |
|---|---:|---:|---:|---:|
| `band_fill_x` | 54 | 130,578 | **27.36** | 2,418 |
| `band_run_x` | 6 | 82,018 | 17.18 | 13,669 |
| `band_emit_x` | 6 | 68,244 | 14.30 | 11,374 |
| `band_open_x` | 6 | 16,772 | 3.51 | 2,795 |

**The cost is PER CHUNK, not per pixel.** Six chunks for two bars means the
open, the six pinstripes and the whole caption walk are paid **three times per
bar**. The blits alone are 14.3 ms, so a composer with free composition would
be **18 ms against 41.9** — a 2.3× win. The composition is what costs 48 ms,
and most of it is paid over and over.

`BAND_MAXW` = 128 was chosen before any of this was measured, on the reasoning
that 256 bytes was a cheap ask. **It was the wrong constant and it is the only
one that matters.** At 256 px a 320-pixel bar is two chunks; at 320 px it is
one. Both need one more 512-byte rung of `KERN_BUDGET` than has been granted —
so the knob stands and the number is somebody's decision, not a build fix.

#### What this cost, and what it is worth anyway

Four emulator rounds to go from "obviously right" to "measurably worse", and
the lesson is the one PERFORMANCE.md keeps relearning: **a design that removes
calls can still lose, because the work it replaces them with is not free.**
Fifteen `gfx_*` calls at 756 µs is 11.3 ms of floor — real, and the composer
does beat it — but composing 16 rows of a band through a general clipped-rect
API costs more than the floor it saves.

Two things came out of it that are worth having regardless:

- **§5.4.2.3**, a real `gfx_blit1` bug: the complemented emit sheared any band
  an odd number of bytes wide. Latent since the pen landed; the first caller to
  chunk found it in one run. That fix ships.
- **The baseline above.** A title bar costs 41.9 ms on Hercules and nobody knew.
  §11.92's title strip and every future change to that routine now has a number
  to beat.

### Set 89 — the composer with a whole screen row to work in, and what one operation really costs (SPEC.md §5.9.1, §5.9.2, §5.9.3, §11.101.1)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla` and `os8088_xt_vga`, two Disk windows, the back one raised by a press on its title |
| harness | Set 88's exactly — a breakpoint pair on `wm_draw_title`, entry to return, both bars of one raise |
| date | 2026-08-24 |

Set 88 ended with "a wider band is the fix and it costs 512 bytes of
`KERN_BUDGET` nobody has granted". The band moved to a **2 KB heap claim**
instead (§5.9.2), which costs the kernel nothing and lifts `BAND_MAXW` to
**640 — a whole screen row**, so a title bar is one chunk on every adapter.

#### What the width bought, and what correctness cost

| build | Hercules | VGA |
|---|---:|---:|
| baseline — the fifteen primitive calls | **40.8 ms** | **29.3 ms** |
| composed, `BAND_MAXW` = 128 → 3 chunks a bar (Set 88) | 71.1 ms | — |
| composed, `BAND_MAXW` = 640 → **1** chunk a bar | 56.0 ms | — |
| …and the ragged ends drawn correctly (§11.101.1) | **61.2 ms** | **60.5 ms** |

Set 88's 41.9 ms baseline re-measures at 40.8 on the same gesture; VGA's 29.3
reproduces to the cycle.

#### The per-op profile, one chunk a bar

| op | calls | cycles | ms | per call |
|---|---:|---:|---:|---:|
| `band_fill_x` | 18 | 96,453 | **20.21** | 5,358 |
| `band_run_x` | 2 | 84,082 | 17.62 | 42,041 |
| `band_emit_x` | 2 | 37,513 | 7.86 | 18,756 |
| `band_open_x` | 2 | 14,313 | 3.00 | 7,156 |

Against Set 88's six-chunk profile: the emit **halved** (14.30 → 7.86 — six
128-pixel blits a bar became one of 312), the open dropped, the fills dropped
by a quarter, and **`band_run_x` did not move at all** (17.18 → 17.62). The
caption walk is per CELL, not per chunk; Set 88's "the cost is per chunk" was
right about the shape and wrong about the caption.

#### Per operation, both paths — and composing a LINE already wins

The totals above compare two different products, so the next pass measured one
operation at a time, entry to return, on the same gesture:

| one title bar | primitive | composed |
|---|---:|---:|
| a 6-px collapse mark | `gfx_hline` 3,235 cyc | `band_hline_x` **1,922** |
| a 312-px pinstripe | `gfx_hline` 4,112 cyc | `band_hline_x` **2,286** |
| an 11×11 box frame | `gfx_frame` 16,402 cyc | `band_frame_x` 20,238 |
| the 4-cell caption | `font_str_x` 18,140 cyc | `band_run_x` **42,041** |
| clearing the band | — | `band_open_x` 7,156 |
| the blit | — | `band_emit_x` 18,756 |

**Composing a line beats drawing one, at both ends of the size range** — 0.56×
on the stripe. That is the opposite of the conclusion this set was first
written with, and it was reached by dividing a mixed mean instead of measuring
the operation.

The whole loss is in `bnd_cell`. `band_run_x` spends **~10,500 cycles a cell**
against `font_run`'s measured **1,243** for the same opaque 8×8 decision —
eight times — because it makes two `bnd_cbyte` near calls per glyph row, each
re-checking the band's bounds: **sixteen calls to place one character**, where
`font_run` makes none. Halving that twice takes ~31,000 cycles (6.5 ms) off
every bar. The band clear and the blit are 25,900 more, both per-bar fixed and
both untouched.

**The gap is one routine and two fixed costs, not a property of composing.**

#### And what the primitive column says about the primitives

`gfx_hline` costs **3,235 cycles to draw 6 pixels and 4,112 to draw 312.** 877
cycles for 306 more pixels on a base of 3,235 — **the width barely matters.**
Over the whole raise, `gfx_fill` ranged 3,106 → 41,323 cycles and `gfx_hline`
3,235 → 4,112.

Two consequences:

- **Part 1's "756 µs fixed" is an average of the family, not a floor**, and it
  should not be quoted as the thing a design has to beat. Measure the call you
  mean. `band_hline_x` at 2,286 cycles is *under* what `gfx_hline` spends
  before it draws anything, which is the whole argument for
  docs/plans/completed/GFX-REWORK-PLAN.md in one comparison.
- **Speed is not the axis this work is on.** docs/plans/completed/TEXT-PLAN.md §1.1 is the
  ordering: flicker first. The composed bar writes every pixel once; the
  fifteen-call bar writes the caption's rows four times, and the gap between
  the third and the fourth is visible on the target machine. A 61 ms bar that
  does not flash is a trade this project takes against a 41 ms bar that does.

#### Two bugs, which is what the exercise was actually worth

Both were found by comparing the composed bar to the primitive one pixel by
pixel, on all three adapters, which nobody had ever done to a title bar:

- **§5.9.3 — the composed bar was INVERTED on Hercules and CGA.** `gfx_blit1`
  ignores the pen on 1bpp: a set band bit is a lit pixel, full stop. A band
  composed ink-as-set-bits is therefore upside down whenever the ink is dark,
  which on Bright is every title bar there is. It had been that way since the
  composer existed, and Set 88 measured it without seeing it — **the first
  check was taken on VGA, where the bug cannot appear.** The fix is a storage
  polarity folded into the ops' constants and costs nothing per pixel.
- **§11.101.1 — a ragged end is not just ground.** The pinstripes reach into
  the up-to-7 pixels the band cannot cover, so filling the ends flat lost three
  or four pixels off every stripe. The fix costs six more primitive calls at
  each end that holds one — 5.2 ms of the 61.2 above — and it is the clearest
  price tag in the file for *what a composer costs at a boundary it cannot
  cross*.

#### One more trap, which cost a whole verification round

Once the composed bar was pixel-identical to the primitive one, **the pixel
check could no longer tell whether the composer had run at all.** It hadn't:
`%define BANDCOMP` had been written beside `%include "band.inc"`, 500 lines
*after* `kmain`'s `call band_init`, and nasm's preprocessor is one pass — so
the claim was never taken, `band_open_x` refused every band and the fifteen-call
fallback drew a perfect title bar. The kernel came out **three bytes smaller**
and every screen was right. The timing is what caught it: 41.0 ms, which is
the baseline to the cycle.

**A correctness check on a path that has a correct fallback proves nothing on
its own.** Pair it with a number, or with a counter on the path itself.

Repeat runs of the timing above land within about 1 ms of each other (60.1 /
61.5 on a second pass), which is well inside every gap being argued from here.

The main lesson is Set 88's, sharpened: a design that removes calls has to beat
the calls it removes **at the work it replaces them with**, and the way to find
out is to price ONE replacement operation against ONE primitive. That
comparison was available before any of this was built — and when it was finally
taken it reversed the conclusion. **A ratio of totals is not a measurement of a
design.** Two aggregates differing by 50% told us nothing about which of six
operations was responsible; six pairs of numbers told us in one run, and five
of the six were fine.

### Set 90 — what a `cw_` shim actually costs, and the 340 bytes it was hiding (SPEC.md §2.6.1)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla`, one window raise with two Disk windows up |
| harness | a breakpoint pair on a `cw_` shim and on the body it wraps, entry to return, and the difference between them |
| date | 2026-08-24 |

docs/plans/completed/GFX-REWORK-PLAN.md's Phase 2 said a cross-segment call "pays a far call
plus a near call plus two returns" and that a direct far entry "roughly halves
it, globally". Half of that was right and the important half was not.

| | cycles |
|---|---:|
| `cw_gfx_rowbase`, entry to far return | **386** |
| `gfx_rowbase`'s body alone | **319** |
| **the shim** — a near call, a near ret and the `retf` | **67** |
| `cw_cur_unlazy` / `cur_unlazy` — the same subtraction | 134 / ~67 |

Deleting the shim leaves the `retf` the caller still owes, so the saving is
**33 cycles a crossing** — and the **far call itself is untouched**, which is
the majority of what a crossing costs and only a segment change can remove.
"Roughly halves it" is true of the shim's own 67 cycles and true of nothing a
user can feel: `gfx_blit1_x` makes five crossings a blit, so a composed title
bar gets 165 cycles back out of 18,756.

The title-bar gesture confirms it end to end: **40.8 ms before the sweep and
40.8 ms after**, to the cycle. Nothing on that path crosses a segment often
enough for 33 cycles to show, which is the point.

**So it is a SIZE change, and as one it is worth doing**: 84 thunks at four
bytes is **340 bytes off the resident kernel** — `.text`'s rung slack went
88 → 162 and `.cold`'s 173 → 419, which are the two tightest rungs in the
build. SPEC.md §2.6.1 is the account, including the 28 candidates that were
refused and why.

Two things came out of it worth more than the bytes:

- **A gate.** `ret` pops two bytes and `retf` pops four, and getting it the
  wrong way round does not fault — the machine resumes at whatever the next
  word on the stack names. `tools/os88ovlchk.py` now classifies every proc by
  the returns in its extent and refuses a far call into a near-returning one
  or a near call into a far-returning one. It was verified by breaking it in
  both directions before it was trusted.
- **Two dead thunks.** `drv_status_x` and `drv_cp_count_x` each had a *second*
  far entry that nothing had called since the file modules moved cold. The
  gate found them on its first run.

**The lesson is the estimate.** "A far call plus a near call plus two returns"
is an accurate description of the instruction sequence and it was written into
a plan as though it were a cost. It is 67 cycles. One breakpoint pair and a
subtraction, ten minutes, would have said so before the plan promised a speed
win — and the plan is what the next reader would have built from.

### Set 91 — `bnd_cell`, and what sixteen calls to place a character were worth (SPEC.md §5.9.4)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla`, one window raise, two Disk windows |
| harness | Set 89's exactly — a breakpoint pair per symbol, entry to return |
| date | 2026-08-24 |

Set 89 located the composer's whole loss in one routine. This is that routine
rewritten so every decision that cannot change inside a cell is made before its
row loop starts — the vertical clip, the one multiply, both masks and their
complements, §5.9.3's polarity as an XOR, and the horizontal case as *which of
four loops runs*. No loop contains a bounds test.

| | before | after |
|---|---:|---:|
| `band_run_x`, a 4-cell caption | 42,041 cyc | **12,498** |
| …per cell | ~10,510 | **~3,125** |
| one composed title bar, whole gesture | 61.2 ms | **47.7 ms** |

**3.4× on the routine and 13.5 ms on the gesture**, for no memory the knob
build did not already have and no pixel changed — verified byte-identical to
the primitive path on Hercules, CGA and VGA before the timing was taken.

Against the primitive path the caption is now **12,498 against `font_str_x`'s
18,140**, and that comparison flatters `font_str_x`: it is *transparent*, so
the bar has to fill its ground first, and the composed cell does not.

#### What was actually slow, in order

| hoisted out of the row loop | it had been |
|---|---|
| the vertical clip | all eight rows run, each tested against both band edges |
| the one multiply | the same, via a flag byte in `.bss` and a call |
| both masks and their complements | four `.bss` bytes re-read per byte written |
| the polarity | a compare, a `not` and two `and`s per byte |
| the horizontal case | a signed bounds test per byte per row |
| — | and `bnd_cput`/`bnd_cbyte`: **sixteen near calls a character** |

The identity that makes the polarity free is worth keeping: a glyph's bits lie
entirely inside its own mask, so `~g & m` is exactly `g ^ m`, and `m` is
constant for the cell.

#### The number that is left, and it is the same shape

`band_fill_x` is **5,368 cycles a call** — 20.25 ms of the bar's 47.7 across 18
calls — because `bnd_span` recomputes the left mask, the right mask, both byte
indices and the middle run's length **once per row**, and a fill's columns do
not change down its rows. That is §5.9.4's transformation one level up, and it
is worth about 8 ms if it goes the same way. The band clear (7,157) and the
blit (18,776) are the two fixed costs after that.

**Twice now the composer's "cost" has been one routine doing per-row what it
could do per-shape.** Neither had been measured before it was described as a
property of composing.

### Set 92 — `bnd_span`, and the composer crossing the baseline (SPEC.md §5.9.1, §5.9.5)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | all three of SPEC.md §39's, one window raise with two Disk windows |
| harness | Set 89's, with the pointer parked at `W_X+3` on every adapter — left of the close box and left of the front window's frame, because on a 640-wide desktop the two windows are 16px apart and `W_X+60` lands on the FRONT bar and raises nothing |
| date | 2026-08-24 |

Set 91 left 6.9 ms in `band_fill_x`, which called `bnd_span` **once per row** —
and `bnd_span` recomputed both byte indices, both coverage masks, the ink
direction and the middle run's length every time, for a rect whose columns do
not change down its rows. §5.9.4's defect one level up. Same answer: decide
once, then run one of three loops with nothing in it but the writes.

| | before | after |
|---|---:|---:|
| `band_fill_x`, mean over a title bar | 5,368 cyc | **2,496** |
| `band_frame_x`, an 11×11 box | 20,238 | **8,647** |
| `band_hline_x`, 6 px / 312 px | 1,922 / 2,286 | **1,714 / 2,110** |

#### And that crosses it

| adapter | the fifteen primitive calls | composed |
|---|---:|---:|
| **Hercules** | 40.8 ms | **36.5 ms** |
| **CGA** | 42.0 ms | **37.1 ms** |
| VGA | **30.3 ms** | 38.3 ms |

**On both 1bpp adapters the composed title bar is now faster than the fifteen
primitive calls it replaces, and it has no double-draw in it at all.** Set 88
opened this line of work at 71.1 ms against 41.9 and called it "not yet worth
it"; Set 89 nearly closed it as unfixable. It was four routines.

The split by adapter is structural: a band is 1bpp everywhere, so the
composition costs the same on every card while the primitives it replaces get
VGA's planar hardware. It looks best exactly where the machine is slowest.

#### Every composed operation now beats its primitive

| one title bar | primitive | composed |
|---|---:|---:|
| a 6-px collapse mark | `gfx_hline` 3,235 cyc | `band_hline_x` **1,714** |
| a 312-px pinstripe | `gfx_hline` 4,112 cyc | `band_hline_x` **2,110** |
| an 11×11 box frame | `gfx_frame` 16,402 cyc | `band_frame_x` **8,647** |
| the 4-cell caption | `font_str_x` 18,140 cyc | `band_run_x` **12,501** |
| clearing the band | — | `band_open_x` 7,157 |
| the blit | — | `band_emit_x` 18,776 |

The caption comparison flatters `font_str_x`: it is transparent, so the bar
fills its ground first and the composed cell does not.

What is left is the two rows with no primitive beside them — **25,933 cycles
(5.4 ms) a bar of fixed cost** — and they are what keeps VGA behind.
`band_emit_x` also swings by up to 5,000 cycles run to run: `gfx_blit1` owes
the cursor's deferred hide and whether it is owed depends on where the pointer
is. That is worth knowing before reading an 8% move in a blit as a regression.

#### What a SMALLER buffer would have bought, measured

The 2 KB band is a heap claim, so the question "could the composer fall back to
a 256-byte buffer in `.bss` if the claim is refused?" is worth an answer rather
than an opinion. `BAND_MAXW` back to 128 — which is exactly what 256 bytes
holds at 16 rows — three chunks a bar:

| | 1 chunk a bar | 3 chunks a bar |
|---|---:|---:|
| the gesture, Hercules | **36.5 ms** | **54.2 ms** |
| `band_fill_x` | 18 calls, 44,930 cyc | 54 calls, 75,242 |
| `band_emit_x` | 2 calls, 37,552 | 6 calls, 63,377 |
| `band_run_x` | 2 calls, 25,002 | 6 calls, 31,221 |
| `band_open_x` | 2 calls, 14,314 | 6 calls, 17,274 |

**54.2 ms against a 40.8 ms baseline.** The op list is replayed per chunk and
`gfx_blit1`'s own prologue is paid six times instead of twice — the fills cost
67% more in total and the blits 69%. So a small embedded fallback would be a
fallback **to something worse than the path it replaces**, on exactly the
machine too small to afford the claim. `wm_draw_title`'s fifteen calls are the
better fallback and they cost nothing, because that path ships regardless.

Worth noting for §5.9.2's benefit: the width fix was worth 15 ms when it was
taken and is worth **17.7 ms now**. Hoisting the routines made the chunk count
matter more, not less.

#### The lesson, which is now four for four

**Every time this composer has been "too slow", it has been one routine doing
per-row what it could do per-shape.** Set 88's `bnd_put` call per byte, Set
89's chunk width, Set 91's `bnd_cell`, Set 92's `bnd_span`. Four rounds, no
change to the design, 71.1 ms to 36.5.

And the corollary, which cost two documents' worth of wrong conclusions: a
*ratio of totals* told us the design was wrong. **Six numbers, one per
operation, told us which routine was wrong** — and five of the six were already
fine the first time they were measured.

### Set 93 — the composer as the default, and the A/B that proves the flip (SPEC.md §5.9.6)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| harness | the same gesture as Sets 88–92: one window raise, two title bars, a 320-pixel window |
| date | 2026-08-24 |

> **ADDENDUM, 2026-08-26: the default went back and the knob inverted with
> it.** The composer is `make BAND=1` now and the shipped bar is the fifteen
> primitive calls again — SPEC.md §5.9.6 is the decision and the reason is
> **1,634 bytes**, 1,278 of them `.cold`, on a kernel that has to be efficient
> with size everywhere. **Not one measurement in this set or
> in Sets 88–92, 94 and 104 is withdrawn or re-taken**: the flip is a polarity
> in one `%ifdef`, and a `BAND=1` kernel assembled today is byte-for-byte the
> kernel that was the default when these numbers were taken. So read every
> `NOBAND=1` below as *the build without the composer*, which is now plain
> `make`, and every "default (composed)" as `make BAND=1`. The A/B is the same
> A/B; only which side you have to type has changed.

`KERN_SIZE` rose three 512-byte rungs, **116,736 → 118,272** — the two
figures in this set's own table below — and `KERN_BUDGET` was raised by the
same three steps to cover it (docs/KERNEL-MEMORY.md move 33's +1,536 arm; the
budget has never held either number). `band.inc`'s composer is kern_big's
default on all three adapters. The knob
inverted: `NOBAND=1` is now the thing that compiles it *out*.

| build | `.text` | `.bss` | `.cold` | KERN_SIZE | Hercules |
|---|---:|---:|---:|---:|---:|
| default (composed) | 57,040 | 6,642 | 40,274 | **118,272** | **36.5 ms** |
| `NOBAND=1` | 56,718 | 6,608 | 39,005 | 116,736 | 40.8 ms |
| delta | +322 | +34 | +1,269 | +1,536 | −4.3 ms |

**The A/B reproduces both numbers exactly** and both builds are pixel-identical
on Hercules, CGA and VGA — which is the point of keeping it: the fifteen-call
path is still live at runtime twice over (`kern_small` has no `gfx_blit1`, and a
machine whose heap refuses the 2 KB claim falls back), so a knob that keeps it
assembling is not ceremony.

**VGA ships at a loss and that is the decision, not an oversight.** 38.3 ms
against the primitives' 30.3. A band is 1bpp on every card while the primitives
get VGA's planar hardware, so VGA is where the trade is worst — and
docs/plans/completed/TEXT-PLAN.md §1.1 is the standing ordering: *flicker first, speed second.*
The fifteen-call bar writes the caption's own rows four times and the gap
between the third and the fourth is visible on the target machine. Both halves
of that — VGA, and eventually mono — are re-decidable if
docs/plans/completed/GFX-REWORK-PLAN.md brings the per-call cost down far enough that fifteen
calls stop flashing in practice. `NOBAND=1` is how that gets measured rather
than argued.

**What is left of the composed bar's cost**, and it is now on a shipped path:
`band_open_x` 7,157 cycles clearing the band and `band_emit_x` 18,776 blitting
it — 25,933 a bar, both per-bar fixed, neither touched. The second one *is*
`gfx_blit1_x`, whose 603 bytes spend 78 on blitting; it has a caller that cares
now.

### Set 93.1 — `gfx_rowbase`, and two designs the arithmetic got wrong (SPEC.md §39.3.1)

> **It was written as a second Set 93** — two sessions appending "the next
> number" to this file in the same round, which is the shape docs/UPSTREAM.md
> describes and the one thing a clean textual merge cannot conflict on. It is
> numbered **93.1** rather than renumbered into the tail because Sets 94-107
> are cited from `kernel/kernel.asm`, `kernel/vga12.inc`, `kernel/viddet.inc`,
> SPEC.md, CLAUDE.md and two tests, and a shift would leave every one of those
> pointing at the wrong measurement. `tools/checkdocs.py` fails on a repeated
> Set number now, which is what would have caught it.

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla`, one window raise, two Disk windows |
| harness | a breakpoint pair per symbol, entry to return, on the same gesture |
| date | 2026-08-24 |

Set 92's chain put **1,011 cycles of a 2,650-cycle `gfx_fill` in
`vga_rect_setup` + `gfx_rowbase`**, and `gfx_rowbase` alone at 319 for an
answer whose every input is fixed until `vid_apply` runs. This is that answer
tabulated.

| design | 54 calls | mean | hit | miss |
|---|---:|---:|---:|---:|
| the arithmetic, as it was | 22,305 | 413 | — | 319 |
| **table by `y`, one guard word** | **13,628** | **252** | **132** | 362 |
| table by `y`, two guards | 14,831 | 274 | 154 | 385 |
| table by row-within-bank | 17,903 | 331 | 331 | — |

**−39% on the routine**, and on the calls that contain it: `gfx_fill`'s floor
2,650 → **2,459**, `gfx_hline`'s 2,771 → **2,592**. The fifteen-call title bar
(`NOBAND=1`) goes 40.8 → 40.3 ms; the composed one barely moves, because it
makes few rect calls — which is the point of it. (`NOBAND=1` was the
composer-less build when this was taken and is plain `make` today — the
addendum at Set 93.)

#### The two that lost, and why the arithmetic said they would win

- **Row-within-bank** is the better table on paper and it is not close: a
  Hercules row-within-bank is at most 87 and a CGA's 99, so it hits **100%** of
  the time on both 1bpp adapters, where indexing by `y` hits 128 of 348 rows.
  It measured **31% worse**. The bank base has to be added *after* the lookup,
  and **BX is the only register an 8086 can index memory through** — so it
  costs a `push`/`pop` pair and a `jmp` that the by-`y` table, with the bank
  already baked into every entry, does not pay. A 100% hit at 331 loses to a
  48% hit at 132.
- **A stride-specific shift-add** instead of the `MUL`. `y*80` is six shifts
  and an add — 15 clocks against ~130 — but **18 bytes against 4**, and an 8088
  charges `max(clocks, 4.34 × bytes)`. It prices at ~78, not 15.

#### And the framing that was wrong before either of them

**The `MUL` was never the cost.** It is ~130 of 319; the rest is five
CS-override memory reads and a call frame. That is why deleting the whole body
beats making the multiply cheaper, and why the first instinct — "replace the
expensive instruction" — was aiming at 40% of the problem.

#### What it cost: nothing

256 bytes, and **`.lowbss` rather than `.bss`**. The image rung had 318 bytes
free and 256 of them crosses a 512-byte step, which puts `KERN_SIZE` over
`KERN_BUDGET` — a budget ask, not a build fix. The low rung had 362 free, and
`SS` is `LOW_SEG` for all kernel code, so `[ss:bx + tab]` is the same one
override byte `[cs:…]` would have been. `KERN_SIZE +0`.

### Set 94 — Phase 1 finished, and what "hoist the resolve" was actually worth (SPEC.md §39.3.1, §39.3.2)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla`, one window raise, two Disk windows |
| date | 2026-08-24 |

docs/plans/completed/GFX-REWORK-PLAN.md's Phase 1: *"the layer resolves the clip region, the
display and the pen per call when none of them changes within a `gfx_lock`
hold."* Set 92 priced the chain; this is what was left after acting on it.

| the supposed invariant | cycles | outcome |
|---|---:|---|
| clip + display (`GFXCLIP`/`GFXDISP`) | 199 | already two compares — **nothing to hoist** |
| the pen (`sw_ink`) | 158 | genuinely varies; a value cache measured **worse** |
| the row base (`gfx_rowbase`) | 319 | tabulated, **−39%** (Set 93.1) |
| the deferred hide (`cur_unlazy`) | ~120 | **a call to be told "already spent"** — inlined |

| | before | after |
|---|---:|---:|
| `gfx_fill`, floor | 2,650 | **2,405** |
| `gfx_hline`, floor | 2,771 | **2,534** |
| the fifteen-call title bar (`NOBAND=1`, and the DEFAULT build since §5.9.6) | 40.8 ms | **40.0 ms** |

**About 9%**, for 114 bytes of `.text` and 256 of `.lowbss`, with no budget
raised.

#### Why that is the ceiling, and it is not a tuning failure

Of a 2,405-cycle minimal call, **367 write pixels**. The other 2,038 is
**per-rect work, not re-resolution**: `vga_rect_setup` spends 654 clipping
*this* rect and computing *its* two edge masks, its span and its offset, and
`sw_rect` spends ~216 on eight pushes and eight pops that its callers'
"preserves every register" contract requires. Those are real answers to real
questions, asked once per call because they are asked *about* the call.

**So the lever is fewer calls, not cheaper ones.** Which is what the composer
has been saying from the other side all along: `band_hline_x` composes a
312-pixel stripe in **2,286** cycles and `gfx_hline` still needs **3,203** to
draw one.

#### One thing the fix ran into, worth more than the fix

`CURUNLAZY` is seven bytes and there were nineteen sites. Applied to all of
them it added 140 bytes of `.text` — and **`make DISKCNT=1` stopped
assembling**, on `KERN_CODE_MAX` and not on `KERN_BUDGET`. That ceiling is what
a 16-bit offset reaches and **nobody can raise it**.

So the macro went only where it is paid per *primitive* — `GFXCLIP`'s four
expansions, the glyph walk, the two line walks — and the dozen once-per-gesture
sites kept the plain call. **The floor measured identical afterwards**, which
is the whole argument: a hoist on a path taken once per gesture buys nothing
and costs the same bytes as one on a path taken per pixel run.

`.text + .bss` is now **63,796 of 65,536 — 1,740 left**. The tightest limit in
this kernel is no longer the one that can be negotiated.

### Set 95 — withdrawn

**Removed 2026-08-27 by the owner's decision, and nothing replaces it.** It
counted crossings out of `.cold` over two gestures on an idle desktop and its
conclusion — that segment crossings cost the system essentially nothing — was
written as a general fact and cited as one, by docs/plans/completed/GFX-REWORK-PLAN.md §4 and
by sessions since. Two gestures cannot establish that. A crossing cost is a
property of the whole system under load, and the paths that would show it are
the ones neither gesture went near.

**So the question is open.** Anyone re-taking it needs a harness that samples
across applications and workloads rather than one path at rest, and needs to
say what it did *not* cover. The one durable finding of the original run — a
guard sitting on the far side of the boundary it was meant to protect — is
SPEC.md §38.1.1, measured independently there and not dependent on any of this.

### Set 96 — what an IDLE desktop costs, and the pointer that was never there (SPEC.md §7.2.1.1, §38.1.1)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla`, desktop at rest, nothing open |
| harness | a breakpoint pair per symbol over a fixed cycle window — calls per second and cycles each |
| date | 2026-08-24 |

`fdlg_reap` was found far-called 619 times a second to be told there was no
file dialog (SPEC.md §38.1.1, which re-measured it at 610 and 87 cycles a
call). The obvious next question is what the rest of the UI ladder costs, and
the answer is that **an idle os8088 spends 11.6% of the machine asking whether
there is anything to do.**

#### First, the number that was wrong

The first run said **16%**, with `kbm_ui` at 477 cycles a pass. It is an
artifact of the instrument: **MartyPC boots with `mou_ptr` = 0** — no pointing
device has proven itself until one *moves* — so `kbm_ui` was running its entire
keyboard-mouse fallback, which is the machine doing its job on a machine with
no mouse, and is not what any field machine runs. With the pointer moved once
it is 65 cycles.

**Move the pointer before measuring anything on the UI ladder.** Nothing about
the reading looked wrong; it was the biggest row in the table and it was fiction.

#### The ladder, 671 passes a second

| step | before | after | of the machine |
|---|---:|---:|---:|
| `cur_shape_pass` | 300 | **212** | 3.07% |
| `kbd_ovspend` | 113 | 113 | 1.64% |
| `ui_arm_trk` | 71 | 71 | 1.02% |
| `ui_arm_chk` | 70 | 70 | 1.02% |
| `wm_close_pass` | 70 | 70 | 1.02% |
| `ui_timer_pass` | 67 | 67 | 0.96% |
| `kbm_ui` | 67 | **not called** | 0% |
| `fdlg_reap` | 71 | **not called** | 0% |
| | **11.63%** | **8.75%** | |

Three fixes, and all of them are the same defect wearing different clothes:

- **`kbm_ui`** is the keyboard mouse (§9.6.1), and its whole body is behind
  `cmp byte [mou_ptr], 0`. `[mou_ptr]` is set the first time any pointing
  device proves itself and **never cleared**, so on a machine with a mouse the
  subsystem is retired for the boot — and was still being *called* 671 times a
  second to say so. §9.6.1.1 records the narrowing that comes with moving the
  test to the call site: unplugging the mouse no longer revives it, which it
  only appeared to survive because the poll never stopped.


- **`cur_shape_pass`** is documented as one compare per pass when nothing
  moved. It was three compares **below four pushes** — 108 cycles of banking to
  reach the question. One register is enough to ask it, so the fast path banks
  one.
- **`fdlg_reap`** now has its compare at the call site, like the seven other
  deferred-work steps in the same routine. A *resident* guard that still gets
  called is not the fix: a near call, a compare and a return is ~70 cycles, and
  at 671 a second that is 1% of the machine.

#### What is left is a floor

Four steps sit at 66–71 cycles, and that **is** a near call, a compare and a
return. Beating it means not calling — the guard at the call site, which this
ladder already does seven times. Worth about 0.6% of the machine each, at the
price of naming each module's guard word in `ui.inc` exactly as the existing
seven do. `ui_arm_trk` and `ui_arm_chk` share `[ui_armw]`, so **one** compare
gates both.

Two are worth more than that, and neither has been done:

- **`cur_shape_pass` is still 212**, and it is the only step that cannot be a
  single flag *today*: it has one for the z-order half (`[cur_shchk]`, set by
  `wm.inc`) but **nothing sets a flag when the POINTER moves** — the ISR writes
  `mouse_x`/`mouse_y` directly — so it detects motion by comparing the live
  position against the last one it looked at. Setting `[cur_shchk]` at the four
  sites that move the pointer (`mou_report`, `kbm_move`, and the two warps)
  makes the flag authoritative, retires `cur_shx`/`cur_shy` entirely, and takes
  this to one byte compare. **3.07% → ~0.4%**, identically behaved: the x/y
  compare *is* the move detector, so a flag set at the same moment is the same
  question asked more cheaply.
- **`kbd_ovspend` at 111** is high for a guard because it is not one: it does
  an unconditional `xchg al, [kbd_ovb]` — a read-modify-write — plus a
  `push ax`, to discover there was no keyboard overrun. A `cmp` before the
  `xchg` costs nothing and skips both.

#### And the caveat that matters

At idle this is nearly free — the UI task is the only runnable one, so the 9.7%
is spent on a machine with nothing else to do. **It stops being free the moment
a worker, a download, a Frotz session or a game is runnable**, because the
ladder runs inside the UI task's slice either way. That is the case to measure
next, and it is not this set.

### Set 97 — the UI ladder stops asking: the tail is 28% cheaper (SPEC.md §7.2.1.1, §9.6.1.1, §13.5.1, §38.1.1)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla`, desktop at rest, pointer moved once so `[mou_ptr]` is 1 |
| harness | breakpoint pairs on `ui_task.tail` and `ui_task.idle` — the pass period, and the whole tail inside it |
| date | 2026-08-24 |

Set 96 priced the eight guarded calls in the UI ladder's tail at 11.63% and
fixed two. This is the other six, all the same move: **the guard goes at the
call site**, which this ladder already did for seven other steps.

| | before | after |
|---|---:|---:|
| the whole tail | **2,485 cyc** | **1,789 cyc** |
| the pass | 6,897 | 6,316 |
| calls made on a quiet pass | 8 | **0** |

**696 cycles a pass, 28% off the tail.** Every one of the eight — `kbm_ui`,
`kbd_ovspend`, `ui_arm_trk`, `ui_arm_chk`, `ui_timer_pass`, `fdlg_reap`,
`wm_close_pass`, `cur_shape_pass` — is now *never called* on an idle desktop.

Two of the six needed more than a moved compare:

- **`ui_arm_trk` and `ui_arm_chk` share `[ui_armw]`**, so one compare gates the
  pair, with their order preserved inside it (§13.5.1).
- **`cur_shape_pass` had no flag for the half that matters.** It had one for a
  z-order change; pointer *movement* it detected by comparing the live position
  against the last one it answered for. Making `[cur_shchk]` authoritative —
  set by each of the four sites that move the pointer — turns three word
  compares behind a call into one byte compare at the call site, and retires
  `cur_shx`/`cur_shy` (§7.2.1.1).

#### Read the percentage carefully

The tail was **36.03% of the machine** and is now **28.32%** — but the UI task
`task_yield`s at the bottom of every pass and, on an idle machine, is the only
runnable task. **A cheaper pass therefore buys more passes, not idle time**:
the rate went 692 → 756 a second. The honest statement is the cycle count, not
the percentage: 696 fewer cycles of work per pass, which is what a *contended*
machine gets back — a worker, a download, a Frotz session, a game.

#### What is left in the tail, and it is bigger than what was just removed

1,789 cycles remain. About 691 of them are the fifteen guards themselves — a
memory compare and a branch each, ~46 cycles, and that is the floor. The other
~1,100 are five more unconditional per-pass calls that nobody has looked at:
`toast_pass`, `mou_hotplug`, `clk_tick`, `wm_fs_vis`, `cp_tick_due`.

#### And a test that did not exist

Nothing in `tests/` asserted the pointer's shape — the property `cur_shape_pass`
exists for — while it was being rewritten. `tests/curshape.py` covers it now:
the crosshair inside Missile Command's content, the arrow on its own title bar,
the arrow on the desktop. The middle one is the assertion that catches the flag
stuck ON rather than off.

### Set 98 — the time-driven steps behind one compare: `clk_tick` was 10% of the machine (SPEC.md §13.12)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla`, desktop at rest, pointer moved once |
| harness | per-symbol rate and cost, plus `ui_task.tail` → `ui_task.idle` for the whole tail |
| date | 2026-08-24 |

Set 97 left three unconditional calls in the tail. All three are driven by the
**system tick** — 18.2 Hz against a loop running ~750 times a second — so on
forty passes out of forty-one there is nothing for any of them to do. One
`[ticks]` compare now says so.

| | rate before | rate after | before | after |
|---|---:|---:|---:|---:|
| `clk_tick` | 755/s | **18/s** | **10.01%** | **0.25%** |
| `toast_pass` | 756/s | **18/s** | 2.80% | 0.07% |
| `mou_hotplug` | 756/s | **18/s** | 1.76% | 0.04% |
| | | | **14.57%** | **0.37%** |

`clk_tick` was the most expensive single thing in the loop: **633 cycles to
discover that no tick had elapsed**, most of it a 16-bit `MUL` scaling a delta
of zero. Skipping it is exactly equivalent — its accumulator advances *from*
that delta, so a delta of zero can never carry a second.

#### The tail, across the whole session

| | cycles a pass | passes/s |
|---|---:|---:|
| where this session started | **2,485** | 692 |
| after the eight guarded calls (Set 97) | 1,789 | 756 |
| after the tick gate | **764** | 907 |

**69% off the tail.** What remains is 764, of which about **691 is the fifteen
guards themselves** — a memory compare and a branch each. The shared posted
word is now the entire remaining story.

#### Why these three and not the posted flags

Coalescing is a **feature** here. Holding an arrow on the Date/Time page steps
the clock on every repeat; collecting on the tick writes the RTC once instead
of once per step. A toast appearing, or a hotplug edge advancing, 55 ms late is
not observable.

The posted flags are the opposite and must stay on the next pass: 55 ms of
latency on `[ui_armw]` is a held chrome box lagging the pointer, and on
`[cur_shchk]` a cursor shape lagging a window edge. **Same mechanism, opposite
answer, and the difference is whether a human can see the delay.**

#### Verified

The clock keeps exact time across the change — 8 guest seconds measured, delta
8 — which is the assertion that matters, since `clk_tick` is what carries a
second into `[clk_sec]`.

### Set 99 — one word for fifteen questions: the UI tail lands at 209 cycles (SPEC.md §13.13)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla`, desktop at rest, pointer moved once |
| harness | `ui_task.tail` → `ui_task.idle`, and the pass period around it |
| date | 2026-08-24 |

Thirteen of the ladder's steps are the same question — *has anything been
posted?* — asked fifteen times at ~46 cycles each. `[ui_post]` is that question
asked once, set beside each flag at its twenty-six setter sites.

#### The tail, across this whole session

| | cycles a pass | passes/s |
|---|---:|---:|
| where it started | **2,485** | 692 |
| the eight guarded calls become compares (Set 97) | 1,789 | 756 |
| the three time-driven steps behind one `[ticks]` compare (Set 98) | 764 | 907 |
| the fifteen compares become one (this) | **209** | **1,014** |

**92% off the tail, and `KERN_SIZE +0` throughout.**

#### The safety net is what made this affordable

Over-setting `[ui_post]` is free; **under-setting is a lost event** — a feature
that silently stops working, spread across twenty-six call sites in ten files.
So the tick section sets it unconditionally, 18 times a second: a setter that
forgets is then **at most 55 ms late instead of never seen**.

That converts the failure mode from *broken* to *slightly late*, which is the
only reason a change this wide is worth making. It costs 18 walks a second —
about 0.26% — and it buys the difference between a bug you find in testing and
one you find in the field.

It also means **testing alone cannot prove every setter is present**: the sweep
would collect a missed one within 55 ms and the row would pass. The coverage
argument is the grep — all 26 confirmed — and a verification build with the
sweep removed.

#### Read the percentage carefully, again

The tail is 4.44% of the machine where it was 36.03%, but the UI task
`task_yield`s every pass and on an idle machine is the only runnable task, so a
cheaper pass buys **more passes** — 692/s to 1,014/s across the session. The
honest number is the cycle count: **2,276 fewer cycles of work per pass**, which
is what a contended machine gets back.


### Set 100 — the whole branch, priced at three points (SPEC.md §6.1.11, §6.1.12, §5.9.6, §39.3.1)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088, `os8088_5150_cga_gla` |
| harness | `tests/gfxbench` and `tests/sysbench`, ONE source, three kernels |
| points | **P1** `a1f5284` the branch's merge base · **P2** `cdee226` end of the text and composer work · **P3** `e643ee2` the tip |
| date | 2026-08-24 |

**The harness is the same at all three points and only the kernel differs.** A
row the older SDK cannot serve drops out through `%ifdef` on the API cell it
calls; two cells that were RENAMED rather than added (`OSAPI_FONT_CHAR` →
`OSAPI_FONT_CHAR_XPARENT`, §6.6) are aliased instead, because the routine
behind each is the same one and an `%ifdef` there would narrow the comparison
for no reason. A benchmark rebuilt per vintage is two sources measuring "the
same" thing, which is the drift `gfxbench` exists not to have.

Counts are **guest PIT counts** and the ratios are what to read.

#### What the text work bought (P2/P1)

| row | P1 | P2 | P3 | P2/P1 | P3/P1 |
|---|---:|---:|---:|---:|---:|
| `FONT_RUN 10 disabled` | 173,824 | 49,397 | 48,651 | **0.284×** | **0.280×** |
| `FONT_RUN 10 skewed` | 158,567 | 76,937 | 76,205 | **0.485×** | **0.481×** |
| `WM_TITLE strip` | 174,292 | 157,194 | 155,034 | 0.902× | **0.890×** |
| `FONT_RUN 10 aligned` | 46,179 | 47,317 | 46,603 | 1.025× | 1.009× |
| `GFX_FILL 8x8` | 204,335 | 204,334 | 190,024 | 1.000× | 0.930× |

Three findings, and the third is the one to keep:

- **A disabled run was 3.76× a live one and is now 1.04×** — §6.1.12's
  checkerboard folded into the mask `font_run` already carries. That is the row
  this harness did not have; see Set 101.
- **An unaligned run halved** — §6.1.11, and it is the case a dragged window
  lands in seven times in eight.
- **The aligned fast path got 2.5% SLOWER at P2 and 0.9% slower net.** The fold
  costs the common case an `xor dl, [font_rn_dt]` a row whether or not anything
  is dithered. It is a real price and it is worth paying at 3.5× and 2×, but it
  is not free and this table is where that is written down.

#### What the ladder work bought (P3/P2)

Every primitive whose cost is dominated by getting INTO it, and nothing else:

| row | P3/P2 | | row | P3/P2 |
|---|---:|---|---|---:|
| `GFX_PIXEL` | **0.917×** | | `GFX_FILL 256x1` | 0.941× |
| `GFX_HLINE 8px` | 0.921× | | `FONT_CHAR one cell` | 0.942× |
| `GFX_FILL 8x8` | 0.930× | | `GFX_LSTEP x8` | 0.945× |
| `GFX_VLINE 8px` | 0.934× | | `GFX_FILL 64x64` | 0.994× |
| `GFX_HLINE 256px` | 0.948× | | `GFX_FILL 256x128` | 0.998× |

**8% off the small shapes and 0.2–0.6% off the big ones** is exactly the shape
§39.3.1 and §39.3.2 predict: they removed per-CALL work, so the gain is a
constant and the ratio is whatever that constant is against the shape's own
size. A design that had removed per-PIXEL work would produce the opposite
column, and reading which column you got is how you check that the reason
survived (Part 1 rule 5).

One row went the other way: **`GFX_UNLOCK+LOCK pair` 1.029×**. It is the mouse
cursor's three passes, not the mutex, and it is the one drawing row this
session's cursor work touches. 2.9% of a pair that is 40.6 ms per 100.

#### sysbench: the machine underneath did not move

| | P1 | P3 | |
|---|---:|---:|---|
| every CPU class (20 rows) | | | **1.000×** to three places |
| `RAM rep movsw` / `stosw` / `scasb` | | | 1.000× |
| `near call + ret` | 3,954 | 3,954 | 1.000× |
| **`API far call cell`** | 16,726 | 16,729 | 1.000× |
| `TASK_YIELD` | 251,105 | 251,106 | 1.000× |
| `FILE_HERE`, `FILE_DFREE`, `RAND`, the clock ladder | | | 1.000× |

**That is the control**, and it is why the `gfxbench` deltas above can be read
as the change rather than as the day. The floppy rows moved, and they are `t`
— tick-timed, quantised to 65,536-count steps — so they resolve nothing at this
scale. So are `whole page of rows`, `FULLSCREEN in+out` and `GFX_BLIT4 4px
runs` (`w`): the last swung 1.200× at P2 and back to 1.000× at P3, which is one
quantum and not an effect.

### Set 101 — the rows `gfxbench` did not have (SPEC.md §5.4.2.2, §6.1.12)

Three call sites the harness could not see, found by walking the API cells
against the rows and asking which were unpriced:

- **`FONT_RUN 10 disabled`** — a run under §47's disabled pen. **It found a
  3.76× regression that had been shipping.** `font_run` could not express the
  checkerboard, so it answered a flagged run by falling back to `gfx_fill` +
  `font_str` — the erase-and-letter pair, inside the one routine whose entire
  purpose is not to write a pixel twice — and **no row in this harness drew
  disabled text**, so the fall-back was invisible here for as long as it
  existed. §6.1.12 fixed it before this row was written; the row is what makes
  it stay fixed.
- **`GFX_BLIT1 128x128 pen`** and the derived **`BLIT1 pen/plain x100`** —
  §5.4.2.2's coloured band. It reads **100** on CGA, which is the assertion
  worth having: the pen is not read on a 1bpp adapter, so a coloured band there
  must cost exactly what a white one costs, and a gap would be a bug. On VGA it
  is the price of a colour, per capsule, in `apps/arkanoid`.
- **`GFX_PEN`** and **`WM_BAND set+retire`** — two published cells that no row
  had ever entered. 20,341 and 101,044 counts per 300; neither is a surprise
  and both are now in the table.

The general point is the finding: a harness's coverage is **the API cells it
enters**, and the way to audit it is to list the cells and diff. Four of 149
were unentered and one of them was hiding a 3.76×.

### Set 102 — where four applications actually spend the machine, and what far calling costs them

| | |
|---|---|
| machine | **MartyPC**, `os8088_5150_cga_gla`, 4.77 MHz 8088 |
| harness | a **CS:IP sampling profiler** over the debug socket, ~210 Hz, 8,700–9,500 samples per scenario over ~150 guest seconds |
| points | P1 `a1f5284` · P2 `cdee226` · P3 `e643ee2` |
| date | 2026-08-24 |

**Why sampling and not a counter.** Part 6 rule 4 says put a counter in a
primitive, and a counter answers *how many* — which for the far-call question
is half of it. A call that is 46.73 µs of a 3 ms frame and the same call in a
60 µs frame are the same count and completely different findings. A profile
answers *what fraction*, and it needs no kernel edit, so the SAME instrument
runs against three kernels that differ — which a patched counter could not.

**Why the far-call bucket is exact.** Every plain API cell is the whole stub in
eight bytes (`OSAPI_SLOT`: `push ds / push cs / pop ds / call / pop ds /
retf`), and the table is 149 of them at `KERNEL_SEG:0x0010..0x04B8`, which is
ABI and asserted at build time. An IP inside that span **is** dispatch and
nothing else, and every `gfx_*` and `font_*` cell is one of them. What it does
NOT include is the caller's own `call far`, which executes in the caller's
segment and is charged to the app.

| scenario | what it is doing | API cell | kernel | app | BIOS |
|---|---|---:|---:|---:|---:|
| **WIREFRAME** | a solid spinning, all `GFX_LINE` | **2.74%** | 84.7% | 12.3% | 0.3% |
| **Missile Command** | in a window, waves falling | **1.33%** | 78.4% | 17.5% | 2.7% |
| **Paint** | its canvas redrawn, fullscreen round trip | **1.01%** | 69.8% | 26.1% | 0.2% |
| **screen saver** | starfield, fullscreen | **5.49%** | 60.7% | 33.4% | 0.3% |

…and it is the same at every point: WIREFRAME 2.79 / 2.96 / 2.74, Missile
1.26 / 1.29 / 1.33, Paint 0.78 / 1.16 / 1.01, saver 5.02 / 5.33 / 5.49. The
branch did not change the boundary and was never trying to.

#### Is it worth optimising the far call? No, and here is the size of it

The dispatch stub is **1–5.5%** of these four, and the saver — the most
call-dense thing in the tree, thousands of one-pixel `GFX_PIXEL` calls a
second — is the ceiling at 5.5%. Add the caller's `call far` and the whole
boundary is roughly a third more; but a near call is not free either, and
`sysbench` prices the two at **46.73 µs against 11.04 µs**, so about a quarter
of the boundary is irreducible whatever replaces it.

So the honest budget for removing far calls **entirely** is under 5% of the
worst case here and 1–3% of the ordinary one, against an ABI change that
reaches every package in the tree. **The graphics layer's cost is not the
boundary — it is what is on the other side of it**: 60–85% of every one of
these four scenarios is in kernel drawing code, and that is where
docs/plans/completed/GFX-REWORK-PLAN.md should be pointed.

#### What each one is really bound by, which is not what you would guess

| scenario | the top of its profile |
|---|---|
| WIREFRAME | `sw_col.row` 10.0%, then six `gfx_line_fast` arms totalling ~20% — it is Bresenham and the column writer, as designed |
| Missile Command | **`sch_switch` + `sch_account` + `task_yield` ≈ 22%** — a real-time game in a window is scheduler-bound before it is draw-bound |
| Paint | **`sw_blit_row.abyte` 27.7%** — one routine, more than a quarter of the machine. The canvas is a backing store and the repaint is a blit |
| screen saver | `vga_rect_setup.x2ok` 7.3%, `sw_rect`/`sw_col`/`sw_plane_op` ~12% — thousands of tiny rects, which is why its dispatch share is the highest of the four |

Missile Command's first run reached "THE END — N FOR A NEW GAME" inside the 40
seconds and spent the rest of them still, and the profile came back **40%
`sch_switch`** — an idle desktop wearing a game's window. Paint's first run was
a scripted brush stroke and came back **94% scheduler, 0.01% package**, because
`os88mouse` injection is ~0.51 guest seconds a report (§7.3.1) and the machine
spends a stroke waiting. **Both were the harness and not the finding**, and
both are recorded here because they look exactly like a result.

### Set 103 — what this session's kernel work is worth INSIDE an application

The same profiles, P1 against P3, by kernel routine. This is Sets 94–99 seen
from the application's side rather than from an idle desktop's.

| routine | scenario | P1 | P3 | |
|---|---|---:|---:|---|
| `clk_tick` | Missile | 3.56% | **0.11%** | §13.12's tick gate |
| `cur_unlazy` | saver | 1.31% | **0.09%** | §39.3.2's inlined guard |
| `cur_shape_pass` | Missile | 1.50% | **0.00%** | §7.2.1.1 |
| `ui_task.tail` | Missile | 1.28% | **0.50%** | §13.13 |
| `gfx_rowbase` | saver | 6.86% | 2.61% | §39.3.1 |
| `gfx_rowbase` | WIREFRAME | 3.25% | **1.41%** | …and no miss path at all |
| `gfx_rowbase` | Paint | 2.76% | **1.31%** | …nor here |

**`clk_tick` was 3.56% of a running game**, which is the same finding as Set
98's idle 10% and is the one that matters: a game gets it back.

#### …and the table's miss rate, which is a follow-up

`gfx_rowbase_calc` — the fall-back for a row past `VID_ROWTAB` — does not
appear at P1 (there was no table) and at P3 it appears at **2.08% for the
saver** and **1.40% for Missile Command**, against **0.00% for WIREFRAME and
Paint**.

| scenario | `gfx_rowbase` + `_calc` at P3 | net against P1 |
|---|---:|---:|
| WIREFRAME | 1.41% | **−1.84 pts** |
| Paint | 1.31% | **−1.45 pts** |
| saver | 4.69% | −2.17 pts |
| Missile Command | 1.66% | **−0.12 pts** |

§39.3.1 says the table is 128 rows "because 256 bytes is what was free", and
that it covers the top 64% of a CGA's 200. **This is what that costs in
practice**: an application drawing in the bottom third of the screen gets
almost none of the win — Missile Command's window sits there, and it recovered
0.12 points of a possible 1.5. A 200-row table is 144 more bytes of `.lowbss`;
the low rung had **106 free** at the time of writing, so it is one 512-byte
step of `KERN_BUDGET` and a decision for whoever owns that budget, not a build
fix. It is written down here rather than taken.

### Set 104 — does the composed title bar flash less? (SPEC.md §5.9.6)

| | |
|---|---|
| machine | **MartyPC**, `os8088_5150_cga_gla` |
| harness | `m.flicker(frames=150)` around a window RAISE, transients filtered to the title strip's rows |
| A/B | ONE kernel, one knob: `make` against `make NOBAND=1` — the same pair is `make BAND=1` against `make` since §5.9.6 sent the composer back to a knob (Set 93's addendum) |
| date | 2026-08-24 |

§5.9.6's claim is not a timing claim — it is that the bar is composed into a
1bpp band and blitted with **every pixel written once**. A claim about
double-draw is a claim about **transient** pixels: a pixel that changed and
changed back inside the capture window. No screenshot and no timing row can
see one, and Part 1 names it as one of the three defects that are invisible in
an emulator — but `flicker` is the one instrument here that can, so it was
worth asking whether it can see this.

Ten raises, alternating between two non-overlapping windows:

| | worst transient in one frame, per raise of the WIDE window | median over all rounds | total |
|---|---|---:|---:|
| `NOBAND=1` — the fifteen primitive calls (the DEFAULT build today) | 327, 141, 83, 66, 250 | 74.5 | 2,204 |
| composed (`BAND=1` today; it shipped when this was taken) | **26, 26, 26, 26, 26** | **26.0** | 1,125 |

**The composed bar's worst frame is 26 transient pixels and it is 26 every
time.** That is the mouse cursor being saved and restored over the strip — the
`gfx_lock`/`gfx_unlock` pair, which is not the bar — and it is invariant
because there is nothing else transient to catch. The primitive bar's is
**variable and up to 12.6× larger**, which is the signature: what a frame
catches depends on where it lands inside the fifteen calls, so the flash is
real and its size is luck.

#### Two things this harness had to be taught, both of which read as results

- **The two windows must not overlap.** Calc opens inside the Disk window's
  box, so every other round clicked the window already in front and raised
  nothing: alternating rounds of `changed=0`, which reads exactly like a
  dropped mouse packet.
- **Transients must be filtered to the strip.** Unfiltered, one round in twelve
  came back with **94,370 transient pixels over 142 frames** — the clock, or a
  repaint of something else entirely, and not a title bar by two orders of
  magnitude.

### Set 105 — the same three points on VGA, where the text work is worth three and a half times (SPEC.md §6.1.10, §5.9.6)

| | |
|---|---|
| machine | **MartyPC**, `os8088_xt_vga` — 640x480 mode 12h, four planes, 4.77 MHz 8088 |
| harness | `tests/gfxbench`, the same source as Set 100, three kernels |
| points | **P1** `a1f5284` · **P2** `cdee226` · **P3** `e643ee2` |
| date | 2026-08-24 |

Set 100 is CGA. VGA is a **different machine underneath the same API** — planar
hardware instead of a software renderer — and the branch lands on it very
differently. This is the column that says so.

#### The text work is a different order of magnitude here (P2/P1)

| row | P1 | P2 | P3/P1 |
|---|---:|---:|---:|
| `whole page of rows` | 7,077,888 | 2,097,152 | **0.287×** |
| `FONT_RUN 20 padded` | 185,290 | 50,468 | **0.268×** |
| `FULLSCREEN in+out` | 28,835,840 | 10,092,544 | **0.350×** |
| `one full-width row` | 720,896 | 251,559 | **0.348×** |
| `FONT_RUN 20 text` | 196,911 | 74,069 | **0.373×** |
| `FONT_RUN 10 aligned` | 106,334 | 43,684 | **0.404×** |
| `FONT_RUN 10 skewed` | 119,015 | 72,192 | 0.600× |
| derived `RUN cell us x100` | 74,320 | 30,511 | **0.403×** |
| derived `skewPAIR/RUN x100` | 108 | 264 | 2.44× |

**A whole page of text is 3.5× and a full-screen repaint is 2.9×**, against
CGA's 1.00× and 1.00× for the same rows. All of it lands in ONE commit —
`5ad10d0`, §6.1.10's plane-grouped single-store path — and none of it in the
Stage 4 sweep, which converted call sites rather than the primitive.

The mechanism is why the two adapters disagree so completely. On a 1bpp card
`font_run` was already a single store per cell row; on VGA a glyph had to be
written through the Graphics Controller with a plane mask per pixel run, and
grouping the planes is what removed the passes. `PAIR 10 aligned` is 0.977×
across the whole branch — the erase-and-letter pair got nothing, because
nothing was done to it. **The gap between those two rows is the entire
argument for §6.6's ratchet**, stated in counts: on this adapter the run is now
**2.35× the pair's speed**, and a call site that reaches for `font_str` out of
habit gives all of that back.

#### The derived row that says the checkerboard is a 1bpp problem

`RUN disabled/live x100` is **101 at P1 and 104 at P3 on VGA**, against
**376 → 104 on CGA**. §6.1.12's fall-back never fired here: `CDGRAY` is a real
colour on a 4-plane card, so a disabled run was always an ordinary run. The
fold that bought CGA 3.6× costs VGA **3%** and buys it nothing. That is the
right trade and it is not a free one, and the new row is what shows both halves.

#### Two rows are worse, and one of them is a decision already taken

| row | P3/P1 | |
|---|---:|---|
| `WM_TITLE strip` | **1.316×** | the composed bar (§5.9.6) |
| `GFX_UNLOCK+LOCK pair` | 1.029× | the cursor's three passes |

**The title bar is 32% slower on VGA**, and it shipped that way for the cycle
in which the composer was the default. CLAUDE.md's knob table states the trade
— a 1bpp band costs the same on every card while the primitives get VGA's
planar hardware — and this is it measured on the harness rather than on the
wall clock: 124,684 counts to 164,029. Set 104 is the other side of the trade,
and it is what the 32% buys. It HAS been re-decided since, on bytes rather
than on either of these numbers (SPEC.md §5.9.6): the composed bar is
`make BAND=1` and this measurement is what a build that types it is choosing.

#### …and the ladder work lands the same on both (P3/P2)

`GFX_PIXEL` 0.910×, `GFX_HLINE 8px` 0.914×, `GFX_FILL 8x8` 0.923×,
`GFX_FILL 256x1` 0.919×, `GFX_BLIT4 solid` 0.939×, `GFX_FRAME 64x64` 0.952×
— against CGA's 0.917/0.921/0.930/0.941/0.933/0.971. **Within a point of each
other on every row**, which is what a per-call saving under a shared entry
path should look like, and a check that §39.3.1 and §39.3.2 are above the
renderer split rather than inside one of them.

### Set 106 — how big should the row table be? Priced on both adapters (SPEC.md §39.3.1)

| | |
|---|---|
| machine | **MartyPC**, `os8088_xt_vga` and `os8088_5150_cga_gla` |
| harness | Set 102's CS:IP sampling profiler, `gfx_rowbase` against `gfx_rowbase_calc` |
| method | the table BUILT at each size and re-profiled — not extrapolated from the miss rate |
| date | 2026-08-24 |

`VID_ROWTAB` is 128 "because 256 bytes is what the image rung had free". Set
103 found the miss rate that costs on CGA. VGA is 480 rows, so the table covers
**26.7%** of them, and the question is whether the fix has to be the whole 480.

#### What each size costs, from `tools/kernsize.py`

| rows | `.lowbss` | low rung | `KERN_BUDGET` |
|---:|---:|---:|---:|
| **128** (ships) | 8,086 | 9,216 | — |
| 200 | 8,342 | 9,728 | **+512** |
| **348** | 8,598 | 9,728 | **+512** |
| **480** | 8,854 | 10,240 | **+1,024** |

**200 and 348 cost the same rung**, so nobody should ever pick 200: 348 is
every row of a Hercules and therefore of every 1bpp adapter this OS ships on.

#### …and what each size is worth, measured

`gfx_rowbase` + `gfx_rowbase_calc` as a percentage of the whole machine:

| scenario | card | 128 | 348 | 480 |
|---|---|---:|---:|---:|
| screen saver | **VGA** | **8.18%** | 4.22% | **3.13%** |
| Missile Command | VGA | 2.06% | 1.76% | **1.19%** |
| screen saver | CGA | 4.69% | **3.14%** | — |
| Missile Command | CGA | 1.66% | **0.69%** | — |

At 480 the miss path is **0.00%** in all four scenarios on VGA — WIREFRAME,
Missile Command, Paint and the saver — and the totals are 3.68 / 1.19 / 1.48 /
3.13.

#### The answer

**The first rung is where the money is, and it is not a VGA rung.** 348 rows
takes CGA and Hercules to a **100% hit rate** — the saver 4.69% → 3.14%,
Missile Command 1.66% → 0.69% — and it happens to take the largest single bite
out of VGA on the way: the saver **8.18% → 4.22%**, because three quarters of
a 480-row screen is inside 348.

**The second rung buys VGA alone**: the saver 4.22% → 3.13% and Missile Command
1.76% → 1.19%, about **1.1 and 0.6 points** of the machine, on the adapter that
is not the target (Part 1: the target is an IBM PC/XT at 4.77 MHz).

So: **no, it does not have to be 480 to help VGA** — 348 gives VGA more than
half of what 480 does and gives both 1bpp adapters all of it, for half the
budget. 480 is a real further gain and a defensible second rung; it is a
`KERN_BUDGET` decision and not a build fix, so it is priced here and not taken.

#### 348 was taken, and this is the shipped kernel

`KERN_SIZE` 118,272 → **118,784**, one further 512-byte rung, and the budget
step for it asked for and granted as part of this same performance pass
(docs/KERNEL-MEMORY.md move 33's +512 row-table arm). Re-profiled against the kernel that ships:

| scenario | CGA before | **CGA now** | VGA before | **VGA now** |
|---|---:|---:|---:|---:|
| screen saver | 4.69% | **2.85%** | 8.18% | **3.99%** |
| Missile Command | 1.66% | **0.75%** | 2.06% | 1.75% |
| Paint | 1.94% | **1.22%** | 2.51% | **1.85%** |
| WIREFRAME | 1.45% | 1.46% | 4.67% | **3.56%** |

**The miss path is 0.00% in all four on CGA**, and in WIREFRAME and the saver's
case on VGA too. Missile Command is the one that still misses on VGA (1.39%):
its window sits below row 348 on a 640x480 desktop, which is the second rung's
whole remaining case.

`kern_small` **keeps the 128-row table** and does not move: its low rung crosses
a step at any size above 128 — 200 crosses it too — and `KERN_SMALL_BUDGET` is
the figure that has to be defended. `%ifdef KERN_BIG`, which is `WM_ANIM`'s and
`OS88_THEME`'s shape.

One thing to carry with either: `vid_apply` fills the table by calling
`gfx_rowbase_calc` per row, so 480 rows is **~155,000 cycles (32 ms)** of boot
against 128's 8.7 ms, paid again on every display change. Against a 9.2 s boot
it does not signify, and it is the kind of thing that is only cheap while
somebody has checked.

---

### Set 107 — the VGA blit stops working per run either (SPEC.md §5.4.1.3)

| | |
|---|---|
| machine | **MartyPC**, `os8088_xt_vga` — an XT with a VGA, 8088 at **4.77 MHz**, GLaBIOS. Not the `--turbo` machine: these are guest cycles at the calibrated clock |
| harness | `tests/blitplane.py` — one `gfx_blit4` bracketed **entry to return**, the return address read off the stack |
| method | two kernels off one tree, `make` and `make NOPLANE=1`, driven through the same script |
| date | 2026-08-25 |

**The report was "Paint is painfully slow on VGA", and the picture was the
one in the tree.** `build/OS8088.GIF` is §63's logo and its ground is the
desktop's **50% dither**, so the coalescer finds **18,978 runs in 51,260
pixels** — 172.5 to a row, and 466 on the thirty rows that are dither edge to
edge. Opening it end-to-end is **36.8 s** of guest time; the canvas blit
inside that is **7.15 s of one call**.

#### Where the 36.8 seconds went, before anything was changed

| | cycles | s |
|---|---:|---:|
| double-click to the first `gfx_blit4` — the launch, the five sectors, the LZW | 82,156,462 | **17.2** |
| **the canvas blit, one `gfx_blit4`** | **34,105,945** | **7.15** |
| the rest of `W_PAINT`, the chrome, and the harness's quiet window | ~59,400,000 | ~12.4 |

Two things fall out of that table before any optimisation does. **`int 13h`
is not in it** — `m.disk()` over the whole span is 11 reads, 84 sectors,
1.6 s — and **the decode is bigger than the draw**, which is a finding for
somebody else and is written down here rather than fixed.

#### What a run costs, and why a dither is the worst thing you can hand it

**1,797 cycles a run** — 34,106,378 ÷ 18,978, off the table below — and that
figure barely moves with the run's length, which is §5.4.1's whole design and
§5.4's whole warning. At 4.77 MHz that is **377 µs**, so it is **about twice**
as good as the ~756 µs a `gfx_hline` costs (Set 32's path) — not the *seven
times* this paragraph used to claim, which divided a cycle count by a
microsecond figure. And it is still 1,797 cycles to draw ONE PIXEL when the
row alternates, which is the sentence that actually matters here: two-to-one
against `gfx_hline` is nothing at all when the dither turns a picture into one
run per pixel.

#### The decoder, both phases

| OS8088.GIF, 466×110 | `NOPLANE=1` | §5.4.1.3 | |
|---|---:|---:|---|
| canvas x **108** (even) | 34,106,378 = **7,146 ms** | 5,476,654 = **1,148 ms** | **6.23x** |
| canvas x **107** (odd) | 34,098,773 = 7,144 ms | 6,985,500 = **1,464 ms** | **4.88x** |
| Paint's **blank** 448×280 canvas, 1 run a row | 1,803,859 = 378 ms | 1,878,850 = 394 ms | **0.96x** |
| …and the first blit of a boot, which carries `vga_p4build` | — | 2,026,170 = 425 ms | +30.9 ms, once |

> **THE RAW COUNTS MOVE BY A FEW HUNDRED CYCLES BETWEEN RUNS, and the ratios
> do not.** `tests/blitplane.py` brackets `gfx_blit4` entry to return inside a
> live session, so the bracket carries whatever the guest was doing at the
> boundary. Three captures of these four cells: 34,105,945 / 5,476,825 /
> 34,098,673 / 6,985,405 (the first, quoted into SPEC.md §5.4.1.3 and since
> corrected to match this table); 34,106,378 / 5,476,654 / 34,098,773 /
> 6,985,500 (this table); 34,106,206 / 5,476,609 / 34,098,385 / 6,985,477 (a
> re-run while auditing it). The spread is **under 0.002%** and every capture
> gives 6.23x and 4.88x to two decimal places. **Quote the ratio and the
> milliseconds; the raw counts are this table's, and a fourth set is not a
> finding.**

**106.9 cycles a pixel** even, 136.3 odd. The odd column is the `rcr` chain
that puts a row back one bit when the destination phase and the source pair
grid disagree; it is 9 bytes of code where a straddling-pair inner loop would
be ~195, and 27% of a row is what that trade costs. It is the number in this
set most worth improving.

#### The pixels are identical, and that is the row rather than the ratio

`tests/blitplane.py` compares the **blitted rect** of two whole-screen
captures, one per kernel, at both phases: **0 differing pixels of 51,260**,
both. Comparing the whole screen instead gives 20 — the menu-bar clock and
the pointer, two boots disagreeing about the time — which is why the rect is
what the gate reads and the screen is not.

#### Why this one has a hybrid where Set 44's did not

Set 44 took the row outright on 1bpp, and the costing was docs/plans/LAST-DROP-PERF.md 3:
the crossover is ~1.84 runs a row and nothing anyone waits on is below it.
Both halves of that move here. The transpose is **four planes deep**, and the
run it replaces is a direct framebuffer write rather than a `gfx_hline` —
so the crossover comes out at **~25 runs a row** at this width:

| | fixed, a row | per run | per pixel |
|---|---:|---:|---:|
| `vga_blit_span`, W = 466 | ~5,000 | 1,797 | — |
| the decoder, W = 466 | — | — | 106.9 |

Solve those and a row is worth decoding above 25.3 runs. **Paint's blank
canvas is one**, and taking the row outright would put it at 448 × 106.9 ×
280 = **1.66 s against 378 ms** — a 4.4x regression on the operation Part 5
lists and nobody waits for the other way round.

So the row is priced instead, off the scan that was going to run anyway: the
**first run's length** is the probe and the **run count** is a budget, both
against `W / 32`. What that costs a flat row is the 394 ms above — **4.2%**,
five instructions on the emit path — and what it costs a dithered row is one
run scan, 1.3%.

**The threshold is deliberately below the measured crossover.** Erring low
costs a row of 15–25 runs about 1.2x; erring high costs a dithered row every
run it emits before giving up, and dithered art is the case this exists for.

#### What is left, and what it would take

The blit now moves one byte per plane per eight pixels — 25,960 bytes for
this canvas, which is what `gfx_scroll` and `gfx_restore` move for the same
area, at Set 30's ~5.5 µs a byte: **~141 ms**. The measured 1,148 is
therefore **~1 s of transpose and ~0.14 s of drawing**, and the remaining
distance to "as fast as a shadow buffer" is entirely the transpose. Two
things would close it and neither is in this set:

- **pre-shifted tables** — 4 KB instead of 512 bytes, one `or` per source
  byte per plane pair and no nibble split at all. Modelled at ~55 cycles a
  pixel against 106.9; it wants a heap claim rather than `.lowbss`, on
  band.inc's terms (§5.9.2), and therefore a refusal path.
- **not transposing at all** — a planar mirror of the canvas, updated per
  edit, so a repaint is `gfx_restore`'s `rep movsb` per plane. That is
  Set 32's raise-cache argument again (~36 KB on VGA at Paint's stock size,
  ~150 KB grown) and it is a **640 KB-machine** optimisation, where this one
  costs every machine the same 1,024 bytes of `.lowbss`.

**No field machine has confirmed any of this.** The 5150 in
docs/FIELD-MACHINES.md is CGA and Hercules; 5150 #2 has a **PVGA1A and a
stock 4.77 MHz 8088**, so it *can* — and a drawing figure taken there is
genuine even though its storage timings are the Picomem's. That is the
request to make.

---

### Set 108 — the canvas stops being a BMP (SPEC.md §5.4.3, §42.13)

| | |
|---|---|
| machine | **MartyPC**, `os8088_xt_vga` — an XT with a VGA, 8088 at **4.77 MHz** |
| harness | `gfxbench`'s two new `GFX_BLITP` rows for the primitive; one `gfx_blit4`/`gfx_blitp` bracketed entry to return for the canvas; `tests/paintgif.py` end to end |
| date | 2026-08-25 |

Set 107 left 1,148 ms on Paint's canvas and said where it went: **106.9 cycles
a pixel, and nearly all of it the transpose**. This is what happens when the
transpose stops being done at all.

#### The primitive, priced in two shapes

The same 2,048 plane-bytes, once as 64×64 and once as 256×16, so the fixed
part and the per-byte part separate:

| | µs | row-plane operations |
|---|---:|---:|
| `GFX_BLITP 64x64` | 37,343 | 256 |
| `GFX_BLITP 256x16` | **15,440** | 64 |
| `GFX_SCROLL 256x128` | 19,193 | (four times the pixels) |

≈**114 µs per row-plane** and ≈**3.97 µs per byte**. The 64×64 row carries the
`!` flag — 37 ms an iteration against a 55 ms PIT wrap — so the wide row is
the one to quote.

#### The canvas, three ways

`OS8088.GIF` open in Paint, 466×110, one full redraw:

| | cycles | ms | |
|---|---:|---:|---|
| one `gfx_hline` per coalesced run | 34,105,945 | 7,146 | where this started |
| §5.4.1.3's decoder, transposing | 5,476,569 | 1,148 | 6.2x |
| **four planes and `gfx_blitp`** | **774,251** | **162** | **7.1x again, 44x in all** |

162 ms is 440 row-plane operations and 25,960 plane-bytes: 50 ms of arriving
and 103 of moving, which is the two terms above, and the model predicted
150–200 before the code existed.

#### What it did NOT buy, which is the part worth carrying

**Opening the file is exactly as slow as it was**: 27.02 s end to end against
27.00 for the packed build. The blit inside it went from 1,148 ms to 162, and
the GIF decoder gave the second back by writing into four planes instead of
nibbles — `pt_line_put` is the decoders' inner loop and the format change
costs it. The whole-byte fast path is what got it back to level: **28.69 s
without it, 27.02 with**. So this is a **redraw** optimisation and says nothing
about load time, which is 17.2 s of launch and LZW that nothing here touches.

**And it does not reach `gfx_scroll`**, which was the original target: 30.2 µs
a byte-column against scroll's 4.69. Scroll's source is already in VRAM and
the latches carry all four planes in one access; a copy from RAM must write
each plane separately. Four writes against one move is the card.

#### What the format cost Paint

**+1,031 bytes of package image** (18,217 → 19,248, of 61,440) and **zero
heap** — `ceil(w/2)` rounded up to 4 is `4 * ceil(w/8)` at every width, so the
two formats want the identical stride and the canvas, the undo image and the
clipboard are the same size to the byte. Eight routines gained a second body;
four needed none.

#### Three bugs, and what found each

- **The row emitter keeps nothing but BP and DS.** Where it came from that was
  free — it was the last thing `vga_blit_prow` did. Inside `gfx_blitp`'s row
  loop it eats the y, the byte column, the row count and the source pointer,
  and the first version drew **470 rows of stripes instead of 64**. Found by
  looking at the screen.
- **`mov cl, 3` and a `pop cx` in one block**, the shift count destroyed by
  the value it was about to shift: every row a byte too wide, reading a byte
  into the next. Found by looking at the screen.
- **No `cld`** in a routine built out of `lodsb`, `stosb` and `rep movsb`.
  `gfx_blit4` clears it for its own `repe scasb`, which is luck rather than a
  contract. Found by reading the code after the other two.

#### And one measurement that was the instrument, not the code

After those three were fixed the picture still came out wrong — one row good,
then rows of the colours that were there before, **at a different row every
run**. Two captures of the same stopped machine agreed with each other
perfectly. It was neither: `fbuf` is the card's RENDERED frame and it is only
as current as the raster, so a machine stopped mid-frame reports the new
picture above the beam and the previous one below it. **The planes read back
exactly right the whole time.** `tests/blitp.py` reads them rather than the
rendered frame, and docs/MARTYPC-DEBUG.md now carries the trap beside the
Hercules offset it sits next to.

### Set 109 — what the segment machinery COSTS, in bytes and in cycles (SPEC.md §2.6, §2.6.1, docs/plans/completed/GFX-REWORK-PLAN.md §4)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla` |
| harness | breakpoint pairs on thunk / pad / body, cycle deltas; plus a static byte census off the `[map all]` symbol map and the NASM listing |
| date | 2026-08-27 |

**Set 95 asked how OFTEN anything crosses and answered it from two gestures.
That set is withdrawn.** This one asks the two questions a static instrument
can answer completely: what does a crossing cost *per crossing*, and how many
bytes does the whole mechanism occupy. Neither is a frequency claim and
neither should be read as one.

#### The shapes, measured

Two shapes ship side by side (§2.6.1): a `.text` thunk that far-calls a
`.cold` **pad** which near-calls the body, and a thunk that far-calls a body
ending in `retf`. Bracketing thunk-entry to body-entry on one of each prices
the far call, and their difference prices the near call the pad adds.

| leg | measured |
|---|---:|
| `files_init` → `files_init_x` — the far call alone | **54 cycles** |
| `xm_boot` → `xmf_xm_boot` — the same, a different site | **55 cycles** |
| `xmf_xm_boot` → `xm_boot_x` — the near call a pad adds | **30 cycles** |

The far call agreeing to a cycle across two unrelated sites is the useful
part: it is not sensitive to prefetch state at this granularity. These are
**inbound legs only** — the far return and the near return are on the way
back, and §2.6.1 measured the pad's full pair independently at **67 cycles**,
which the 30 above is consistent with.

#### The bytes, censused

Every stub identified by its opcode bytes rather than its name, every call
site decoded from the emitted displacement rather than read out of the source
— a source scan cannot see a macro argument, and `OSAPI_SLOT`'s body is
`call %1`, so 151 API cells resolve to a routine called `%1`.

| | n | bytes | where |
|---|---:|---:|---|
| free-standing far-call sites, +2 bytes each over a near call | 311 | 622 | `.text` 61 / `.cold` 217 / `.ovl` 33 |
| `.cold` inbound landing pads | 107 | 430 | `.cold` |
| `mod.inc` loader + `mod_fp` (§2.8) | — | 464 | `.cold` 314 / `.text` 54 / `.bss` 96 |
| resident in-thunks — `call far COLD_SEG:x` / `ret` | 64 | 384 | `.text` |
| `cw_*` out-shims — `call near x` / `retf` | 92 | 367 | `.text` |
| `ovw_*` out-shim + `.ovl` inbound pads | 8 | 32 | `.text` 4 / `.ovl` 28 |
| `OVLCALL` sites (§2.5.1), +7 each over a near call | 4 | 28 | `.text` 3 / `.cold` 1 |
| module entry pads + far-call sites + `mod_fp` dispatch | 156 | 328 | in the `.DRV` files |

**2,655 bytes emitted, of which 2,245 are resident** — `.ovl`'s 94 are
transient (§2.5.1; a heap claim when this was taken, stage 2's blob since
§2.9.6), and 316 are in the module
images. That is **1.90% of `KERN_SIZE`**, spread **952 in `.text` (1.66%)**,
**1,197 in `.cold` (3.10%)** and 96 in `.bss`, across **391 crossing sites**.
Those are the figures AFTER the thunk sweep below; before it, 2,363 resident
and 1,087 in `.text`.

**`OVLCALL` is the newest shape and the most expensive per site.** Since
§2.5.1 the overlay is not at a constant segment, so an entry cannot be an
immediate far call: `mov word [spl_fp], x` + `call far [spl_fp]` is **ten
bytes against a near call's three**. Four sites survived the shipped build's
`%ifdef`s when this was taken — three in `.text`, one in `.cold` — and the
shape is bounded by how many entries have to outlive the mount, not by
anything this set can shave.

> **Since measured (§2.9.6).** The overlay moved out of the heap claim and into
> stage 2's blob, which deleted `ovl_relocate` (−108 `.ovl`) and the second far
> pointer, and converted the three remaining immediate `call FAT_SEG:` sites to
> `OVLCALL` — so the table's four sites are **seven** now, +15 bytes of `.text`,
> and `.ovl`'s 94 bytes above are transient in the blob rather than in a claim.
> The rest of the set stands.

**The distribution is what decides every proposal**, and it is lopsided in
opposite directions. Out of `.cold` into `.text`: 111 targets, 317 sites, but
63 targets have exactly one site and 22 targets carry 191 of them. Into
`.cold` from `.text`: 114 targets, 115 sites — **essentially every one is
unique**, which is why the thunk-per-target shape is close to worst-case
there.

#### Three ways to spend less. One was taken, one deferred, one does not exist

| | bytes | where they land | cycles | |
|---|---:|---|---|---|
| **delete unpinned low-fanout thunks** — a thunk costs `6 + 3N`, a direct far call to its own far target costs `5N`, so the thunk only pays from N ≥ 4 | **−160** | `.text` | faster: one call level goes at every site | **TAKEN** |
| **trampolines** — a near-callable `call far cw_Y / ret` in `.cold` per high-fanout target, sites drop 5 → 3 bytes | −250 | `.cold` | **+67 a crossing, on 191 sites** | **deferred** |
| **move misplaced bodies into `.cold`** | — | — | — | **no such measure** |

**All 250 of the trampoline's bytes are real bytes.** They land in `.cold`
rather than `.text`, which decides where their 512 eventually comes from and
nothing else — CLAUDE.md's rung rule refuses *"it saves 500 and uncrosses no
rung, so it buys nothing"* in as many words, and the ledger in
docs/KERNEL-MEMORY.md is 35 moves long with no slack ever unspent. So the
only thing wrong with the trampoline is the **cycles**: the near call it adds
at every site is the exact pair §2.6.1 deleted 84 of, for this reason,
measured at 67. **Any report that it costs no performance is describing the
instruction sequence, not the cost** — the error this document already has a
paragraph about, one section over.

**And whether 67 cycles matters is a FREQUENCY question, which is exactly
what this set cannot answer.** 67 cycles on a crossing taken at tick rate
(18.2 Hz) is 1,219 cycles a second out of 4.77 million — 0.03%, and the 250
bytes are worth having. The same 67 on a per-cell or per-run path is not.
Withdrawing Set 95 removed the only frequency data there was, and it deserved
withdrawing; **the trampoline is therefore deferred, not refused**, and what
un-defers it is a rate for those 191 sites taken by a harness that samples
under load. Owner's decision, 2026-08-27.

#### The thunk sweep, taken: 43 thunks, −160 bytes of `.text`

Each deletion is one edit with no code moved: the call site far-calls the
thunk's **own** far target, which already has the right return discipline
because the thunk was far-calling it. 43 thunks went, 49 call sites grew from
three bytes to five, and `.text` fell **57,505 → 57,345**. It is also faster
everywhere it applies — a near call and a near return come off each of those
49 sites, and nothing is added.

Three things decided which 43, and each of them refused candidates a call
scan alone would have taken:

- **A `mov ax, cp_onup` is a reference.** Window callbacks are registered by
  address and dispatched through `wm_pkgcall`; twelve thunks looked dead to a
  scan that only counted calls, and files.inc's own comment at the
  registration says *"THE RESIDENT THUNK, not the body"*.
- **A tail `jmp` is a reference**, and it cannot become a far call: the
  jumper pushed no far frame. `jmp dskw_dfree` is one.
- **A quoted name in a host script is a reference**; a name in a driver's
  prose is not. Fifteen candidates were held back for naming outside
  `kernel/` and then released — every one was a comment, a `/* */` block, or
  a same-named local label in a standalone host test. The distinction worth
  keeping is *quoted in a `.py` that calls `os88sym`*, not *appears in a
  file*.

#### The third measure does not exist, and the reason is worth more than it was

An earlier pass here costed *"move 8 misplaced bodies into `.cold`"* at −82
bytes on the model `delta = 6 − 2X`, X being the crossings into the body.
**Both halves were wrong.**

- **A crossing from a module or the overlay is not convertible.** `.modc`,
  `.modf` and `.modl` are loaded at a heap address and `.ovl` runs at
  `FAT_SEG`; none of them can near-call `.cold` any more than it can
  near-call `.text`, so moving the target changes `call KERNEL_SEG:cw_Y`
  into `call COLD_SEG:Yf_Y` and saves **nothing**. Only `.cold`-origin
  crossings convert. `clk_tobcd` looked like the best candidate in the tree
  at 14 crossings; **all 14 are in `clockw.inc`, which `ctrl.inc` `%include`s
  into `.modc`**, so its true score is zero.
- **The cadence rule was not applied**, and §2.6's criterion for what may go
  cold is the cadence of the path, not the size of the win. Re-scored on
  `.cold`-origin crossings alone, the four candidates left with a positive
  number are the four that fail it anyway: `wm_content` and `gfx_pen_cf` are
  reached from an **OSAPI cell**, whose body near-calls its argument, so the
  target must be resident; `font_run` and `icon_draw` are drawing paths.
  `font_width` fails for a third reason — `font_width_x` is already a
  *different* routine (§20.1's ES:SI entry), so the `_x` convention has
  nowhere to put the body.

What is left after both corrections is `gfx_lock` (+22), `gfx_unlock` (+22)
and `gfx_fill` (+20) — and those have **47, 46 and 31 resident callers**
against 14, 14 and 13 crossings, so moving them would create twice the
crossings it removed, on the drawing path. **Zero candidates.** The `.text` /
`.cold` split is already placed correctly by caller mix, which is a real
finding and the opposite of what the first pass reported.

#### One dead entry

`dsk_get_dir` is a resident thunk that nothing calls, nothing tail-jumps to,
no table names and no API cell reaches — six bytes of `.text`, four of `.cold`
in `dkf_dsk_get_dir`, and whatever `dsk_get_dir_x` is worth behind them. It is
the same class as the eleven the previous sweep found.

#### What this set does NOT establish

**Nothing about how often anything crosses**, and therefore nothing about what
crossings cost the system as a whole. A per-crossing cycle count multiplied by
a guess at a rate is a guess. The byte figures are exact for this build and
for no other.


### Set 110 — what apps.inc going cold cost Bounce, paired frame for frame (SPEC.md §2.6, §14)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088, `os8088_5150_cga_gla` |
| harness | `tests/bouncecost.py` — exec breakpoints on the loop body's two ends, cycle deltas, two kernels. **Retired with the kind** (SPEC.md §14.8, 2026-10-15): Bounce is a package, `apps/bounce/`, and the frame it measured is the API's to price now |
| date | 2026-08-27 |

Set 109 priced a crossing and said, in its own last paragraph, that it could
say nothing about how often anything crosses. This is one case where the rate
is knowable exactly, because the code is a loop with a fixed body: **a visible
Bounce frame makes eight crossings** — `gfx_lock`, `wm_clip_set`,
`gfx_unlock`, and `wm_content` + `gfx_fill` inside each of `app_ball_fill` and
`app_ball_wipe`.

#### The bracket

`app_bounce_task` sleeps at the top of its loop, so `.loop` to `.loop` is a
110 ms period of which ~108 ms is the sleep — the work under test would be 2%
of the number. The bracket therefore runs from **the instruction the sleep
returns to** to the next `.loop`: the die check, the lock, the `W_FLAGS`
test, `wm_clip_set`, `app_ball_step`, `app_ball_fill`, `app_ball_wipe` and
`gfx_unlock`. `task_sleep`'s own crossing straddles the sleep and is outside
it, which is why eight and not nine.

That first address is **decoded rather than computed**: it is `.loop + 3 +
len(call)`, and the call is three bytes near or five bytes far depending on
which side of §2.6 the module is on. Reading the opcode — `E8` near, `9A` far
— lets one script measure both kernels and print which one it is looking at.

#### Frames are PAIRED, because the spread is work

A first run reported 20,336 to 23,534 cycles over 24 samples and it would
have been easy to call that noise and take a mean. It is not noise:
`app_ball_wipe` draws a column strip and a row strip whose areas follow the
step, and a bounce shortens the step at the wall. **Different frames
legitimately cost different amounts, and a mean over them answers a question
nobody asked.**

The trajectory is deterministic from `app_bounce_kinit`'s (4,4) and (3,2), so
the ball's `(x, y, vx, vy)` names a frame's work in any build. Recording it
with each sample makes two runs a paired comparison. Two things had to be got
right for that to work:

- **The seed is WRITTEN.** The path's cycle is ~93 frames in x and 111 in y,
  so forty consecutive frames taken from wherever the first breakpoint landed
  overlap the other run's forty essentially never — measured, on the first
  attempt: **zero keys in common**. Writing (4,4,3,2) at the bracket's start
  puts both walks at the same place. The frame stays self-consistent because
  the bracket opens *before* the task banks CX/DX from `BAL_X`/`BAL_Y`.
- **The gesture is retried.** The boot gate watches the desktop and §9.4.1's
  ~596 ms identify window is not part of it, so the first press after a boot
  can land before the mouse is listening — and *whether it does* depends on
  how the kernel's size moved the boot around. That read as a difference
  between two kernels twice running, on code neither had changed.
  `app_bounce_kinit` is armed before the press now, so what is waited on is
  the launch rather than a duration.

#### Measured

| | `.text` (baseline) | `.cold` | delta |
|---|---:|---:|---:|
| cheapest frame | 19,627 | 20,334 | +707 |
| median frame | 21,840 | 22,542 | +702 |
| dearest frame | 22,800 | 23,534 | +734 |
| **mean over 40 paired frames** | | | **+712** |

**40 of 40 frames matched and every one of them is slower**, in a band of
662 to 772 cycles. That consistency is the result: it is eight crossings and
nothing else, and **712 / 8 = 89 cycles a crossing** — which is what Set 109's
54-cycle far call plus the shim's own near call and the two returns predict,
arrived at from the other end.

In time: **149 µs a frame** at 4.77 MHz. A Bounce frame goes from 4.11–4.78 ms
to 4.26–4.93 ms, **+3.4%** of its own work; against its 109.9 ms period, one
live Bounce goes from 3.74–4.35% of the machine to 3.88–4.49%, **+0.14
points**. Its frame RATE cannot move at all — `task_sleep` sets the period,
and the work is nowhere near filling it.

**What this does not say**: Bounce is the fastest-waking of the three kinds
and the only one that draws every frame, so it is the worst case in `apps.inc`
and was chosen for that. The Timer wakes at 9 ticks and redraws only the
digit cells that changed; About draws on repaint alone. Neither was measured,
and neither is claimed.


### Set 111 — Cyclone runs at the tick, and the first version of this set was wrong twice (SPEC.md §67.22, §67.9.4)

Cyclone had **no rows in this file at all**. It has an object layer built
entirely around the redraw budget — damage rects, a did-not-move exit, a
repair pass — and none of it had ever been priced.

**The first version of this set reported 4.6–7.1 fps and "drawing is 9% of a
busy frame". Both numbers were wrong, and they are recorded here rather than
deleted because each is a general trap.** What caught them was the owner
saying he had never seen Cyclone run at 4 fps — an instrument disagreeing with
somebody who has watched the thing run is the instrument's problem.

**Error 1 — the denominator was a different clock.** `cy_frame` increments in
`cy_play_update`, which runs **only in `CYS_PLAY`**. There are six other
states, and two of them are unavoidable and long: `CYS_WARPIN` extrudes the
web at every level entry and `CYS_DIE`/`CYS_OVER` play out every death. So
"frames ÷ wall seconds" was **frame rate × fraction of time spent playing**.
Worse, the call counters keep counting in every state, so a warp-in's drawing
was being charged to the play frames alone — which is where "16–25 fills a
frame" came from. In the corrected run only **19 of 60 sample windows** were
entirely inside `CYS_PLAY`.

**Error 2 — 756 µs is not a per-call cost.** Part 1 of this file says so in
terms and Set 89 is its worked example: it is the fixed part of a *small* call
and an average of the family, while `gfx_fill` itself measures **3,106 to
41,323 cycles** over a single window raise. Multiplying a call count by it
produces a number that means nothing, which is exactly the argument-from-the-
aggregate Set 89 exists to warn about. **The "12.3 ms" and the "9%" are
withdrawn outright** — not corrected, withdrawn: this set never measured the
drawing's share of a frame and cannot, from call counts.

**The corrected method.** Sample in short windows (15 display frames), read
`cy_state` at both ends, and keep only windows that began *and* ended in
`CYS_PLAY`; accumulate cycles, `cy_frame` and the call counters across those
alone. Cycles come from MartyPC and need no conversion constant. `make
CYPROF=1` provides the counters (`cy_fillx`, `cy_obj_dmg`, `cy_obj_put`, the
web walker, `font_run`); the package is found in guest RAM by its header name
and confirmed by `cy_frame` ticking at the game rate; bss offsets are resolved
by replaying the declarations in source order, **validated against `os88pkg`'s
own `bss=3424`**. MartyPC, 5150 + CGA + GLaBIOS.

| | clean windows | in-play fps | cycles / play frame | ms / play frame |
|---|---:|---:|---:|---:|
| no droid | 19/60 | 18.08 | 263,952 | 55.3 |
| droid, FIXED | 7/60 | 18.26 | 261,345 | 54.8 |
| droid, DRIFT | 50/60 | 18.22 | 262,001 | 54.9 |

**All three sit on the tick.** 18.2 Hz is 54.9 ms and the measured frame is
54.8–55.3, so Cyclone is **paced and not compute-bound** — the loop is waiting
on `cy_due`, and the earlier suspicion that a 140 ms frame was 668,000 cycles
of work was an artefact of the bad denominator and nothing else. There is
headroom, and the object layer is nowhere near spending it.

| calls per **play** frame | no droid | FIXED | DRIFT |
|---|---:|---:|---:|
| `gfx_fill` (all of `cy_fillx`) | 2.72 | 5.41 | 4.95 |
| `cy_obj_dmg` scans | 1.22 | 2.19 | 2.23 |
| `cy_obj_put` repairs | 0.00 | 0.25 | 0.24 |
| `OSAPI_GFX_LSTEPV` (web) | 0.26 | 0.25 | 0.25 |
| `font_run` (HUD) | 0.00 | 0.00 | 0.04 |

**Under three fills a play frame with no droid, about five with one.** The web
walker is a quarter of a call a frame, which is §67's extrude-once design
working as written, and the HUD is essentially free.

**Since superseded on the design, not on the numbers**: the FIXED arm was
play-tested against DRIFT, lost, and has been **deleted** — §67.9.4 is now a
hunt (one step a tick toward the nearest live enemy) rather than either. That
is the same single-lane step DRIFT made, so the row below still prices it.

**On the droid's two arms: DRIFT is not the dearer one.** 4.95 fills a frame
against FIXED's 5.41 — the opposite of the intuition, and the difference is
inside the scene-to-scene noise either way, so the honest statement is that
**they cost the same** and §67.9.4 is a look question with nothing riding on
frames. §67.9.4's arithmetic (a drift step is two fills every `CY_DRSTEP`
frames, ~0.33 a frame) sits comfortably inside that noise, which is consistent
but is not confirmation.

**What this set still does not say.** It does **not** price the drawing's
share of a frame. Doing that needs Set 89's method — bracket the actual calls
with breakpoints and time them — not a call count times a constant. And the
scene confounds remain: `DROIDNOW` arms the droid from the first game, an
armed droid kills enemies and so changes how long the player survives (note
FIXED's 7 clean windows against DRIFT's 50 — that is survival, not speed), and
`cy_entry` seeds the RNG from `OSAPI_GET_TICKS`, so boot timing decides the
whole game. Compare like with like or not at all.

### Set 113 — the mono round, priced three ways (SPEC.md §39.27, §39.25, §39.26)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150, 4.77 MHz 8088 — `os8088_5150_cga_gla` and `os8088_5150_herc_gla` |
| harness | `tests/gfxbench`, run from a scratch APPS disk, report read back with `os88flush` |
| method | **three A/Bs, each isolating ONE change**, same commit wherever a knob or a define allowed it |
| date | 2026-09-01 |

Counts are guest PIT counts; `N` is identical on both sides of every pair, so
the ratio is the reading. Rows the harness flagged coarse (`t`/`w`) are
excluded from every "moved" list below.

#### 113a — `sw_col`'s whole-column store (§39.25), `NOCOLFAST=1` against the default

The cleanest of the three: one knob, one commit, 24 bytes of `.text`.

| row | CGA | Hercules |
|---|---:|---:|
| `GFX_FILL 64x64` | **−20.14%** | **−19.76%** |
| `GFX_FILL_GRAY 64x64` | **−20.14%** | −19.76% |
| `GFX_FILL 64x64 clipped` | −17.71% | −17.35% |
| `GFX_FILL 256x128` | −13.65% | −13.11% |
| `GFX_FILL 8x8` | −12.59% | −11.73% |
| `PAIR 10 aligned` | −2.01% | −2.02% |
| `GFX_FILL 256x1` | −1.92% | −1.93% |
| `GFX_HLINE 256px` | −1.86% | −1.86% |
| `GFX_HLINE 8px` | −1.22% | −1.21% |

**Nine rows moved and no other row moved by 0.5%**, on either adapter.

**This is far more than the design predicted**, which was a per-row saving of
10 bytes of bus traffic out of 25 on the two edge columns. The reason it lands
at 20% rather than a few per cent is that a fill's edge columns are
`[gfx_rrows]` rows *each* — a 64×64 aligned rect walks `sw_col` 128 times — and
§11.94 means both of them are whole. **The size of the win is a fact about how
often a rect is byte-aligned**, and the answer is "nearly always".

**The two mono columns agree to 0.4%**, which is the harness checking itself:
they are the same renderer over four different numbers, so a gap between them
would be a finding about `gfxbench` rather than about `sw_col`.

#### 113b — the plane loop removed (§39.26), the pre-removal `softgfx.inc` against HEAD

| row | CGA | Hercules |
|---|---:|---:|
| `GFX_PIXEL` | **−6.43%** | **−6.43%** |
| `GFX_HLINE 8px` | −5.90% | −5.90% |
| `GFX_FILL 8x8` | −5.10% | −4.87% |
| `GFX_FILL 256x1` | −4.72% | −4.69% |
| `GFX_VLINE 8px` | −4.46% | −4.50% |
| `GFX_HLINE 256px` | −4.29% | −4.29% |
| `GFX_XOR_RECT 256x1` | −2.66% | −2.67% |
| `GFX_XOR_RECT 64x64` | −2.41% | −2.18% |
| `GFX_FRAME 64x64` | −2.11% | −2.28% |
| `GFX_XOR_RECT 256x128` | −1.67% | −1.60% |
| `GFX_VLINE 128px` | −0.76% | −0.79% |
| `GFX_FILL 64x64` | −0.54% | −0.67% |
| `GFX_FILL 64x64 clipped` | — | −0.60% |

**THE SHAPE IS THE RESULT, not the size.** This removed per-CALL work — a
counter, a step, a branch, `sw_ink`'s dead test and a memory read — so the
saving is a constant and the ratio is whatever that constant is against the
shape's own cost. `GFX_PIXEL` gains 6.4% and `GFX_FILL 64x64` gains 0.5%. A
change that had removed per-PIXEL work would produce the opposite column, and
**reading which column you got is how you check that the reason survived**
(Part 1 rule 5). It is §39.3.1 and §39.3.2's signature again.

#### 113c — `kern_small` with the VGA renderer gated out (§39.27)

The size half is `.text` −1,805 and four rungs. This is the speed half, which
§2.2 of docs/plans/MONO-RECLAIM-PLAN.md predicted and nothing had measured. Both
sides carry §39.26, so the only difference is the gate.

| row | CGA | Hercules |
|---|---:|---:|
| `GFX_LINE shallow fat` | **−8.72%** | **−8.75%** |
| `GFX_LINE steep thin` | −6.60% | −6.60% |
| `GFX_LINE shallow thin` | −6.57% | −6.60% |
| `GFX_LINE steep fat` | −3.96% | −3.84% |
| `GFX_UNLOCK+LOCK pair` | — | −2.27% |
| `FONT_STR 10 aligned` | −1.97% | −2.16% |
| `GFX_VLINE 8px` | −1.87% | −1.07% |
| `FONT_RUN 10 skewed` | −1.80% | −1.64% |
| `FONT_CHAR one cell` | −1.79% | −2.25% |
| `PAIR 10 skewed 5` | −1.72% | −1.80% |
| `PAIR 10 aligned` | −1.64% | −1.89% |
| `GFX_HLINE 8px` | −1.37% | −1.96% |
| `GFX_HLINE 256px` | −1.27% | −0.92% |
| `GFX_FILL 256x1` | −1.03% | −0.94% |
| `GFX_FILL 8x8` | −0.91% | −1.37% |
| `GFX_PIXEL` | — | −0.84% |
| `GFX_XOR_RECT 256x1` | −0.84% | −0.62% |
| `GFX_FRAME 64x64` | −0.55% | — |
| `GFX_XOR_RECT 64x64` | **+1.32%** | −0.62% |

**The LINE rows move most and that is the prediction landing.** `gfx_line_raw`
opened with two adapter tests — `[vid_mono]` and `[vid_planes]` — on the fixed
cost of every line, and with no VGA in the build both are constants and both
go. A thin line is nearly all fixed cost, which is why it gains 6.6% where a
fat one gains 3.9%.

**One row disagrees between the adapters and is reported rather than dropped**:
`GFX_XOR_RECT 64x64` is **+1.32% on CGA and −0.62% on Hercules**. Nothing in
the gate touches the XOR path's inner loop, the two adapters run the same code,
and every other row agrees between them to a few tenths — so the likely reading
is code layout, not a regression. It is the one figure here worth a second run
before anybody quotes it.

##### 113c's FIRST run found a correctness bug, and that is the finding

The table above is the **second** run. The first was taken against a `kern_small`
that was silently broken, and the numbers are how it was caught:

| row, first run | before | after | |
|---|---:|---:|---|
| `GFX_FILL 64x64` | 230,155 | 229,929 | −0.1% |
| `GFX_FILL_GRAY 64x64` | 230,153 | **148,447** | −35.5% |
| `GFX_FILL_PAT 64x64` | 386,451 | **148,441** | −61.6% |

**A gray fill cheaper than a solid one, and a pattern fill costing exactly what
the gray fill costs.** Neither is possible: gray and solid share `sw_rect` and
differ by a mode byte, and a pattern fill indexes a row byte and costs about
2.1× a solid one on every working build. Two numbers that cannot both be right
is what a wrong code path looks like from a bench.

The cause is SPEC.md §39.27.5: the gated build wrote those two entries as
`equ sw_fill_gray` / `equ sw_fill_pat`, and both are **fallen into** from a
`GFXDISP` that expands to nothing on `kern_small`. An `equ` emits no code, so
the fall-through went past it into the next routine — `gfx_fill_gray` ran
`osapi_gfx_fill_pat`'s body.

**`tests/smallboot.py` boots that kernel on three machines and passed it**, with
the desktop's lit fraction unchanged to a tenth of a percent. **A benchmark
found a correctness bug that the boot gate could not see**, which is worth
remembering next time a suite looks like it is only about speed.

#### The apparatus, because it did not exist

`gfxbench` has always been run by hand (`make test VIDEO=… TESTAPPS=…`, then
page the report off the screen or flush it). These runs were driven end to end
from a script — scratch APPS disk, boot, open the package, `R`, `S`, and
`os88flush` for the report — which is what made twelve runs affordable. Two
things it had to learn: the report is written into the package's **launch
folder**, so it comes back from volume 1 as `APPS/GFX<CARD>.TXT` and not from
volume 0; and `os88sym` needs **both** `$OS88_DEFINES` and `$OS88_BUILD` to
read a `make small` kernel, whose map and image live in `build/smallk`.

**Two of the three A/Bs are same-commit**, which is worth preferring wherever a
knob exists: 113a is `NOCOLFAST=1`, and 113c forces `GFX_VGA` on for
`kern_small` at HEAD — verified against the recorded pre-gate figures, which it
reproduces at `KERN_SIZE` 100,864 exactly and `.text` 44,468 against 44,503,
the 35-byte difference being §39.26, which both sides then share. Only 113b
needed a file from an older commit.

### Set 112 — the straddled blit, cut at the seam (SPEC.md §39.14.7.2)

| | |
|---|---|
| machine | **MartyPC**, `os8088_xt_vga_mda` — an XT with a **VGA and an MDA**, 8088 at **4.77 MHz**, extended **Right**: display 0 at (0,0) 640×480, display 1 at (640,20) 720×348, seam at x = 640 |
| harness | `tests/blitcut.py` — one `gfx_blit4` bracketed **entry to `.pops`**, with **SP back where it started**, which is what tells the outer call from the cut's two halves |
| method | two kernels off one tree, `make` and `make NOBLITCUT=1`, driven through the same script |
| workload | `build/OS8088.GIF` opened in Paint through the association, then the window **dragged across the seam** — the drag is also what makes `gfx_blitp` refuse and Paint convert its canvas to nibbles (§42.13.1), which is what puts the block through `gfx_blit4` at all |
| date | 2026-08-30 |

**One 466×110 canvas, straddling, at x = 528 — so 112 columns on the VGA and
354 on the MDA:**

| | cycles | ms | |
|---|---:|---:|---|
| `NOBLITCUT=1` — §39.14.7's whole-virtual path | 132,962,695 | **27,858.9** | |
| the cut (§39.14.7.2) | 2,983,572 | **625.1** | **44.56x** |

**That is a factor, not a percentage, and the reason is that `.slow` is not a
slower way of writing a run** — it is §5.4.1's fast path given up on the whole
block, including every run nowhere near the seam. Set 63 measured the same
shape at 4.17x on a 64-run *solid* blit, which is the case the cut helps
LEAST: a flat row is nearly all per-row setup and the cut pays that setup
twice. §63's dither is the other end — 18,978 runs in 51,260 pixels — and it
is what a Paint canvas actually holds.

#### The arithmetic closes, which is the check that this is real

Set 107 priced §5.4.1.3's planar decoder at **106.9 cycles a pixel** and
measured this same picture, unstraddled on a VGA, at 5,476,654 cycles. Split
at x = 640 the cut puts **12,320 pixels** on the VGA and **38,940** on the
MDA, so:

| | pixels | cycles | per pixel |
|---|---:|---:|---:|
| the VGA half, §5.4.1.3's decoder | 12,320 | ~1,317,000 (at Set 107's rate) | 106.9 |
| the MDA half, §5.4.1.1's row decoder | 38,940 | ~1,667,000 (the remainder) | **42.8** |

**So the straddled blit is now CHEAPER than the same blit wholly on the VGA**
— 2.98 M against Set 107's 5.48 M — because three quarters of it lands on the
1bpp row decoder, which is about 2.5x cheaper a pixel than four planes are.
That is not a claim the cut makes; it is what falls out of it, and it is the
strongest evidence the two halves really are on their fast paths, because
neither rate is reachable from `gfx_fill`.

**The whole-virtual figure divides out at ~7,006 cycles a run** (132,962,695 ÷
18,978), which is a `gfx_fill` arrival on the mono renderer plus `gfx_disp_run`
— consistent with Set 63's straddled `GFX_FILL 8x8` at 1,036 µs and with
Set 62's ~756 µs mono floor. Nothing here is a new cost; the cut simply stops
paying it 18,978 times.

#### The Below layout, and what it cost

The same picture, the same machine, `set_mode below` — display 1 at (0,480),
seam at row 480 — with the canvas at y = 422 so **58 rows land on the VGA and
52 on the MDA**: **3,674,182 cycles, 769.8 ms**. Set 107's rates predict
3.93 M for that split (27,027 VGA pixels at 106.9 and 24,233 MDA pixels at
42.8), so the measurement is 7% under the prediction and the two halves are
plainly both on their decoders. **A row seam has no parity question at all** —
the second half's source is `n` strides along — so this is the case with
nothing to refuse.

**What the whole thing cost: 199 bytes** — 195 of `.text`, 4 of `.bss` — and
20 bytes of stack, the cut being a recursive call into `gfx_blit4`. Task 0's
measured high water is 274 of 1,024 (docs/KERNEL-MEMORY.md), which is where a
`W_PAINT` runs.

**Take no absolute number here to another machine.** The split is 112/354 at
this window position, and a window straddling the other way round would put
three quarters on the VGA and land nearer Set 107's figure. The ratio is what
travels, and even that is workload-shaped: 44.6x on a dither, and Set 63's
4.17x is the floor a flat blit sees.
---

### Set 114 — WEAVE's grid band composer, against Set 68's numbers (WEAVE-SPEC §6.9.1, §14)

`apps/weave/wband.inc` is the grid's painter: one row of cells composed into a
1bpp band in RAM and put down with ONE `OSAPI_GFX_BLIT1` (WEAVE-SPEC §6.9.1).
It is RUNCPM's `rcband.inc` shape - Set 68's own subject - with WEAVE's
inversion rule in place of RunCPM's attribute cursor, and WEAVE-SPEC §14's
whole grid pricing is computed from the constants Set 68 measured. Rule 4 says
measure before quoting, and rule 5 says keeping the SHAPE of an optimisation
is not keeping the optimisation. So this is the same loop, measured again, on
the same harness and in the same units.

**Harness**: `tests/weaveband/weavebandbench.asm`, `make weavebandbench`, run
under `qemu-system-i386 -icount shift=3`; one count is **0.359 ms of real XT**
(Part 4's conversion). Eight iterations a row. The line is 79 cells - CGA's
own `CW` (WEAVE-SPEC §7.1.1) and a framed 640-px window's whole content - and
the seed string is shaped like a GRID ROW (`  1 Item  3.5  #DIV0  22.75  -7`)
rather than prose, because that is the glyph mix the composer actually sees.

| row | counts (8 iters) | per call | XT |
|---|---|---|---|
| `FONT_RUN 79 aligned` | 558 | 69.75 | **25.0 ms** |
| `WG_BAND 79 plain` (compose only) | 262 | 32.75 | **11.76 ms** |
| `WG_BAND 79 inverted` (compose only) | 263 | 32.88 | **11.80 ms** |
| `BLIT1 632x8 stride 90` (emit only) | 45 | 5.63 | **2.02 ms** |
| `BAND 79 compose+blit` | 306 | 38.25 | **13.73 ms** |
| `BAND 8 = one grid column` | 50 | 6.25 | **2.24 ms** |
| `BAND 1 cell` | 24 | 3.00 | **1.08 ms** |
| `FONT_RUN 1 cell` | 24 | 3.00 | **1.08 ms** |

**The composer's own constants, solved from the 79-cell and 1-cell rows**:

```
per cell = (13.73 - 1.08) ms / 78 = 162 us
per call = 1.08 ms - 162 us       = 915 us
```

against **Set 68's 173 µs a cell and 860 µs a call**. Six per cent apart in
opposite directions on a harness whose own quantum is 0.359 ms - which is
within one count on the 1-cell row and is the answer this set was taken to
get. **WEAVE-SPEC §14's grid rows are Set 68's numbers, and they are quotable
for this composer too**: §14 prices a 79-cell row at 14.5 ms and this loop
measures 13.7.

**The inversion is free, and that was a claim until now.** WEAVE-SPEC §6.9.1
draws the selected cell and the whole column-header band INVERTED, and says
the inversion costs nothing because a cell's mask byte is `0xFF` or `0x00` and
the glyph is XOR-ed with it either way. Measured: 262 counts against 263 over
eight iterations of 79 cells - **0.6 µs a cell, 0.4%**, one count on the whole
row. A selection frame drawn with a second `gfx` call would have been ~756 µs.

**What this set does NOT say, and it is the interesting half.** The
`FONT_RUN 79` bar measures 25.0 ms here, where the field figure implies
~60–71 ms (CLAUDE.md's cost table: ~900 µs a glyph cell, ~71 ms for a 78-cell
row; §14 prices the row it replaces at ~60 ms). So the ratio this harness
prints - `FONT_RUN/BAND x100 = 182`, 1.8× - is a **floor** on the real one and
not a measurement of it. The reason is the harness rather than either loop:
Part 4's icount conversion is calibrated for straight-line 8086 work, and
`OSAPI_FONT_RUN`'s per-cell cost on a real 5150 is dominated by things icount
prices differently. Set 68 took the band constants on this same harness, which
is exactly why the band numbers agree to 6% and this one does not - and it is
why the composer's own constants are what §14 quotes, never the ratio.

**And the identity rows are the correctness half.** The bench draws the same
79-cell string three times: lettered by `OSAPI_FONT_RUN`, composed by
`wg_band` and blitted directly under it, and composed again with cells 12..20
inverted. The first two are pixel-identical on the glass and the third differs
in exactly those eight cells - which is the one thing a plain-text screendump
would never exercise, and the reason the bench draws a picture at all.


### Set 115 — the review's A/B: the three size passes and the stack rework, row for row, on both adapters (SPEC.md §5, §20, §11.96.16)

The code review that followed the size passes left two performance questions
open, both raised from reading the diff and neither measured: the drag
outline on VGA had become four `gfx_rect_setup`s where it was one GC arming
and four cores, and every X-slot API cell had become `push bp / mov bp /
jmp api_x` where it was a direct `call`. Rule 4 says measure before
redesigning, so this is `tests/gfxbench` on MartyPC, the kernel at the last
squash into `main` (`f6e00ac`, before size pass 1) against the branch at
`6336637` (every pass, the stack rework, SPEC.md §7.4 and the review's fixes),
one report each, same bench disk shape, `os8088_xt_vga` and
`os8088_5150_cga_gla`. The third VGA column is the branch with the pre-pass
VGA outline body put back (`vga_xor_rect_raw`, 304 bytes) — built and
measured to price the trade, and NOT shipped: docs/plans/LAST-DROP-PERF.md §4 is
the decision.

**The target machine is better off everywhere that matters.** On CGA the
fills are 13–22% faster (§39.25's whole-column store, §39.26's plane loop),
`GFX_PIXEL` −9%, the outline −7%, and the text rows 1–3% faster. Nothing on
CGA regressed by more than `WM_OBSCURED`'s +25% and `FONT_WIDTH`'s +3.5%, and
both are call-shaped rather than pixel-shaped (below).

**On VGA the outline was the one real regression, and it is ACCEPTED.**
`GFX_XOR_RECT 64x64` read **2,997 → 4,083 µs (+36%)** on the branch: the
strips walker draws an outline as four filled strips, which on 1bpp is what
`sw_xor_rect` always did and costs nothing, but on the planar card every
strip is a whole `gfx_rect_setup` (~1,236 cycles) for a rect one row or one
column deep. The pre-pass body — one `vga_set_xor`, two `vga_xor_hline`s, two
`vga_vline_core`s, one `vga_gc_reset` — was put back under `GFX_VGA` to price
the trade: **3,087 µs (+3.0% against the pre-pass figure, the X-cell's
share)**, 256x128 6,552 → 5,558, 256x1 1,068 → 881, for 304 bytes of
`kern_big` `.text` and one image rung, pixel-exact on the glass in five
outline shapes. And it was taken out again, because no current use of the
outline pays a frame for the difference: `ui_drag` is tick-paced and draws
exactly two a tick — +2.2 ms of a 55 ms tick that the owner could not see by
hand — the dock's focus mark is one rect per focus change, and the four
package callers of slot 0x0050 (Paint's rubber band and marquee, Solitaire's
drag outline, Cyclone's aiming box) are tick- or event-paced at one or two
rects each. That is
docs/plans/LAST-DROP-PERF.md §4's accounting, taken when the strips shipped; the
review's contribution is the body's own measured price beside it, so the day a
use for the outline arrives that is not one of these two, the answer is the
review's commit and 304 bytes rather than a rebuild.

**The X cell costs ~7–9 µs a call on VGA and is invisible on CGA.** Every
drawing slot whose body did not otherwise change moved by that much on VGA —
`GFX_PIXEL` +6.8 µs, `HLINE 8px` +8.5, `VLINE 8px` +10.6, `FILL 8x8` +8.4 —
which is the `push bp / mov bp,imm16 / jmp` plus `call bp / pop bp` against a
direct `call`, on the fetch floor. `GFX_PEN`, a cell that draws nothing, went
the other way (−1.7 µs), so it is not the far call itself. On CGA the same
rows are 9–20% FASTER because the renderer under them changed more than the
cell did. It is 1.4% of a pixel and 0.5% of a 64x64 fill; the six hottest
cells could be given per-slot stubs back for ~30 bytes, and this set records
the price rather than paying it.

**Two rows moved that nobody predicted.** `WM_OBSCURED` is **142 → 178 µs
(+25%) on both adapters**: the size pass factored the z-order search into
`wm_zabove`, which itself calls `wm_ptr2idx`, so a query that was one body
is now three call levels and a bounds check — ~36 µs on a call painters make
once a paint, not once a pixel, and `wm_zabove` serves five sites. Left as
it is, and priced here. `GFX_UNLOCK+LOCK pair` is **430 → 457 µs (+6%)**,
which is SPEC.md §7.4's work in `gfx_unlock` and the task-scoped
`[cur_barok]` test — 26 µs on a pair every callback takes, and the price of
a pointer that tracks the hand through disk I/O. `FONT_WIDTH 10` +3.5% is
the far entry (F-kernel-1).

**VGA, os8088_xt_vga**

| row (VGA, os8088_xt_vga) | pre-pass, us | branch, us | delta | restored, us | delta |
|---|---:|---:|---:|---:|---:|
| `GFX_PIXEL` | 485.93 | 492.74 | +1.40% | 492.70 | +1.39% |
| `GFX_HLINE 8px` | 492.49 | 501.01 | +1.73% | 501.09 | +1.75% |
| `GFX_HLINE 256px` | 614.96 | 634.45 | +3.17% | 634.45 | +3.17% |
| `GFX_VLINE 8px` | 589.24 | 599.86 | +1.80% | 599.88 | +1.81% |
| `GFX_VLINE 128px` | 2399.66 | 2410.24 | +0.44% | 2410.24 | +0.44% |
| `GFX_FILL 8x8` | 576.36 | 584.78 | +1.46% | 584.71 | +1.45% |
| `GFX_FILL 64x64` | 3868.52 | 3887.84 | +0.50% | 3887.91 | +0.50% |
| `GFX_FILL 64x64 clipped` | 4914.30 | 4990.74 | +1.56% | 4989.52 | +1.53% |
| `GFX_FILL 256x1` | 591.60 | 614.83 | +3.93% | 614.73 | +3.91% |
| `GFX_FILL 256x128` | 14000.46 | 14020.57 | +0.14% | 14020.43 | +0.14% |
| `GFX_FRAME 64x64` | 3916.47 | 3871.70 | -1.14% | 3871.42 | -1.15% |
| `GFX_FILL_GRAY 64x64` | 4266.55 | 4251.78 | -0.35% | 4250.87 | -0.37% |
| `GFX_FILL_PAT 64x64` | 5850.11 | 5834.57 | -0.27% | 5834.74 | -0.26% |
| `GFX_XOR_FILL 64x64` | 7040.73 | 7056.03 | +0.22% | 7056.52 | +0.22% |
| `GFX_XOR_RECT 64x64` | 2997.22 | 4083.39 | +36.24% | 3086.89 | +2.99% |
| `GFX_XOR_RECT 256x128` | 5469.99 | 6551.70 | +19.78% | 5557.99 | +1.61% |
| `GFX_XOR_RECT 256x1` | 833.21 | 1067.80 | +28.15% | 881.01 | +5.74% |
| `GFX_LINE steep thin` | 28338.29 | 28834.34 | +1.75% | 28834.44 | +1.75% |
| `GFX_LINE shallow thin` | 27748.96 | 28089.44 | +1.23% | 28089.96 | +1.23% |
| `GFX_LSTEP x8 (8 calls)` | 7611.04 | 7735.19 | +1.63% | 7735.04 | +1.63% |
| `GFX_LSTEPV x8 (1 call)` | 6650.37 | 6700.74 | +0.76% | 6700.55 | +0.75% |
| `GFX_BLIT1 128x128` | 12623.39 | 12622.79 | -0.00% | 12622.17 | -0.01% |
| `GFX_BLITP 64x64` | 38079.35 | 38087.31 | +0.02% | 38087.17 | +0.02% |
| `GFX_SCROLL 256x128` | 19193.69 | 19511.28 | +1.65% | 19510.07 | +1.65% |
| `FONT_CHAR one cell` | 643.95 | 628.76 | -2.36% | 628.82 | -2.35% |
| `FONT_STR 10 aligned` | 5992.41 | 5827.37 | -2.75% | 5827.23 | -2.76% |
| `PAIR 10 aligned` | 7024.95 | 6882.54 | -2.03% | 6881.84 | -2.04% |
| `FONT_RUN 10 aligned` | 3010.45 | 2997.18 | -0.44% | 2997.04 | -0.45% |
| `FONT_RUN 10 skewed` | 4997.52 | 4906.93 | -1.81% | 4906.86 | -1.81% |
| `FONT_WIDTH 10` | 218.35 | 226.09 | +3.54% | 226.10 | +3.55% |
| `GFX_PEN` | 56.83 | 55.09 | -3.06% | 55.09 | -3.06% |
| `WM_CONTENT` | 207.61 | 199.33 | -3.99% | 199.32 | -3.99% |
| `WM_GEOM` | 393.39 | 378.61 | -3.76% | 378.62 | -3.75% |
| `WM_OBSCURED` | 141.97 | 177.57 | +25.08% | 177.54 | +25.05% |
| `WM_CLIP_TEST` | 75.78 | 75.78 | +0.00% | 75.78 | +0.00% |
| `WM_CLIP_SET+CLEAR` | 845.14 | 870.58 | +3.01% | 870.55 | +3.01% |
| `GFX_UNLOCK+LOCK pair` | 430.50 | 456.70 | +6.09% | 456.72 | +6.09% |
| `WM_TITLE strip` | 25513.85 | 25421.87 | -0.36% | 25572.52 | +0.23% |

**CGA, os8088_5150_cga_gla**

| row (CGA, os8088_5150_cga_gla) | pre-pass, us | branch, us | delta |
|---|---:|---:|---:|
| `GFX_PIXEL` | 591.54 | 538.58 | -8.95% |
| `GFX_HLINE 8px` | 599.77 | 531.17 | -11.44% |
| `GFX_HLINE 256px` | 841.01 | 763.70 | -9.19% |
| `GFX_VLINE 8px` | 830.61 | 764.21 | -7.99% |
| `GFX_VLINE 128px` | 4903.78 | 4686.92 | -4.42% |
| `GFX_FILL 8x8` | 817.21 | 659.23 | -19.33% |
| `GFX_FILL 64x64` | 8089.89 | 6333.94 | -21.71% |
| `GFX_FILL 64x64 clipped` | 9136.65 | 7447.11 | -18.49% |
| `GFX_FILL 256x1` | 820.65 | 741.53 | -9.64% |
| `GFX_FILL 256x128` | 23951.08 | 20389.99 | -14.87% |
| `GFX_FRAME 64x64` | 6944.28 | 6346.19 | -8.61% |
| `GFX_FILL_GRAY 64x64` | 8081.55 | 6348.95 | -21.44% |
| `GFX_FILL_PAT 64x64` | 13496.86 | 13441.51 | -0.41% |
| `GFX_XOR_FILL 64x64` | 9265.02 | 9001.96 | -2.84% |
| `GFX_XOR_RECT 64x64` | 5142.58 | 4795.29 | -6.75% |
| `GFX_XOR_RECT 256x128` | 8645.97 | 8056.51 | -6.82% |
| `GFX_XOR_RECT 256x1` | 1172.95 | 1141.84 | -2.65% |
| `GFX_LINE steep thin` | 5364.22 | 5366.84 | +0.05% |
| `GFX_LINE shallow thin` | 4312.09 | 4326.62 | +0.34% |
| `GFX_LSTEP x8 (8 calls)` | 6213.19 | 6255.98 | +0.69% |
| `GFX_LSTEPV x8 (1 call)` | 5248.28 | 5248.28 | +0.00% |
| `GFX_BLIT1 128x128` | 15019.38 | 15017.77 | -0.01% |
| `GFX_BLITP 64x64` | 238.09 | 244.65 | +2.76% |
| `GFX_SCROLL 256x128` | 29998.16 | 30372.06 | +1.25% |
| `FONT_CHAR one cell` | 871.20 | 796.17 | -8.61% |
| `FONT_STR 10 aligned` | 8109.94 | 7486.39 | -7.69% |
| `PAIR 10 aligned` | 9816.17 | 8934.63 | -8.98% |
| `FONT_RUN 10 aligned` | 3257.41 | 3247.56 | -0.30% |
| `FONT_RUN 10 skewed` | 5327.59 | 5238.89 | -1.66% |
| `FONT_WIDTH 10` | 218.36 | 226.10 | +3.54% |
| `GFX_PEN` | 56.84 | 55.09 | -3.08% |
| `WM_CONTENT` | 207.62 | 199.32 | -4.00% |
| `WM_GEOM` | 393.39 | 378.62 | -3.75% |
| `WM_OBSCURED` | 141.98 | 177.57 | +25.07% |
| `WM_CLIP_TEST` | 75.78 | 75.78 | +0.00% |
| `WM_CLIP_SET+CLEAR` | 845.17 | 870.56 | +3.00% |
| `GFX_UNLOCK+LOCK pair` | 425.16 | 430.63 | +1.29% |
| `WM_TITLE strip` | 35751.87 | 32994.94 | -7.71% |

**Harness**: `build/bench360.img` from each tree, launched from a B: window,
Bench → Run, the report read back with `tools/os88flush.py`. The pre-pass tree
is `git archive f6e00ac` built in a scratch directory; the reports are one
run each, and the rows that did not change agree to 0.05%, which is the
harness checking itself. The menu click that starts the run is at x=150 on a
640-wide bar, not the 110 docs/TESTING.md quotes for `sysbench` — that lands
on the app-name menu for a package whose title is nine characters, and the
run silently never starts.

### Set 116 — Paint's one-bit canvas on a 1bpp adapter: where a repaint went, on both kernels — and what the `kern_small` body would buy, measured and refused (SPEC.md §5.4.2.5, §42.23.4, §42.26, §42.8.6.2)

| | |
|---|---|
| machine | **MartyPC**, `os8088_5150_herc_gla`, 4.77 MHz 8088, Hercules 720x348 |
| harness | breakpoints on Paint's own labels, cycle-exact (tests/tankperf.py's shape): `pt_paint` → `pt_fsbed` → `pt_draw_pal` → `pt_draw_dims` → `pt_draw_strip` → `.nosep` → `pt_blit_dmg` → `pt_marq` → `.out`, and `pt_undo_swap` → `pt_blit` → `.out`; a deterministic CS:IP sampler between two of them (advance 1,009 cycles, read CS:IP, bucket by the nearest preceding kernel or package label) |
| points | before `8fecf19`; after, the same tree with §5.4.2.5, §42.26 and §42.8.6.2. The `kern_small after` column is the variant body that was built for the measurement and NOT SHIPPED (§5.4.2.5) |
| kernels | `kern_big` with the shipped Paint; `kern_small` (`build/small360.img`) with the SAME Paint, which is a legal pairing (CLAUDE.md, "not a second ABI") and the one that shows the slot with no body |
| date | 2026-09-05 |

**The report was "Paint is slow to draw in 1bpp mode — initial draw, undo,
redo".** §42.23 had made the canvas one bit a pixel and `gfx_blit1` was the
path, so the first thing to find out was whether the band move was being
reached at all. It was, on one kernel, for pictures of one shape.

#### Where the initial paint of a fresh window went (kern_big, blank 448×258)

| stage | before | after | |
|---|---:|---:|---|
| `pt_fsbed` — the beds | 26.8 ms | 26.8 | two fills |
| `pt_draw_pal` — eight tool buttons | **201.3** | **111.0** | §42.26: a glyph was ~30 `gfx_hline`s, it is one `OSAPI_ICON_DRAW`; ~10 ms a draw and two fills a well are what is left |
| `pt_draw_dims` + the size boxes | 30.5 | 30.5 | |
| `pt_draw_strip` + the separator | 106.2 | 106.2 | ~35 small primitives; `sw_col.row` 9.6% of the whole paint is in here — the separator's 258 rows and every frame's two verticals. **The next item** |
| `pt_blit_dmg` — the canvas | 61.4 | 61.4 | a blank canvas is one `gfx_fill` (§42.15), 64.9% of it `sw_plane_op.irow` |
| **`pt_paint`** | **426.8** | **337.7** | |

The canvas was a seventh of a blank window's paint; the pictures nobody looks
at were half. The same eight buttons on `kern_small` (small Paint): 193.8 →
107.4.

#### Where a PICTURE's paint went — OS8088.GIF, 466×110, dithered (the benchmark the report named)

| | kern_big before | kern_big after | |
|---|---:|---:|---|
| the load (click → the picture's own paint begins) | 9.5 s | 9.5 s | §42.25's decoder; untouched |
| `pt_draw_pal` | 245.8 | 121.8 | |
| strip + separator | 119.1 | 119.1 | |
| **`pt_blit_dmg` — the canvas** | **809.4** | **36.6** | **22×** |
| **the picture's paint** | **1,202.0** | **306.5** | |
| **undo (Ctrl+Z, all 110 rows)** | **722.7** | **73.0** | the swap 68.7 → 43.1, the blit 654.0 → 29.8 |

466 is not a multiple of 8, and `pt_blit_1` rounded its width up to the byte
grid and gave the whole rect to the row loop when that reached past the
picture — so on the shipped kernel every full repaint of this picture went
through `pt_ex1` and `gfx_blit4`, and the sampler inside the blit read
**48.6% `pt_ex1.byte`** (the package expanding its own one-bit rows to
nibbles) and **35.8% `sw_blit_row.abyte`** (the kernel decoding them back).
Two passes over every pixel to reach a framebuffer that wanted the bytes as
they were. §5.4.2.5's tail mask is what makes the width exact.

#### ...and on kern_small, where NO canvas reaches the band move — measured with a body it does not ship

| | kern_small as shipped | kern_small WITH the body (not shipped) | kern_big after |
|---|---:|---:|---:|
| undo, 192 rows × 327 px of a 448×258 canvas: the swap | 155.0 | 93.6 | 95.1 |
| ...the blit | **1,309.3** | **55.3** | 55.8 |
| **the undo** | **1,464.3** | **148.9** | 151.0 |
| maximize (448 → 670 wide): the canvas | 1,368.0 | 113.9 | 111.8 (111.1 before: already the band move) |
| **the maximize** | **2,042.1** | **672.2** | 690.4 (813.3 before) |

`kern_small` carries the slot and a `stc`/`ret` stub, so the fallback is that
kernel's only path — for the very canvas §42.23 was built to give the 128 KB
machine. A body for it was built to take this column — the same source with
the pen, VGA and two-display arms compiled out — and it draws the same rows
in the same time as `kern_big`, **24× on the blit**, for `.text` +16, `.cold`
+403, **+419 bytes**, one `.cold` rung crossed, `KERN_SIZE` 80,896 → 81,408.
**It is not shipped**: the owner's decision is that `kern_small` may stay
slower here, SPEC.md §39.27.4's rule standing, and §5.4.2.5 keeps the bytes
and the 24× beside the stub for whoever decides otherwise. What shipped is
`kern_big`'s `.cold` **+38** for the tail mask, no rung crossed.

#### The undo's other half

The 192-row undo on `kern_big` was **211 ms** and 156 of them were
`pt_uswap_row` — 3,878 cycles a row to exchange 56 bytes with the undo image,
where the words themselves are ~2,400 of that. Eight blocks a row each with a
shift, two compares and a segment reload, and `pt_imark` once a row at 344,
was the 4bpp canvas's shape applied to seven-byte blocks. §42.8.6.2 walks
runs of saved blocks and marks once: **156 → 95 ms**, 2,360 a row; the undo
**211 → 151**. The tail test §5.4.2.5 adds to every row of the plain emit
reads here as the blit's 55.1 → 55.8 ms over 192 rows — ~17 clocks a row,
as priced.

#### What was NOT done, and what is next

- **The palette went on to be composed too** (SPEC.md §42.26.1), which is
  the follow-up this list asked for: a whole ROW of two buttons is one
  42-wide band, 24 drawing calls become 4, and `pt_draw_pal` reads **111.0 →
  33.0 ms** with a fresh window's paint **337.7 → 258.5**. A width of 42 is
  what §5.4.2.5's tail mask made expressible, so the two halves of this set
  are one change used twice.
- **The strip** is 106–124 ms of every full repaint and is now the largest
  furniture item: ~35 primitives, most of them frames and one-column fills
  that go through `sw_col` a row at a time. Composing it as a band (§5.9's
  shape) or cutting the call count is the next candidate; it is the same on
  both adapters and both kernels.
- **The resize a maximize or restore does** (`pt_track` → `pt_bands`,
  217–258 ms) was not sampled; it is not in the report's list.
- **`ICON_DRAW` at ~10 ms a 16×16** is more than Set 84's 6.7 for a 12×12
  would predict and is worth a look of its own; the palette's 111 ms is
  eight of them plus sixteen fills.
- **The load** (9.5 s for OS8088.GIF on a Hercules) is §42.25's and dwarfs
  every paint after it; it is not "the draw" and was left alone.


### Set 117 — Word's own dropdowns banked, and the italic run priced (SPEC.md §68.2.1, §5.3)

All on `os8088_5150_both_gla` — a cycle-accurate 4.77MHz 8088 — with
`WELCOME.DOC` open in Word's shipped window (content 600x136). Brackets are
entry-to-return, taken by arming an exec breakpoint on the entry and a second
on the near return address read off SS:SP. The counter is the MACHINE's, so a
PIT tick inside a bracket only ever makes a sample longer: repeats keep the
minimum.

**The dropdown.** Utilities, 9 items, panel 168x109 covering 80% of the
content height:

| | cycles | ms |
|---|---:|---:|
| open, `wd_mdraw` | 475,304 | 99.6 |
| close, `wd_mrepair` (before) | 2,488,591 | **521.4** |
| close, `wd_surest` (after) | 93,940 | **19.7** |
| bank, `wd_subank` (after, new) | 96,863 | 20.3 |

**26.5x on the close**; the round trip 621 -> 139.6 ms. The open is untouched
and is now the dominant term. `wd_mtrack` closes and reopens per title
crossed, so a File -> Help slide went ~4.97 s -> ~1.12 s.

Why the close was so much dearer than the open: `wd_mrepair` erases the
covered text rows at the FULL column width — all 600 px, not the panel's 168 —
and re-letters them at ~915 us a glyph cell, plus the ribbon and ruler strips
whole.

### Set 117.1 — …and the italic run is NOT the 4bpp disaster it reads like

`wd_drawrun`'s italic arm stages sheared kernel glyphs into a FOUR-bit buffer
(`WD_STG4`, stride = cells x 4 bytes) and puts them down with
`OSAPI_GFX_BLIT4` — one-bit data on a four-bit path, and it looks like an
obvious defect. A reading of the tree priced it at 1,797 cycles a coalesced
run (Set 107) x ~13 runs a cell, making a 7-cell run **37.7 ms**, and
proposed a 1bpp band conversion worth ~20x.

**Measured, it is 7.71 ms**, and the proposal is refused on that number:

| run | cycles (min) | ms | per cell |
|---|---:|---:|---:|
| 6 cells | 33,691 | 7.06 | 5,615 cy |
| 7 cells | 36,785 | 7.71 | 5,255 cy |

**~5,300-5,600 cycles a cell, ~1.15 ms** — against ~900 us for an ordinary
opaque `font_run` cell. Italic costs **1.28x** ordinary text, not 20x.

The derivation was wrong for a reason worth writing down: **`gfx_blit4` is not
a run-only primitive.** `vga12.inc` arms a per-PIXEL row decoder on both mono
adapters (`sw_pairbuild`) and §5.4.1.3's planar decoder on VGA, so the italic
blit never reaches the 1,797-cycles-a-run cell it was priced against. Set 107's
figure is real and describes a different path.

So the conversion buys ~1-2 ms on a realistic run, against a delicate change:
the kernel glyph row is 1 = INK and a screen band needs 1 = PAPER, so the
shear must run before a complement; the x must be a multiple of 8 or
`gfx_blit1_x` refuses (`test ax, 7`); and `gfx_blit1` is `stc`/`ret` on
`kern_small` (§5.4.2.5), so it needs the 4bpp path kept as a fallback. Not
worth it. **This is rule 4 of CLAUDE.md's performance section doing its job —
measure before redesigning — and the measurement is the whole finding.**

What IS true and unpriced here: `wd_itinit` builds a 3,040-byte 4bpp glyph
table into a 9KB claim whose information is one bit deep. It is built once and
cached (the brackets above include the call and are far below its cost), so it
is a MEMORY question and not a speed one; ~2.2 KB is available to whoever wants
it. The Show-all pilcrow is the same class — one `OSAPI_GFX_BLIT4` per mark for
a two-colour 8x8 stamp — and has not been bracketed.


### Set 117.2 — what a Word keystroke actually costs, and the document movers (SPEC.md §68.3.1)

Nobody had ever priced a Word keystroke: §68.6 declares the standing budget
"unchanged", and the ~2-cell figure in it is **Note Pad's** measurement,
inherited. These are Word's, on `os8088_5150_both_gla` with `WELCOME.DOC`
(1,524 chars) in the shipped window — `vrows` = 6.

**The caret is placed by CLICKING.** Writing `[wd_cur]` invalidates the
checkpoint (`[wd_ckok]`, §27.4) that lets pass 1 skip the rows above the
caret, so a poked index prices the slow path and calls it typing: 215 ms
against 140 for the same keystroke.

| keystroke | `wd_onkey` | of which `wd_walk` (pass 1) |
|---|---:|---:|
| printable, caret on row 1 | 205.6 ms | 149.2 ms (73%) |
| printable, caret on row 3 | 224.9 ms | 88.6 ms |
| Enter, caret on row 3 | 287.3 ms | 53.8 ms |

**A keystroke is four system ticks**, and the layout walk is most of it. The
walk is bounded by the VIEW and not the document (5 rows below the caret →
149 ms, 3 rows → 89 ms, ≈30 ms a row), so it is already doing the right thing;
it simply costs ~2,000 cycles a character across the many small near calls of
§27's "one walk, four questions". No single hot spot: `wd_wordfit` already
returns at once mid-word on `[wd_wstart]`, and `wd_ask` with every query
disabled is a compare and a return.

**The visual break was NOT engaged in any of this** — `[wd_bmode]` = 0 and
`wd_brkdraw` is never reached — because `wd_brktry` stands down on
`[wd_hasfmt]`, and `WELCOME.DOC` is formatted. That is §68.6's documented
degrade, not a defect, and it is why mid-document typing in a *formatted*
document pays a full reflow where Note Pad pays two cells. **Anyone wanting
the big win here is buying §68.6's height model, and inherits all three of its
degrades.**

**The movers** (§68.3.1), which is what was actually taken:

| | cycles a byte, both moves | each | 1,524-byte tail | at `WD_MAXKB` |
|---|---:|---:|---:|---:|
| `rep movsb` | 36.0 | 18.0 | 12.35 ms | ~232 ms |
| `rep movsw` | **26.6** | **13.3** | **9.31 ms** | **~171 ms** |

26% off, and the fixed part of `wd_ins` is unchanged at 3,734 cy (0.78 ms).
It is 1.5% of a keystroke on this document and ~15% at the ceiling: the move
is the whole cost of typing into the front of a long document, where the
redraw has already been taken away.

### Set 117.3 — where an Enter's 448 ms goes, and what a push takes off it (SPEC.md §27.4.5)

Set 117.2 priced an Enter at 287.3 ms with the caret on row 3 and left it
there. Taken again on row 1 it is **448.2 ms**, and the reason to take it a
third time was that `wd_walk`'s pass 1 was only 34.3 ms of it: **414 ms was
somewhere else, and the walk is where everyone looks.**

A TIMELINE settles it — one breakpoint per routine entry, the delta between
consecutive stops read as the work done in between. `os8088_5150_cga_gla`,
`WELCOME.DOC`, shipped window, `vrows` = 6, caret CLICKED on row 1:

| | before | after |
|---|---:|---:|
| `wd_onkey`, whole keystroke | 448.16 ms | **116.91 ms** |
| ...the same keystroke A/B'd on a QUIET machine | 410.7 ms | **71.9 ms** (5.71x) |
| the edit itself (`wd_selkill` → `wd_redraw`) | 9.7 ms | 9.8 ms |
| pass 1: rows laid out, drawing nothing | **7 rows, 165 ms** | **2 rows, 23 ms** |
| pass 2: rows laid out AND drawn | 6 rows, 189 ms | 2 rows, 55 ms |
| the push's own `OSAPI_GFX_SCROLL` | — | 17.1 ms |
| `wd_sbcheck` (the thumb) | 33.8 ms | 1.5 ms |

**The finding is that the two passes cost the same.** A full row of *layout*
was 19–43 ms with `[wd_draw]` clear — `wd_rflush` returns on its first compare
— so pass 1, which draws not one pixel, was 47% of the keystroke. That is the
half a `gfx_scroll` cannot touch and a BOUND can, which is why §27.4.5 is a
reconvergence test first and a blit second: the seed took pass 1 from row 0 to
the caret's row, and the early stop took it from the bottom of the view to the
split.

**Two numbers that were nearly a wrong design.** `[wd_hasfmt]` is 1 on
`WELCOME.DOC` and `[wd_hastab]` is 1 — the two flags `wd_brktry` and
`wd_append` both stand down on — so the obvious reading is that no
height-uniform trick is legal here. The banked ys say otherwise:
`wd_ryb` = [110, 118, 126, 134, 142, 150], a **uniform 8-pixel stride**. The
flags are document-wide and conservative; the rows on the glass are not. The
push therefore gates on neither and takes its delta from the **pen**, which is
right whatever the heights are — and is why it works on the one document
anybody actually opens, where §68.6's degrade had already made the visual
break worthless (Set 117.2).

**And one that was a wrong screen.** The first build scrolled the band to
`[wd_bot]` and read **429 differing bits against the reflow**, all of them in
`y` 158–161: the sliver below the last whole row, `ty` = 110 + 6 rows of 8 =
158, `bot` = 161. `wd_rflush` refuses to draw a row that would cross it, so
nothing erases what a scroll pushes into it — `wd_vshift`'s own comment,
one routine along, in a routine that did not call it. Cutting the band at the
last whole row's bottom is 0 differing bits, and `wd_rows`/`wd_ryb` then match
the reflow's entry for entry.

**Two more numbers, each of which changed the code.** The first build fired
one row LATE on every caret position tried, because the split compares against
`wd_rows[R−1]` and `wd_rstart` overwrote that entry a row earlier — it was
matching a row whose old and new entries happened to be equal, which is luck
and not a proof. A one-entry shadow fixed it and took two refusals to firings.
The second was the caret guard: a row of slack below `[wd_ckpr]` is the
conservative reading and cost a drawn row every time; `[wd_curseen]` is the
exact condition and is 133.3 → **116.9 ms**.

**And one that did not.** A stopwatch across `wd_onkey` read **412 ms in both
arms of the A/B** — the push doing nothing at all — until the machine was made
quiet first. `[wd_hdirty]` is set by every edit and cleared only by a walk that
reaches the note's end (§27.6), so after any editing the chunked row counter is
running on its own wake; a bracket between two breakpoints counts every cycle
the guest spends inside it, another task's included. `tests/wdenter.py` waits
the counter out before it times anything, and says why.

**And a third that was a wrong screen on the OTHER arm.** `[wd_eodel]` was
set for kind 5 before the arming rather than inside it, so an Enter the push
declined kept §27.4.3's early-out — whose test is about a row's own entry and
whose repair bumps indices where a shift was owed. A ten-scenario A/B caught
it as 6 to 53 differing bits on every row, including the ones the push never
took, which is what said the fault was in the arm with the feature *off*.

`.text` +369 bytes, `.bss` +10. `tests/wdenter.py` is the gate, and the
ten-scenario A/B that found two of these three is what it was cut from.

### Set 117.4 — one pass instead of two for a caret move (SPEC.md §27.4.6)

Set 117.3 found that Word's two layout passes cost about the same, and that
pass 1 draws nothing. This is that finding acted on, for the one kind of
redraw where the split buys nothing: a caret move reflows no text, so no row
changes height, so no band is erased before it is lettered — and with no fill
in the way a row can be drawn the moment its signature says it changed.

`os8088_5150_cga_gla`, `WELCOME.DOC`, shipped window, `vrows` = 6, caret
CLICKED, and the A/B is `wd_1pok` patched to `stc`/`ret` inside one boot on a
machine made quiet first:

| keystroke, from a fresh click | two passes | one |
|---|---:|---:|
| Right | 67.6 ms | **47.0 ms** (1.44x) |
| Right ×8 | 67.8 | **46.3** (1.46x) |
| Left off a row | 67.6 | **46.1** (1.47x) |
| Left | 107.7 | **81.9** (1.32x) |
| Down then Up | 127.0 | **102.1** (1.24x) |
| Right off a row | 163.7 | **132.1** (1.24x) |
| Home then End | 290.2 | **209.8** (1.38x) |
| Down ×7, scrolling the view | 321.2 | 337.3 (**0.95x**) |

**The last row is the honest one**: a caret move that scrolls is the case the
collapse cannot help, because `wd_seecaret` now runs *after* the drawing, so
the rows drawn before the scroll are drawn for nothing. It is 5% slower and
it is one keystroke in seven of a page.

**The trap is a level below the pixels and cost the first build 419 bits.**
`[wd_clip]` gates the **glyph store** as well as the drawing — the same three
tests at all three store sites, deliberately — so clipping the one pass to the
dirty range composed no cells at all for a row whose signature was not yet
known. `wd_rflush`'s delta then diffed a stale `wd_rbuf` against `wd_prow`,
found every cell changed, and re-lettered the whole row. On a centred title
that is 23 cells where the two-pass form drew 2, and the screen still read as
text.

**And a measurement trap that nearly became a bug report.** A ten-scenario A/B
run as two BOOTS, comparing whole framebuffers, read 6 and 15 bits apart on two
of them. The 15 was the **desktop clock**, which is outside the window and
which two boots do not agree on. The 6 survives banding to the window and is
still not the collapse: the same sequences read **0 against a full repaint in
both forms**, and the two boots' screens already differed by 31 bits before a
key was pressed. The reference is the full repaint taken inside one boot; a
cross-boot framebuffer diff is a signal, not a verdict.

`.text` +475 bytes for §27.4.5 and §27.4.6 together, `.bss` +13.
`tests/wdcaret.py` is the gate, and its leg A is the change itself: ONE
`wd_walk` in the keystroke, counted.

### Set 117.5 — a scroll UPWARD is priced, not refused (SPEC.md §27.7.2.2)

`os8088_5150_cga_gla`, `WELCOME.DOC`, shipped window, `vrows` = 6, `hasfmt` = 1,
one scroll-bar track click bracketed at `wd_onclick`:

| track click | before | now | what runs |
|---|---:|---:|---|
| below the thumb (down) | 251.3 ms | 252.3 ms | `wd_vshift` + `wd_shiftrows`, 5 rows |
| **above the thumb (up)** | **622.2 ms** | **307.6 ms** | was `wd_paint` + `wd_chrome` + 7 rows; now the blit, 2 walks, 8 rows |

The second walk is the price: `wd_upheight` lays out |d| rows to learn how far
the retained rows move. It buys the content fill and the whole of the chrome.

**Three defects on the way, all of them found on the glass and none by
reading**, and the third is the one worth remembering:

1. the formatted erase band was derived for one direction only — an up scroll
   vacates the TOP;
2. the <8px **sliver** below the last drawable row: a down scroll's vacated
   band covers it, an up scroll pushes pixels into it, and `wd_rflush` will
   never draw there again. **529 differing pixels**, four scanlines. The scan
   for the last drawable row then had to reject a bank outside the band — a
   slot never written reads 0, and 0 + `[wd_gh1]` is under `[wd_bot]`, so the
   first version filled from y = 8 to the foot of the window: **7,522 pixels**;
3. **the pricing walk banked `wd_rows`**, and `wd_shiftrows` reads exactly
   those entries as its source. The up blit's own screen was **perfect to the
   pixel** and the NEXT page down drew three rows of the wrong text. A gate
   that only ever compares what a scroll DRAWS cannot see this, which is what
   `tests/wdscroll.py` leg F is for.

**And a note on how it was found**, because two wrong diagnoses came first.
The failing comparison was a round trip - page down, page back, require the
same pixels - and both ends of it were suspect. Putting each end against a
FORCED repaint separately (`wd_upheight` patched to `stc`/`ret`) read *start
7522, end 0* in one line, which named the half that was wrong and turned the
next experiment into a two-armed one: page-downs after a repaint, 0 bits;
page-downs after an up-blit, 7522. A round trip says something is wrong. It
never says which end.

### Set 118 — PACCMAN's band composer, and the CGA row merge (SPEC.md §91)

`tests/pmcband/pmcbandbench.asm` `%include`s the **shipping**
`apps/paccman/pmcband.inc` and brackets each of its four entry points, the
three emits a band can go down through, and four whole bands. It is
`tests/rcbandbench.asm`'s shape and Set 65's lesson — *measure a band before
believing a per-cell guess* — and it is the only source of any microsecond in
SPEC.md §91 or `apps/paccman/README.md`.

**Harness**: `make pmcbandbench`, then
`make test TESTAPPS=build/pmcband.img QEMU="qemu-system-i386 -icount shift=3,sleep=off"`,
double-click Disk B and `PMCBBAND.O88`, press `R`. Counts are PIT ticks and
are converted at Part 4's **one count = 0.359 ms of real XT**; N = 8 per row,
except the three `TILE` rows, which run at `PB_N_TILE` = **256** — see below.
Two things a repeat of this needs to know. **The screen saver arms**: the
guest's clock runs ~22× real time under `-icount`, so five minutes of guest
idle is ~14 s of yours, and the saver then eats the first click of every
double-click. QEMU's monitor cannot write memory — add `-s` and poke
`[ss_idle]` and `[ss_mins]` to zero over the gdb stub, and **detach** (`D`),
because QEMU stops the machine the moment a gdb client attaches and a client
that walks away leaves every later screendump showing one frozen picture.
**And read the SECOND run**: the first run of a session prices `BLIT4` about
10% high and every other row within a count and a half. Runs 2 and 3 below
agree to the COUNT on all sixteen rows. The report is longer than the window
and does not auto-scroll: press `End`, or the four `BAND` rows and the two
`pb_recon` lines look like a bench that hung.

ONE RUN, the second of a session (see the warm-up note below), so a reader who
subtracts two of these rows gets the quantity the reconciliation row states:

| row | N | counts/op | real XT |
|---|---|---|---|
| `TILE` step 1 — one 8×8 tile into the packed band, 8 rows | 256 | 1.949 | 0.70 ms |
| `TILE` step 2 — the CGA layout SAMPLED, 4 rows | 256 | 1.164 | 0.42 ms |
| `TILE` step 2 MERGED — the shipping CGA arm | 256 | 1.520 | 0.55 ms |
| `PACK_PL` — one 8-row band → four bitplanes, 28 columns | 8 | 116.250 | **41.73 ms** |
| `PACK_1` — one 8-row band → 1bpp | 8 | 50.375 | 18.08 ms |
| `SPRITE` 16×8, even destination nibble, SAMPLED | 8 | 19.375 | 6.96 ms |
| `SPRITE` 16×8, odd nibble + flipx, SAMPLED | 8 | 20.375 | 7.31 ms |
| `SPRITE` 16×8, even nibble, MERGED | 8 | 23.125 | **8.30 ms** |
| `SPRITE` 16×8, odd nibble + flipx, MERGED | 8 | 24.375 | **8.75 ms** |
| `BLITP` 224×8, four planes | 8 | 20.500 | **7.36 ms** |
| `BLIT4` 224×8, packed | 8 | 134.625 | **48.33 ms** |
| `BLIT1` 224×8, 1bpp | 8 | 3.375 | 1.21 ms |
| `BAND colour` — 28 tiles + `PACK_PL` + `BLITP` | 8 | 193.875 | 69.60 ms |
| `BAND mono` — 28 tiles + `PACK_1` + `BLIT1` | 8 | 110.750 | 39.76 ms |
| `BAND cga` — 28 tiles step 2 + 4-row pack + 4-row `BLIT1`, SAMPLED | 8 | 62.375 | 22.39 ms |
| `BAND cga` — the same band MERGED | 8 | 72.875 | **26.16 ms** |

**The two 8-row `BAND` rows equal the sum of their parts to within 1.5%** —
28 × 1.949 + 116.250 + 20.500 = 191.3 against 193.875 measured, and
28 × 1.949 + 50.375 + 3.375 = 108.3 against 110.750 — which is what says the
rows above them measure what their labels claim. **The two CGA rows have
no measured parts**: their pack and their blit are 4-row emits and only the
8-row ones are rows of this table, so halving those is arithmetic and not
measurement, and it lands 5% low on each. What those two rows ARE checked
against is each other, by `pb_recon`: the merge's cost per band must be 28× its
cost per tile, and the bench prints both — 28 × 0.356 = **9.97 counts** against
a band A/B of **10.50** on the same run, **4.7% apart**.

**AND THAT CHECK EXISTS BECAUSE THE TWO ONCE DISAGREED BY 3×.** With the tile
rows at `PB_N` = 8 the merge measured 1.250 − 1.125 = 0.125 counts a tile —
**one PIT count spread over eight iterations, the instrument's floor** — while
the band A/B over the same 28 tiles measured 10.5. The band row was the
credible one; `PB_N_TILE` = 256 is the fix, and the tile figures above are the
re-take. The shipping merged tile is 1.520 counts, not 1.250: **+31% on a
tile**, not +11%.

**THE LEVER WORKS AND THE REPACK EATS IT.** `OSAPI_GFX_BLITP` puts a 224×8
band down in **7.36 ms** where `GFX_BLIT4` takes **48.33** — 6.6×, and at 224
pixels wide `BLIT4` always takes `kernel/vga12.inc`'s planar decoder, so that
ratio is the whole of the port's performance premise. But turning the packed
band into four planes costs **41.73 ms**, so a whole colour band is 69.60 ms
against the ~68.5 ms the same band costs composed and sent straight through
`BLIT4`: **a wash, and the win is spent before it is banked.** Composing
straight into planar on the colour path is the change that would bank it, and
it is a recorded follow-up rather than a wave-4 edit. The model the plan
started from was four times wrong in the other direction: `BLITP` priced from
Paint's 64×64 and 256×16 shapes (Set 107's neighbourhood, 756 µs a call +
114 µs a row-plane) predicts 4.4 ms for this band against the measured 7.36.

**The CGA row merge costs +16.8% of a band** — 22.39 ms to 26.16 — and that is
the number the look decision in SPEC.md §91 was taken on. It buys the arcade
font's horizontal middle strokes back on a 200-line screen, which the fixed
alternate-row sample drops with source row 3: `HIGH SCORE` read `IIIGII SCORC`
before it. Per tile it is **1.164 counts against 1.520**.

**And it reaches the SPRITE layer too, where sampling was taking the top and
bottom caps off Pac-Man's circle.** A `SPRITE 16×8` row goes from **2.422
counts to 2.891** even-nibble and **2.547 to 3.047** odd-nibble-plus-flipx —
**+20% on a row** — and the arm that does NOT merge pays **one test a source
byte**, +3.9% on the two sampled rows (18.5625/19.625 before it, 19.375/20.375
after), because one byte loop is cheaper in image than two are in time.
`PMC_T_SPRROW` is the mean of the two SAMPLED rows over their eight, **892 µs**,
and `PMC_T_SPRROWM` the mean of the two merged ones, **1,066 µs**; the two
cases differ by 5% and Pac-Man spends about half his frames at each.

On a whole CGA FRAME, which is what the look decision is written about,
`pmcuitest`'s `drive_cga_arms` prices both merges together at **+16.4% of a
full repaint and +7.5% of a play frame**. The repaint has no sprites in it — it
is the tile merge alone, 1,008 tiles — and a play frame is 46 tiles and 80
sprite rows, so most of its 8% is the sprite half.

**And one term here is NOT the bench's.** `game_tick()` is a C function and
this bench is a standalone assembly package that cannot call one, so
`tests/paccman.py` brackets it on MartyPC between `pmc_game_tick`'s entry and
the return address read off the stack there, taking the minimum of eleven
samples. Six runs across three profiles read 85,374 / 86,742 / 89,990 /
90,496 / 91,432 / 91,576 cycles — **17.9 to 19.2 ms of 4.77 MHz 8088**, and
18.6 ms is the term. A play frame carries three of them, which is why the
harness's play-frame row went from 131.2 ms with the sprite and logic terms
zeroed to **257.5 ms** with them in.

**What the whole thing adds up to, measured on the machine rather than
modelled**: `tests/paccman.py`'s one `bracket()` over both Pac-Men on the same
profile reads **PACCMAN.O88 at 2.18 fps against PACMAN.O88's 4.14** on
`os8088_xt_vga`, 2.94 against 18.21 on `os8088_5150_cga_gla`, and 2.62 against
16.71 on `os8088_5150_herc_gla`. The two draw different pictures — the arcade's
28×36 field against Roklan's 40×22 — so that is not a race between C and
assembly; it is the answer to "maybe this port is more performant on XTs",
which is **no**.

### Set 119 — CLEAR SKIES: the shared edge, the cull walk, and why a NOPed call lies (SPEC.md §88.4.2.1, §88.11.1, docs/plans/SKIES-FRAME-PLAN.md)

The question: `cs_wire` (SPEC.md §88.13.3) draws each edge of a solid ONCE
because two faces share it, and that was worth 284.7 → 167.5 ms on Mode X. The
FILL has the same redundancy — `cs_poly` traces all four edges of every front
face — so **is there an indexed-face-set win in the filled path too?**

**Harness**: `make skiesprobe` (SPEC.md §88.11.1) + `tests/skiescount.py`,
`os8088_5150_herc_gla`, mean of 12 exact frames with the `OSAPI_FSX_WAIT` out,
four arms per row interleaved 0-1-0-1 so drift cannot land on one of them.

**THE METHOD IS THE FIRST FINDING. Every term is priced by ADDING it, never by
removing it, so every arm draws the identical picture** — and that is not
fastidiousness, it is a factor of two. `tests/skiesperf.py` prices a stage by
NOPing its call, and **a NOPed call takes its consequences with it**: NOP
`cs_edge` and the chains keep their +big/−big, the polygon's rows are never
filled, and the reading is the tracing PLUS the fill it removed. On `city`
that is **17.50 ms removing against 8.47 adding**. A candidate sized against
the first number is sized against pixels it was never going to save.

So: `cs_edge` is idempotent (a chain takes the same value, `.both` takes
min/max), and the arm runs it **twice** per edge — the frame's difference over
the trace count is one trace, exactly. The dedup test is priced by an arm that
*skips* it. The copy is `rep movsw`'d **into scratch** in front of the trace it
would replace. The face preamble is repeated into scratch likewise.

**THE SECOND FINDING IS THE SCENE.** SPEC.md §88.12's `runway`, `city` and
`tower` hold a distant skyline that is LOD-boxed (§88.5.4) and contributes no
faces; what covers the view there is the one-face FLAT models. They are the
wrong scenes for a question about building faces, and they understate it
fourfold. `dflevel`, `dfangled` and `dfsquare` stand among La Défense's six
110 m towers at ~950 m, and the discriminator is the **pitch**: eye above the
roofs and a box shows two walls AND a roof — three faces at three shared edges
of twelve — eye below and it shows two walls sharing one of eight. The
textbook 3/12 and 1/8, landing on the glass at **25.0%, 23.2% and 11.1%**.

| per frame | runway | city | tower | dflevel | dfangled | dfsquare |
|---|---|---|---|---|---|---|
| frame (probe build) | 172.19 ms | 178.18 | 195.59 | 231.4 | 255.28 | 248.7 |
| eye vs. the roofs | — | — | — | below | above | above |
| objects in the frame | 7 | 13 | 11 | 7 | 7 | 7 |
| faces walked | 9.0 | 15.8 | 14.6 | 28.1 | 28.1 | 28.1 |
| …back-culled | 3.4 (38%) | 4.5 (29%) | 5.6 (38%) | 16.9 (60%) | 11.2 (40%) | 11.2 (40%) |
| edge traces | 20.2 | 31.5 | 27.0 | 40.5 | 63.0 | 67.5 |
| …duplicates | 1.1 (5.6%) | 4.5 (14.3%) | 3.4 (12.5%) | 4.5 (11.1%) | 14.6 (23.2%) | 16.9 (25.0%) |
| rows a trace | 10.2 | 6.6 | 5.9 | 26.7 | 17.3 | 16.8 |
| **one trace** | 1,352 cy | 1,285 | 1,119 | 2,866 | 2,121 | 1,902 |
| **all the tracing there is** | 5.74 ms (3.3%) | 8.47 (4.7%) | 6.33 (3.2%) | 24.24 (10.5%) | 28.00 (11.0%) | 26.85 (10.8%) |
| **the duplicates — the prize** | 0.32 ms (0.19%) | 1.21 (0.68%) | 0.78 (0.40%) | 2.69 (1.16%) | 6.50 (2.55%) | 6.71 (2.69%) |
| the dedup test, per edge | 295 cy | 490 | 477 | 481 | 496 | 501 |
| …per frame | 1.33 ms | 3.17 | 2.72 | 4.05 | 6.55 | 7.11 |
| the copy, per frame | 0.10 ms | 0.30 | 0.16 | 1.37 | 1.71 | 2.02 |
| **NET at runtime** | **−1.12 ms** | **−2.26** | **−2.10** | **−2.73** | **−1.76** | **−2.42** |
| **NET, topology precomputed** | −0.02% | +0.29% | +0.14% | +0.35% | **+1.56%** | **+1.54%** |
| a face's preamble | — | 1,326 cy | — | 1,402 | 1,380 | 1,376 |
| **the back-culled faces cost** | — | **1.25 ms (0.70%)** | — | **4.96 (2.14%)** | **3.25 (1.27%)** | **3.24 (1.30%)** |

**A runtime dedup is a LOSS on every one of the six**, and it is not close: the
test is 295–501 cycles paid on 20–68 edges to save on 1–17. Precompute the
topology per model — a flag beside each face index, ~60 cycles — and the
ceiling is **+1.56% of a frame** in the view it is best in and under +0.35% on
four of the six, for a topology byte per face-edge over 122 models in a
package that has already met `APP_MAX_SIZE` at a merge.

**Why §88.13.3's version was worth 117 ms and this one is worth four, in one
sentence: in WIREFRAME the duplicate is duplicate PIXELS, and in a FILL it is
duplicate BOOKKEEPING.** The second `cs_seg` re-walks a span doing a
read-modify-write per pixel over a line already on the glass. The second
`cs_edge` refills a span TABLE — two front faces fill two different interiors,
`cs_polyrows_herc` lays a row as two masked end bytes and a `rep stosw`
between into the SHADOW, and `cs_blit` carries it to the card once. **The shape
of a redundancy says nothing about its price.**

**AND THE CULL WALK IS THE BETTER CANDIDATE, which is what the last two rows
are for.** `cs_faces` decides a face is back-facing from the signed area of its
PROJECTED points (§88.5.10), so a culled face has already been gathered by
index into `cs_pv` and paid the two `imul`s: **1,326–1,402 cycles, and 29–60%
of walked faces are culled.** On `dflevel` — level flight among buildings,
which is the ordinary case, where a box shows two of its five faces — that is
**4.96 ms, 2.14% of the frame**, and it needs no per-model data at all. It is
also the exact complement of the dedup: `dflevel` is where the dedup is worth
least (0.35%) and this is worth most. docs/plans/SKIES-FRAME-PLAN.md §3 is the
design; the figure is a **lower bound**, the arm repeating the gather and the
cross but not the `.cnt` in front of them.

Two readings that outlive the question:

1. **A trace is nearly all fixed cost where the polygons are small** — 6.6
   rows an edge on `city` at 1,285 cycles — and the rows only start to matter
   in a building view (26.7 rows at 2,866). A scheme that shares ROWS is
   sharing the part that was never the expense in half the frames measured.
2. **The vertex pipeline is already an indexed face set**: `cs_projall`
   transforms and projects each vertex once per object and every face reads it
   by index, so the nine multiplies a vertex — the part worth sharing — is
   shared already. What is left unshared is scan conversion, and that is
   3.2–11.0% of a frame in total.

### Set 120 — CLEAR SKIES: the back-face cull moved in front of the projection, and the wireframe's per-pixel write priced (SPEC.md §88.5.12, §88.4.3.1, docs/plans/SKIES-FRAME-PLAN.md)

Set 119's two leftovers, both measured with `make skiesprobe` +
`tests/skiescount.py` on `os8088_5150_herc_gla`, means of 12 exact frames with
the `OSAPI_FSX_WAIT` out, arms interleaved.

**THE CULL.** `cs_faces` decides a face is back-facing from the signed area of
its PROJECTED points (§88.5.10), so a culled face has already been counted
against the near and side planes, gathered by index into `cs_pv` and paid two
`imul`s — **1,326–1,478 cycles, and 29–60% of walked faces are culled.**
`cs_axcull` (§88.5.12) decides it first and with **no multiply at all**: a
stack's side face is an axis-aligned plane in WORLD space when its level pair
is untapered, so the test is one compare against the eye's own world position,
and `cs_scale` already has that offset because it is the input to the rotation
(`dot(M x̂, M d) = d.x` for orthonormal M). 143 bytes.

`[cs_axoff]` is the A/B — one image, one speed, the cull acting or computing
and not acting:

| | runway | city | tower | dflevel | dfangled | dfsquare |
|---|---|---|---|---|---|---|
| the winding alone | 176.08 ms | 181.20 | 204.76 | 236.69 | 260.35 | 253.76 |
| `cs_axcull` on | 175.05 | 180.55 | 204.12 | **231.05** | **256.64** | **250.09** |
| | −0.58% | −0.35% | −0.32% | **−2.38%** | **−1.43%** | **−1.45%** |
| faces walked, off → on | 112→70 | 196→168 | 182→154 | 350→140 | 350→210 | 350→210 |

**`dflevel` — level flight among buildings, where a box shows two of its five
faces — walks 140 faces where it walked 350, and the winding is left with
nothing to cull at all.**

**THE WIREFRAME'S PIXEL.** `cs_dblplot` prices one `or [es:di], al` by doing it
twice (`or` is idempotent, so the picture is identical):

| per frame, wire | dfangled | tower |
|---|---|---|
| segments: shallow per-pixel / SLICED / steep / vertical | 9.0 / 23.6 / 7.9 / 6.8 | 8.6 / 21.6 / 9.4 / 7.9 |
| pixels plotted (shallow / steep / vertical) | 861 (188/327/345) | 601 (133/226/242) |
| **one plot** | **14.5 cy** | **14.2 cy** |
| **every plot in the frame** | 2.62 ms (1.5%) | 1.79 ms (0.9%) |
| **plots a byte accumulator could merge** | 0.37 ms (0.21%) | 0.16 ms (0.08%) |

**The write is 14 cycles of a steep pixel's ~85**, 78% of the pixels are steep
or vertical and 80 bytes apart so nothing can merge, and above six pixels a row
the slice already lays runs. §88.13.3's dedup was worth 16.7 ms because it
removed whole SEGMENTS — ~2,400 cycles each — and because that figure is Mode
X, where a pixel is an `out` and a store.

**THREE THINGS THE VERIFICATION COST, and they are the value of this set.**

1. **`cs_axcull` must preserve SI.** The caller falls through to `.cnt`, which
   walks the face's indices with `lodsb` from the SI it already has, where
   `.plain` reloads it. Invisible on every WHOLE object (§88.3.2) and wrong on
   every other: one building drawn wrong in a 32×6 patch. **The verdict audit
   could not see it** — both tests agreed about the face and its indices were
   then read from the wrong place. The framebuffer A/B found it.
2. **…and a framebuffer A/B of this program cannot CERTIFY.** Two arms
   byte-identical in behaviour and speed differ in **2 runs of 6, by 865 and
   896 pixels**, in a band along the horizon, with the scene pinned and the
   world paused. Four fixes were tried (capture at a breakpoint, count guest
   frames, pin the nine flight-state words the position does not, re-pin every
   frame at the breakpoint) and none removed it. The gate is the VERDICT AUDIT
   instead — the new test's answer against the old one, face by face on the
   guest — which reads 0 disagreements over 12 scene-and-fill configurations.
3. **An A/B that can silently measure NOTHING needs an arm check.** Package bss
   is zeroed, `cs_axmask` defaulted to 0, `and dl, [cs_axmask]` cleared every
   axis bit, and the cull was inert in BOTH arms: six scenes read a tidy
   +0.06%, and the timings looked entirely reasonable. What caught it was
   printing the counters of what each arm actually did beside the milliseconds.

### Set 121 — `font_run`'s VGA fast path covers 57% of the colour pairs, and no row in the tree drew one of the other 43% (SPEC.md §6.1.10.1)

| | |
|---|---:|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapters | `os8088_xt_vga` (mode 12h) and `os8088_5150_herc_gla` (720×348) |
| harness | `tests/gfxbench`, report read back with `tools/os88flush.py` |
| date | 2026-09-08 |

Raised by an agent writing a game, reporting an attract line falling to
`gfx_fill` + `font_str` on VGA — the pair §6.1 exists to replace — and asking
whether §6.1.10 had regressed. **It had not**: `.plno` is byte-identical to the
commit that introduced it (#116). What is true is narrower and was never
written down for callers.

#### The measurement

Two rows added, the same string, length and place as `FONT_RUN 10 aligned` and
differing only in the pen — the construction §6.1.12's disabled row already
uses, and for the same reason.

| row | VGA | Hercules |
|---|---:|---:|
| `FONT_RUN 10 aligned` — `CBLACK` on `CWHITE` (subset) | **2,997.88 µs** | 3,179.19 |
| `FONT_RUN 10 coloured` — `CYELLOW` on `CBLUE` (shares no plane) | **7,200.25** | **3,178.70** |
| `PAIR 10 coloured` — the same two colours written by hand | 6,882.19 | 8,654.36 |
| `FONT_RUN 10 aligned` re-run, same session *(instrument control)* | 2,997.18 | 3,180.03 |

**2.40× on VGA.** The instrument repeats to **0.023% (VGA) / 0.026% (Hercules)**
within a session, so the gap is four orders of magnitude outside noise. And the
sharpest number is the one Set 76 already taught us to look for: the coloured
run is **4.6% SLOWER than the hand-written pair** at those colours (7,200.25
against 6,882.19) — the pair, plus the cost of deciding not to take a fast path
that does not cover this pen. Set 76 measured the identical shape at 3.3% when
the fast path covered *no* VGA pen at all.

**The Hercules column is the control and it is flat**: 3,179.19 against
3,178.70, **0.015% apart** — inside the instrument's own repeatability.
`font_ink` reduces either pair to 00/FF before the mono prologue runs, so the
pen cannot reach that path, and the divergence is therefore VGA's alone rather
than anything about the two strings. `PAIR 10 aligned` and `PAIR 10 coloured`
read **identically** on VGA (6,882.19 both), which is the second control:
`gfx_fill` + `font_str` does not care what the colours are, so the whole of the
VGA movement is `font_run`'s own gate.

Cross-check against the record: this session's Hercules `whole page of rows`
reads **494,331.49 µs** against Set 76's **494,331** — the same instrument,
three tree-months apart.

#### Why it was invisible

- **Every `FONT_RUN` row in `tests/gfxbench` drew `CBLACK` on `CWHITE`** — a
  subset pair, always the fast path.
- **All 42 statically-resolvable `OSAPI_FONT_RUN` call sites in `apps/` are
  subset pairs.** (98 sites total; 56 take their colours from a variable and
  cannot be ruled out by reading.) Nothing shipped has ever taken `.plno`.

So the fall-back had no witness in the tree — which is *exactly* the sentence
§6.1.12's disabled row is already there to stop being true, one pen along.
**The lesson is the one that keeps recurring in this file: a fast path with a
predicate needs a row on BOTH sides of the predicate, not a row on the side the
kernel happens to use.** A census over the kernel's own pens sized the omission
correctly and then got quoted as the exposure; the callers it did not count are
the packages.

#### What a caller needs to know, and what it costs

The rule is a subset test on the plane bits, and its useful corollary is free:
**if either colour is `CBLACK` or `CWHITE`, the pair always takes the fast
path** (`0 ⊆ x`, `x ⊆ 15`). 146 of 256 ordered pairs are fast; the 110 that are
not all have two "mixed" colours. A game wanting yellow letters gets the single
store on black paper and the pair on blue.

Not proposed here: the `Map Mask` second pass §6.1.10 left out. It is still two
passes over the run, so against a 6,882 µs pair it would buy something well
short of the 2.40× the subset pairs get, and the honest first move is that
packages can have the fast path today for nothing by picking the pen.

#### …and the pen was not the reporter's problem: the follow-up rows

The report that raised this was **coloured text on a BLACK background**, and
`bg = 0` makes `B` empty for every ink: **colour on black is always a subset
pair and always takes the single store.** So `.plno` is not that bug, and the
next candidate was the phase. Two more rows, 19 cells — an attract line's
length — at `CYELLOW` on `CBLACK`:

| VGA row | measured | vs aligned |
|---|---:|---:|
| `FONT_RUN 19 col/blk` — aligned | **4,891.29 µs** | — |
| `FONT_RUN 19 col/blk +5` — off the byte grid (§6.1.11) | **7,832.39 µs** | **1.60×** |

**§6.1.11 costs 1.60× and not an order of magnitude**, which is what its own
arithmetic predicts: a run of `n` cells off the grid is `n−1` whole stores plus
**2 merges**, not `4n` accesses, and the two edge bytes are stashed and written
by two column passes with the Bit Mask set once rather than per row.

The aligned row is also the **cross-check that the pen is on the fast path**:
the cost model fitted to the `CBLACK`-on-`CWHITE` rows — 898.8 µs fixed plus
209.9 µs a cell — predicts **4,887 µs** for 19 cells and the machine reads
**4,891.29**, 0.09% out. A run that had fallen to `.slow` would read ~13,700.

**So neither the pen nor the phase explains a reported 176 ms for 19
characters**: that is **36× the aligned run and 22× the unaligned one**, or
9.26 ms a character against a `FONT_CHAR one cell` of 629 µs — about fifteen
primitive calls per character. The cost is above `font_run`, not inside it.
Three things to rule out in that order, all of which have produced a number
of this shape before: **a measurement taken under QEMU** (Part 3 — the µs
column there is host speed and means nothing); **the line being redrawn per
frame** and the span covering tens of frames; and **a per-character call**,
which pays the 899 µs fixed part of a run nineteen times instead of once.

### Set 122 — CLEAR SKIES IN FLIGHT: five moving profiles, every stage bracketed (SPEC.md §88.12.1)

Everything in Set 119, Set 120 and SPEC.md §88.12 is a PINNED frame — the
aeroplane parked, the world paused — which is what makes those A/Bs exact and
what means none of them has ever measured a frame that had to step the flight
model, redraw a panel field that changed, or refill a horizon that had rolled.
This set flies.

**Harness**: `tests/skiesprof.py`, `os8088_5150_herc_gla`, 24 flown frames a
profile, tier 3. A profile pokes a starting state, sets the throttle and lets
go; nothing is pinned after that except a held bank, where the profile says so.
Every stage is bracketed **at its call site** — a breakpoint on the `call` and
another on the instruction after it — so a stage's cost is one subtraction of
the emulator's cycle counter and no arm is compared with another. A stopped
guest burns no cycles, so `os88marty.bp_trace`'s pump is free to the
measurement. The brackets nest, so the walk keeps a stack and an EXCLUSIVE
cost is the inclusive one less the brackets inside it.

**The unaccounted line is 0.07–0.13 ms, 0.0–0.1%, on all five.** That is what
says these are the frame and not a sample of it.

The view is the one asked for: over the Champ de Mars heading north-east —
**three solids drawing polygons, two box impostors (§88.5.4), five FLAT ground
models** (the Seine, the axis road) — a dozen objects.

| 24 frames each | descend | climb | cruise | bank | turnhold |
|---|---|---|---|---|---|
| | −12° nose down, 600 m | rotating off Issy, full throttle | level, 300 m | 45° RELEASED, decaying | 45° HELD |
| **frame** | **124.7 ms** | **152.8** | **164.5** | **238.9** | **282.8** |
| fps | 8.02 | 6.54 | 6.08 | 4.19 | 3.54 |
| spread | 16% | 17% | 4% | **71%** | 17% |
| `cs_input` | 0.59 | 0.59 | 0.59 | 0.59 | 0.69 |
| `cs_stick` ×ticks | 1.29 | 1.51 | 1.63 | 1.60 | 1.68 |
| `cs_step` ×ticks | 8.06 | 9.61 | 10.17 | 10.20 | 10.45 |
| `cs_r_begin` + `cs_matrix` | 1.8 | 1.9 | 1.85 | 1.9 | 1.85 |
| `cs_skyground` | 8.55 | 9.28 | 8.76 | 30.33 | **47.77** |
| `cs_scene` | 88.72 | 116.58 | 128.42 | 143.48 | 178.72 |
| …`cs_consider` (47 objects) | 11.18 | 9.90 | 17.27 | 18.18 | 19.02 |
| …`cs_drawobj` (n) | 74.83 (10) | 102.28 (7) | 108.28 (11) | 122.12 (14) | 156.22 (17) |
| `cs_panel` | 4.87 | 5.04 | 3.57 | **20.61** | 5.02 |
| `cs_blit` | 10.30 | 9.90 | 9.01 | 29.62 | **36.13** |

Inside `cs_drawobj`, inclusive, level (`cruise`):

| | ms | % frame | calls |
|---|---|---|---|
| `cs_faces` | 33.94 | 20.6% | 8 |
| …`cs_poly` | 21.72 | 13.2% | 9.8 |
| …… `cs_edge` | 6.83 | 4.2% | 28 |
| …`cs_fclip` | 4.39 | 2.7% | 1 |
| …`cs_axcull` | 1.21 | 0.7% | 14 |
| `cs_edges` | 17.46 | 10.6% | 6 |
| …`cs_seg` | 11.30 | 6.9% | 37 |
| `cs_projall` | 18.02 | 11.0% | 8 |
| `cs_scale` | 10.19 | 6.2% | 11.2 |
| `cs_flatverts` | 10.03 | 6.1% | 5 |
| `cs_stackverts` | 7.36 | 4.5% | 3 |
| `cs_boxlod` (the impostors) | 3.25 | 2.0% | 2 |
| `cs_markrows` | 2.01 | 1.2% | 7 |

**A BANKED TURN IS 1.7 TIMES A LEVEL ONE and almost none of it is the
objects.** §88.3.1's own sentence is what does it — a rolled horizon is
refilled EVERY ROW WHOLE — so `cs_skyground` goes **8.76 → 47.77 ms (5.5×)**
and `cs_blit`, which then has every row to carry, **9.01 → 36.13 (4.0×)**.
Together **75.9 ms of a 282.8 ms frame, 26.8%, against 17.8 ms and 10.8%
level.** That is the largest single lever this project has not taken.

**The RELEASED bank walks the cost down inside one trace**, roll +42.6° → 0.0°:

| frame | roll | total | skyground | blit | panel | scene | faces | poly | markrows |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 45° | 302.4 | 47.9 | 40.9 | 41.0 | 157.8 | 66.7 | 54.0 | 10.4 |
| 4 | ~40° | 313.9 | 47.9 | 39.9 | 40.9 | 169.2 | 59.1 | 45.1 | 7.9 |
| 8 | ~33° | 304.0 | 43.4 | 40.8 | 44.7 | 159.1 | 45.8 | 33.8 | 7.0 |
| 10 | ~30° | 250.1 | 38.7 | 38.0 | **2.4** | 156.2 | 43.4 | 31.4 | 6.4 |
| 14 | ~20° | 215.6 | 23.1 | 30.4 | 2.4 | 145.0 | 41.2 | 29.2 | 3.9 |
| 18 | ~9° | 165.4 | 10.0 | 15.4 | 2.4 | 122.9 | 40.0 | 25.7 | 2.2 |
| 22 | ~0° | 150.0 | 9.0 | 9.9 | 2.4 | 116.1 | 37.1 | 25.1 | 2.1 |

**THE PANEL'S CLIFF AT FRAME 10 — 44.7 ms to 2.4 — IS THE ADI, and it is the
one thing on this page a still frame cannot show.** §88.9's items are redrawn
when the value they show has changed, so the attitude indicator costs **41 ms
a frame, 14% of a banked one**, for exactly as long as the roll keeps moving
and nothing once it settles. It is why the HELD bank is *cheaper in the panel
than the released one* — 5.02 against 20.61 — while being dearer everywhere
else: a held attitude does not change, so the ADI stops redrawing.

**Three more things no pinned frame charges for:**

1. **The flight model is 6.2% of a level frame** — `cs_step` three times a
   frame, one per tick, 10.17 ms. §88.12's table charges it nothing because
   the world was paused there.
2. **`cs_fclip` is 10.91 ms in the CLIMB** against 4.39 level, 7.1% of that
   frame over 1.8 calls. On the runway the strip crosses both side planes at
   its near end, which is §88.5.7's own worst case measured in flight.
3. **`cs_consider` is 9.9–19.0 ms and never less than 6.5%** — 47 objects
   considered every frame to draw 7 to 17. It is the largest single stage
   after the drawing itself, and it grows with the bank because the cone
   opens (§88.5.1).

**Where the levers are, ranked by what a frame would give back:**

| | level | banked | note |
|---|---|---|---|
| the rolled-horizon refill + its blit | 17.8 ms | **75.9 ms** | §88.3.1; nothing has been tried |
| the ADI while the attitude moves | 0 | **41 ms** | one panel item, §88.9.2 |
| the cull over 47 objects | 17.3 | 19.0 | §88.5.2's skips already cut it |
| `cs_faces` inclusive | 33.9 | 73.8 | Set 120 took the back faces out |
| `cs_edges`/`cs_seg` outlines | 17.5 | 13.7 | §88.4.7's size test governs |
| the flight model | 10.2 | 10.2 | fixed per tick, not per pixel |

### Set 123 — CLEAR SKIES: the ADI's erase, and what F6's four modes cost (SPEC.md §88.9.2.5)

Set 122 found the attitude indicator at **41 ms a frame, 14% of a banked one**,
for as long as the roll keeps moving. This is where that goes and what the
four modes `F6` cycled are worth. (`Fast` won and shipped; see the note
below the table.)

**Harness**: `tests/skiesprof.py --tier 4 --profile rollsweep --adi <mode>`,
`os8088_5150_herc_gla`, 20 flown frames. `rollsweep` drives the bank **2° a
frame** so the ADI's key (§88.9.2 — the top bytes of roll and pitch) changes
every frame; `bank` only passes through that state and its 71% frame spread
swamps the comparison.

**Where the ADI's time is**, bracketed inside `cs_d_adi` on `bank`:

| | per frame | of the ADI |
|---|---|---|
| `cs_adwin` — the erase | **20.45 ms** | **90%** |
| …`cs_elhw`, the half-width a row | 10.52 | of which `cs_isqrt` **7.08** |
| …`cs_prect`, the row itself | 8.23 | |
| the chord + the aeroplane, four `cs_seg` | 2.25 | 10% |

**It is not the line — it is the erase, and half the erase is a SQUARE ROOT A
ROW.** The glass is a filled ellipse and `cs_elhw` takes `sqrt(ry² − dy²)`
per row, on every redraw, for a radius that cannot change in flight: 35 roots
a redraw for 35 answers that were the same last frame.

| `F6` mode | `cs_panel` mean | worst frame | the erase PER REDRAW |
|---|---|---|---|
| `Full` — as shipped | 22.43 ms | 44.88 | **30.8 ms** |
| `Fast` — the table | 15.84 | 33.41 | **14.6 ms** |
| `Small` — `Fast` + a half-radius glass | 9.06 | 20.99 | **7.5 ms** |
| `Off` | 4.28 | 8.31 | 0 |

**`Fast` halves the erase for the IDENTICAL picture** — 0 differing pixels of
5,040 over the instrument's own box. +254 bytes of image, of which 82 are the
table.

**`Fast` is what ships, and `F6` is gone** — the ladder was the instrument
that took this table and it has answered. Removing it and the three other
modes gave **107 bytes** back (§88.9.2.5).

**Three things about measuring this that cost time:**

1. **The frame MEAN is the wrong comparison.** A roll sweep changes what is in
   the view, so `Small` reads a 161.8 ms frame against `Full`'s 254.6 for
   reasons that have nothing to do with the instrument. Compare `cs_panel`, or
   the erase per redraw.
2. **A pixel comparison needs the world PAUSED.** The ADI redraws when its key
   changes, so with the model running the roll has moved on by the time it
   draws and two shots of the SAME mode differ by 74 pixels. Paused, the poked
   attitude is the one it draws and `Full` against `Fast` is 0.
3. **The first `F6` after the bracket opens is swallowed**, so a script that
   steps the ladder has to settle first and then check it arrived — the mode
   byte is readable, so check it rather than counting presses.

### Set 124 — CLEAR SKIES: the rolled horizon's span, and why the SAME code costs three times more inline (SPEC.md §88.3.1.1)

`tests/skiesprof.py`, MartyPC, `os8088_5150_herc_gla`, the game's view 400×112
and so 50 bytes wide on Hercules. Twenty flown frames of `turnhold` — a 45°
bank HELD, so every row of the view is a split row for the whole run — and of
`bank`, which decays out of one. Each stage is bracketed at its call site, so
the numbers are one subtraction of the emulator's cycle counter and no arm is
compared with another.

**What a split row cost.** The band gave every split row `cs_fullspan`, so it
was refilled AND carried whole:

| | split rows a frame | carried | the crossing's band | crossing did not move a BYTE |
|---|---|---|---|---|
| `turnhold` | 112 — every row | 5,600 B | 336 (6.0%) | **112 of 112** |
| `rollsweep` | 109.1 | 5,455 | 441 (8.1%) | 64.5 (59%) |
| `bank` | 29.1 | 1,452 | 123 (8.5%) | 12.6 (43%) |
| `cruise` | 1.0 | 50 | 3 (6.0%) | 1 (100%) |

**THE HEADLINE IS NOT THE SAVING, IT IS THAT THE SAME DECISION HAS TWO
PRICES.** The span decision — read the row's kind, take the crossing's byte,
clamp it to the view, write the pair — was built first INLINE in the band's
fill loop, which was already walking exactly those rows and already had the
crossing in a register. It cost **12.5 ms a frame, 533 cycles a row**, and the
whole change measured **280.2 ms against 280.1**: the blit's 7.9 ms saving
spent entirely on the bookkeeping that produced it.

Moved into a walk of its own immediately ahead of the fill loop — the view's
first and last byte in a register, the shift count held in CL for the whole
walk instead of being loaded and restored around the crossing 112 times, the
rows stepped with `lodsw`/`stosw` instead of `mov di, si / add di, [cs_spcur]`
— the identical decision costs **~168 cycles a row**. Nothing was taken out of
it. What fell is the number of BYTES of code a row runs through, which is
Part 2's `max(clocks, 4.34 × instruction bytes)` collecting on a loop that
runs 112 times a frame.

| Hercules 8088, 20 flown frames | frame | `cs_skyground` | `cs_blit` |
|---|---|---|---|
| `turnhold`, before | 280.1 | 47.75 | 36.17 |
| ...decided inline | 280.2 | 55.88 | 28.31 |
| ...**decided in a pass** | **276.0** | 51.70 | 28.37 |
| `bank`, before | 256.0 | 34.60 | 33.39 |
| ...**decided in a pass** | **254.3** | 36.88 | 29.04 |
| `cruise`, before | 164.3 | 8.77 | 9.95 |
| ...decided in a pass | 164.5 | 9.27 | 8.83 |

**And the companion optimisation is REFUSED on its own measurement.** Laying
only `union(last frame's span, this frame's band)` instead of the whole view
was built and bracketed at all 112 calls of `cs_hzproc`:

| `cs_hzrow_sh`, `turnhold` | ms a frame | cycles a row |
|---|---|---|
| the whole view — 50 bytes | 33.76 | 1,437 |
| the union — typically 4 to 10 bytes | 29.92 | 1,273 |

**A tenth of the pixels is 11% of the time.** ~1,100 cycles of a split row's
fill is fixed — the row's offset, the crossing's byte (recomputed, the span
pass having just done it), the mask lookup and two `cs_fillrun` calls — and
the 50 bytes it lays are ~350 of it. `cs_blit`'s own per-row walk is ~300
more. So after this change the rolled horizon is **112 rows × ~1,400 cycles of
fixed cost**, and the pixels are nearly free: that is where the next reading
goes, not at the fill's width.

Three things worth not re-deriving:

1. **`cs_dbg_hzby` is a WORD, and 112 × 50 × 20 is 112,000.** The first
   reading of the table above said `turnhold` refilled **2,323 bytes a
   frame** — one wrap of 65,536 divided by the frames — and `rollsweep` 2,178
   for the same reason. Both are small, plausible numbers. Rows × `[cs_wbn]`
   is what caught it, which is rule 3 of the summary in one line.
2. **Writing the FILL's range as the row's span makes the span MONOTONIC.**
   A row that was ever full stays full for ever, so the blit never comes back
   down: 36.33 ms against 36.13, the change doing nothing but cost. The span
   is what CHANGED; the fill is allowed to be wider than it.
3. **A "this row is already right" skip is wrong and would not fire.**
   `cmp ax, dx` against last frame's span is `cs_hzrows`' own skip and looks
   free, but the band is the crossing's BYTE: a crossing that moves within one
   byte gives the same band while the byte's own split moves, which quantises
   the horizon to 8 pixels of x. It also never fired — in a held 45° bank the
   crossing moves ~4 pixels a frame, so the byte changes every second one.

### Set 125 — CLEAR SKIES: a split row's fill was 1,421 cycles and 350 of them were pixels (SPEC.md §88.3.1.2)

`tests/skiesprof.py --tier 5`, MartyPC, `os8088_5150_herc_gla`, the view
400×112 and so 50 bytes wide. `cs_hzproc` is bracketed at all 112 of its calls
a frame, and its two `cs_fillrun` calls inside that, so the split is exact.

| `cs_hzrow_sh`, `turnhold` | ms a frame | cycles a row |
|---|---|---|
| the two `cs_fillrun` calls — 49 bytes of pixels | 15.60 | 664 |
| **its own body, everything else** | **17.76** | **756** |
| the whole call | 33.37 | 1,421 |

`rep stosw` over 49 bytes is ~350 cycles, so **1,070 of the 1,421 is
overhead** — and all of it is work the caller had already done or the frame
had already decided. The band loop holds the row's first view byte in DI and
steps it by the stride; the routine rebuilt it from `cs_rowoff` and
`cs_tbase`, reloaded ES, and bracketed the left run in `push di`/`pop di` to
get back to it. Each run was a `call` into a routine that re-did `cld`, the
odd-address test and the halving. And which pixel-mask table to use, and
whether the index masks to 7 or 3, was re-decided every row for an answer that
is the ADAPTER's and cannot change inside a frame.

Taking the three of them: DI is passed and WALKS the row (the left run leaves
it on the crossing's byte, the blend is a `stosb`, the right run carries on),
the runs are a `FILLRUN` macro inlined at both sites, and the mask is
`[cs_hzmt]`/`[cs_hzmm]` set once beside the ink patterns.

| Hercules 8088, 20 flown frames | frame | `cs_skyground` | `cs_blit` |
|---|---|---|---|
| `turnhold`, before Set 124 | 280.1 | 47.75 | 36.17 |
| ...with the span pass | 276.0 | 51.70 | 28.37 |
| ...**and this** | **267.3** | **42.74** | 28.31 |
| `bank`, before Set 124 | 256.0 | 34.60 | 33.39 |
| ...**and this** | **248.7** | **31.81** | 28.89 |

**+8 bytes** — the two inlined runs are paid for by the pointer arithmetic and
the mask decision that came out. A held bank is 280.1 → 267.3 ms, 3.57 → 3.74
fps, for the two changes together and 133 bytes.

**And this set is also why a "the horizon has not moved" cache is refused.**
The horizon is a function of `(roll, pitch)` alone — `cs_matrix`'s second
column is `(-sr·cp, cr·cp, sp)` and carries no heading term — so "has the
picture moved" is an exact five-word compare once a frame, and in a held bank
it has not: **20 frames of 20, longest run 20**. Read off the shipping build
at the `call cs_blit` site, with no probe:

| `turnhold`, 20 frames | |
|---|---|
| horizon identical to last frame | 20 of 20 |
| band rows that are object-free | **0 of 112** |
| mean span width where not empty | **31 bytes of the view's 50** |
| `bank`, same measure | still in 2 of 20 |

A still horizon ought to mean a row needs no fill at all. It never does,
because every band row is already widened by `cs_markspan` — **`cs_skyground`
in a bank is mostly erasing last frame's objects, not drawing a horizon.** The
cache therefore degrades to laying 31 bytes instead of 50, which Set 124
prices at 3.84 ms, against ~2 ms a frame to obtain it.

**And the change had a defect the fast tier could not see**, worth writing
down because it is what "pass a pointer instead of rebuilding it" costs: the
band loop borrows a register for the row's pattern PHASE two instructions
before the call, and that register was **DI**. Harmless while `cs_hzrow_sh`
rebuilt DI from `cs_rowoff`; fatal the moment DI became the pointer being
passed. Every split row then laid itself at the top of the shadow. **A
one-row band hides it completely** — level flight and roll 180 draw the
identical picture, and `make`'s fast tier is host-side and cannot see a pixel
at all — so it took `tests/skieshz.py`, which pins the attitude and sweeps the
bank angle, to fail it: 0 groups wrong at roll 0 and 180, **867 at roll 150**,
where the band is the whole view. The timings above were first taken on that
build and are unchanged by the fix, because the bug wrote the same bytes to
the wrong address.

Two instrument notes, both of which cost a run:

1. **A breakpoint takes a FLAT address**, and the listing gives an offset in
   the package. Arming one without the load segment makes nothing hit, and the
   wait then sits out its whole limit looking like a slow guest rather than a
   bad address. `tests/skiesprof.py` says so in a comment for the same reason.
2. **`cs_hzy0`/`cs_hzy1` are not the band.** They are where the horizon meets
   the view's left and right edges, which at 45° in a 400-wide view is rows
   −61..174 of a 112-row view — so a host-side walk of "the band's rows" that
   trusts them reads 236 rows, and `y0` being NEGATIVE reads in front of the
   span array. The band loop clamps to `[0, cs_wh)`; anything reading it must.

### Set 126 — CLEAR SKIES: the band's row stops being a CALL, and a byte count that was a quarter right (SPEC.md §88.3.1.3)

Set 125 took the row filler's half of the overhead and left the seam. `tier 5`
on the post-diet build, `turnhold`, Hercules, view 400×112:

| | ms a frame | cycles a row |
|---|---|---|
| `cs_hzrow_sh` (`hzproc`) | 24.46 | 1,042 |
| the band LOOP around it — `cs_skyground` exclusive, less the span pass | 14.1 | **601** |
| the row, all in | 38.6 | 1,643 |

The loop's own 601 is three `push`/`pop` pairs, the row's ink pair fetched as
two bytes through two pointers, the 0x7FFF sentinel test and a `call`/`ret`.
So the band is now ONE loop with no call in it on the shadow backends: the ink
PAIR is a word in `cs_hzpat4` built once a frame, the walk of `cs_xl` is
`lodsw` against a hoisted `[cs_hzend]`, and the row's three runs — left, the
crossing's blended byte, right — write straight through DI without restoring
it. Mode X keeps the per-row call, its filler selecting planes as it goes;
`cs_hzrow_sh` and `[cs_hzproc]` are deleted, so the fusion is **+89 bytes**.

| Hercules 8088, 20 flown frames | frame | `cs_skyground` | `cs_blit` |
|---|---|---|---|
| `turnhold`, before Set 124 | 280.1 | 47.75 | 36.17 |
| ...span pass | 276.0 | 51.70 | 28.37 |
| ...fill diet | 267.3 | 42.74 | 28.31 |
| ...**fused** | **263.1** (3.80 fps) | **38.41** | 28.44 |
| `bank`, **all three** | **246.1** (4.06 fps) | 29.18 | 29.21 |

**280.1 → 263.1 ms in a held bank for 222 bytes across the three changes.**

**THE FUSION BOUGHT A QUARTER OF WHAT THE BYTE COUNT SAID, and that is the set
worth remembering.** It was predicted at ~936 cycles against 1,643 — 16.6 ms —
by the same method that made Set 124's span pass a 3× win: count the bytes of
code the row runs through, multiply by 4.34. It measures ~1,460: **183 cycles
a row, 4.3 ms.**

The difference is what the row is made of. The span pass's body is ~33 bytes
of register work with two memory operands, so its fetch floor IS its cost. A
fill row is ~135 bytes with twenty memory operands and two `rep stosw` runs,
and at ~24 cycles a word the 25 words it lays are **~600 cycles, 41% of the
row.** Hoisting cannot touch the stores or the operand fetches, so
`max(clocks, 4.34 × bytes)` priced the third of the row it applies to and said
nothing about the rest. **Use the byte count where the body is registers; use
it as an upper bound on the saving where the body is memory.**

So the next candidate is the one that reduces the WRITES: laying
`union(last frame's span, this frame's band)` — a mean of 31 bytes of the
view's 50 — which Set 124 measured at 164 cycles a row and refused when the
row cost 1,437 and the range had to be threaded through three row fillers. In
a fused loop it is a handful of bytes, and it is the largest single item left.

**And a new profile joins the set: `sparse`** (SPEC.md §88.3.1.3.2). The other
five are busy on purpose, so the horizon cache Set 125 refused had only ever
been measured where every band row has an object on it. `sparse` is
`turnhold`'s held bank over an EMPTY quarter of the map — no object in the
view at all — and it is a different machine:

| held 45° bank, 20 frames | `turnhold` | `sparse` |
|---|---|---|
| frame | 263.1 ms (3.80 fps) | **77.6 ms (12.88 fps)** |
| `cs_scene` | 176.07 | 6.50 |
| `cs_skyground` | 38.41 (14.6%) | **38.64 — 49.8%** |
| `cs_blit` | 28.44 | 15.09 |
| band rows object-free | 0 of 112 | **112 of 112** |
| mean span width | 31 of 50 | **3.0** |
| horizon still frame-to-frame | 20/20 | 7/20 |

**With nothing to draw the horizon IS the frame**, and every row of it is
skippable — the case the cache wanted. Over these twenty frames that is ~13.5
ms of 77.6; on a still frame 77.6 → ~39.

**The aerodrome was tried first and is the wrong scene, which is the finding
to keep.** Three short buildings and two of the Seine's ribbons reads as
sparse and measures as busy: **0 of 112 rows object-free and spans WIDER than
turnhold's, 33.1 bytes against 31**, with FEWER objects and an empty sky.
`cs_markrows` marks an object's bounding BOX (§88.3.2) and a flat ground model
kilometres across whose ink is a thin diagonal has a box the size of the view.
A per-row interval represents a diagonal horizon perfectly; one rectangle per
object cannot represent a diagonal at all. `cs_poly` already computes the
exact per-row bounds it fills between, so marking from those is a
compare-and-store on a pair the loop already holds — a different trade from
§88.3.2's refusal, which was a wireframe tower's 32 segments each running
`cs_markrows` over the same hundred rows.

### Set 127 — CLEAR SKIES: a row costs ~50 cycles to MARK and ~4.5 a byte to CARRY (SPEC.md §88.3.2.1)

Set 126 left "the box is the wrong shape for a diagonal" as the next lead, and
this set prices it and refuses it. Stopping after every `cs_drawobj` in a held
45° bank and reading the span set's total width — host-side, no build:

| `turnhold`, one frame | span total | it added |
|---|---|---|
| after `cs_skyground` | 336 (112 rows × the 3-byte band) | — |
| **after the AXIS ROAD** | **2,928** | **2,592** |
| every one of the eight objects after it | 2,928 | **0** |

**One object does all of it.** `cs_m_axis` — Paris's Louvre-to-La-Défense
axis — is `CSM_FLAT` with three vertices, no faces and two edges: a polyline.
In a bank one segment crosses the whole view, so its clipped box IS the view
and it marks 26 bytes on every one of 112 rows where its ink is a few. Every
later object then finds everything already marked, which is why a "sparse"
scene with two Seine ribbons measured busier than `turnhold` (Set 126).

Marking a flat model's segments in sixteen ROW BANDS instead — each band with
the x range the line actually has there, one divide for the step, addition
after — was built and measured:

| `turnhold`, 20 flown frames | fused | + banded marks |
|---|---|---|
| span total marked | 2,928 | **1,752** (−40%) |
| `cs_blit` | 28.44 | **27.34** (−1.10) |
| `cs_scene` | 176.07 | **180.04** (+3.97) |
| frame | **263.1** | 266.0 (**+2.9**) |

**The marks got 40% tighter and the frame got 2.9 ms slower.** Two unit costs
explain it, and they decide every marking question in this program:

> **A row costs ~50 cycles to MARK and ~4.5 cycles a byte to CARRY.**

`cs_markrows`' inner loop is a read, two compares and a write; `cs_blit` moves
a byte for about a ninth of that. So a marking pass over R rows pays only if
it saves more than **eleven bytes on every row it touches** — banding the axis
road saved 10.5. More bands narrow the marks and cost nothing per row, so it
is not a tuning problem: the PASS is what is dear, and a segment that marks
its own rows stops accumulating into the object's box, so a two-segment object
walks the rows twice where it walked them once.

§88.3.2 refused per-primitive marking on a wireframe tower's 32 segments and
lost by 45 ms. This is the friendliest case imaginable — one object, two
segments, a box the size of the view, ink a few bytes wide — and it still
loses. **The mark is per object and off its box; that is settled.** The
change is reverted and `build/skies.bin` is byte-identical to before it.

**And the instrument was wrong about the aeroplane.** Set 126 reported the
empty turn's horizon still in only 7 frames of 20 and a held bank that seemed
to wobble. It was the PIN wobbling: `tests/skiesprof.py`'s held-bank profiles
pinned the roll at the frame's START and then let the model run, so what
`cs_matrix` saw was 45° less whatever §88.7.5's easing rolled out over that
frame's ticks — and at 77.6 ms a frame takes one tick or two. The raw attitude
took exactly two values, 146 units apart, which is one tick of roll-out; the
horizon alternated between two positions three rows apart. Pinned at the
matrix instead, the same profile reads **19 of 20, longest run 19** — so the
cache §88.3.1.1.2 refused is worth ~33 ms of the empty turn's 77.6 (12.9 → ~23
fps) and still nothing at all in a busy one.

### Set 128 — CLEAR SKIES: REFUSED, the narrow fill — a proportional saving against a fixed cost (SPEC.md §88.3.1.3.3)

Set 126 left the row's two `rep stosw` runs at ~600 cycles, 41% of it, and the
mean span at 31 bytes of the view's 50. So the last candidate is the one that
reduces the WRITES: lay `union(last frame's span, this frame's band)` instead
of the whole view. Correct, gated (`tests/skieshz.py` passes unchanged),
**+109 bytes, and a regression wherever there is anything to draw**:

| 20 flown frames | fused | + the narrow fill |
|---|---|---|
| `turnhold` | **263.1** | 270.1 (**+7.0**) |
| `bank` | **246.1** | 248.6 (**+2.5**) |
| `sparse` — the EMPTY turn | 77.6 | **71.3** (−6.3, 12.9 → 14.0 fps) |
| `turnhold` `cs_skyground` | 38.41 | 41.90 |
| `sparse` `cs_skyground` | 38.64 | 36.84 |

**A proportional saving against a fixed cost.** Obtaining the union costs
~340 cycles a row — three indexed reads, four compares, and u0/u1/the pixel
mask in memory temporaries because the fused loop has no register left — and
laying one byte fewer saves ~10. So it pays when the union is under **16 bytes
of the 50**: `sparse`'s is 3 and it wins by 8%, `turnhold`'s is 31 and it
loses. Halving the block's cost would only move break-even to 30, so this is
not a code-quality problem.

**It is the same wall as Set 127, seen from the other side.** The narrow fill
fails because the mean span is 31 and not 12; the mean span is 31 because a
mark is an object's BOX; and tightening the box costs more than the blit it
saves. Three changes in this family now measure: the span (Set 124, kept), the
fill's range (this, refused), the mark's shape (Set 127, refused).

Reverted; `build/skies.bin` is byte-identical to before it. **What the family
did buy is Sets 123–125: 280.1 → 263.1 ms in a held bank, 3.57 → 3.80 fps, for
222 bytes** — all of it from removing per-row FIXED cost, none of it from
drawing less.

### Set 129 — CLEAR SKIES: cs_blit's row, and why a control must be SAME-SESSION (SPEC.md §88.3.6)

Set 128 left `cs_blit`'s per-row walk as the last per-row fixed cost in the
horizon. Breakpointing the row loop's own top and taking the delta between
consecutive hits gives the row whole, copy and all — 856 of them over
`turnhold`, no model in between:

| a `cs_blit` row, Hercules | cycles |
|---|---|
| **empty** — nothing in either set | **~129** |
| narrowest working row (p10) | ~518 |
| median working row | 904 |
| widest | 1,850 |

The narrowest working row is the fixed cost with almost nothing copied, so it
is **~490 a row**, and the slope over the median's ~11 words puts a word to
Hercules VRAM at **40–49 cycles**. Solving the same two unknowns from two
scenes instead (`turnhold` 126 working rows and 2,879 bytes at 28.42 ms,
`sparse` 119.6 and 372.6 at 14.47) gives 490 and 49 independently. So
`turnhold`'s blit is **12.9 ms of walking, 14.8 of copying, 0.6 of empty
rows** — and the empty rows are not the target, the range being rows 0..157
and not the screen's 348.

**What was in the 490 was a segment register.** The row swapped DS to the
shadow and back every iteration — `push ds` / `mov ds, [cs_shseg]` / `pop ds`,
43 clocks for a value that cannot change inside a frame. A package runs
**CS = DS**, so DS holds the shadow for the whole walk now and the three reads
that want the package's own data take a `cs:` override at one byte and two
clocks each. **+4 bytes**, `cs_blit` **28.36 → 27.2 ms**.

**AND THE CONTROL IS THE REAL SET.** That −1.1 ms frame is quoted against a
control built from the committed source and run in the same session, because
measured an hour apart the identical build reads **263.1 ms and then 266.6**
on the same profile — 1.3%. Host-side breakpoint overhead changes how many
18.2 Hz ticks land inside a frame; the aeroplane flies a slightly different
path; `cs_scene` follows it, at 176.07 and then 177.67 for code that did not
change. Measured against yesterday's number, a change inside `cs_blit`
appeared to make `cs_scene` 1.8 ms slower.

`tests/skiesprof.py` is exact *within* a run — the brackets are cycle counts
and a stopped guest burns none — and the drift is entirely in WHICH FRAMES get
flown. So: **build the control from the tree you are comparing against and run
it beside the change**, which is what `git stash` plus one rebuild costs, and
treat any cross-session delta under ~2 ms on a 260 ms frame as unmeasured.

### Set 130 — CLEAR SKIES: where cs_scene's 169 ms goes, and the cull taken apart (SPEC.md §88.5.2.1)

`cs_scene` is 169 of `turnhold`'s 265 ms and had never been split. Tier 2 over
twelve flown frames with tier 3's sub-splits:

| | ms | % of scene | calls | cycles each |
|---|---|---|---|---|
| **the polygon FILL** (`cs_poly` less `cs_edge`) | 39.8 | 24% | 11.5 | **16,500** |
| the object cull `cs_consider` | 19.1 | 11% | 47 | 1,894 |
| `cs_project` | 15.6 | 9% | 8.8 | 8,450 |
| `cs_scale` | 14.3 | 8% | 16.1 | 4,246 |
| `cs_edges` (own + `cs_seg`) | 12.8 | 8% | 6.8 | — |
| `cs_edge` (polygon edge trace) | 12.4 | 7% | 21 | 2,813 |
| `cs_flatverts` | 11.7 | 7% | 5.8 | **9,640** |
| `cs_markrows` | 9.5 | 6% | 5.4 | 8,410 |
| `cs_faces`' own | 7.3 | 4% | 8.8 | — |
| **`cs_fclip`** | 6.1 | 4% | **1.0** | **29,000** |
| `cs_stackverts` | 4.9 | 3% | 3.0 | 7,840 |
| boxlod / wireclr / sizepx / axcull | 7.6 | 4% | — | — |

**THE CULL IS NOT FAT.** `cs_consider` bracketed at its own call site, 323
calls over six frames, split by whether `cs_nvisn` moved:

| per frame | calls | cycles each | ms |
|---|---|---|---|
| cheap rejects — tier ladder, skip counter, Manhattan | ~21 | ~390 | 1.7 |
| **cone rejects** | ~14 | ~2,080 | **6.1** |
| **filed** | ~15 | **3,255** | **10.3** |

A filed object costs ~1,175 cycles *more* than a rejected one that did the same
work — `.file`'s six-word record and an insertion sort whose body is 29 bytes
and ~126 cycles a shift. The ~2,080 common to every expensive call is the range
test and the cone: **five 8086 multiplies** (one in `cs_range`, four `MUL14` at
~150 clocks) over a ~200-byte fetch floor. Twenty-nine in-range objects a frame
each need a rotation to know where they are.

**What WAS redundant is +13 bytes' worth.** `cs_range` looked the Detail rung's
scale up once an OBJECT — `[cs_setlod]`, a shift, an index into `cs_lodscl` and
a `push bx`/`pop bx` — for an answer that cannot change inside a frame; it is
`[cs_lodsc]` now, read once in `cs_scene`. And at `CSL_MOD`, the rung the
simulator ships on, **that scale is 256**, so `range × 256 >> 8` is an ~130-cycle
`mul` by one and the identity is tested for instead. `cs_lodat` takes the same.

| turnhold, tier 2, **same session** | control | + the hoist |
|---|---|---|
| `cull#1` | 18.75 | **17.80** |
| `cs_scene` | 169.05 | **168.00** |
| `drawobj` / `faces` | 146.81 / 68.34 | 146.82 / 68.34 |

The neighbouring terms are identical to 0.01, which is what a same-session
control buys (Set 129).

**And one probe error worth not repeating.** The first run of that split read
five visible objects where the profiler sees eighteen, and priced the cull at
half. **A poke is a teleport, so the cull's skip counters have to go**
(§88.5.2) — `tests/skiesprof.py` does it and the scratch probe did not, so
most of the world stayed filed away as out-of-range and the very thing being
measured was halved.

### Set 131 — CLEAR SKIES: REFUSED, the angular skip — and the four gates that could not see it (SPEC.md §88.5.2.2, §88.5.2.3)

Set 130 named the angular skip as the biggest thing left in the cull, and
built it measures like it. Twelve of the twenty objects a frame that reach the
cone are refused by it, at ~2,080 cycles each, every frame, and §88.5.2's
`CSO_SKIP` was already the mechanism. Measured on `turnhold`, tier 2, twelve
frames, **same-session controls throughout** (Set 129):

| | control | skip `/32` | skip `/64` |
|---|---|---|---|
| `cull#1` | 17.80 | 16.46 | **15.46** |
| frame | 257.6 | — | **251.6** |
| cone rejects a frame | 12.6 | — | **7.7** |

**It was buying a changed picture. Three landmarks and a road stopped being
drawn, and it is refused.**

**The four gates that reported it clean**, which is the reusable half of this
set:

| gate | why it says nothing |
|---|---|
| the profiler's `objects 18 → 18` | that is the WORLD's object count, not the drawn one |
| the FILED SET, frame by frame | an object can be filed and then refused by `cs_drawobj`'s frustum. The first comparison found ten differing frames that were all one road drawing no pixels |
| a hash of the WHOLE framebuffer | the panel integrates over TICKS and two builds do not spend them alike — **29 of 46 frames "differed"** on airspeed and altitude |
| a turn scripted per FRAME | the bound is per TICK. `sparse` is ~1.8 ticks a frame, so 2.88° a frame is **1.5° a tick, 2.5× what the aeroplane can do** — the harness violated the premise, not the code |

**The instrument that works** pins `[cs_last]` as well as the attitude: every
frame advances the tick counter by exactly N and the heading by exactly
N × 0.626°, the flight model's own ceiling (`CSP_TURNK` 90 + `CS_RUDDER` 24 =
114 units a tick). Both builds then see the identical world at the identical
tick at frame *i* whatever they cost to draw. The reading is the DRAWN set
(`CSO_SEEN`) beside a hash of the **3D view's** pixels alone. It is exactly
reproducible — **the same build twice differs in 0 of 93 frames** — and that
control is what turned a counter-intuitive result into a second bug.

**Why it cannot be made to pay.** The cone is not a conservative test: it
refuses at `f·|along| + r` where a vertex `r` from the centre needs
`f·|along| + (1+f)·r`. At f = 1 it is short by a whole radius — **3,739 m for
`cs_m_per1`**, a Paris périphérique segment. The cone throws the road out, the
frustum keeps it, and it stays on screen only because §88.5.1 files an object
drawn last frame **without a cone test at all**. Re-testing every frame
repairs that in one frame; a skip does not. Widen the margin to
`|along| + 2(r + |dy|)`, make every compare unsigned (the sum passes 32,767,
and a signed `jle` reads an object well inside as enormously outside and hands
it the full 255 ticks), and the picture becomes exact — **0 of 91 and 0 of 90
frames differ in the DRAWN SET** — while the saving disappears:

| turnhold, tier 2, same session | control | sound skip + sort |
|---|---|---|
| `cull#1` | 17.70 | 17.58 / 17.59 |

Only **3.0 of 17.1 cone tests a frame** qualify once the margin is sound, and
they save about what they cost. 56 bytes for 0.0 ms.

**What did pay, from the same session:** the insertion sort's shift body. A
breakpoint on it counts **67 shifts over 15 filed objects a frame — 1.77 ms**.
The loop kept a source pointer in SI when `[di-4]`/`[di-2]` address the source
for nothing, and loaded the compare's word twice. 131 → 116 cycles a shift,
**29 → 26 bytes**:

| turnhold, tier 2, same session | control | + the sort |
|---|---|---|
| `cull#1` | 17.80 | **17.42 / 17.43** |
| frame | 257.2 | 256.9 / 256.9 |

**0.375 ms against 0.21 predicted** — the arithmetic prices the shift and not
the prefetch, and three bytes out of a 29-byte loop relieve the 8088's queue
for the code around it as well. The two arms agree to 0.01 ms.

**The standing lesson is rule 5 one level up.** The shape of the optimisation
survived every rebuild and every timing; what it had stopped doing was drawing
three landmarks and a road. **A cull change is not measured in milliseconds
until it has been measured in pixels.**

### Set 132 — CLEAR SKIES: `cs_poly` taken apart, and a row loop that is 89% ENCODING (SPEC.md §88.4.5.1)

Set 130's cull work left `cs_scene` at 67% of a banked frame, and the parts
round (§88.10.5) changed none of it — the worlds became lazy parts and the
frame is **identical to 0.3 ms on every stage**, which is what a bss overlay
was for. What HAS changed rank is `cs_poly`: §88.5.4.6's banked impostor
covers 12.5 rows where the compressed one covered 6, so the row filler is now
the largest single exclusive term in the program.

**Where `cs_poly`'s 40 ms goes**, `turnhold`, 14.2 calls a frame of which half
exit at the bounding-box reject:

| phase | ms a frame | cycles a call |
|---|---|---|
| the min/max pass + the rejects | 1.58 | 1,029 |
| the box mark | 0.68 | 444 |
| the one-or-two-row test | 0.04 | 28 |
| the sentinel pass (§88.5.4.7) | 1.89 | 1,265 |
| the edge loop (`cs_edge` is 13.5 of it) | 17.71 | 11,524 |
| **the ROW LOOP** | **37.96** | **25,084** |

**A row is 725 cycles and 2.1 bytes wide.** Regressed over 1,800 rows with the
deltas reset at each polygon — the first attempt let a delta span from one
polygon's last row to the next one's first, folded a whole edge loop into a
row, and read a **negative cost a byte**:

    whole iteration   509 + 101.5 x bytes     70% of it fixed
    the storing body   49 +  93.1 x bytes

So **480 cycles of every row is bookkeeping and 245 is storing**. The mean row
is 17 pixels while the median polygon BOX is 45 wide by 36 tall, and those
only reconcile one way: **a banked polygon is diagonal** — a wide box with
narrow rows. It is the same geometry that makes `cs_markrows` 9.25 ms in a
bank against 2.04 level.

**AND THE LOOP IS FETCH-BOUND, which decides what a fix may look like.** A
masked row executes **148 bytes**; at the 8088's `max(clocks, 4.34 x bytes)`
floor that is **642 cycles against 725 measured — 89%**. Removing clock cycles
from this loop buys nothing. Removing ENCODED BYTES buys 4.34 each.

| a row's 148 bytes | bytes | cycles of floor |
|---|---|---|
| loop head + the `cs_xl`/`cs_xr` read | 12 | 52 |
| **the CLAMPS** | **25** | **108** |
| the empty-row test | 4 | 17 |
| the pattern byte | 10 | 43 |
| first byte + its mask | 15 | 65 |
| last byte + its mask | 15 | 65 |
| address + width | 10 | 43 |
| **the STORES** | 43 | 187 |
| pop + advance + loop test | 14 | 61 |

**Only 43 of 148 bytes write pixels.** §88.4.5.1 takes the 25 out of line
behind BP: **148 -> 128 bytes**, `cs_scene` **174.73 -> 172.23 ms** and the
frame **262.2 -> 259.7** on `turnhold`, for **+33 bytes** — and **nothing at
all** on `bank`, `cruise` or `descend`, because in level flight the near
buildings fill the view and 59 of ~63 rows a frame still need the clamp,
where a held bank runs 257 rows and 76% of them skip it.

**...and the sentinel pass is retired outright (§88.4.2.2).** The other two
items the breakdown named came out very differently from how they were
estimated. The edge loop's own per-edge setup is **2.43 ms**, not the 4.2 a
cross-run subtraction had given it - `cs_edge` itself is **16.02 ms over 30.2
edges** and is the real weight there. And the sentinel pass, at 1.89 ms, had
**no customer at all**: reading `cs_xl`/`cs_xr` back at `.rows` over each
polygon's own row range found **0 rows left bare of 4,654, over 209
polygons** on four profiles. The only thing that ever read a chain back was
`cs_edge`'s horizontal arm, and a convex polygon at its top row IS its top
edge - so that store is unconditional now, nothing reads back, and the pass,
its `[cs_pnosent]` promise, the `push ds`/`pop es` that only the `rep stosw`
wanted and `cs_edge`'s already-unreachable sloped `both` arm all go:

| tier 1, 16 frames | control | + the removal |
|---|---|---|
| `turnhold` `cs_scene` | 172.23 ms | **170.50 / 170.12** |
| `bank` `cs_scene` | 155.93 | **154.50 / 154.50** |
| `cruise` `cs_scene` | 126.62 | **126.22 / 126.22** |

**-1.9 ms and -100 BYTES**, on every profile rather than only the banked one,
and 0 differing frames of 557 across six profiles.

**...and `cs_edge`'s two chains were ONE loop written twice (§88.4.2.3).** At
16.0 ms a frame it is the largest routine in the scene after the row filler,
and it splits into a **4.60 ms setup** (765 cycles a call; its above-view arm
runs on 12% of them) and **13.48 ms of Bresenham stepping** at `83 + 90.0 x
rows` over **689 row-stores a frame**. `.left` and `.right` were the same
thirty-six lines differing only in the array - and the array was also why each
store cost FOUR bytes, `mov [cs_xl + bx], si` carrying a disp16 where
`mov [bx], si` is two. BX becomes a real pointer, the arms become one loop,
and the reload of q and r moves into the only arm that clobbers them:

| tier 1, 16 frames | control | + both |
|---|---|---|
| `turnhold` `cs_scene` | 170.50 ms | **169.39 / 169.32** |
| `bank` `cs_scene` | 154.80 | **153.92 / 154.07** |
| `cruise` `cs_scene` | 126.22 | **125.88 / 125.88** |

**-1.13 ms and -54 bytes.** The duplicate is the part worth remembering: two
arms since the routine was written, reading as a deliberate specialisation,
and the only thing specialised was a constant.

**Three things this set is a worked example of.** A delta that crosses a
structure boundary measures the boundary — the negative slope above was the
finding that said so, not a noisy fit. And a prediction off a fetch floor is
an UPPER bound: 3.6 ms predicted, 2.5 delivered, because 4.34 x bytes is only
reached when the operands are registers. **And an instrument that hangs the
guest is not the change hanging it**: a callback raising inside a breakpoint
trace never resumes the machine, and CSO_SEEN latched during an UNPINNED
warm-up made one terrain object differ on all 93 frames of `descend` with the
pixels identical. The same build against itself is what separates those, and
it is taken before any conclusion.

### Set 133 — CLEAR SKIES: which REGISTER the scalar sits in, and a third of `cs_flatverts` (SPEC.md §88.5.6.2)

docs/plans/SKIES-FRAME-PLAN.md §7.6.3 ranked the vertex pipeline by multiply share and put
`cs_flatverts` at the head of it. Bracketed phase by phase — `bank`, 7 frames,
5.9 calls a frame of 4.5 vertices each — it read:

| phase | ms a frame | cycles a vertex |
|---|---|---|
| the prologue (once a call) | 0.14 | — |
| A the x setup | 0.86 | 155 |
| **B `cs_colscale` (x M0)** | **3.78** | **683** |
| C the z setup | 0.78 | 140 |
| **D `cs_colscale` (z M2)** | **3.93** | **714** |
| E the sum and the stores | 2.04 | 370 |
| F the loop's advance | 0.29 | 66 |
| **total** | **11.81** | **2,128** |

Six `MUL14` a vertex is ~144 clocks each, so **936 of the 2,128 is the
multiply and 1,192 is not**: two `call`/`ret`, eight push/pops, two reloads of
a loop-invariant `[cs_pshr]`, and — the largest single item — **twelve memory
round-trips**, `cs_colscale` writing three words to `cs_col0`/`cs_col2` that
the caller then reads back and adds.

**What deletes the lot is which register the scalar sits in.** `MUL14` is
`imul bx`, so it clobbers AX and DX and **leaves BX alone**. Put the scalar in
BX and the matrix element in AX — a multiply is commutative, so the product is
the same bit for bit — and one scalar serves all three of its multiplies with
no save, no call and no scratch array. CL then holds `[cs_pshr]` for the whole
routine, BP is the counter, and each product lands straight in its output
word: the x column STORES, the z column ADDS INTO the same word.

Same-session control, NEW/BASE/NEW, tier 2, 16 frames:

| | `cs_flatverts` | | frame | |
|---|---|---|---|---|
| | control | + BX | control | + BX |
| `turnhold` | 11.87 ms | **8.60 / 8.83** | 256.8 ms | **253.7 / 253.7** |
| `bank` | 10.04 | **7.71 / 7.71** | 248.5 | **245.9 / 245.9** |
| `cruise` | 10.44 | **7.53 / 7.37** | 162.6 | **159.5 / 159.2** |

**−2.3 to −3.2 ms, and the whole frame moves by the same amount** — the frame
is 3.89 → 3.94 fps in `turnhold` and 6.15 → 6.28 in `cruise`. A vertex is
**2,128 → 1,394 cycles**, so what is left is **62% multiply** where it was
44%: the scaffolding is gone and the arithmetic is what remains.

The predicted saving was ~4.0 ms and 2.8 delivered, which is Set 132's rule
again — a prediction off the fetch floor is an UPPER bound. The routine grew
**+28 bytes**, and they come out of the declared gap ahead of `CS_VOCAB_AT`,
so the package image is the same 49,216 bytes it was.

**The gate is that the picture cannot have moved at all**, and it did not:
`tickscript.py` over six profiles — `turnhold`, `sparse`, `cruise`, `bank`,
`rollsweep`, `descend` — with `[cs_last]` and the attitude pinned so both
builds see the same world at the same tick, reads **0 drawn-set differences
and 0 differing pixels across 554 frames**. That is what a commutative
multiply and an unchanged sum order should give, and it is worth taking
anyway: the sum order is only unchanged because integer addition wraps the
same either way, which is an argument rather than an observation.

### Set 134 — CLEAR SKIES: a row's SHAPE decides its bytes, and a gate one comparison too loose (SPEC.md §88.4.5.2, §88.4.5.3)

Set 132 priced `cs_polyrows_herc` at 725 cycles and 148 bytes a row and said
the only thing worth removing is ENCODED BYTES. The clamp gate took 25 of them
out of line; this set censuses what is left **by arm**, because a fetch-bound
loop only pays for the bytes a row actually executes. `turnhold`, six frames,
279.5 rows a frame, each row measured `.row` to `.row` — **with the delta
closed at the routine's `ret`**, without which the last row of one polygon
runs into the first of the next and reads 38,478 cycles instead of 658, the
same boundary error Set 132 found in the regression:

| the row | a frame | share | cycles |
|---|---|---|---|
| multi, two bytes | 70.7 | 25.3% | 635 |
| clipped multi, two bytes | 70.0 | 25.0% | 763 |
| multi with a middle run | 63.3 | 22.7% | 728 |
| ONE byte | 50.3 | 18.0% | 537 |
| clipped multi with a middle | 21.0 | 7.5% | 828 |
| clipped ONE byte | 4.2 | 1.5% | 658 |
| **all** | **279.5** | | **685** |

Two bytes or fewer is **43%** of every row, only 30% have a middle run at all,
and an EMPTY row never happens — `cs_edge` leaves `xl <= xr` on every row it
writes, so the `jg .nrow` guard has fired zero times in every census taken.

**Finding 1: the one-byte arm was in the wrong place, twice.** It sat inline,
jumped over by `jnz .multi`, so 80% of rows took a jump they did not need —
and a taken jump flushes the 8088's prefetch queue. Worse, its fifteen bytes
were fifteen bytes of the loop's SPAN: at 138 the backward `jle .row` was
outside `rel8` and nasm was emitting `jnle $+5` / `jmp .row`, **five bytes and
a second taken jump on every row of the program**. That is the kind of cost
that never appears in a diff. Out of line the span is 122, the `jle` is two
bytes, the common arm falls through, and with `cmp bp, 0` rewritten as the
two-byte `or bp, bp` it is **−4 bytes a row for −4 bytes of image**:

| tier 1, 16 frames | control | + the span |
|---|---|---|
| `turnhold` `cs_scene` | 166.04 ms | **165.09 / 165.24** |
| `bank` | 151.27 | **150.31 / 150.53** |
| `cruise` | 122.89 | **122.71 / 122.86** |

**Finding 2, and it is the one worth remembering: the gate was one comparison
too loose in each direction, and that was 32% of every row in the program.**
§88.4.5.1 turned the clamp block on when the polygon's box was `<=` the left
edge or `>=` the right. Touching is not crossing, and `cs_edge` proves it:
the walker interpolates strictly BETWEEN an edge's endpoints, so every `xl`
and `xr` lies inside the box, and a box whose left extreme IS `wx0` has no row
needing the left clamp. Instrumented at the row loop's entry, reading the
whole `cs_xl`/`cs_xr` range against the box the gate tested:

| | clipped rows a frame | of which NEITHER end clamped |
|---|---|---|
| `turnhold` | 82.3 | **100%** |
| `descend` | 8.1 | 78% |
| `cruise` | 35.2 | 72% |
| `climb` | 104.3 | 43% |

**One polygon a frame in `turnhold` carried 81.6 of those rows.** On `jl`/`jg`
the block is off for every row of that scene. Two things had to be checked
before taking it: that the WHOLE-VIEW arm survives — it wants the box to touch
BOTH edges at once, and nothing lands there because `cs_fclip` clips to the
frustum, whose side crossings are at 4z ≈ 1,772 pixels, so `climb` keeps its
5.5 whole-view rows a frame — and that a tie test for the case was worth its
eight bytes. **It was not**: measured, it cost 0.1 ms of `cs_poly` and bought
0.1 ms of nothing, so it came back out.

Both, on the `cs_poly` bracket with the call counts identical in every arm:

| tier 3, 16 frames | `cs_poly` control | + both | frame |
|---|---|---|---|
| `turnhold` | 49.09 ms | **47.79 / 47.79** | 253.7 → 252.6 |
| `bank` | 36.54 | **35.52 / 35.22** | 244.7 → 243.9 |
| `climb` | 18.27 | **17.72 / 17.72** | 151.8 → 151.4 |

**569 frames over six pinned profiles are pixel-identical**, which is the only
thing that can license a tighter gate — the change is an argument about what
`cs_edge` can produce, and an argument is not evidence.

**Two method notes.** The row COUNTS are not comparable between runs of the
probe: it flies 40 rendered frames before arming, and a faster build takes
fewer ticks to do that, so it arms in a different place — only the shares
within one run mean anything, and the `calls` column of a same-session tier
bracket is what says the two arms saw the same scene. And `cs_scene` at 16
frames wanders about **0.3 ms between runs of the same code**, which is the
size of the second finding: the `cs_poly` bracket, whose call count is
identical in every arm, is the instrument that could see it.

### Set 135 — CLEAR SKIES: the row loop split in two, and the register that was worth 11 bytes (SPEC.md §88.4.5.4)

Set 134 made the clip gate exact, which left it never firing in `turnhold` —
**four bytes on every row of the program to ask a question the polygon already
answered.** The reason it could not simply go is that BP was where the answer
lived, and BP is the one register the loop could use for something better.

Moving the question to the caller (`cs_poly` picks `[cs_rowsprocc]` over
`[cs_rowsproc]` once a polygon; `cs_rect` always takes the clamping one)
turns `cs_polyrows_herc` into **one source assembled twice** — a `%macro` with
`%%`-local labels — and BP then pays for the duplication three times over:

| | bytes a row |
|---|---|
| the gate is gone | −4 |
| BP counts the rows DOWN: `cmp bx, [cs_py1]` → `dec bp` | −3 |
| `push bx` leaves BX dead, so `mov si,bx`/`and si,3` → `and bx,3` | −2 |
| ...and `and bx, 3` leaves BH zero, retiring `xor bh, bh` | −2 |
| **total** | **−11** |

...plus, in the clipping arm, the clamp INLINE, so the 43-100% of clipped rows
that need neither end moved fall through it rather than taking a jump out and
a jump back — two fewer prefetch flushes.

The last two rows are worth separating out because neither is about the split.
They are what re-reading a loop for register pressure turns up: twelve
instructions sit between `push bx` and the `mov bl, al` that rebuilds BX, so
the pattern index had no business being computed in SI — and once `and bx, 3`
is there, BH is provably zero and the `xor bh, bh` under it is dead. **It was
not dead before**: a Hercules view is ~300 rows, so the row index really does
reach BH, and that instruction was doing real work right up until the `and`
arrived above it.

Same-session control, NEW/BASE/NEW, on the `cs_poly` bracket with the call
counts identical in every arm:

| tier 3, 16 frames | `cs_poly` control | + the split | frame |
|---|---|---|---|
| `turnhold` | 47.79 ms | **44.98 / 44.98** | 252.4 → 249.4 (3.96 → **4.01 fps**) |
| `bank` | 35.90 | **33.44 / 33.51** | 243.9 → 241.4 (4.10 → **4.14**) |
| `climb` | 17.72 | **16.64 / 16.80** | 151.4 → 150.8 (6.60 → **6.64**) |

**−2.4 to −2.8 ms**, against a costing of 1.4 — the estimate was made on the
−6 bytes the split itself buys, and the other −5 came free with the rewrite.
That is the opposite error to the usual one here: a prediction off the fetch
floor is normally an UPPER bound (Set 132), and it undershot only because the
byte count it was made against was the wrong one.

It costs **+155 bytes of image** for the second expansion, plus six in
`cs_poly`, eight in the two backend arms and a word of bss. **This is the
first change in this round that buys speed with SIZE rather than by removing
work**, and it was taken on the owner's decision with the trade stated
beforehand — about 170 bytes for ~2.4 ms of a 250 ms frame.

**653 frames over SEVEN pinned profiles are pixel-identical.** The gate's
usual six do not include `climb`, and `climb` is the only one that reaches the
whole-view arm or `cs_rect`'s dispatch at all — so a register reallocation
gated on the six would have been gated on the arm it did not touch.

### Set 136 — CLEAR SKIES: 2,560 bytes of RAM for the row's two ends, and the disk pays NOTHING (SPEC.md §88.4.5.5)

The largest single block left in the row's fixed cost was **thirty bytes to
turn two pixel x's into two byte indices and two sub-byte masks** — `and si,
7`, three `shr`, a byte load, twice. The 8088 has no shift-by-3 shorter than
three `shr`, and CL, the register that would make it one instruction, is the
last byte.

A word table indexed by x fixes it, and the shape is the point: `cs_lend[x] =
(cs_hlm[x & 7] << 8) | (x >> 3)` is **exactly the AH:AL the left end wants**
and `cs_rend` the CH:CL the right one does, so fifteen bytes become eight and
twelve — **−10 a row**, both spans still inside `rel8` (101 and 113).

**This was REFUSED in docs/plans/SKIES-FRAME-PLAN.md 7.5.4 and the refusal was wrong**,
which is the finding worth keeping. The arithmetic that refused it was
correct — 640 entries × 2 bytes × 2 tables is 2,560, against a 1,389-byte gap
below `CS_VOCAB_AT` — and it never asked what that gap was protecting. Three
facts, all cheap to check and none checked:

| | |
|---|---|
| the bss ships inside the part as a run of ZEROS, and LZ4 is best at that | `skies.o88` is **43,717 bytes in both arms of the A/B — identical to the byte** |
| what actually grows is the heap CLAIM | 49,216 → **51,776**, `CS_VOCAB_AT` 0xB400 → 0xBE00 |
| `SKIES` is in `SMALLOMIT_GAMES` | the 128 KB floor machine never loads it at all |

So the cost is 2.5 KB of a `kern_big` machine's heap, in a program that takes
the whole screen and the whole scheduler for as long as it runs.

Same-session control, NEW/BASE/NEW, `cs_poly` bracket, call counts identical
in every arm:

| tier 3, 16 frames | `cs_poly` control | + the tables | frame |
|---|---|---|---|
| `turnhold` | 44.90 ms | **42.96 / 42.96** | 249.3 → 247.6 (4.01 → **4.04 fps**) |
| `bank` | 33.51 | **31.89 / 31.82** | 241.5 → 239.9 (4.14 → **4.17**) |
| `climb` | 16.64 | **16.03 / 16.25** | 150.6 → 149.9 (6.64 → **6.67**) |

**−1.6 to −1.9 ms** against a prediction of 2.3, which is Set 132's rule
holding: a fetch-floor prediction is an upper bound. `x` cannot leave
`[0, 639]` — the shadow row is 80 bytes and `cs_vptab`'s Hercules entry is a
640-wide box that `cs_r_size`'s Full arm hands out whole — so 640 entries is
exact rather than generous, and `cs_endtab` fills both beside `cs_ktabs` in
`cs_r_setup`, ~4 ms once a bracket.

**659 frames over seven pinned profiles are pixel-identical.**

**The method note is the one to carry forward.** A size refusal is only as
good as its account of where the size lands, and this one had three places to
land — the file, the claim, and the floor machine — of which the refusal
priced none. "It needs 2.5 KB and the gap is 1.4" was true and useless.

### Set 137 — CLEAR SKIES: `cs_scale`, where a 32-bit shift turned out to be a per-FRAME constant (SPEC.md §88.5.6.3, §88.5.6.4)

`cs_scale` was 14.6 ms a frame at 16.4 calls and had never been opened below
the top. Bracketed by phase — the same probe shape as Set 133's, `turnhold`:

| phase | cycles a call | |
|---|---|---|
| A the `pshr` ladder and the projection variant | 309 | 7.7% |
| **B three `cs_sdiff` and the `cs_odx` stores** | **1,101** | **27.6%** |
| C1 `cs_rot`'s prologue | 119 | |
| C2/C3/C4 the three `cs_dot` | 726 / 737 / 767 | **55.8%** |
| D the three `sar` to whole metres | 226 | 5.7% |
| **total** | **3,994** | |

**Finding 1, and it is arithmetic rather than a peephole.** Phase B built a
32-bit `coordinate x 256`, subtracted the 32-bit 16.8 eye position and shifted
the pair down `8 - pshr` — three times an object, 1,101 cycles for what is
three subtractions. **The shift distributes, exactly:** `c x 256` is divisible
by `2^s` for every `s <= 8`, so

    (c * 256 - p) >> s   ==   (c << (8 - s))  -  ceil(p / 2^s)

for every integer `c` and `p`, and `ceil(p / 2^s)` is `sar(p + 2^s - 1, s)` —
**a property of the frame, not of the object**. So nine of them are computed
once a frame (`cs_eyeshift`, three axes by three scales) and the call site is
`shl ax, cl` and a word subtract. `cs_sdiff` is deleted, and so is the ladder
inside it that tested `[cs_pshr]` on every one of three calls for an answer
that could not change between them. **1,101 → 457 cycles**, at a cost of
**+0.38 ms** on `cs_matrix`.

**Finding 2 is Set 133 one subject along, with the registers the other way
round.** `cs_rot`'s vector lived in `cs_rvx`/`cs_rvy`/`cs_rvz` and `cs_dot`
read it back three times a row, three rows — nine loads, three `call`/`ret`s
and an `add si, 6` a row around nine `MUL14`. In `cs_flatverts` the fix was to
put the SCALAR in BX, because `imul bx` leaves BX alone; here the multiplicand
must be AX and it is the matrix element that varies, so the vector needs three
registers of its own. **CX, SI and BP** are free, DI accumulates, and the two
finished rows park on the stack — a byte and a clock cheaper each way than the
bss words, which are now gone. **2,365 → 1,979 cycles**, and `cs_rot` is 71%
multiply where it was 59%.

Same-session control, NEW/BASE/NEW, tier 3, call counts identical in every arm:

| | `cs_scale` | `cs_matrix` | frame |
|---|---|---|---|
| `turnhold` | 14.53 → **10.99 / 10.99** ms | 1.15 → 1.53 | 247.4 → **244.1** (4.04 → **4.10 fps**) |
| `bank` | 13.14 → **9.64 / 9.87** | 1.15 → 1.54 | 239.9 → **237.3** (4.17 → **4.21**) |
| `climb` | 6.23 → **4.83 / 4.83** | 1.22 → 1.53 | 149.5 → **149.2** |

A call is **4,229 → 3,199 cycles, −24%**, and the phase probe attributes −644
to the origin and −386 to the rotation — which **sums to −1,030, the A/B's
figure to the cycle**. That agreement is worth more than either number alone:
the probe's own scene drifted between the two runs (5.8 calls a frame against
19.0), so phases A and D moved for reasons that are not the change, and the
two that did change still land on the total.

**+148 bytes of image and +10 of bss.** `cs_eyeshift`'s `s = 8` group is a
byte move rather than eight `sar`/`rcr` pairs — 28 bytes and 84 clocks, and
the same trick `cs_sdiff`'s whole-metre arm always used.

**649 frames over seven pinned profiles are pixel-identical.** An identity is
a claim about every input, so it is the only kind of change where the gate is
not a formality: `(A - B) >> s == A>>s - ceil(B/2^s)` is true, and
`A>>s - (B>>s)` — the version anybody would write first — is off by one
whenever `B` has low bits set.

### Set 138 — CLEAR SKIES: the flight model gets a tier, and 55% of it was one walk (SPEC.md §88.7.13)

`cs_step` is 10.8 ms a frame at three calls and had never been opened at all —
there was no profiler tier below it. Adding one (`skiesprof --tier 6`, TIER1
plus the flight model's own calls) answered it in a single run:

| `cs_step`'s calls, `turnhold` | ms a frame |
|---|---|
| **`cs_collide`** | **5.92** |
| `cs_move` | 1.00 |
| the aeroplane's own attitude proc | 0.46 |
| `cs_sin` x3, `cs_cos`, `cs_lift`, `cs_fence`, `cs_msgage` | 0.81 together |
| the model's own arithmetic (exclusive) | 2.41 |

**One call was 55% of the flight model**, and what it does is walk every
object in the picked location's world — three times a frame — asking whether
the aeroplane is inside its footprint in x, in z, and below its top. It asked
in that order, and **the y question is the expensive one**: an object's top is
its base plus the height of its model's TALLEST LEVEL, so answering it chases
the object to its model, the model to its vertex table, and multiplies by six
to index the last level. Every collidable object paid that to be told it was
250 m below.

`cs_ctop` holds that word per object now — filled at `cs_wldpick`'s success
exit, the only place it can change — so the walk opens with `cmp bp, [di]`.
An object that cannot be hit carries **−32768**, so the same compare rejects a
non-collider and the `CSO_COLLIDE` test leaves the loop entirely.

**A world-wide maximum was the first idea and the numbers killed it.** Paris'
tallest collidable top is the Eiffel Tower's **324 m** and every pinned profile
flies at 300, so one object of 47 would have kept the whole walk alive for the
other 46. Per object, 46 of the 47 now reject on the first compare.

| tier 1, 16 frames | `cs_step` control | + the table | frame |
|---|---|---|---|
| `turnhold` | 10.77 ms | **7.63 / 7.63** | 244.1 → **241.0** (4.10 → **4.15 fps**) |
| `bank` | 10.61 | **7.63 / 7.63** | 237.3 → **234.1** (4.21 → **4.27**) |
| `climb` | 9.57 | **9.70 / 9.70** | 148.6 → 148.7 |

**`climb` costing +0.13 ms is the honest half of it**, and it is the right way
round: on the runway the aeroplane is below everything, so the new first
compare never rejects and the walk pays it before doing the work it always
did. A frame on the ground is the cheapest one the program draws.

**The gate here is not the pixels.** A collision table that is subtly wrong is
an aeroplane that flies through a building, and no screenshot shows that until
it happens — so `cs_ctop` is read back off a running machine and checked row
by row against the arithmetic it replaces (**47 of 47 agree**). 647 frames over
seven pinned profiles are pixel-identical, and the soak's `skiescrash` passes
with the other 28 skies rows.

**The method note is that the tier paid for itself in one run.** Four rounds of
this work have started by bracketing a routine's internals; this is the first
where the bracket table did not exist, and adding nine rows to `skiesprof`
turned "10.8 ms and never opened" into "one call, 55%, here is which" before
any code was read. The instrument is cheaper than the reading.

---

### Set 139 — the resumable walk against an APP-SIDE walker plotting `OSAPI_GFX_LINE` (docs/plans/completed/GFX-EMBEDDABLE-PLAN.md 3.2)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla` |
| harness | `tests/gfxbench`, six new rows: `kwalk n=N x8` / `aline n=N x8` |
| subject | eight live walks stepping N pixels a frame, two ways |
| date | 2026-09-09 |

docs/plans/completed/GFX-EMBEDDABLE-PLAN.md 3.2 asks whether a package holding its own
Bresenham can plot through `OSAPI_GFX_LINE` — one call a frame-segment,
`(p_prev, p_now)` — instead of asking the kernel to step a block the kernel
holds. SPEC.md 5.6.2 makes a line's pixel set a pure function of the endpoint
PAIR, so replaying the same segments erases exactly what they drew; the
question was never correctness, it was cost.

#### The rows

| pixels a block a frame | `gfx_lstepv` x8 | 8 x `gfx_line` | |
|---:|---:|---:|---|
| 1 | **5,243.9 µs** | 7,884.8 | kernel **1.50x** |
| 3 | **7,703.8** | 10,496.9 | kernel **1.36x** |
| 10 | 16,271.5 | **9,179.6** | app **1.77x** |

**The two sides have different SHAPES, and that is the whole finding.** The
kernel walk is linear and agrees with SPEC.md 5.6.8 to within 3% — a fitted
intercept of **4,013 µs** for eight blocks (5.6.8's ~480 µs a block setup x 8 =
3,840) and **1,230 µs** a pixel across the eight (5.6.8's ~175 x 8 = 1,400,
measured 154 a pixel a block). The `gfx_line` side is **near enough FLAT**:
986 µs a call at two pixels and 1,147 at eleven, because a short line is its
own fixed part and almost nothing else.

**So the crossover is at about FOUR pixels a block a frame**, from the kernel's
own line against the app's flat band: (9,180 − 4,013) / 1,230 = **4.2**. The
plan predicted 2, on a `gfx_line` fixed part of 714 µs taken from the intercept
of a 127-pixel row; the real fixed part for a SHORT line on this geometry is
**~1,150 µs**, and that is the correction.

#### What it decides

- **Missile Command's drain is well past the crossover.** `MC_DRNBUD` is 64
  pixels a frame over ~4 blocks — sixteen a block — where the kernel walk
  models at 4,013 + 1,230x16 = **23.7 ms** against a measured app-side
  **9.2 ms**. **2.6x, to the app.**
- **An ordinary trail is not — but the band is narrow.** One to three pixels a
  block a frame is what Cyclone's warp and Missile's missiles do, and the walk
  leads there against `gfx_line`; against `GFX_PIXEL` it leads only above
  ~1.3 a block. **What `gfx_lstep` is actually worth is a window of two to
  four pixels a block a frame**, and whether the two programs sit in it is a
  reading nobody has taken - `MC_DRN_RATE` is jittered per trail and
  `MC_DRNBUD` caps the queue at 64 a frame, so Missile spans the whole range
  inside one `gfx_lstepv` call.

So GFX-EMBEDDABLE-PLAN's wave 4 is **not free**, and the plan says so now: the
walk earns its 537/641 bytes on fine-grained animation and loses on coarse.

#### The THIRD route, off the same run's own rows — and it moves the answer

`aline` is not the only thing an app-side walker can plot through. The same
report carries **`GFX_PIXEL` at 539.52 µs**, and a walker that owns its state
knows each pixel's coordinates, so eight blocks stepping N pixels is 8N of
them. Against the walk's fitted `4,013 + 1,230N`:

| pixels a block a frame | `gfx_lstepv` x8 | 8 x `GFX_PIXEL` | 8 x `GFX_LINE` | best |
|---:|---:|---:|---:|---|
| 1 | 5,243.9 | **4,316** | 7,884.8 | **PIXEL**, 1.21x |
| 3 | **7,703.8** | 12,948 | 10,496.9 | **walk** |
| 10 | 16,271.5 | 43,162 | **9,179.6** | **LINE**, 1.77x |

**The walk is the best of the three only between about 1.3 and 4.2 pixels a
block a frame** — `4,013 / (4,316 − 1,230)` at the bottom and
`(9,200 − 4,013) / 1,230` at the top. Below it the per-block setup is bigger
than a whole `gfx_pixel`; above it the 154 µs marginal pixel is bigger than
amortising one `gfx_line` over the segment.

The walk's own decomposition checks out against SPEC.md 5.6.8 exactly: the
report's derived rows read **`lstep arrival` 142.49 µs** and **`lstep pixel`
637.70**, and 142.49 + 8 x 637.70 = **5,244** against a measured 5,243.9 for
`kwalk n=1 x8`. 5.6.8's own point — *"a one-pixel walk costs what a pixel
costs, because it is one"* — is why the bottom of the band exists at all: at
N=1 the walk IS eight pixels with a staging round each, and the staging is
what `GFX_PIXEL` does not pay.

#### One anomaly, left named rather than explained

`aline` is **non-monotonic**: a four-row segment is 1,312 µs a call and an
eleven-row one 1,147. Both are steep (dx = 1), so it is not the octant
dispatch; a `gfx_line_fast` eligibility refusal on one and not the other is the
obvious suspect and was not run down. It does not move the finding — the app
side is flat to ±15% across the range either way — but it is the kind of thing
Set 116's ICON_DRAW note was: worth its own look, and cheaper to write down
than to rediscover. The row was first built ADVANCING each iteration's
segments down the sandbox, and reads the same either way, so it is not the
clip region.

---

### Set 140 — `gfx_points` BUILT and measured (SPEC.md 5.6.9)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla` |
| harness | `tests/gfxbench`, rows `pts n=1 x8` / `pts n=3 x8` |
| subject | the same eight walks Set 139 stepped, handed over as coordinates |
| date | 2026-09-09 |

Set 139 ended by naming the slot that was missing. It is built:

| | |
|---|---:|
| `pts n=1 x8` — 8 points | **1,662.69 µs** |
| `pts n=3 x8` — 24 points | **4,317.97 µs** |
| fitted **per point** | **165.96 µs** |
| fitted **arrival** | **335.0 µs** |

Two points fit `arrival + N x marginal` exactly, which is the whole shape of
the row. **The marginal was estimated at ~170 µs from the walk's own 154 plus a
full `gfx_ls_addr`; it measures 165.96** — 2.4% out, and the reason it is close
is that the body IS `gfx_lstep_mono`'s with the Bresenham advance replaced.

#### Against the three routes Set 139 measured

| pixels a block a frame | `gfx_lstepv` x8 | 8 x `GFX_PIXEL` | 8 x `GFX_LINE` | **`GFX_POINTS`** |
|---:|---:|---:|---:|---:|
| 1 | 5,243.8 | 4,316.3 | 7,884.7 | **1,662.7** |
| 3 | 7,704.2 | 12,949.0 | 10,497.0 | **4,318.0** |
| 10 | 16,272.0 | 43,163.2 | **9,180.0** | 13,611.5 *(fit)* |

- **It is the best route below 6.66 pixels a block a frame** — Set 139
  predicted 6.6 from the estimated marginal.
- **It beats the resumable walk out to 37.7**, which is past anything in the
  tree. `MC_DRNBUD` caps Missile's drain at 64 pixels a frame over ~4 blocks,
  which is sixteen.

> **So `gfx_lstep` is no longer the best route at any n a shipped program
> uses**, which is what Set 139 said it would take and what
> docs/plans/completed/GFX-EMBEDDABLE-PLAN.md wave 4 was waiting on.

#### What it cost

Per-symbol from `[map all]`, reconciled against the section lengths:

| | `.text` | + cell | + `.bss` | total |
|---|---:|---:|---:|---:|
| `kern_small` | **157** | 8 | 2 | **167** |
| `kern_big` | **211** | 8 | 2 | **221** |

Estimated at +150 / +165. `kern_small` is 17 over; `kern_big` is 56 over,
because the `gfx_pixel` fallback arm and the three gates in front of it cost
more than the estimate allowed. Both reuse `gfx_ls_box`, `gfx_ls_addr` and
`gfx_rowbase` and add nothing to them.

#### What is NOT established

**There is no correctness gate yet.** What the rows establish is that the draw
path *executes* — 165.96 µs a point is within 8% of the walk's own measured
marginal, and a loop that skipped every point could not cost that — and not
that the pixels land where they should. The body is `gfx_lstep_mono`'s
verbatim, which is an argument and not a check.

~~**Nothing shipped calls the slot**~~ — true when this set was taken and false
since: Cyclone, Missile, Tank, `SAVER.DRV` and Mines all commit through it now
(SPEC.md 5.12.5, 5.13), and Set 141 is what they cost.


### Set 141 — the embeddable library BUILT: what four programs and two kernels actually did (SPEC.md 5.12, docs/plans/completed/GFX-EMBEDDABLE-PLAN.md waves 3-7)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla` — the GLaBIOS twin; the IBM ROM is not in this tree |
| harness | exec-breakpoint brackets around the one call under test, guest cycles from the emulator's own counter. `tests/paintstroke.py` is the one that shipped as a row |
| subject | every headline figure waves 3–7 are quoted on |

**Everything here is GUEST CYCLES between two breakpoints, not arithmetic.**
Set 139's window was the thing this set was supposed to resolve and it did,
twice in the same direction: the model over-predicted the win in both places it
was checked.

#### 134.1 The stroke's screen half (SPEC.md 42.23.8)

Paint rasterises a one-pixel stroke twice — into its 1bpp canvas, then onto the
glass. Bracketed between the call and its return, median of ~23 segments:

| route | cycles | µs | |
|---|---:|---:|---|
| `OSAPI_GFX_LINE` — §42.8's | 10,646 | 2,231 | was |
| `pt_blit` of the segment's rect | 14,268 | 2,989 | **refused, +34%** |
| `OSAPI_GFX_BLIT1` direct | **9,243** | **1,937** | ships, −13% |

**The middle row is the one to remember.** *"Commit the damaged band with one
blit"* reads as *"call `pt_blit`, which the program already has"* — and
`pt_blit` is the path for everything that **cannot know what it changed**, so
it pays a clip, an inked-table band walk and a decode setup before it reaches a
blit at all. A stroke segment knows exactly what it changed. The same trap is
waiting wherever a program has a general repaint routine and a specific one is
called for.

#### 134.2 Pixels a block a frame — the reading the walk's window needed

Read off the descriptor arrays `gfx_lstepv` was actually handed, over ~14 guest
seconds of play:

| | live blocks a call | pixels a call | **pixels a BLOCK** |
|---|---:|---:|---:|
| Cyclone | 10.43 | 38.68 | **3.71** |
| Missile | 3.64 | 10.08 | **2.77** |

Both inside `GFX_POINTS`'s best-route window (≤ 6.66, Set 140), Missile further
in — and **that ordering predicted the result**, which is the only part of the
model that survived intact.

> **Set 143 re-took this slot on the real caller and both figures moved.** Set
> 133's geometry is eight VERTICAL columns, which is the one shape in which the
> points' incoherence does not show; a game's trails are y-major. A point is
> **573 cycles rather than 903** since SPEC.md 5.6.9.3, so any arithmetic
> resting on the older marginal wants re-doing against 136.

#### 134.3 …and what the conversion was worth

Guest cycles inside one batch-step call, bracketed entry to exit:

| | before | after | |
|---|---:|---:|---:|
| Cyclone `cy_dsc_run`, median | 75,537 | 68,596 | **−9.2%** |
| …mean | 66,872 | 58,759 | −12.1% |
| Missile `mc_dsc_run`, median | 18,429 | 12,250 | **−33.5%** |
| …mean | 13,589 | 10,110 | −25.6% |

**The arithmetic predicted −41% and −47%.** It is right about the ordering and
about the sign and wrong about the size, in both cases the same way: a point
committed through `gfx_points` costs more than Set 140's marginal 165.96 µs when
the points are SCATTERED, because `gfx_ls_box` re-resolves and every point pays
a full `gfx_ls_addr`, where the walk carried its framebuffer byte and bit mask
forward. Set 140 measured eight walks stepping in step; a game's warp does not.

> **SET 135 RE-TOOK THE MISSILE ROW DETERMINISTICALLY AND THE MEAN ABOVE DOES
> NOT SURVIVE IT.** These are medians over LIVE PLAY on two trees playing two
> different games. On one game run twice, the median holds (−26.3% and −24.8%
> against this −33.5%) and the mean is **−1.6% to −4.6%, not −25.6%** — the
> distribution changed shape rather than shifting, the tail getting a quarter
> dearer as the typical call got a quarter cheaper. **Quote Set 142.2 for this
> call and Set 142.1 for what a frame and a game do with it.**

#### 134.4 What it bought the kernel, and what it cost the apps

| | `.text` | `.bss` |
|---|---:|---:|
| `kern_small` | **−493** | −20 |
| `kern_big` | **−597** | −20 |

`kern_big` **uncrosses an image rung** with it, so a further 512 bytes of every
machine's RAM come back on top of the sum.

Against, in four package images and none of it resident: Cyclone +238 and 384
of bss, Missile +251 and 384, Tank +236 and 256, `SAVER.DRV` +392 (a driver's
bss ships inside its image). **That is the premise made good rather than
asserted** — duplicate code only used by programs that monopolise the machine
anyway, instead of permanently spending kernel RAM on them — and the programs
got faster doing it.


### Set 142 — the SAME GAME twice: Missile's walk conversion, deterministically (SPEC.md 48.16.2)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_5150_herc_gla` |
| harness | `tests/mcperf.py` over `apps/missile/mcbench.inc` — a fixed seed, scripted shots, 400 frames back to back, exec-breakpoint brackets on the frame and on `mc_dsc_run` |
| arms | `2324ede` (the kernel walk, `OSAPI_GFX_LSTEPV`) against this branch (the app-side walk, `gfxe_wstepv` + `gfxe_pput`) |

**Set 141.3 is the reason this exists.** It priced the conversion over LIVE
PLAY — two trees playing two different games, medians over whatever the waves
happened to do. Set 141.2 had to measure blocks-per-call separately for exactly
that reason. This runs one game twice, and **the two arms end on the same state
checksum in both scenarios** (`C3B7` busy, `6430` calm), so what follows is a
comparison rather than two numbers.

#### 135.1 The whole game

| | busy (a shot every 7 frames) | | calm (every 29) | |
|---|---:|---:|---:|---:|
| | kernel walk | app walk | kernel walk | app walk |
| 400 frames, cycles | 68,767,775 | **68,511,561** | 54,449,606 | **53,696,467** |
| | | **−0.37%** | | **−1.38%** |
| median frame, cycles | 144,038 | **142,146** | 112,924 | **107,168** |
| | 30.18 ms | **29.78 ms, −1.30%** | 23.66 ms | **22.45 ms, −5.10%** |
| system ticks | 262 | 261 | 207 | **204** |
| state checksum | C3B7 | C3B7 | 6430 | 6430 |

#### 135.2 …and the converted call inside it

`mc_dsc_run`, entry to `.out`, over the same runs. Empty calls (`jcxz .out`,
about a fifth of them) are separated out because they cost nothing and would
otherwise move a mean without meaning anything.

| | busy | | calm | |
|---|---:|---:|---:|---:|
| | kernel | app | kernel | app |
| calls / of them empty | 1,074 / 239 | 1,079 / 240 | 1,027 / 187 | 1,023 / 187 |
| walks a non-empty call | 3.53 | 3.53 | 2.63 | 2.63 |
| **median, non-empty** | 27,434 | **20,217** | 17,558 | **13,211** |
| | | **−26.3%** | | **−24.8%** |
| mean, non-empty | 27,754 | 27,309 | 19,734 | 18,833 |
| | | −1.6% | | −4.6% |
| **max** | 79,224 | **99,398** | 75,833 | **98,903** |
| | | **+25.5%** | | **+30.4%** |
| share of the run | 33.70% | 33.44% | 30.48% | 29.37% |

#### 135.3 What it found, and it is not what Set 141.3 says

**The median is confirmed and the mean is refuted.** Set 141.3 reported the
Missile call at −33.5% median and −25.6% mean; deterministically it is **−26.3%
and −24.8% median** — same sign, same order, close enough — and **−1.6% and
−4.6% mean**. The two statistics have parted because **the distribution changed
shape**: the typical call got a quarter cheaper and the expensive tail got a
quarter to a third DEARER. That is Set 141.3's own explanation for why its
model over-predicted, arriving as a measurement — a point committed through
`gfx_points` costs more when the points are SCATTERED, and the worst calls are
the ones laying a whole new trail at once.

**So the game gets 1–5% faster, not a third** — and 135.4 is why that sentence
is not the whole answer: the busy scenario's 0.37% is a REDISTRIBUTION, and it
moves four frames in four hundred across §44.1's tick deadline. The arithmetic
closes exactly:
`mc_dsc_run` is 30–34% of the run, its TOTAL falls 1.1% (busy) and 4.9% (calm)
once the tail is counted, and 30% × 4.9% is the 1.38% the whole calm run moved.
A per-call median is not a frame and a frame is not a game, and this is the set
where all three are on the table at once.

**The batch size is not the explanation, which had to be checked.** The obvious
reading of the gap is that this scenario is busier than live play, and it is
not: 3.53 walks a non-empty call against Set 141.2's 3.64 live. The calmer arm
at 2.63 gets a BIGGER whole-game win (−5.10% median frame against −1.30%),
which is the direction Set 140's window predicts — `GFX_POINTS` is at its best
with few points — but the effect is in the frame rather than in the call.

#### 135.4 It is a REDISTRIBUTION, and the tick deadline is where that costs

The whole-run figure is a wash in the busy scenario (−0.37%), so the natural
reading is that nothing much happened. Both arms play the same game, though,
so frame N in one is frame N in the other and the two runs compare **pairwise**
— which is a far sharper question than two distributions, and it says the
opposite of "nothing much".

| | busy, 400 frames, paired |
|---|---|
| frames faster on the app walk | **182** |
| frames slower | **218** |
| total | **−0.38%** |
| the 200 QUIETEST frames | **−4.63%** |
| the 40 BUSIEST frames | **+2.53%** |

| percentile | kernel walk | app walk | |
|---|---:|---:|---:|
| p50 | 143,082 | 141,446 | **−1.1%** |
| p75 | 218,548 | 220,122 | +0.7% |
| p90 | 285,806 | 291,916 | **+2.1%** |
| p95 | 315,964 | 330,576 | **+4.6%** |
| p99 | 432,172 | 449,380 | **+4.0%** |

**So the time was MOVED and not spent**: the quiet frames pay for the busy ones.
That would be a free trade if a frame's cost were linear in what the player
sees, and it is not — §44.1 is a **cliff**. `mc_worker` sleeps to a deadline of
one tick, and a frame that crosses it does not make the rate sag, it HALVES it.

| | kernel walk | app walk |
|---|---:|---:|
| frames over one tick (54.93 ms) | **56 of 400** | **60 of 400** |
| newly over, pairwise | | **6** |
| newly under, pairwise | | **2** |
| frames over 2 / 3 / 5 ticks | 2 / 2 / 1 | 2 / 2 / 1 |

**Four net frames in four hundred — 1% — and it is EXACT rather than
indicative.** Two independent runs of each arm give 56, 56, 60, 60; the
within-arm noise is **0 newly-over and ±0.01% of total** and all four
cross-arm pairings give the same 6 and 2. Nothing here is a sampling artefact.

And the six were all standing on the line already: 52.20 → 57.04, 52.96 →
57.98, 52.81 → 56.47, 53.92 → 54.98, 54.12 → 55.07, 52.81 → 55.31 ms against a
54.93 ms tick. **Three of the six cross by under 0.4 ms.** The worst frames are
untouched — the 2-, 3- and 5-tick frames are the same count in both arms, and
the maximum is 1,313,399 against 1,312,551, marginally in the app walk's
favour. This is not the peak getting worse; it is the shoulder of the
distribution rising through a threshold that happens to sit on it.

**Where it comes from** is 135.2's tail, one level down: `mc_dsc_run`'s p95 and
p99 are **+34% and +36%** where its median is −26%, and the expensive calls are
the ones laying a whole new trail at once — many SCATTERED points through
`gfx_points`, which is Set 141.3's own explanation for its over-prediction. The
busiest frames are the ones with a launch in them.

**The lever is §48.15's drain budget** — `MC_DRNBUD` bounds how much trail a
frame erases and was calibrated against the kernel walk's per-pixel cost, so a
budget that no longer matches the commit it is spending is the mechanism.
**135.5 is that re-tune, and it took the count back to 57 against the
pre-conversion 56** for one frame in four hundred of extra smoke.

#### 135.5 The re-tune: `MC_DRNBUD` 64 -> 32, and what fixed it

135.4 named the drain budget as the lever and did not pull it. Pulling it
needed one more measurement first — **which producer fills the expensive
batches** — because `mc_dsc_add` has three callers and re-tuning the wrong one
would have been a look change for nothing. `mc_dsc_run`'s median against the
pixels it was handed:

| pixels in the batch | kernel walk | app walk | | cyc/px, kernel | cyc/px, app |
|---|---:|---:|---:|---:|---:|
| 1–8 | 21,665 | **13,425** | **−38%** | 3,710 | 2,307 |
| 9–16 | 28,679 | **19,639** | **−32%** | 2,662 | 1,823 |
| 17–32 | 29,423 | 37,309 | **+27%** | 1,205 | 1,530 |
| 33–64 | 53,649 | 75,503 | **+41%** | 1,082 | 1,523 |

**The crossover is between 16 and 17 pixels, and it is an AMORTISATION
difference rather than a constant one.** The kernel walk's cost per pixel falls
by 3.4x across that range because it carried a framebuffer byte and bit mask
forward; `gfx_points` re-resolves per point and stays near 1,500 whatever the
batch. So a big batch is exactly where the conversion loses, and `MC_DRNBUD` =
64 put every drain batch there — the other two producers add a missile's speed
each and never leave the 1–16 rows.

The sweep, busy scenario, everything else fixed:

| `MC_DRNBUD` | 400 frames | p90 | p95 | p99 | over one tick | smoke frames |
|---|---:|---:|---:|---:|---:|---:|
| *(kernel walk, 64)* | 68,802,005 | 285,806 | 315,964 | 432,172 | **56** | 240 |
| 64 — as shipped | 68,541,774 | 291,916 | 330,576 | 449,380 | **60** | 240 |
| 48 | 68,465,106 | 286,012 | 330,656 | 445,060 | 59 | — |
| **32 — taken** | **68,298,000** | 280,396 | 320,130 | 387,172 | **57** | **241** |
| 24 | 67,530,664 | 266,932 | 313,866 | 418,266 | 43 | 263 |
| 16 | 66,660,576 | 247,996 | 294,940 | 404,298 | 30 | — |

**32 is not the empirical optimum and is deliberately not chosen as one.** 24
and 16 fix the deadline further — 43 and 30 against the pre-conversion 56 — and
both cross a line: `MC_DRNRATE` is 24, the per-trail cap, and a budget at or
below it caps a SINGLE trail's drain, which is a different promise from the
one this constant makes (SPEC.md 48.15). 16 costs 23 extra frames of smoke on
screen for it. **32 is the smallest value that leaves the per-trail rate
alone**, and `%if MC_DRNBUD < MC_DRNRATE` now refuses the build below it.

**Its cost is one frame in four hundred** (240 → 241 with the queue non-empty)
and one more queue entry alive at once (5 → 6, against `MC_MAXDRN` = 16). The
calm scenario comes out ahead of the tree it came from on both counts: **21
frames over a tick against 24**, 187 smoke frames against 186.

**The surprise is that it does LESS work.** The same pixels erased on a smaller
per-frame budget is 0.4% cheaper overall, and repeatably so across the whole
sweep — 68.54M at 64 down to 66.66M at 16, monotonically. A trail that drains
more slowly is more likely to be under a burst when one arrives, and SPEC.md
48.19 gives those pixels to the burst: slower draining sheds work to a routine
that was going to run anyway. Nothing in 135.4's reasoning predicted that, and
it is the reason the re-tune has no downside to weigh beyond the smoke.

**And the conversion is still the right trade**, which this set does not
disturb: it took **−597 bytes of `.text` and an image rung** out of `kern_big`
(Set 141.4) for +251 bytes of one package image, and the game is faster rather
than slower. What is corrected is the size of the win, and the place to quote
it is 135.1 rather than 134.3.

### Set 143 — `gfx_points` inlined and specialised: 903 -> 573 cycles a point (SPEC.md 5.6.9.3)

| | |
|---|---|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapters | `os8088_5150_herc_gla`, `os8088_5150_cga_gla`, `os8088_xt_vga` |
| harness | `tests/mcperf.py --pts` — the deterministic Missile run of Set 142, with the KERNEL's `gfx_points` bracketed and the arrays it is handed read back |
| subject | the one slot §5.12.7 left standing: every app-side walker in the tree commits through it |

**This set exists because Set 140 measured the slot on the wrong shape.** That
was gfxbench's geometry — eight VERTICAL columns — and the figure it produced
was fine and hid everything interesting. Read off the real caller instead:

| | before | after | |
|---|---:|---:|---:|
| arrival | 2,928 | 3,200 | +272 |
| **a point** | **903** | **573** | **−36.5%** |
| instructions a point | 52.7 | **31.1** | **−41%** |
| cycles an instruction | 17.15 | 18.40 | |

**The load-bearing number is 17.15 cycles an INSTRUCTION**, and it is not a
rounding — the arrival fits the same ratio (148 instructions, 19.8 each). On
this path an 8088 is fetch- and operand-bound, so **the currency is
instructions removed and not clocks saved**: a routine that looks cheap by
clock count is not, and the 41% fewer instructions is where the 36.5% comes
from.

#### 136.1 The obvious optimisation is refused by the geometry

Caching the resolved row, or the framebuffer byte, is what anyone would reach
for first. It buys nothing here, and only measuring says so:

| | |
|---|---:|
| consecutive points sharing a ROW | **0.4%** |
| …sharing a framebuffer BYTE | **0.3%** |
| points per byte touched | **1.00** |

A sampled array says why in one line — `297,50 297,51 296,52 296,53 296,54` —
**y-major**, which is what a falling missile is. `y` moves every point and `x`
every second or third, and the byte is (x>>3, y), so neither cache ever hits.
Set 140's vertical columns are the one shape where that is invisible.

#### 136.2 What was done instead, all of it data-independent

- **`gfx_ls_addr` is gone into the loop.** It was a call inside this loop, and
  `gfx_points` was its only caller once §5.12.7 took the walk family out — so
  inlining it is a move, not a duplication. `gfx_rowbase`'s fast path went with
  it: a call whose whole body is four instructions.
- **The caller's array is in DS and the framebuffer in ES**, both set once, so
  the loop loads **no segment register per point** where it loaded two. Kernel
  words are reached `cs:` (`.bss` and `.text` share the segment) and
  `vid_rowtab` stays `ss:`.
- **The bit comes from a table.** `shr bl, cl` is 8+4n clocks and wants CL,
  which is the loop counter's.
- **Three loops, one per ink class.** Ink commits with `or [es:di], bl` and
  paper with `and [es:di], bl` — ONE read-modify-write instruction where the
  general form is seven. Only the dither class needs the general form.
- **The hot path is straight**: the clip-rect miss and the row past the row
  table both live after `loop`, so a point executes no jump but the loop's own.

#### 136.3 What it did to the game, and what it cost

| Missile, 400 deterministic frames | Hercules | CGA |
|---|---:|---:|
| whole run, before | 68,298,000 | — |
| whole run, after | **63,836,496** | **52,823,161** |
| | **−6.5%** | |
| frames over one tick, before | 57 of 400 | — |
| frames over one tick, after | **39 of 400** | **17 of 400** |
| cycles a point, after | 573 | **547** |

**Against the tree this arc started from** — the kernel walk at `MC_DRNBUD` 64
— the game is **68,802,005 → 63,836,496 cycles, −7.2%**, and frames over the
tick are **56 → 39**.

The break-even is under one point: +272 of arrival against −330 a point, so
any call with a single point in it is already ahead, and the real caller hands
over 15.8.

**Bytes: `.text` +329, `.bss` 0, `.cold` 0.** `kern_big` crosses no rung (this
branch's arc had already freed four). **`kern_small` does cross one** — 74,981
→ 75,493 — so the 128KB floor machine pays 512 bytes of heap for it and stands
at **52.5 KB free** (`tests/small128.py`). That is the trade stated rather than
buried: the floor machine is also the machine a 36% faster point loop is worth
most to.

#### 136.3.1 Where the +329 went, since it is NOT what a move costs

The obvious model — a routine moves from A to B, so B grows and A shrinks —
predicts about zero, and it is right about the part it describes. Symbol spans,
both builds:

| | before | after | |
|---|---:|---:|---:|
| the early-out | 5 | 5 | |
| prologue, the VGA gates and `.slow` | 72 | 74 | +2, the `push ds`/`pop ds` |
| setup and the class dispatch | 21 | 44 | +23 |
| **the loop** | **104** | **394** | **+290** — 146 dither, 125 paper, 123 ink |
| epilogue | 9 | 10 | +1 |
| `gfx_pt_box` + `gfx_pt_row` | 0 | 26 | +26 |
| `gfx_bitset` + `gfx_bitclr` | 0 | 16 | +16 |
| `gfx_ls_ink` | 10 | 10 | |
| **`gfx_ls_addr`** | **29** | **0** | **−29** |
| **total** | **250** | **579** | **+329** |

**ONE loop went 104 → 123 bytes**, and that is the number the move model is
about: +19 despite absorbing `gfx_ls_addr`'s body *and* `gfx_rowbase`'s fast
path, because it gave back a call, a `push`/`pop` pair, the per-point class
test and five instructions of commit. Take the 29 bytes of `gfx_ls_addr` off
that and the inlining is **−10 bytes net**, exactly as it ought to be.

**+290 of the +329 is the loop being emitted THREE TIMES**, which is not a move
at all. That is the price of the one-instruction commit, and it is the change
that bought the most.

Two smaller terms have nothing to give back by construction. **`gfx_rowbase` is
not deleted** — its own comment calls it *the fixed cost of every drawing call
in the machine*, and `gfx_fill`, `font_char` and the rest still call it — so
inlining its fast path here is pure addition. And the bit tables replace a
shift that was *inside* the loop, so they add 16 while removing bytes from a
body that is then emitted three times.

#### 136.3.2 …and what the THREE loops are worth, built both ways

The expansion is not forced by anything. `gfx_ls_ink` resolves a colour to
three 1bpp classes — `FF` ink, `00` paper, `01` dither (§5.4.2) — and
specialising the commit per class is what turns nine instructions into one.
One loop can serve all three; it has to ask the class per point and keep the
general read-modify-write, which is what the routine did before. Both were
built and measured on the same deterministic run:

| | before | ONE loop | THREE loops |
|---|---:|---:|---:|
| `.text` | 48,870 | **+72** | **+329** |
| `gfx_points` span | 211 | 270 | 527 |
| instructions a point | 52.7 | **38.7** | **31.1** |
| cycles a point | 903 | **665** | **573** |
| Missile, 400 frames | 68,298,000 | 65,142,657 | **63,836,496** |
| frames over one tick | 57 | 46 | **39** |
| screen hash | `28bc481…` | `28bc481…` | `28bc481…` |

**So the split costs 257 of the 329 bytes and delivers 92 of the 330 cycles**
— 78% of the bytes for 28% of the win, which is exactly the shape a duplication
has and is worth stating rather than implying. The other three changes are the
bargain: 72 bytes for 238 cycles a point.

**Taken: three loops on `kern_big`, ONE on `kern_small`.** The question a
duplication asks is *do we spend N resident bytes for M cycles?*, and it
answers differently per machine — yes at 257 for 92 on the build with memory,
no on the build with 128KB. Measured on the floor machine, `gfx_points` is
**215 bytes against 472**; `kernel.bin` is **75,493 either way**, so the file
size cannot see the decision at all and the symbol span is what to read
(CLAUDE.md's *rungs are temporary, bytes are forever*).

**And the `kern_small` rung is crossed EITHER WAY.** The one-loop build is
74,981 → **75,493**, the same figure the three-loop build gives: the slack in
that rung was under 72 bytes, so the floor machine's 512 is the price of the
inlining and not of the expansion. An earlier revision of this set said the
lever was the expansion; it is not, and there is no version of this change that
is free there short of not making it.

#### 136.4 The pixels are gated, not asserted

`tests/mcperf.py` hashes the screen 400 deterministic frames into a Missile
game. Before and after, on three adapters with different geometry and banking:

| adapter | before | after |
|---|---|---|
| Hercules | `28bc48113a562257` | `28bc48113a562257` |
| CGA — different banking, so `gfx_rowbase`'s bank path | `9a23245295c71fbe` | `9a23245295c71fbe` |
| VGA — the `.slow` planar arm, untouched | `9ba6396856939c66` | `9ba6396856939c66` |

Eighteen registered rows pass with it, `gfxpoints` and `gfxewalk` among them.
### Set 144 — the 176 ms was never measured, and the band that replaced it was 2.4× slower than the slot (SPEC.md §93.5.5)

| | |
|---|---:|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapters | `os8088_xt_vga` (mode 12h), `os8088_5150_herc_gla` (720×348), `os8088_5150_cga_gla` (640×200) |
| harness | breakpoint pair on the package's own `dd_play_line`, guest cycle counter |
| date | 2026-09-08 |

Set 121 ends by ruling out the pen and the phase and naming three things to
check above `font_run`. **The answer is none of the three: the 176 ms was not a
measurement.** It was inherited from two sentences in this tree that described
the pre-§6.1.10 world in the present tense, one of them `font_run`'s own header
docblock; Set 121's other half is the correction to those. This set is what the
line actually costs, and what the renderer built on that number costs beside it.

#### The instrument

An exec breakpoint on `dd_play_line`'s entry, the near-call return address read
off the task stack (SS:SP), a second breakpoint there, and the difference of
`status()["cycles"]`. **The minimum of nine samples**, because an IRQ0 or a
mouse packet landing inside the window adds an ISR to a sample and never
subtracts one — and in practice eight of nine samples were bit-identical, so
the window is short enough that the tick usually misses it.

No rebuild is needed to point it at a package: a probe assembly emits the code
label's org-0 offset, and the package's segment comes out of its window record.

#### The measurement

`dd_play_line` end to end — a nineteen-character line, `CWHITE` on `CBLACK`, at
an x rounded down to the byte grid — in three builds that differ only in
`dd_text`:

| adapter | band, as first written | band, cell-outer | `OSAPI_FONT_RUN` |
|---|---:|---:|---:|
| VGA 640×480 | 12,882 µs | **4,887** | 5,422 |
| Hercules 720×348 | 12,969 | **4,988** | 5,663 |
| CGA 640×200 | 12,986 | **5,000** | 5,797 |

The `font_run` column agrees with Set 121's `FONT_RUN 19 col/blk` — 4,891 µs
for the bare run against 5,028 µs measured here for `dd_text`'s wrapper around
it, the difference being the caller's own string walk and stack frame. Two
independent harnesses, 2.8% apart.

#### The finding, and the tell that was in the table all along

**The band as first written was 2.4× slower than the slot it was written to
replace.** It composed ROW-outer and CELL-inner, so the whole glyph lookup —
two bounds compares, a shift and two adds — ran eight times a character instead
of once: **393 cycles a band byte**. Cell-outer with the eight stores unrolled
is 2.6× faster.

The tell is the first column, and it is the kind that is free to notice:
**three adapters whose `gfx_blit1` costs differ by a factor of two agree to
0.9%**. A cost that does not move with the adapter is not in the blit. That one
comparison would have found this at any point in the three weeks the wrong
version shipped, and nobody made it because the number it was being checked
against was 176 ms and 12.9 looked like a triumph.

#### What it does not say

At **twice a second** the play line is under 2% of the machine at either cost,
so **neither renderer is why that attract screen ran at 9.8 fps**. The 46% it
was overrunning by belongs to the two fixes that landed in the same commit —
a pellet blink that walked all 868 tiles three times a second, and two 16-bit
`div`s per tile lookup from a dozen call sites a tick. Three fixes and one
measurement afterwards cannot attribute, and Part 7's rule is the one that was
broken here: **one row per thing changed.**

### Set 145 — where a DOT DELIRIUM frame goes, and the 677 ms nobody had priced (SPEC.md §93.5.3.1)

| | |
|---|---:|
| machine | **MartyPC**, cycle-accurate IBM 5150/XT, 4.77 MHz 8088 |
| adapter | `os8088_xt_vga`, mode 12h, tile 16×13, five actors, in play |
| harness | Set 137's breakpoint pair, on each proc in turn |
| date | 2026-09-08 |

| proc | µs, min of twelve |
|---|---:|
| `dd_render` — lock, clip, draw, unlock | 34,599 |
| `dd_draw` | 25,962 |
| `dd_actors_draw` — five actors | 23,111 |
| `dd_actor_emit` — one of them | 4,068 |
| `dd_blit` — the `gfx_blit1` under it | 1,856 |
| `dd_band_one` — the sprite into the band | 1,135 |
| `dd_band_build` | 886 |
| `dd_band_ground` / `dd_band_items` / `dd_band_others` | 102 / 209 / 323 |
| `dd_step` — one whole tick of game logic | **71** |
| `dd_draw`, the FULL-repaint outlier in the same sample | **677,018** |

Three findings, in the order they are worth having.

**A full repaint is 677 ms — twelve and a half ticks — and it was happening on
every lost life.** §93.5.3's own text had it at "~90 ms for the walls and ~36
for the dots", which is a 1bpp figure quoted for every adapter; on a VGA the
board is 448×403, the walls are 403 blit rows and the dots about eighty bands
of thirteen rows each, and `gfx_blit1`'s planar cost is per ROW rather than per
byte. The tell that it was per row is in the table: an actor band of 4–6 bytes
× 13 rows costs 1,856 µs where a pellet tile of 2 bytes × 13 rows costs ~550.

**It is what made a regression row flap.** `tests/dotdel.py` leg E measures
frames against the guest's own tick over eight seconds, and an unsteered Smiles
dies two or three times in that window: the row read **65.8%** in one soak lane
and **97.7%** standalone half an hour later, off the same binary. Nothing was
slow — the window sometimes contained two 677 ms repaints and sometimes none.
A rate measured over a window that can contain a rare event two orders of
magnitude above the mean is not a rate, and the fix was to stop the event
(SPEC.md §93.5.3 item 5) rather than to widen the window.

**And the logic is 0.2% of the frame.** `dd_step` — four ghosts thinking, line
of sight down a row or column, the eyes, collisions, the mode and fright clocks
and every animation counter — is **71 µs against one actor band's 4,068**. It
is worth writing down because the instinct on a 4.77 MHz machine is to price
the AI first, and on this evidence a maze game's AI is free and its renderer is
the whole bill.

### Set 146 — what a TONE costs, and why the dot's warble is not a performance question (SPEC.md §93.10.1)

Taken 2026-09-10 on MartyPC's cycle-accurate 4.77 MHz 8088, `os8088_5150_herc_gla`,
kern_big, `DOTDEL.O88` in play with `[dd_lives]` poked to 99 and `[dd_want]`
held left so Smiles keeps eating. Both figures are cycle counts read off the
guest's own counter with it **halted at a breakpoint**, so they are exact
rather than sampled; the minimum of 25 samples is quoted because an IRQ0
landing inside a bracket inflates a reading and never deflates it.

| bracket | cycles | µs | spread over 25 |
|---|---|---|---|
| `dd_wak_tick` entry → `.out`, on a tick that is **not** a bite's second syllable | **40** | **8.4** | min = median = max = 40 |
| `dd_tone` entry → after `call OSAPI_SND_TONE` | **1,997** | **418.4** | median 2,004, max 2,007 |

**418 µs is the number worth keeping.** It is what a package pays to change the
tone channel: the far call, `snd_tone_req`'s priority compare, `snd_tone_out`'s
two port writes and the owner-record stamp, all inside one `pushf`/`cli` window.
Set it against the table at the top of Part 2 — a bare `OSAPI_*` far call is
46.7 µs and a small `gfx_*` call is 756 — and a tone lands between the two,
which is not where the instinct puts it. **`OSAPI_SND_TONE` is fire-and-forget,
so a caller waits for nothing; it is not free.**

What §93.10.1's warble does with that: a bite is **two** `dd_tone` calls where
it used to be one, plus 8.4 µs on every tick for the test. At `DD_PCTPAC` = 100
a tile is `DD_TILET` = 4 ticks, so 4.55 dots a second:

| | µs a second | share of the machine |
|---|---|---|
| one note a dot (as it was) | 1,904 | 0.19% |
| two, plus the per-tick test | **3,960** | **0.40%** |
| what the warble ADDED | 2,056 | 0.21% |

The frame view is the one that decides it, and it is not the per-second view: a
bite's *first* syllable lands on the tick a dot was eaten and cost that much
before, so the new money is the *second*, landing on the next tick, which paid
nothing. A DOT DELIRIUM frame on this adapter is **44.13 ms of a 54.93 ms
tick**, so 418 µs is **3.9% of the slack**, on a quarter of the ticks. The
answer to "do we have the headroom" is yes, with the arithmetic attached.

### Set 147 — 1942 desktop splash on the XT (SPEC.md §101.5)

Measured 2026-09-28 by `tests/n1942front.py` on MartyPC's cycle-accurate
4.77 MHz 8088 models: `os8088_xt_vga`, `os8088_5150_cga_gla` and
`os8088_5150_herc_gla`, using the full kernel and cartridge game package.
The test brackets guest calls at the locked keyboard callback and checks
all reveal steps. Times include the native decoder, clipping and blit.

| operation (ms) | VGA | mono CGA | Hercules |
| --- | ---: | ---: | ---: |
| initial black surround and controls | 77.32 | 61.13 | 101.95 |
| slowest six-row decode/reveal step | 45.87 | 12.39 | 12.19 |
| complete cached repaint | 239.03 | 91.59 | 162.08 |
| player selection (pointer only) | 6.52 | 5.98 | 9.33 |
| slowest help/menu change | 59.40 | 57.85 | 69.13 |

The initial whole-image decoder took 470.93 ms on VGA before drawing. The
shipped implementation uses the existing window timer to decode and reveal
one six-row band, then returns. Every step stays below a 55 ms BIOS tick;
there is no background worker. The completed cache needs no further decode
until fullscreen reuses it or the window changes adapters. Full window
repaints are measured separately from selection and help; ordinary selection
changes only the two aircraft-pointer cells.

Artwork is generated at build time from original vector contours. VGA uses
native planes through `GFX_BLITP`'s ownership-region walk, with packed fallback
pixels in each cached band. Monochrome adapters use `GFX_BLIT1` contour bands,
without per-pixel runtime drawing or dithering. The existing 64 KB canvas
holds the cache (62,208 bytes for VGA, 8,064 for Hercules, 4,032 for CGA).
The splash adds no memory claim. Kernels lacking window timers prepare the
same static cache during entry; the progressive timing figures above apply
to the full kernel.

The regression compares every logo pixel to its build-time raster on all
three adapters and checks input, help, About/reveal interaction, dragging,
mouse launch, resume, new game and desktop restoration. It gates reveal
steps below 55 ms, selection below 20 ms, menu changes below 100 ms and
cached repaint below 250 ms. These are guest-cycle measurements, not a
claim of a hardware field run; package disk loading is outside the brackets.

### Set 148 — Excitebike's scroll engine on the XT, and what a VRAM word really costs (SPEC.md §102.1, §102.6)

Measured 2026-09-29 by `tests/excitebike_perf.py --scroll --governor` on MartyPC's
cycle-accurate 4.77 MHz 8088 models `os8088_xt_vga` and `os8088_5150_cga_gla`, the
shipped package on `build/excitebike360.img`, one bike, the first course scrolled at
3.4 px/step (`xb_tspeed` = 0366h). The counter is MartyPC's; a breakpoint costs the guest
no cycle; the labels are `xv_t0..t4`, `xc_t0..t5` and `xb_presented`. **Emulator numbers
only**: a real card's wait states and a real floppy are what
docs/FIELD-MACHINES.md is for, and nothing here says Excitebike runs at 54.6 Hz on a 5150.

| clocks a frame (150 frames) | VGA 0Dh | CGA 320x200x4 |
| --- | ---: | ---: |
| period, mean | **87,381** (54.62 Hz) | **87,819** (54.35 Hz) |
| governor | n = 1 | n = 1 |
| erase (VGA: footprints; CGA: in the boxes) | 5,131 | - |
| entering columns | 9,068 | 7,640 |
| sprites: draw / boxes in RAM | 13,541 | 9,929 (19.1k a rewrite) |
| sprites: card write | - | 3,033 (5.9k a rewrite) |
| HUD | 1,674 | 6,713 |
| scroll arithmetic + HUD image | - | 2,121 |
| flip / retrace wait (idle) | 338 | 33,654 |
| **sprite erase + draw a bike** | **18,672** (gate 20,000) | **12,962** a frame, **26,534** a rewrite (gate 15,000) |

The hard gate (mean period <= 174,763 clocks, 27.3 Hz) is met by a factor of two: a
sub-tick is 87,381 clocks and the work is ~30k of it. **The plan's per-component table is
not met and the reasons are measurements, not tuning:**

* **A VRAM word is 2-3x the model.** Latch copies on the VGA are near it (37 clocks a
  line; `movsb` + `add di,39`), but a VGA sprite (byte, layer) pair is ~130 clocks
  (plan: 94.6, and 73 for the write-mode-3 loop MartyPC cannot run), and a CGA word
  written by `rep movsw` is **~86 clocks** where the plan priced 36. The CGA's
  whole-column write is ~21k clocks (plan 6k).
* **The skip lists are the art.** With the first art a plain band pair still differed
  on 103 lines of 128; redrawn in vertical runs it writes 33 in 7 runs, and a run costs
  ~155 clocks to start (`xv_runs`), so an entering VGA column is ~6.5k clocks (top
  strip 55 changing lines of 64, band ~2k) against the plan's 2.65k, which assumed ~30
  lines of 192. The three pages (SPEC.md §102.1: a start address takes effect a CRT
  frame later, and two pages cannot be proved safe without a retrace spin) make each
  page bring 3 frames of columns up to date, ~1.4 columns a frame at this speed.
* **The CGA gate is met a frame and missed a rewrite.** An unchanged bike under a window
  that did not scroll is skipped, so the scripted scroll (the window moves on ~46% of
  frames at n = 1) averages 13.0k; a racing bike pays the full 26.5k: RAM box fill 4.9k,
  the pose over it 10.1k (92 trimmed bytes, ~85 clocks each: `lodsw`, `and`, `or`,
  `stosb`, `loop`), bookkeeping ~2k, and 5.9k to the card.

The governor test is in the same run: a busy loop of 8 x 17.4k clocks injected into one
frame raises n from 1 to 3 at the end of THAT frame on both adapters, and n returns to 2
after exactly 64 quiet frames (work < 0.8 of (n - 1) sub-tick). Engine start inside the
loading screen (dictionaries, the sprite claim, the course, the palette) is 1.9 s on VGA
and 1.5 s on CGA; the VGA sprite loader is ~0.5 s, the CGA's ~0.3 s by a 256-word
expansion table (a per-pixel loop took 2.5 s).

**Set 148 repair (wave 2).** Four changes after independent verification: (1) the
CGA no longer SKIPS a frame whose retrace missed its boundary - it waits for the next
retrace (at most two sub-ticks from entry) and commits late; a skip threw away all the
frame's work and a heavy frame skipped again and again, which made the governor test
(the burst landed in a "neutral" catch-up frame) and the pixel gate's landing loop
intermittent; (2) the governor's quiet test is "work, rounded up, fits n - 1 sub-ticks"
(the 0.8 margin sat inside the CGA's steady 0.83-0.93 and n could never fall from 2);
(3) CGA HUD: image line 0 (black over black) is not written and the changed cells are a
list rather than a scan of 20 flags: 6.8k -> 5.3k a frame; (4) VGA: HUD loop end in DX
(1.67k -> 1.48k) and `xv_col` reuses BP/DI instead of reloading (6.5k -> 6.35k a column).
Now asserted in `excitebike_perf.py` at +25% of the plan: VGA erase +22%, HUD +23%,
column write +22% (of the plan's measured full write 5.18k), sprites -15%; CGA HUD +9%.
CGA sprite: 13.4k a frame (gate met), 27.0k a rewrite (floor: ~110 card words at ~86
clocks is ~9-10k before any RAM work, so 15k cannot be met by a moving bike here).

**Set 148, wave 6 (the Hercules column, and what the compiled poses did to the other two; SPEC.md §102.7).**
Measured 2026-09-29 by `tests/excitebike_perf.py --scroll --governor --adapter both` and `tests/excitebike_perf.py
--herc --scroll --governor` (logs `/tmp/exb-reports/w6f-scroll.log`, `w6f-scroll-herc.log`), same conditions as above (150
frames, the first course at 3.4 px/step under one bike), on `os8088_xt_vga`, `os8088_5150_cga_gla` and
`os8088_5150_herc_gla`. "Before" is Set 148 as repaired and Set 150's regression figures. **Emulator numbers only**;
MartyPC charges the Hercules's bus what it charges the CGA's.

| clocks a frame | VGA before | VGA now | CGA before | CGA now | **Hercules** |
| --- | ---: | ---: | ---: | ---: | ---: |
| period, mean | 87,381 | **87,355** (54.64 Hz) | 87,819 | **80,156** (59.54 Hz) | **94,895** (50.29 Hz) |
| governor n | 1 | 1 | 1 | 1 | 1 |
| erase (VGA footprints) | 5,183 | 5,183 | - | - | - |
| entering columns | 9,068 (6,439 a column) | 9,000 (6,441 a column) | 7,640 | 6,771 (0.42 a frame) | 9,624 (0.50 a frame, ~19.2k a column) |
| sprites: draw / boxes in RAM | 13,541 | **8,650** (-36%) | 9,929 | 9,250 | 10,143 |
| sprites: card write | - | - | 3,033 | 2,794 | 3,258 |
| HUD | 1,478 | 1,484 | 5,300 | 4,420 | 5,515 |
| retrace wait (idle) | - | - | 33,654 | 46,969 | 55,311 |
| **sprite erase + draw a bike** | 18,951 (gate 20,000) | **13,833** | 14.2-14.6k a frame (gate 15,000) | **12,044** a frame | **13,401** a frame |
| ...a REWRITE (a racing bike) | - | - | 29.5-30.1k | **24,438** (63 of 151 frames) | **24,138** (73 of 149) |

The Hercules is the CGA engine with another card side (SPEC.md §102.7.1) and costs what the CGA costs to within what its
geometry changes: **a rewrite 24.1k against 24.4k**, a frame 13.4k against 12.0k because the CRT frame is longer (94.7k clocks
against 79.6k) so a 3.4-pixel step is 0.50 of a column a frame, not 0.42, and the window scrolls on 49% of the frames instead of
42%. A column is dearer (19.2k against 16.1k: twelve runs of `movsw / add di,88` over four banks against four, and a `mul` and a
`div` per run and column for the ring arithmetic) and the HUD 5.5k against 4.4k (it repaints on the scrolling frames, of which
there are more). The card is otherwise the same: 200 words a column, the boxes a line at a time, ~86 clocks a word.

**The compiled poses** (SPEC.md §102.7.2) are the change behind the sprite rows: `sprites` on the VGA fell 13,541 -> 8,650 and
the erase + draw of a bike 18,951 -> 13,833; a CGA rewrite 29.5-30.1k -> 24.4k. What they cost is load time, once, inside the
loading screen: **the engine start went 1.9 s -> 2.27 s on the VGA and 1.5 s -> 1.89 s on the CGA and Hercules**
(`tests/excitebike_front.py`, `guest time`, log `/tmp/exb-reports/w6-front.log`), 10,299 bytes of code on the CGA/Hercules (18
pose-phases) and 12,276 on the VGA (12), in the sprite claim (28 KB and 41,389 of 44 KB). The gates: `REWRITE_BUDGET` moves
31,000 -> 26,000 and the Hercules is held to the CGA's 15,000 a frame.

### Set 149 — Excitebike's rider over a whole course, and a CGA loop that waited twice (SPEC.md §102.3, §102.6)

Measured 2026-09-29 by `tests/excitebike_perf.py --lap` on MartyPC's cycle-accurate 4.77 MHz
8088 models `os8088_xt_vga` and `os8088_5150_cga_gla`, the shipped package on
`build/excitebike360.img`: Selection A at turbo, the reference rider (`exbsim.bot_input`,
closed loop against the model) feeding the guest's script ring, **rendering on**, both laps
of a course through ramps, hurdles, mud, arrows, crashes and the finish. The frame period is
the counter between successive `xb_presented` marks and the simulation's price the gap
between `xm_s0` and `xm_s1`; a breakpoint costs the guest no cycle. **Emulator numbers
only** (a real card's wait states and a real floppy are docs/FIELD-MACHINES.md's), and they
say nothing about a 5150 until a field run.

| a whole course, clocks | VGA t1 | VGA t2 | CGA t1 | CGA t2 |
| --- | ---: | ---: | ---: | ---: |
| steps / frames | 2,744 / 2,493 | 3,801 / 3,454 | 2,744 / 2,713 | 3,801 / 3,697 |
| period, mean | **87,379** (54.62 Hz) | 87,380 | **80,354** (59.40 Hz) | 81,673 (58.44 Hz) |
| period, min / max | 71,284 / 103,011 | 66,586 / 106,683 | 40,172 / 191,187 | 30,124 / 195,446 |
| period, p99 | **101,016** | 101,448 | **114,886** | 150,152 |
| game speed (steps a second) | 60.1 | 60.1 | 60.1 | 60.1 |
| the simulation a step, mean | **3,019** | 2,912 | **3,174** | 3,043 |
| ...median / p95 / p99 | 2,912 / 4,026 / 4,743 | 2,751 / 4,027 / 4,818 | 2,934 / 4,703 / 8,288 | 2,775 / 4,637 / 8,013 |

Gates (all met): mean period <= 174,763 (27.3 Hz), p99 <= 262,144, the simulation <= 4,500 a
step (mean; the plan priced 4,500 and the step costs two thirds of that, ~3.0k: the p99 is a
step an interrupt landed in), the rider reaches the finish. The VGA holds n = 1 for the whole
lap; the sim is 3.5% of its frame.

**The CGA number is what the wave changed, not what it inherited.** The first lap measured
178,950 mean, 420,670 p99 and 55 steps a second: 26.7 Hz with frames of 3.6 and 4.5
sub-ticks. Two causes, both found by putting the per-frame parts of the lap in a table
(`xc_ts` -> `xc_t1` is RAM work, `xc_t1` -> `xc_t2` the retrace spin, `xc_t2` -> `xc_t5` the
card):

1. **The sub-tick clock lost a boundary on a wait of n >= 2.** It counts a reload only when
   the PIT count read is LARGER than the last sample's; a wait samples once a sub-tick, so a
   task that resumed later in this sub-tick than in the last reads a SMALLER count and the
   loop waited an extra whole sub-tick. `FSXW_FRAME` returns only after a new IRQ0, so the
   wait now counts the boundary it proves: 420k -> 273k p99 on its own.
2. **The CGA spun for the retrace on top of its n-sub-tick wait.** RAM work is ~30k, the
   card writes ~30k (46k with a second box) and the spin 30-75k idle in between, so the
   frame overran its sub-tick whatever n said and settled at n = 2. The loop no longer waits
   n sub-ticks on the CGA: a frame ends when its card writes do, one CRT frame (79.6k
   clocks) when the work fits and two when it does not (the p99 above is two). Steps a
   frame are made from the frame's length in PIT counts (start sample to start sample, so
   nothing is lost between frames): 60.1 steps a second on both adapters, where the first
   version of the accumulator measured to the end of the wait and ran 2% slow.

What a step costs, by the counter: ~1.9k for a step on the ground (lane, class lookup, heat,
pitch timer, position, column compare, a speed update on every 4th), +0.9k for a column
crossing (once every 2.3 steps at turbo), +0.3k a script keyframe, ~0.5k in the air. Nothing
multiplies or divides. The frame's other rider costs: six `OSAPI_KEY_DOWN` far calls
(~1.7k) and the HUD compare (~0.6k VGA; on the CGA the changed cells).

Two limits this set found and did not remove: (a) **the CGA composes each bike's box from
the world alone**, so records whose boxes overlap lose the earlier one's pixels (the rider,
its shadow and its dust are placed so they cannot overlap; wave 4's opponents can pass each
other and the back end will have to draw every bike a box meets); (b) **`XB_MAXBIKES` = 4**
has no room for three opponents and their shadows, and a CGA rewrite is 27-29k a bike
(a card word ~86 clocks): four racing bikes cost ~110k, over a sub-tick, so the CGA's
wave-4 loop is the two-CRT-frame one at best.

### Set 150 — Excitebike's opponents: a frame of four bikes, a sub-tick clock that lost time, and a CGA that takes two riders (SPEC.md §102.4, §102.6)

Measured 2026-09-29 by `tests/excitebike_perf.py --selfb` on MartyPC's cycle-accurate 4.77 MHz
8088 models `os8088_xt_vga` and `os8088_5150_cga_gla`, the shipped package on
`build/excitebike360.img`: **Selection B**, the rider and the opponents ALL driven by the game's
own AI (the attract demo's brain, `xb_attract`: a closed loop, so the run is deterministic and needs no
script), over the whole first course, **rendering on**. The frame period is the counter between
successive `xb_presented` marks; the on-screen count is read from the bike records every sixth
frame; game speed is the rider's `xm_stepn` over the guest's seconds. Two runs on the same build
agree to 0.4%. **Emulator numbers only**, as in Sets 148 and 149.

| Selection B, a whole course | VGA, rider + 3 | CGA, rider + 2 | CGA, rider + 3 (not shipped) |
| --- | ---: | ---: | ---: |
| frames | 832 | 780-785 | 537 |
| period, mean | **246,959** (19.33 Hz) | **248,542-249,226** (19.2 Hz) | 363,930 (13.1 Hz) |
| period, min / max | 145,749 / 379,450 | 150,552 / 352,209 | 224,448 / 543,672 |
| period, p99 | **297,518** | **338,832-340,060** | 488,001 |
| the opponents on the screen (all of them) | 79% | 93% | 74% |
| game speed (steps a second) | 60.1 | 60.0 | 59.9 |
| governor n at the end | 2-3 | 3-4 (a report: the CGA is paced by its retrace) | 4 |

Gates (plan G4, all met): mean <= 262,144 (18.2 Hz), p99 <= 349,525 (13.7 Hz), the rider finishes, the
opponents on the screen on at least half the frames. **The CGA runs two opponents: the plan's recorded
fallback**, because three measure 364k a frame (four to five CRT frames) and 488k p99, over both gates by 39% and 40%; the
margin two leave is 5% of the mean and 3% of the p99, which is why the row is a gate and not a claim.

**Where a frame goes, clocks** (`xb_frame_step`, `xa_frame`, the back end's marks; n = 3 on the VGA, a
243k frame on the CGA):

| | VGA, rider + 3 | CGA, rider + 2 |
| --- | ---: | ---: |
| the rider's steps (3.3 a frame on the VGA) | 14.2k | 13.7k |
| the opponents: swap, steps, records, respawn, collisions | 55.5k | 37.2k |
| HUD string, records, bookkeeping | 5.4k | 7.1k |
| erase / RAM boxes (compose) | 26.1k | 103.9k |
| columns | 23.8k | 19.0k (+26.1k retrace wait) |
| sprites / HUD / box transfer | 58.1k / 1.8k | 8.7k / 22.4k |
| work | ~185k | ~217k + the wait |

An opponent's step is 3.1k for `xm_step` (the rider's own routine, the same rules) plus 0.3k typically for
`xa_input`; the frame adds ~1.2k a swap in and out and ~3k for the collision pass.

**Three defects the wave found by measuring, each a real bug:**

1. **The sub-tick clock lost sub-ticks in a heavy frame, and the game ran at HALF SPEED.** The clock counts a
   PIT reload only when a sample reads a LARGER count than the last, so two samples more than one sub-tick
   (87k clocks) apart lose a whole one. Wave 3's frames were 55k of work and never showed it; four bikes are 130-250k,
   and the first Selection B run measured **30 steps a second** where 60.1 are wanted (the game clock ran at half
   the time). `xb_clk_sample` (now CS-relative, callable with any DS) is called at the SEAMS of the back ends
   and the opponents' loop: before every bike but the first, every second footprint, every column of a full window
   write, every opponent. A lone rider pays nothing - the first cut sampled every column and record and cost the
   scroll gate 3% (the erase and column bands went over their +25%), so each seam is conditional on there being
   more than one thing to do. After: 60.0-60.1 steps a second.
2. **The governor could not come down from n = 3.** It asked "does this frame's work fit n - 1 sub-ticks", but the work
   was measured at THIS n's step count and the simulation is 40% of a Selection B frame: at n = 3 (3.3 steps) the work
   is 185k, over two sub-ticks, although a frame of n = 2's 2.2 steps is ~155k and fits. It now predicts
   `work - simulation / n` (+6%), the simulation timed between the frame start and the render (`xb_swl`); a wrong
   prediction costs an immediate raise and 64 more quiet frames, and the wave-2 governor test (a burst, no
   simulation) is unchanged (raised to 3 in the burst's frame, back after exactly 64).
3. **The opponents' lane look-ahead cost 26k clocks a frame.** The first version asked `exb_ccls` for each lane in
   turn (300 clocks a column a lane, 16k a look-ahead, every 8 steps). Four 61-byte tables (`xa_tables`, built once at
   the load) let one pass over the 10 columns sum all four lanes (~165 a column, 1.7k), every 12 steps: the opponents fell from
   67.7k to 55.5k a frame with density UP (see below). **A second, measured cost: `xc_drawc`.** Compositing overlapping
   bikes on the CGA drew every neighbour into a box checking every byte (~60 clocks a byte, 50k a box with three riders
   bunched round the player); it now steps over the bytes outside the box with one ADD and draws only the overlap
   (~120 a row, ~40 a byte), and `xc_prep` lists the present records once a frame so a lone rider walks one, not six.

**What the wave costs the earlier gates**, all still met: the VGA scroll test measures erase 5,183 (+23.4% of the plan's
4.2k, limit +25%), columns 6,439 (+24.3% of 5.18k), sprite erase + draw 18,951 (gate 20,000); the CGA rewrite is now
29.5-30.1k (wave 3: 28.1k; the fence moves 30,000 -> 31,000 with these reasons: the present-record list, six-record loops
and the clock's seams) and 14.2-14.6k a frame (gate 15,000). The lap gates (`--lap`) are unchanged: VGA n = 1 all lap.

**Opponent density is a tuned rule, not a measurement of the machine.** With the rubber band at +160 / -40 pixels and
respawn at 330 / 250 the three opponents were on the screen on 23-31% of the frames (the rider, itself the reference
bot, cannot be caught by a rider of the same speed, so a slower opponent fell off the left edge and stayed there);
at +110 / -20 with respawns at 260 ahead / 100 behind (from the screen's edge: 110 behind or 215 ahead) they are on
79% (VGA). That raised the VGA's mean from 203k to 247k - an honest price: more of the frames carry four bikes.

### Set 151 — Excitebike's sound: what one far call costs, and where it is made (SPEC.md §102.5, §102.6)

Measured 2026-09-29 by `tests/excitebike_perf.py --lap --audio-ab` on MartyPC's cycle-accurate 4.77 MHz
models `os8088_xt_vga` and `os8088_5150_cga_gla` (no sound card: the speaker path, which is the one an XT has),
the shipped package on `build/excitebike360.img`: the wave-3 lap (Selection A, a whole course, the reference bot
feeding the steps, rendering on), run **muted** (`xu_mute` poked before the bracket opens) and then **on**. The
sound's price is read off breakpoints, which cost the guest no cycle: `xu_race_frame` entry to `xb_flushed` (the
whole of a frame's sound) and the hits on `xu_tonecall` between two `xu_race_frame` entries (calls in a frame).
**A frame the kernel's IRQ0 tick landed in is dropped from these figures**: the tick's handler is 2-4k clocks
of the kernel's, and a p99 taken over frames it landed in measures the tick (the CGA's first run read p99 4,731 with
them in). The tick's phase is a least-squares line through 300 stops at `sch_isr` (+-1.5k of slop), so the CGA drops
3-4% of its frames and the VGA, whose frame STARTS on the tick, none. **Emulator numbers only**, as in Sets 148-150.

| the wave-3 lap, sound on | VGA | CGA |
| --- | ---: | ---: |
| period mean, muted / on | 87,378 / 87,379 | 80,028 / 80,144 |
| the sound a frame, mean / p50 | 1,593 / 1,218 | 1,622 / 1,220 |
| ...p95 / p99 / max | 3,712 / 4,543 / 6,349 | 3,700 / 4,405 / 6,326 |
| frames that made a driver call / most in one frame | 13.4% / 1 | 12.2% / 1 |

**The plan's gate, "audio adds <= 4,000 clk a frame at peak", is NOT met as a p99 of the whole (4.4-4.5k, max 6.3k):
one `OSAPI_SND_TONE` is ~2.1k clocks** (the far call is 223 of them; the rest is the kernel's dispatcher, the tone
arbiter and the timer's port writes) and the eighth of the frames that move the engine's pitch pay it, with a cue's
frame (`xu_events` + `xu_fx`, up to ~2.6k of its own) making the p99. **What it does not do is cost the frame
anything**: the sound runs after `xb_gov` has measured the work and before the idle wait (`.paused: call xb_gov / call
xu_race_frame / .wait`), so the governor never sees it and the period does not grow (A/B: +1 clk a frame on the VGA,
+116, 0.14%, on the CGA). On a frame with no slack it would cost its clocks; the VGA and CGA lap frames have tens of
thousands.

**What the first version cost, and what took it out.** The first cut ran in the frame and measured **2,985 clocks a
frame, p99 5,396**: memory-operand instructions are ~30 clocks each on an 8088 (four bytes of fetch at 4 clk, plus the
effective address), and a frame that changes nothing was ~2.4k of them. Now a frame that changes nothing is ~1.2k
(p50). The changes, in the order they were made (the per-routine figures are the breakpoint profile of the first 900
steps of the lap, entry to next entry; the item sizes marked ~ are instruction counts, not separate measurements):

1. `xu_race_frame` does not save and restore the eight registers (it ends the frame's tail and loses them anyway): ~-215.
2. One flag (`xu_run` = live AND racing) for two compares at the top; the checks for an event, an effect and a song
   are inline, so the common frame calls none of them: measured, the three calls' 335 clocks fell to 6-40.
3. The frame's step count is `sub-ticks x 282 / 256` - a multiply, 291 clocks - and is `add byte [xu_phase], 26` and
   a carry when the period is one sub-tick (all but the slowest frames).
4. The engine's target is `KTAB[speed / 16]`, a 76-byte table in `EXB.SND`, and not `speed x 51 >> 10`: no multiply,
   no ten-place shift, and a frame whose step is where it should be returns after one compare. Measured: 960 -> 551
   median clocks. The fifth below (a second table read) is worked out only for FM.
5. Branches laid out so the common path falls through (a taken jump is 16 clocks, a fall-through 4).
6. The counters: the first version kept `calls this frame`, `the most in one frame` and `all told` in the guest, ~250
   clocks on a frame that called. Now the guest counts only `xu_ntone` (one `inc`) and the per-frame count is the
   harness's, from the breakpoints above.
7. **The whole sound moved out of the frame's work**, after the governor (the events are captured into `xu_ev` at the
   end of `xb_sim_frame`, which clears `xm_ev`). Moving only the far call first (a deferred `xu_flush`) took the in-frame
   p99 from 4,190 to 2,485; moving all of it took the sound out of the governor's `work` altogether.
8. The engine's tone on the speaker is asked for at most once in three frames while the pitch moves (`XU_HOLD`), at
   once when the engine starts or stops: the calls fell from 16% of the frames to 13%, and a note that moves a
   semitone in 40 ms does not need every 18 ms.

**Two defects found by measuring**: a **frozen effect held the speaker** - pausing while a takeoff was sounding left
its second note on, because a pause froze the effect's clock and the effect kept the speaker (`xu_pause` cancels what
plays but the start lights, which freeze silent; the ride arm of `tests/excitebike_audio.py` caught it as `xu_sent =
380`); and **the finish fanfare made two tone calls in one frame** (a tone-off from `xu_silence`, then the lead's
note): the speaker's silence at a song change is now the next emit's, and the one-call-a-frame gate reads 1.

**What the wave does to the earlier gates.** The lap gates (`--lap`) hold with the sound on (above). **Selection B on
the VGA is a different matter and is not clean.** The VGA race STARTS at n = 3 (three sub-ticks a frame) and the
governor comes down to n = 2 only after 64 consecutive quiet frames; a race whose opponents stay near never gets them
and sits on the **n = 3 plateau, which is 3 x 87,381 = 262,143 clocks**, the wave-4 gate's number (262,144) to the clock.
With the sound muted, six default-seed runs (and three seeded ones) all dropped to n = 2 at frame ~666 (mean
244.4-245.2k, opponents on the screen 76%); with it on, **of ten default-seed runs of the shipped build four stayed on
the plateau** (mean 262,133 / 262,211 / 262,523 / 262,634, opponents 93-94%) and **three of them failed the old gate
by 67-490 clocks (0.03-0.19%)**; three seeded runs (`--seed`) all dropped. It is chaos, not a cost:
the sound moves the frame boundaries by a few thousand clocks on a sixth of the frames, which changes the AI's
trajectory, and the muted trajectory is one deterministic sample of it. **The gate's mean moved 262,144 -> 263,000**
(the plateau plus 0.33%; a drop to n = 4 is 349k and still fails it): a change to a wave-4 number that is the
maintainer's to accept or put back - and to fix properly, by letting the governor come down off n = 3 sooner. `--mute`
and `--seed` are the A/B; the CGA (three sub-ticks, then four) reads 248,677 on / 238,915 muted, both inside it.
The test also read `xm_fin` while `xa_frame` had an opponent's state block swapped in and reported a finished ride
as unfinished once; it is read halted at the frame's end now.

### Set 152 — Excitebike on the Hercules: a whole lap, Selection B, and what the compiled poses and a rule about neighbours bought (SPEC.md §102.7, plan gate G6)

Measured 2026-09-29 on MartyPC's cycle-accurate 4.77 MHz 8088 models `os8088_xt_vga`, `os8088_5150_cga_gla` and
`os8088_5150_herc_gla`, the shipped package on `build/excitebike360.img`, by `tests/excitebike_perf.py` (logs
`/tmp/exb-reports/w6f-lap-*.log`, `w6f-selfb-*.log`, `w6f-lap2-herc.log`, `w6f-prof-*.log`). **Emulator numbers only**, as in
Sets 148-151: a real Hercules card's wait states are docs/FIELD-MACHINES.md's.

**Selection A, a whole course at turbo, sound on** (`--lap --audio-ab`, the second block of each log; the Hercules by `--herc
--lap`, the wave's acceptance):

| a whole course, clocks | VGA | CGA | **Hercules** | Hercules, course 2 |
| --- | ---: | ---: | ---: | ---: |
| steps / frames | 2,749 / 2,498 | 2,749 / 2,730 | 2,749 / 2,302 | 3,807 / 3,196 |
| period, mean | 87,378 (54.62 Hz) | 79,969 (59.68 Hz) | **94,871 (50.31 Hz)** | 94,615 (50.44 Hz) |
| period, p99 | 101,592 | 113,237 | **148,846** | 132,156 |
| frames of two CRT frames | 0.00% | 0.40% | 1.56% | 0.88% |
| the simulation a step | 3,056 | 3,214 | 3,199 | - |
| the sound, mean / p99 | 1,613 / 3,929 | 1,644 / 3,927 | 1,670 / 3,926 | - |
| game speed | 60.1 | 60.1 | 60.1 | - |

**Gate G6 (Hercules >= 18.2 Hz = 262,144 clocks): met 2.76x, by a game frame that is one CRT frame.** (Muted, the Hercules's mean is
94,381: the sound "adds" 490 clocks a frame on a loop whose frame is a whole number of 94.7k CRT frames, i.e. the frames that
fall on the second CRT frame; the VGA adds 0 and the CGA -88.) The CRT frame is 94.7k clocks (the desktop mode's R4/R5 are
untouched, ~50.4 Hz) and a lap frame does not fill it: the scroll test's retrace wait alone is 55k of it.

**Selection B** (`--selfb`; the Hercules by `--herc --selfb`), the game's own AI on the rider and the opponents, rendering on:

| whole course 1 | VGA, rider + 3 | CGA, rider + 2 | **Hercules, rider + 2** | Hercules, rider + 1 | Hercules, rider + 3 (not shipped) | Hercules + 2, before the compiled poses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| frames | 966 | 832 | 883 | 1,102 | 606 | 707 |
| period, mean | **213,817** (22.32 Hz) | **235,659** (20.25 Hz) | **220,829** (21.61 Hz) | 176,092 (27.10 Hz) | 321,923 (14.83 Hz) | 275,279 (17.34 Hz) |
| period, p99 | 299,681 | 302,381 | 308,297 | 236,127 | 403,104 | 372,744 |
| the opponents on the screen (all) | 91% | 100% | 100% | 100% | 91% | 88% |
| Set 150 / 151 said | 246,959 (p99 297,518) | 248.5-249.2k (p99 338.8-340.1k) | - | - | - | - |

Gates (plan G4): mean <= 263,000 (18.2 Hz is 262,144), p99 <= 349,525. **All three shipped configurations pass, the Hercules with two
opponents at 16% under the mean gate** (default seed 220,829; `--seed 1` 222.9k, `--seed 2` 222.3k). Three opponents on the
Hercules measure 321,923 / p99 403,104 and on the CGA 318,651 / 407,304: over both gates, which is why `XB_NAI_CGA` = 2 covers
both. **Two changes took the Hercules there, and the first was not enough**: the compiled poses (SPEC.md §102.7.2) brought
275,279 to 252.8-259.7k on three builds - under the gate by 1.3% at worst, and a soak-runner run of that build then read 263,286
and failed it (a frame is a whole number of 94.7k CRT frames and the work sat between two and three of them) - and **a rule
about neighbours** (below) brought it to 220.8k, where the seeds no longer decide.

**The rule.** A box (a bike's old and new footprint, composed in RAM) used to draw into itself every OTHER present bike that met
it, clipped, so two bikes within a word of each other drew each other twice; a bike later in record order lies on top and its
own box is written after this one, so it carries this bike itself. `xc_comp` now leaves a later record out of an earlier
record's box whenever the window moved (then `xc_prep` gives every present bike a box: an unchanged bike has none only when
nothing scrolled, and is drawn into its neighbours as before). Pixel-identical (`excitebikevideoherc`'s overlap arm, 16
scenes, moving and still), and the negative control - leaving the later bikes out ALWAYS - fails that arm at once ("difference box x 26..52 y
73..86"). It took the CGA's Selection B 240,786 -> 235,659 and the VGA nothing directly (it has no boxes: 221,544 -> 213,817 is
trajectory).

**Where a two-opponent Hercules frame goes** (`/tmp/exb-reports/w6/prof_selb.py`, a breakpoint profile of 300 frames of the second
half of a race, entry to next entry):

| clocks a frame | before the compiled poses | with them | with the neighbour rule |
| --- | ---: | ---: | ---: |
| the rider's steps | 15,865 | 15,033 | 11,963 |
| the opponents: swap, steps, records, respawn, collisions | 41,325 | 39,598 | 33,672 |
| HUD string, records, flow | 4,284 | 4,208 | 4,253 |
| scroll arithmetic + HUD image | 2,878 | 2,821 | 2,774 |
| **the boxes in RAM (fill from the world, poses over it)** | **107,777** | **85,854** | **68,418** |
| retrace wait (idle) | 44,760 | 53,939 | 31,710 |
| entering columns (card) | 25,351 | 23,932 | 18,921 |
| HUD (card) | 9,066 | 8,931 | 8,503 |
| box transfer (card) | 23,006 | 22,356 | 21,250 |
| period, mean | 281,799 | 264,101 | 208,898 |

(The three columns are three windows of the same kind of race, not the same frames: the rider and opponent rows differ by what
the race was doing, which is why they move with the work around them; the box row is the one that moved on purpose.) The RAM boxes
are still the biggest line: three boxes of 4-6 words x 24 lines (373 words) a frame, each filled from the world at ~7.7k a box
(`xc_fill`, 23.0k for 2.99 boxes) and drawn over (`xc_draw` 22.3k for 2.97 bike draws, compiled), the clipped neighbours 9.9k for
0.63 draws a frame (it was 24.7k for 1.9), `xc_geo` 5.0k for 3.2 calls (12.9k for 6.3).

**What was not done.** The Hercules's skip lists (an entering column writes all 200 lines: 18.9k of the frame above, 9% of the
work; the plan's plain-over-plain lists are for the pair (pitch 40, step one line) and the Hercules's is (45, four)), merging the
overlapping boxes of two bikes into one (one fill, one transfer: unbuilt, and the neighbour rule already took the biggest part of
it), a register-only `xc_drawc` (its rows cost ~500 clocks in memory operands), compiling the poses outside the hot nine, and the
VGA pan (SPEC.md §102.7.5: eight phases are 58,259 bytes against the 44 KB claim, the window would need a 42-column pitch, and the
compiled poses another ~24 KB).


**Set 152, wave 7 (the polish, and what it cost; SPEC.md §102.8).** Same machines, package and test as above, rerun with the
wave-7 changes in (the banner flash `xb_banner` once a frame, `Art.rows` for the two flat-ground adapters, two bytes of bss);
logs `/tmp/exb-reports/w7-lap.log`, `w7-lap-herc.log`. A lap of course 1 at turbo with the sound on: **VGA 87,378 clk (54.62 Hz,
p99 101,986) - byte for byte wave 6's mean; CGA 79,998 (59.66 Hz, p99 112,267) against 79,969; Hercules 94,584 (50.46 Hz, p99
129,931) against 94,871** - the CGA and Hercules differences are the CRT-frame quantisation of Set 152's own table, not the change.
The banner flash is priced from the code (not measured): ~80-100 clocks on a quiet frame (about 0.1% of a VGA frame), a few hundred more
(plus a bounded wait for a blanking interval) on the ~19 frames of a 2.5 second flash that change the DAC. The lane-dash tile change costs nothing at run time: it changes bytes in a tile record, not
its size. The 28 KB sprite claim that the CGA and Hercules loader now falls back from (SPEC.md §102.8.3) draws the poses
INTERPRETED; its speed was not measured (`excitebikesmallclaim` proves the pixels, not the rate), and by Set 148's wave-6 block it
is the ~30k-clock sprite frame the compiled poses replaced, so a machine that refuses the big claim is a slower, not a wrong, game.

### Set 153 — Excitebike's launch: loader entry to a title that takes keys (SPEC.md §102.8)

Measured 2026-09-29 on MartyPC's 4.77 MHz 8088 models `os8088_xt_vga`, `os8088_5150_cga_gla` and `os8088_5150_herc_gla`, the
shipped package on `build/excitebike360.img`, by `tests/excitebike_load.py` (log `/tmp/exb-reports/close-load.log`): from the
kernel's `ld_run_body_x` for the double-clicked EXCBIKE.O88 to the splash reveal finishing. **Emulator numbers**, as in Sets
148-152. The package's sprite-blob build and its art reads are inside the span; the double-click is not.

| adapter | clocks | seconds | of which disk transfer | sectors read |
| --- | ---: | ---: | ---: | ---: |
| VGA | 27,762,841 | 5.82 | 1.33 s | 78 |
| CGA | 35,717,180 | 7.48 | 0.66 s | 52 |
| Hercules | 38,183,175 | 8.00 | 0.93 s | 62 |

Most of the wait is the CPU, not the floppy: 4.5 s (VGA), 6.8 s (CGA) and 7.1 s (Hercules) are neither transfer nor seek.
That is the compiled-pose build (SPEC.md §102.7) plus the splash reveal, and it is what a shorter launch would have to attack;
nothing here is a gate, the row (`excitebikeload`, soak) asserts only that the title comes up on each adapter.

**Set 153, the launch broken into its steps (final audit).** `tests/excitebike_load.py` now walks the launch by breakpoints (the
loader's `ld_run_body_x` and `ld_start`, the package's `xb_entry`, then from the Enter that starts the game `xb_loading`,
`xb_gfx_load`, `xb_race_open`, `xs_load_*`, `xs_compile*`, `xu_start`, `xb_game`), each a stop that costs the guest no cycle; log
`/tmp/exb-reports/c-load.log`. Seconds on the 4.77 MHz machine, cumulative from the loader's entry (step in brackets):

| step | VGA | CGA | Hercules |
| --- | ---: | ---: | ---: |
| image read (45 sectors, 3 reads) + lz4-expanded + bss zeroed (`ld_start`) | 2.14 | 2.15 | 2.18 |
| the window created (`xb_entry`) | 2.20 (0.04) | 2.16 (0.04) | 2.19 (0.04) |
| **splash reveal done, taking keys** | **5.85 (3.65)** | **3.83 (1.67)** | **4.91 (2.72)** |
| Enter -> `xb_gfx_load` (full screen, splash bitmap) | +0.5 | +0.4 | +0.4 |
| tiles/art read (`xb_gfx_load` -> `xb_race_open`) | 1.36 | 1.46 | 1.41 |
| shifted sprite blobs (`xs_load_*`) | 1.91 | 1.51 | 1.51 |
| compiled poses + sound start (`xs_compile*` -> `xu_start`) | 0.50 | 0.48 | 0.48 |
| **title screen up** | **10.67** | **8.28** | **9.30** |

So a double-click to a title you can play from is **8.3-10.7 s** on a 5150-class machine, floppy transfer being 1.1 s (VGA) to
1.3 s of it (78+32 sectors, 7+4 reads; the rest is 24-80 ms seeks). The two biggest CPU items the package owns are the sprite-blob
build (1.5-1.9 s) and the art decode/read (1.4 s); the reveal is the splash's own band animation on the window timer, paced by
the tick and the floppy reads it interleaves, and is a look decision, not a cost. Not changed: shipping the shifted blobs
pre-built would replace 1.5-1.9 s of CPU with ~28 KB (55 sectors, ~1.0 s) of floppy transfer on a 360 KB disk that has the room
for neither, so it is a trade and not a cheap win.

### Set 154 — Excitebike, the shipped build: the steady state on the XT (final audit; SPEC.md §102.6)

Measured 2026-09-29 on MartyPC's 4.77 MHz 8088 models `os8088_xt_vga`, `os8088_5150_cga_gla` and `os8088_5150_herc_gla`, the
shipped package (`build/excbike.o88`, 24,881 bytes) on `build/excitebike360.img`, by `tests/excitebike_perf.py` (logs
`/tmp/exb-reports/c-scroll.log`, `c-lap.log`, `c-lap-herc.log`, `c-selfb.log`, `c-selfb-herc.log`). Emulator numbers: no real
VGA/CGA/Hercules card wait states (docs/FIELD-MACHINES.md). Period is the cycle counter between `xb_presented` marks; the game is
locked to the CRT frame, so **period is quantised to it and is not the work** - the work columns are the honest headroom.

**Riding at speed, a whole course at turbo (jumps, ramps, obstacles, lap change; sound on):**

| course 1, 2,749 steps | VGA | CGA | Hercules |
| --- | ---: | ---: | ---: |
| frames | 2,498 | 2,730 | 2,314 |
| period, mean | 87,378 clk (**54.62 fps**) | 79,969 (**59.68**) | 94,380 (**50.57**) |
| period, p99 | 101,664 | 112,506 | 129,679 |
| frames of two CRT frames | 0.00% | 0.40% | 0.56% |
| simulation a step, mean / p99 | 3,056 / 4,800 | 3,209 / 8,267 | 3,180 / 7,976 |
| the sound a frame, mean / p99 | 1,615 / 3,929 | 1,641 / 3,911 | 1,659 / 3,934 |
| game speed (steps a second) | 60.1 | 60.1 | 60.1 |

Every figure is inside Sets 148-152's gates (mean 27.3 Hz, p99 20.5 Hz) by 2-3x, and within 0.1% of wave 7's (VGA's mean is
87,378 both times).

**Scrolling under one bike, per component** (`--scroll`, 151 frames, 3.4 px a step):

| clocks a frame | VGA | CGA |
| --- | ---: | ---: |
| erase / scroll + HUD image | 5,184 | 2,031 |
| entering columns | 9,041 | 6,573 |
| bike: erase + draw (RAM boxes on CGA) | 8,649 (VGA sprites) | 9,317 |
| HUD | 1,484 | 4,508 |
| flip / box transfer | 392 | 2,805 |
| **work total** | **24,750** | **25,300** (+ 46,884 idle retrace wait) |
| sprite erase + draw (gate 20,000 / 15,000) | 13,833 | 12,122 |

That is a **frame of ~25k clocks of work in an 80-87k CRT frame**: 29% (VGA) and 32% (CGA) of the machine, plus 3.4k of
simulation - the 4.77 MHz XT holds the CRT rate with about 3x to spare.

**Selection B, the game's own AI on the rider and the opponents (the worst frame the game draws), whole course 1:**

| | VGA, rider + 3 | CGA, rider + 2 | Hercules, rider + 2 |
| --- | ---: | ---: | ---: |
| frames | 945 | 841 | 910 |
| period, mean | 220,401 (**21.65 fps**) | 232,550 (**20.52**) | 215,308 (**22.17**) |
| period, p99 | 317,273 | 262,198 | 305,902 |
| opponents on screen | 100% | 100% | 94% (at least one 100%) |
| game speed | 59.9 | 60.1 | 60.1 |

Gates (plan G4: mean <= 263,000, p99 <= 349,525) pass on all three; the governor holds game speed at 60 steps a second by
dropping drawn frames (n = 2-4 steps a frame). The VGA/CGA figures are 3% and 1.3% above Set 152's, one trajectory apart (a
different governor history), and the Hercules is 2.5% under it.

**Verdict.** Nothing on a hot path is clearly improvable at a cheap price: the free-running frame is 29-32% of the CRT frame
(nothing to win at the frame rate the CRT allows), and Selection B's biggest line is Set 152's RAM boxes (68k of a Hercules
frame), whose remaining ideas are its "what was not done" list (merged boxes, a register-only `xc_drawc`, skip lists) - each a
rewrite of a pixel-verified path, not a cheap change. No code changed in this audit; the audit added `tests/excitebike_load.py`'s
timeline.

### Set 155 — isoTron windowed: the head-step and the wake on the XT (SPEC.md §108.10.3, §108.11.7)

Measured 2026-10-13 on MartyPC's 4.77 MHz 8088 models `os8088_5150_cga_gla`, `os8088_5150_herc_gla` and `os8088_xt_vga`, the
package (`build/isotron.o88`, image 9,106 bytes) on `build/isotron360.img`, by `tests/isotron.py --perf all` (the `isotronperf`
row; log in the wave's reports, `w2/perf-final.log`). Emulator numbers: no real card wait states (docs/FIELD-MACHINES.md).

**The head-step** is a computer head's whole step - its RNG byte, its decision (SPEC.md §108.6), its move and its picture
(§108.10) - between the `it_hs0` / `it_hs1` marks, as the MEDIAN over six windows of 60 head-steps 2.5 guest seconds apart in a
seeded FAST game, so an early round's open field and a late round's crowded one both count (the first measurement took round 1's
opening only and read ~300 cycles low at Lunatic):

| cycles, median (p90) | Rookie | Lunatic | move + picture | plan §16 ceiling |
| --- | ---: | ---: | ---: | ---: |
| CGA | **2,415** (3,347) | **2,669** (3,207) | ~1,540 | 3,000 |
| Hercules | **2,468** (2,860) | **2,707** (3,698) | ~1,545 | 3,000 |
| XT-VGA | **2,440** (3,435) | **2,754** (3,848) | ~1,545 | 3,000 |

The path there, Lunatic medians: **3,735** at the first build - its picture 2,118 (424 to find the column and ids, 628 for 22 grid
probes in pairs, 657 for 22 nibble read-modify-writes, 178 of counters, 231 of dirty box) - then the canvas one byte a pixel and
column-major (the face one `rep stosb`, 657 -> 276), k* off the canvas column by `repne scasb` with a per-column fast path
(628 -> 478, and nothing in an open column), the RNG inline (273 -> ~170), the dirty box grown on the one side a step can grow it
(231 -> ~100), the AI's look-ahead unrolled per tier and inline (54 -> ~30 a cell), N/S runs the ring bounds as an unrolled scan
and one DIV (54 -> ~25 a cell), and rule 5 skipped in one test for a head whose sides are parallel to the player. A head-step's
logic is now ~1,100-1,200 of it and its picture ~1,000; the move ~460 of that is wave 1's.

**The wake** is one worker pass's gfx lock hold, from before `OSAPI_GFX_LOCK` to after `OSAPI_GFX_UNLOCK` (`it_wake0` /
`it_wake1`), wakes in play only, a paced BOT game (Rookie h1, the bot's one F10: p = 3) and a Lunatic round at h4 with p = 9:

| ms, median (most) | CGA | Hercules | XT-VGA | ceiling 1bpp / VGA |
| --- | ---: | ---: | ---: | ---: |
| Rookie h1 | **13.6** (17.4) | **16.8** (23.4) | **27.3** (39.3) | 22 / 30 |
| Lunatic h4, full boost | **24.9** (33.3) | **27.8** (50.4) | **37.1** (97.9) | 35 / 50 |
| presentation governor | idle / idle | idle / engaged | idle / engaged | above 45 ms |

What the XT-VGA wake is made of, measured inside it: the fixed part of a present ~9,800 cycles (CLIP_SET and the content box
~8,000, OBSERVED and CLIP_CLEAR ~1,400) once the surface probe (~11,900, asked every wake at first) moved to when the window
moves; and per head a box of 1-2 device bytes by ~46 device rows, ~50-70k cycles - `gfx_blitp`'s plane-major ~5,000 + ~340 a row,
and the conversion ~1,000 a logical row for both its device rows (it was ~1,073 a device row plus ~1,003 a copied one). The
1bpp cards are the cheap ones: ~150 cycles a device byte of conversion and `gfx_blit1`. **The governor latched on at Rookie
three ways, each found here**: round-start whole presents (now not counted), the round's result lettered by a VGA `font_run`
(~1 ms a cell: not counted), and its own doubled presents compared whole with the 30 ms release (the share is now half the
hold); and it now starts every round clear.

**Verdict.** Every §16 windowed ceiling is met on all three machines. The tightest lines are the Lunatic head-step (~250 cycles
under 3,000, and the median moves ~100 with the sample) and the XT-VGA Rookie wake (27.3 of 30 ms). A real 8-bit VGA pays more
on the `gfx_blitp` half than MartyPC's (Set 107's caveat), so that line is the one to re-measure on iron.

**The review's fix pass** (same machines, same row, `isotronperf` with its new round-start lines; package image 9,882 bytes).
The wake, median (most), ms:

| ms | CGA | Hercules | XT-VGA |
| --- | ---: | ---: | ---: |
| Rookie h1 | **11.7** (15.8) | **13.1** (21.0) | **21.1** (36.9) |
| Lunatic h4, full boost | **23.5** (28.3) | **27.6** (36.3) | **32.9** (78.8) |

The XT-VGA Rookie wake went 27.3 -> 21.1 ms, counted from the review's breakdown: a box no longer carries the column its head
stood on (14,649 logical byte-rows presented for 12,034 changed, x1.217, over 509 boxes); the narrow colour row loop lost a
call, two pushes and five `cs:` operands a logical row (~450 cycles); the mono row loop its five-instruction page and 12-byte end
test (`xor bh, 2` on 1,024-aligned tables, one compare); and the content box is asked only when the frame moves (3,043 cycles a
wake). **A round's start** was ONE lock hold - rebuild and whole present - of 2.61 / 2.84 s (h1 / h4) on the XT-VGA, 1.82 s on
the Hercules, 0.99 / 1.22 s on the CGA, and the first paint then drew the picture a second time behind it. Now the rebuild is
one pass down the column-major canvas, every byte once (1.84M -> 1.49M cycles at h1, 2.94M -> 2.06M at h4: 0.31 / 0.43 s), and
the whole present goes out in 4-row bands in holds of at most 43 ms with a yield between, on the glass 0.71 s (CGA), 1.46 s
(Hercules) and 3.28 s (XT-VGA) after the rebuild - against 0.57 / 1.17 / 2.18 s in one hold, the difference being each hold's
own fixed part (the lock's release alone ~15,000 cycles on the XT-VGA). The head-step medians moved with where the windows
landed (Lunatic 2,554 - 2,984 across runs on the CGA, 2,685 - 2,944 elsewhere), not with the step, which changed by a few tens of
cycles. **What it leaves**: the XT-VGA's whole present (3.28 s banded) is over both wave 3's 1.5 s toggle and wave 4's 2.2 s
sweep, and its conversion (~402 cycles a device byte of 32,000) is most of it.

**Wave 2's repair** (same machines; `isotronperf` run four times, three of them directly with `--json`, logs in the wave's
reports, `w2r/`). The verification failed the row on two counts, and neither was the step's cost alone. **The sample**: six
windows of ~50 consecutive head-steps landed wherever the harness's host-timed pokes put them, and the Lunatic median read
2,581 - 3,072 across runs, over 3,000 once on the Hercules. Traced whole, all nine rounds of that game (13,344 computer
head-steps, every tower height) read **2,648 - 2,691** a round on the same build, so the spread was the windows'. The row now
takes EVERY computer head-step of two whole rounds (Rookie 1,049, Lunatic 3,177), each round's count held to the model's, and
reads the same head-steps on every run:

| cycles, median (p90) | Rookie | Lunatic |
| --- | ---: | ---: |
| CGA | **2,375 - 2,377** (2,943 - 2,957) | **2,576** (3,409 - 3,413) |
| Hercules | **2,375 - 2,377** (2,942 - 2,943) | **2,575 - 2,576** (3,407 - 3,409) |
| XT-VGA | **2,377 - 2,383** (2,959 - 3,008) | **2,575 - 2,576** (3,404 - 3,472) |

**The margin**, Lunatic round 2 whole on the CGA, **2,648 -> 2,553**: rule 5 in one try (the two sides share k and their t
differ in sign, so only the side with t > 0 can pass: a try was ~390 cycles, made in pairs about one step in three; p90 3,875
-> 3,628); `it_span` with BX the head throughout and SI its one scratch, so no `push bx`, no `push di` round the scan and ES put
back as `it_seg` (picture 1,135 -> 1,089); the head loop by record (`it_hend`, `it_openp`) so nothing keeps CX (1,089 -> 1,061,
and ~36 off the decision); and an E/W look-ahead a word a pair of cells (seven byte compares ~245 -> three words and a byte
~115). Found by single-stepping 150 head-steps and summing MartyPC's cycles per instruction (`it_span_ud` 1,072, `it_ai` 854,
`it_move` 479, `it_icpt_try` 310 a head-step on average). **The round-start lines** were the other failure: a pause from the
harness thread inside the trace could resume past a stop the pump had not yet recorded - a lost `it_rb0` crashed the row, a
lost `it_wake0` charged a 431 ms rebuild to a 1 ms hold. The round is now started by one byte written inside the trace, the
wait is for the `it_fdone` after the rebuild, and a trace with non-alternating wake marks is refused. Wakes (median, ms):
Rookie h1 11.7 - 11.8 / 13.1 / 21.1 - 21.2, Lunatic h4 full boost 23.0 - 23.2 / 27.3 - 27.5 / 32.8 - 34.6 (CGA / Hercules /
XT-VGA). Every §16 windowed ceiling is met, the head-step's by ~420 cycles (14%) at Lunatic and ~620 at Rookie, with no sampling
spread left to eat it.

### Set 156 — isoTron full screen: the step on the glass, the whole present and the way back (SPEC.md §108.12.7)

Measured 2026-10-14 on MartyPC's 4.77 MHz 8088 models `os8088_5150_cga_gla`, `os8088_5150_herc_gla` and `os8088_xt_vga` (and
the XT-VGA running the `VIDEO=ega` kernel tree for EGA), the package on `build/isotron360.img`, by `tests/isotron.py --perf all
--json` (the `isotronperf` row, a boot of its own a machine; JSON in the wave's reports, `w3/perf-fs-*.json` for the first
build and `w3fix/perfall-*.json` for the review's fix pass). Emulator numbers: no real card wait states, and MartyPC's VGA writes
are ~0.9 cycles over RAM where an 8-bit ISA VGA's are more (docs/FIELD-MACHINES.md) - the VGA and EGA lines are floors.

**The head-step with its span hook** - RNG byte, decision, move, canvas, and the new wall's column written straight into video
memory (SPEC.md §108.12.3) - over EVERY computer head-step of Set 155's two whole rounds of a seeded FAST game (1,049 at Rookie,
3,177 at Lunatic), in the bracket. The median is the gate (ISOTRON-PLAN 16's ceilings); the fix pass's numbers:

| cycles, median (p90) | Rookie | Lunatic | the hook, ~ | ceiling |
| --- | ---: | ---: | ---: | ---: |
| CGA 320 x 200 x 4 | **3,979** (4,663) | **3,455** (5,033) | 1,550 | 4,500 |
| Hercules 2x by 1.5 | **4,536 - 4,641** (5,801 - 5,989) | **3,949 - 3,953** (6,257) | 2,150 | 5,000 |
| VGA 0Dh | **3,287** (3,906) | **3,316** (4,360) | 850 | 4,000 |

A device row is ONE read-modify-write (CGA, Hercules) or ONE `xchg` (VGA set/reset: the read loads the latches) at a fixed
displacement in an unrolled run entered by count - ~50 cycles a row, 12 bytes and fetch-bound on the 8088, VGA's ~30. The
Hercules pays per CARD row, 1.5 a logical row, so a full 23-row wall is ~34 of them; its first build worked the row numbers out
and read **4,869** at Rookie; the per-row tables (`it_fs_herc_tabs`, 1.6 KB in the windowed strip) took ~330 off. **The
Hercules' Rookie median is not one number**: two runs of one build read 4,536 and 4,641, because it falls between round 1's own
median (4,780) and round 2's (4,530) and moves with where the timer's interrupts land - the margin to 5,000 is ~360 cycles. The
fix pass gave the runs their shortest displacements (k = 0, which every face executes, is `[di]`) and the Hercules' a COMPUTED
entry instead of four 34-word jump tables (272 bytes): about even on the step, by count, and no change the medians can resolve.

**The whole present** - the canvas through the surface's tables minus the text cells, then the text, every byte once (SPEC.md
§108.12.5) - on F, at the title and in a round with the HUD up:

| | CGA | Hercules | VGA 0Dh | EGA | ceiling |
| --- | ---: | ---: | ---: | ---: | ---: |
| W3's first build, at the title | 0.86 s (4.12M) | 1.25 s (5.97M) | 1.38 s (6.60M) | - | 1.5 s |
| W3's first build, in a round | - | - | **2.89 s** (2 x the picture, below) | - | 1.5 s |
| the fix pass, at the title | **0.67 s** (3.21M) | **0.88 s** (4.22M) | **1.27 s** (6.04M) | 2.08 s (9.92M) | 1.5 s (EGA reported) |
| the fix pass, in a round | **0.67 s** | **0.88 s** | **1.29 s** | 2.08 s | 1.5 s |

**ISOTRON-PLAN 8.3 priced these at 0.23 / 0.57 / 0.3 s** (CGA / VGA / Hercules), from a device byte's table look-ups alone (~70
cycles on the CGA), and the first build measured 3.7x / 2.4x / 4.2x that: the column-major canvas puts a device byte's four canvas bytes 200 apart, so
each was four `es:`-overridden disp16 byte reads (~257 cycles a CGA device byte, all in). The fix reads a canvas WORD - rows y and
y + 1 of one column - so two output rows share every read: the CGA's loop is 27 bytes an output byte where it was 39, and the
Hercules' converts a row PAIR into its THREE card rows where it converted two card rows for every logical row and threw one away
for each odd one (0.66M cycles). The VGA's c2p tables became eight 512-byte WORD tables (planes 0-1 and 2-3 a pair position),
indexed with `mov bx, ax / shl bx, 1` and AH held 0 where it was `xor bh, bh / mov bl, al / shl bx, 1 / shl bx, 1` four times a
cell: ~740 -> ~640 cycles a cell. **The 2.89 s**: `it_fs_whole` kept its row cursor in BP across `it_fs_rect`, and the VGA
presenter counted its cells in BP and returned it 0, so with the HUD up the last two passes presented rows [0, 192) and [0, 200)
- the picture twice, the left HUD blanked for 1.4 s; nothing measured F in a round. `it_fs_rect` keeps BP now, and the row tiles
every traced present: the rects, read at the presenters' entries, cover the 200 x 40 cells exactly once outside the text (with
the defect put back it fails, "row 0 cell 0 presented twice").

**The way back** - the bracket's last frame to `OSAPI_FSX_RUN`'s return: the kernel's exit mode set and whole-desktop
`wm_paint_all` with our `W_PAINT` inside it. The first build made the window's whole picture in that paint, one hold with the
pointer off; the fix pass makes the content black there and owes the picture, which the worker puts out in bands (SPEC.md
§108.12.6):

| | CGA | Hercules | VGA 0Dh | EGA | ceiling |
| --- | ---: | ---: | ---: | ---: | ---: |
| W3's first build: one hold | 0.88 s | **1.57 s** | **2.65 s** | - | 1.5 s |
| the fix pass: first light | **0.38 s** | **0.48 s** | **0.59 s** | **0.34 s** | 1.5 s |
| ...then the band holds, the longest | 40.5 ms (22) | 40.1 ms (48) | 33.5 ms (100) | 43.9 ms (73) | 50 ms |
| ...and the picture all out, after first light | 0.70 s | 1.47 s | 3.29 s | 2.82 s | reported |

The trade: no hold over 44 ms and first light in 0.3 - 0.6 s, for a reveal that takes longer in total than the one hold did -
the VGA's 4-row band is ~22 ms, so each hold carries one, and each pays the lock, the clip and the yield. The first build also
synced the governor's clock INSIDE the bracket, before the way back, so the worker's first wake after it owed DEBT_CAP: 7
iterations where a paced wake runs 3. V = now is taken once `OSAPI_FSX_RUN` returns, and the round's pace waits for the banded
picture (`it_vsync`): the first wake that iterates runs 1 (`isotrontoggle`, CGA and XT-VGA).

**EGA in full screen** presents the steps as dirty boxes through the windowed colour presenter once a tick, now under a
presentation governor (SPEC.md §108.12.4: a present that runs into the next tick engages it; the TICK, because FASTTICK runs PIT
channel 0 at 3x and `os88pit.inc` assumes one period a tick). Lunatic h4 at speed 9, a frame's work (logic and present): at most
52.0 / 52.0 / 68.5 ms over three runs; in the third the governor engaged and the median frame fell to 4.5 ms. The game held 33
iterations a second in all three. Its whole present, 2.08 s, is the windowed one at Hc 350 (Set 155's colour conversion) and is
over 1.5 s: reported, not gated.

**The windowed lines after wave 3** (the same run; every windowed step now ends in `jmp [it_spanhk]`, and a band that passes an
overlay's last row leaves its text to a hold of its own - the title's 40-cell line with a band was ~50 ms on the XT-VGA):

| | CGA | Hercules | XT-VGA | ceiling |
| --- | ---: | ---: | ---: | ---: |
| head-step, median: Rookie / Lunatic | 2,416 / 2,619 | 2,423 / 2,619 | 2,420 / 2,615 | 3,000 |
| ...Set 155's (wave 2's repair) | 2,375 - 2,377 / 2,576 | 2,375 - 2,377 / 2,575 - 2,576 | 2,377 - 2,383 / 2,575 - 2,576 | |
| wake, median (most), ms: Rookie h1 | 11.7 (15.8) | 13.2 (21.1) | 21.1 (36.9) | 22 / 22 / 30 |
| wake, Lunatic h4 full boost | 23.1 (27.4) | 27.6 (36.3) | 35.4 (86.3, governor engaged) | 35 / 35 / 50 |
| round start, the longest band hold (h1, h4) | 40.0, 39.9 ms | 40.0, 40.0 ms | 33.0, 33.0 ms | 50 ms |

The indirect jump is ~40 cycles a windowed head-step (2,576 -> 2,619 at Lunatic): the Lunatic margin to 3,000 is ~380 cycles.

**The package** after the fix pass: image 16,286 bytes (12,648 lz4), bss 3,000; ISOTRON-PLAN 13's budget is 16 KB, 98 to spare.

At Lunatic's worst rate (228 head-steps a second, ISOTRON-PLAN 4.1) the full-screen steps alone cost ~19% of the XT on the
Hercules and ~17% on the CGA (the plan's paper 24% / 21% also charged each of 54.6 frames a second ~1,500 of its own).

### Set 157 — isoTron's pace and its sound on the XT (SPEC.md §108.14.3, §108.14.4)

Measured 2026-10-14 on MartyPC's 4.77 MHz 8088 model `os8088_5150_cga_gla` (the machine the pace is fitted to), the package on
`build/isotron360.img`, by `tests/isotronlive.py --pace` and `--sound` (the `isotronpace` and `isotronsound` rows; logs in the
wave's reports, `w5-pace*.log`, `w5-sound*.log`). Numbers are guest state and MartyPC's cycle counter, never wall clock.

**The pace.** A seeded harness round (NOFLOW, paced, nobody steering, p = 2), traced at every wake end (`it_wake1`) or bracket
frame end (`it_fs_frame`) - where the debt is in (-cost, 0], so a count between two is good to one iteration - against SPEC.md
§108.4.1's model, `768 x 18.2065 / (A + B h + C p / 6)` iterations a second:

| iterations / guest s | windowed | full screen (CGA 320) | model |
| --- | ---: | ---: | ---: |
| Rookie h1 (2.0 s window) | 59.53 (-0.10%) | 59.55 (-0.05%) | 59.58 |
| Rookie h2 (3.0 s) | 34.10 (+0.65%) | 33.77 (-0.34%) | 33.88 |
| Lunatic h1 (1.0 s) | 119.71 (+0.45%) | 119.17 (+0.00%) | 119.17 |

The governor's CREDIT over each window - the iterations' costs plus the debt's change - is the clock itself: 28,416 u over 37
ticks windowed is 768 a tick exactly; in full screen 28,160 over 37 ticks, the phases' 256 each making up the difference to
within a tick. Four runs of the row read the windowed lines identically and the full-screen ones within 0.06 of each other
(where a window starts depends on when the host's trace comes up; the stall read 10.1 - 11.1 ticks, crediting 1,024 or 1,536 by
the phase the frame before it had paid).

**A stall** of ten ticks (`it_tstall`, the wake or the frame waiting on the BIOS clock with the lock held) credits exactly
`1,536 - 256 x lastph` u: **1,536** windowed after 11.0 ticks, **1,024** in full screen after 10.4 (the last frame had paid
phase 2) - its own tick and one owed; the other eight or nine are dropped and nothing bursts. **V = now**: after a guest second
paused the first wake back credits 768 u (256 in full screen); across a toggle mid-round the first iterating frame credits 256
and the window's first wake back 0.

**The sound's price**, the call site's own marks (`it_tonecall` -> `it_tonecall1`) and a bracket frame's sound
(`it_fs_frame` -> `it_fssnd1`), medians over a boosted round in full screen:

| | cycles | at 4.77 MHz |
| --- | ---: | ---: |
| one `OSAPI_SND_TONE`, a tone on | 1,814 | 380 us |
| ...a tone off | 1,521 | 319 us |
| a bracket frame's sound, no call | 390 | 82 us |
| ...with one call | 2,528 | 530 us |
| the wall tick's count, a player cell | ~40 (by count) | 8 us |

(Re-measured after the wave's review fixes: `it_tone` records a lease only on a grant, reading the tick before the call, and
`it_snd_frame` tests the About card - +75 cycles a calling frame, +43 a quiet one, against the first run's 1,818 / 1,533 / 347 /
2,453.) Set 146's 1,997 cycles a call (Excitebike's) is the same driver at a different site.

**The worst case, COMPUTED from those medians** (the cost leg itself runs at Rookie, p = 5): the wall tick at Lunatic h1 full
boost, 34 four-cell boundaries a second. Windowed, at most one call a wake, and a wake that calls spends the frame's sound with
a call: 18.2 x ~2,530 = **~46k cycles a second, ~1.0%** of the XT. Full screen, `it_snd_frame` makes at most ONE call a frame
and the bracket runs 54.6 frames a second: the hard bound is 54.6 x 2,528 = **~138k cycles a second, 2.9%** - at ISOTRON-PLAN
12's 2.9% estimate - and the expected rate is under it, a tick's off being skipped once its one-tick lease has run out (~48
calls a second, ~2.6% with the quiet frames).

**Where it lands.** The head-step and the bracket's frame work keep Set 155's and Set 156's numbers: the sound is after them.
**The windowed wake does NOT**: `it_snd_frame` is the last thing inside the wake's lock hold (`it_wake0` -> `it_wake1`), after
the governor has read the hold, so a wake that calls grows by ~2,530 cycles (0.53 ms) and every wake by `it_tsample`'s ~30 -
280. Set 155's wake lines were taken SILENT (a NOFLOW game is silent, `it_snd` = 0), so `isotronperf`'s Lunatic h4 full-boost
line now pokes `it_snd` on and counts the calls (at least 20, or the row fails as no longer audible), gating the ceiling WITH
the sound - measured 2026-10-14:

| wake, Lunatic h4 full boost, audible | CGA | Hercules | VGA | ceiling |
| --- | ---: | ---: | ---: | ---: |
| median (most), ms | 24.5 (29.1) | 28.9 (40.2) | 34.0 (81.8, governor engaged) | 35 / 35 / 50 |
| `OSAPI_SND_TONE` calls over the 120 wakes | 83 | 76 | 89 | |

against Set 155's silent 23.0 - 23.5 / 27.3 - 27.6 / 32.8 - 35.4: about a millisecond, a call most wakes.

### Set 158 — isoTron, the shipped build: every ISOTRON-PLAN 16 line on the XT (final audit; SPEC.md §108.15)

Measured 2026-10-14 on MartyPC's 4.77 MHz 8088 models `os8088_5150_cga_gla`, `os8088_5150_herc_gla` and `os8088_xt_vga`
(plus a `VIDEO=ega` tree on the XT-VGA), the package as wave 6 found it - image 21,312 bytes, 16,845 lz4 on the disk, bss 3,734 (wave 6's fix then added two bytes off every hot path, §108.15) -
by `python3 tests/isotron.py --perf all --json` (the `isotronperf` row, alone in its lane). MartyPC's cycle
counter throughout; host load 4.4 - 5.6 moved no number, since none is a wall clock.

| line | CGA 5150 | Hercules 5150 | XT-VGA | ceiling | the wave it was pinned in |
| --- | ---: | ---: | ---: | ---: | --- |
| head-step, Rookie / Lunatic median | 2,416 / 2,610 | 2,417 / 2,612 | 2,417 / 2,612 | 3,000 | 2 (2,375 / 2,576), 3 - 5 (~2,417 / ~2,615) |
| ...90th centile | 2,987 / 3,453 | 3,028 / 3,459 | 2,989 / 3,448 | | |
| head-step + full-screen span, Rookie / Lunatic | 3,983 / 3,449 | 4,534 / 3,951 | 3,280 / 3,317 | 4,500 / 5,000 / 4,000 | 3 (3,979 / 4,536 - 4,641 / 3,287) |
| wake, Rookie h1, ms median (most) | 12.3 (16.3) | 13.6 (21.5) | 22.3 (37.4) | 22 / 22 / 30 | 2 (11.7 / 13.1 / 21.1) |
| wake, Lunatic h4 full boost, audible | 24.5 (29.1) | 28.4 (37.3) | 34.6 (80.9) | 35 / 35 / 50 | 5 (24.5 / 28.9 / 34.0) |
| round start: rebuild h1 / h4; longest band hold | 322 / 450 ms; 40.7 | 322 / 450; 42.5 | 322 / 450; 33.5 | 50 ms a hold | 2 |
| F's whole present, title / round | 725 / 670 ms | 944 / 883 | 1,129 / 1,294 | 1,500 | 3 - 4 |
| the way back: first light | 379 ms | 481 | 595 | 1,500 | 3 |
| sweep, windowed (4 cases) / full screen (3) | 1,534 - 1,535 / 1,453 - 1,471 ms | 1,578 - 1,581 / 1,493 - 1,494 | 1,751 - 2,108 / 1,540 - 1,541 | 2,200 | 4 |
| CRASH -> WAIT, the longest hold | 18.6 ms | 18.4 | 22.4 | 100 | 4 |

EGA (`VIDEO=ega` on the XT-VGA, MODELLED - the card's memory cycles are not MartyPC's): F's whole present 2.07 / 2.08 s
(reported, exempt), first light 342 ms then 2.83 s to all out, holds at most 44.5 ms; a Lunatic h4 frame at speed 9 4.4 ms
median and 66.5 at most, the bracket's governor engaged, 33 iterations a second; sweeps 1.54 - 1.82 s windowed and 1.49 -
1.66 full screen. WINDOWED (measured after the review, the colour window at 640 x 350): the Rookie h1 wake **21.0 ms**
median (33.8 most, the governor idle), the Lunatic h4 audible wake **33.8 ms** (74.2 most, 88 calls, the governor engaged),
the round start's longest band hold 44.3 ms over 73 bands - against VGA's 30 / 50 / 50 ceilings, and pinned.

**Nothing moved and nothing was tuned**: the head-steps (a fixed sample, §108.10.3) read within a few cycles of the wave
that pinned them; the wakes (120 from wherever the trace arms) carry run-to-run noise of about 3% - the XT-VGA's Rookie h1
median read 21.6 ms on wave 5's fix and 22.3 here with the package byte-identical (+0.7 ms), 21.1 in wave 2 (+1.2 ms, 6%),
the Hercules' 13.1 then 13.6. None is over +25% of its pin, and every one is under its ceiling. The two lines over the plan's PAPER figures - the
CGA span hook at ~1,567 against 1,200 and F's whole presents at 0.67 - 1.29 s against 0.23 - 0.57 - were measured and pinned
in wave 3 (Set 156 has why: the hook is fetch-bound at four instructions a row, the presents read word tables a cell).

**What the row gates now.** The plan's ceilings are a paper budget most lines sit far under (12.3 ms against 22), so
`isotronperf` also fails every gated line over **1.25 x its own pinned value**, whichever is lower (`PINNED` in
`tests/isotron.py`; SPEC.md §108.15.1 lists them) - the head-steps, the wakes, the band holds, F's presents title and round
pinned apart, first light, every sweep case, the sweep and CRASH -> WAIT holds, and EGA's windowed wakes; where 1.25 x the
pin is above the ceiling (the XT-VGA's windowed sweeps, the holds on F's way back) the ceiling stays the gate - and
fails if the windowed presentation governor engages at Rookie h1 - it did not on any machine: `it_gskip` never set in the 81 -
95 wakes traced. It does engage on the XT-VGA's Lunatic h4 audible wake (80.9 ms the longest) and the pace holds.

**The worst rate, ESTIMATED** (Lunatic h1 full boost, 228 head-steps a second; not a bound): ISOTRON-PLAN 16's formula
with the measured terms, 228 x the step with its span + 54.6 frames x (the plan's paper ~1,500 a frame, never measured
alone + Set 157's 2,528 of sound charged on every frame, its hard bound). The step is the larger tier median - Rookie's
whole h1 rounds, long spans in an open field: 4,534 / 3,983 / 3,317. That reads **1.25M cycles a second, 26%** in the
Hercules bracket, 24% on the CGA's and 20% in VGA 0Dh - and at the 90th centile step (6,251 / 5,035 / 4,354) 34% / 29% /
25%. The plan's paper 24% was the closer figure; this set first printed 19% (228 x 3,951, Lunatic's median step alone,
no frame and no sound). SPEC.md §108.15.1 has the table.

**Two more facts this set rests on**: on MartyPC's 256KB 5150 (kern_big) isoTron launches with both claims (63 + 30 KB)
granted, plays and toggles full screen; on kern_small's 128KB floor machine it refuses in its own words with 38 KB the
largest run (`isotronsmall`). Both are SPEC.md §108.15.3 / §108.15.4.

### Set 159 — isoTron, the closing audit: launch to play, the rate against the 5150 original, and the machine it leaves (SPEC.md §108.15.6)

Measured 2026-10-14 on MartyPC's 4.77 MHz 8088 models `os8088_5150_cga_gla`, `os8088_5150_herc_gla` and `os8088_xt_vga`, the
shipped package (image 21,365 bytes, 16,904 lz4 on the disk, bss 3,734) on `build/isotron360.img` beside `os8088-360.img`, by
`python3 tests/isotronload.py` (the new `isotronload` soak row; logs and JSON in the audit's reports, `close-perf-final-*`).
MartyPC's cycle counter throughout, never a wall clock; host load moved nothing. Set 158 stays the authority for the gated
lines (the head-steps over whole rounds, the wakes, F's presents, the sweeps): this set adds the three things it did not
measure - the launch, the game's rate as a player gets it, and how much of the machine that rate leaves free.

**Launch to play.** The double-clicked ISOTRON.O88 walked by breakpoints (tests/excitebike_load.py's recipe, each a stop that
costs the guest no cycle), no harness flag set; the second half measured from the `1` key's ARRIVAL at the package
(`it_onkey`), since the gap before the harness presses is the host's. Seconds, cumulative from the loader's entry (step in
brackets), the shipped build:

| step | CGA 5150 | Hercules 5150 | XT-VGA |
| --- | ---: | ---: | ---: |
| image read (30 sectors, 2 reads) + lz4-expanded, bss zeroed (`ld_start`) | 1.44 | 1.39 | 1.45 |
| entry proc: window, both claims, menus (`it_lut_build`) | 1.47 (0.03) | 1.43 (0.03) | 1.48 (0.03) |
| the presenters' tables | 1.56 (0.09) | 1.52 (0.09) | 1.57 (0.09) |
| the title's canvas: the grid cleared / the slab (`it_rebuild`) | 1.60 / 1.91 (0.04 / 0.31) | 1.55 / 1.87 | 1.61 / 1.92 |
| ...the word **isoTron** (79 glyph cells of 4 x 4 floor cells) | 2.19 (**0.285**) | 2.15 (0.285) | 2.21 (0.285) |
| the window shown, the worker's first wake | 2.56 (0.37) | 2.56 (0.41) | 2.67 (0.46) |
| **title up**: its whole present out (the first `W_PAINT`), taking keys | **3.06** (0.50) | **3.69** (1.13) | **4.77** (2.10) |
| `1` -> the arena built (`it_bld0 .. it_bld1`, the worker, outside the lock) | +0.41 (0.36) | +0.41 | +0.39 |
| the sweep: slab, tower and rims onto the glass (`it_sw0 .. it_sw1`) | +1.96 (1.55) | +2.03 (1.60) | +2.18 (1.77) |
| READY's half second (`it_rdy1`), then the first wall moves (`it_step0`) | +2.52 | +2.58 | +2.72 |
| **launch to play** | **5.58 s** | **6.27 s** | **7.49 s** |

The floppy is 30 sectors in 2 reads before `ld_start` (~0.33 - 0.40 s of transfer, 16 ms of seek) and **nothing after it**:
no art, no sidecar, every table built in RAM. Of the 2.5 - 2.7 s from the key, 2.0 s is PACE by design - the sweep at ~1.5 s
(SPEC.md §108.13.3; the footage's first slab sweep is ~1.5 s) and READY's 9 ticks - and 0.36 s is the arena's canvas. The
title's own whole present is the windowed presenter's whole picture (Set 155: ~150 cycles a 1bpp device byte, ~400 a VGA one),
the only line where the adapters part company. Excitebike (Set 153) is 8.3 - 10.7 s to a title; isoTron is 3.1 - 4.8 s to one
and 5.6 - 7.5 s to walls moving.

**The cheap change this audit made: the title's word, 0.443 -> 0.285 s.** The first walk of the launch put **0.794 s** in
`it_title_build` - 0.037 the grid, 0.314 the slab, **0.443 s (2.11M cycles) the word**, where its comment said ~0.25 s: 1,264
floor cells, each a whole `it_span` at ~1,670 cycles with the loop's own bookkeeping. A column's logo pixels are drawn top to
bottom, so every one takes `it_span`'s fast path, and the next one down (x the same, d one less, u one more: k_ring and k*
fall by at most one) writes its TOP over this one's first face row and its own face over all the rest - a face above a glyph
cell's last row is never seen. Now the three rows above it write the TOP byte and the column's lowest TOP (`it_ctop`) and
return; only the block's last row runs `it_span` (`it_logo_cell`, itcanvas.inc: +51 bytes of image). **2.11M -> 1.36M cycles, the title
build 0.794 -> 0.635 s, -0.158 s on every adapter**, at every launch and every return to the title. The canvas is byte for
byte the model's, which still draws every span whole: `isotronwin` and `isotronflow` compare the two at the title and after a
game over, and the sixteen `isotron*` soak rows pass on the change (`close-perf-soak1.log`). The rest of the word (~1,080
cycles a cell on average) is the walk itself - memory-held counters and one MUL a cell in `it_logo_cell` - and drawing a
block's four columns at once would take another ~0.1 s for a rewrite rather than a cheap change; not taken.

**The rate, against the original.** A harness BOT round at Rookie h1 (the bot's one F10: p = 3) and at Lunatic h1 with p
poked to 9 - the worst rate anywhere, SPEC.md §108.4.1 - windowed and in the full-screen bracket, audible: every head-step
counted between two frame ends over two guest seconds of one steady state (heads, speed and state unchanged). Head-steps a
GUEST second, against §108.4.1's model:

| head-steps / s (computer a head + player) | CGA win | CGA 320x200x4 | Herc win | Herc box | VGA win | VGA 0Dh | model |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Rookie h1, p 3 | 85.7 (57.1 + 28.6) | 85.5 | 85.8 | 85.8 | 86.1 | 85.5 | 85.6 (57.1 + 28.5) |
| Lunatic h1, p 9 | 228.4 (91.2 + 137.1) | 228.3 | 228.3 | 227.3 | 229.5 | 227.8 | 227.7 (91.1 + 136.6) |

Every renderer holds the model within 0.8% (the window's ends are a frame apart, so ~1 iteration of error), and Set 157 has
p = 2 within 0.65%: **59.5 computer cells a second and 19.8 player cells at Rookie h1, 34.1 / 11.4 at h2**. The 5150 footage
(the timing scout's tracks) read **~60 px/s** for the computer along the back rim at a game's first round and **~17 - 20
rows/s** for the player in depth, **~34 / 12 at h2**, and ~3x for the player after F10 (17 -> 50 rows/s; here p 2 -> 9 is
x3.4 for the player, 19.9 -> 68.3, and slows the computer by a quarter - SPEC.md §108.4's coupling). One cell is one CGA pixel along
the floor (E is +1 on the screen, N is +1 across and -1 down), so cells a second ARE the footage's pixels a second: isoTron on
the XT runs the original's Rookie pace to within the footage's own reading error, on every adapter and in both modes, and
Veteran / Lunatic are x4/3 and x2 of it by design.

**What that rate leaves of the machine** - the share of the guest's cycles inside the game's frames: windowed the worker's lock
holds (`it_wake0 .. it_wake1`: the iterations, the present and the frame's sound), in the bracket each frame's work and sound
(`it_fsf0 .. it_fssnd1`). Everything else is the kernel's tick, the scheduler and idle:

| share of the XT (hold median / most, ms) | CGA | Hercules | XT-VGA |
| --- | ---: | ---: | ---: |
| windowed, Rookie h1 | **24.0%** (13.3 / 15.8) | **29.5%** (16.6 / 21.0) | **50.5%** (29.4 / 36.9) |
| windowed, Lunatic h1 p 9 | **35.2%** (19.4 / 22.8) | **42.9%** (23.7 / 30.1) | **52.6%** (29.8 / 74.0, governor) |
| full screen, Rookie h1 | **12.3%** (2.2 / 4.4) | **14.3%** (2.5 / 5.2) | **11.1%** (2.1 / 3.8) |
| full screen, Lunatic h1 p 9 | **25.6%** (5.0 / 6.9) | **29.5%** (5.2 / 8.1) | **22.7%** (4.5 / 5.9) |

So the worst rate the game can ask for takes **a quarter to 30% of a 4.77 MHz 8088 in full screen** - Set 158 ESTIMATED 24% /
26% / 20% (CGA / Hercules / VGA) from medians and the plan's paper frame, and this is the measurement - and 35 - 53% windowed,
with the XT-VGA's window the only renderer near half. Its presentation governor (SPEC.md §108.11.6) engages there at Lunatic
h1 p 9 in the round's first seconds (14.5 presents a second, the longest hold 74 ms) and the pace holds (229.5 head-steps a
second). **The XT-VGA's windowed wake depends on where in the round it is sampled**: the first two seconds of a round read 29.4
ms median at Rookie, 200 iterations in it reads **20.5** (`--after 200`, `close-perf-rate5-vga-after200.log`), and Set 158's
22.3 is 120 wakes from a second in - the opening's long straight walls make tall boxes, and the VGA conversion is paid by the
row. A step's own price in these windows (`it_step0 .. it_step1`, the move and its picture without the decision, 300 steps
after each window) is ~1,460 - 1,500 cycles windowed on every adapter and ~2,000 - 2,900 with the bracket's span hook (CGA /
Hercules / VGA medians 1,977 / 2,223 / 2,026 at Lunatic); Set 158's whole-round head-steps are the gated figure.

**Where the time goes at the worst rate** (`tests/isotronload.py --profile win|fs`: MartyPC's flat IP sampled from the host -
uncorrelated with the guest - 15,000 samples, bucketed by the package's labels and the kernel's): windowed CGA, 67.8% the idle
task, the largest package item the mono row loop `it_praw1` at 3.5%, then `it_span_ud` 2.8%, `it_iterate` 2.0%, `it_move` 1.6%;
full-screen CGA, ~77% the bracket's own wait (the frame yielding: `sch_switch`, `task_yield`, `fsx_wait`), the span hook (`it_hk_cga`, `it_hk_cga_x`) 4.1%;
windowed XT-VGA, 53.1% idle, the colour conversion `it_praw4p.c16d` 8.6% and the kernel's `gfx_blitp` 5.9%, the pointer's
save and restore around the lock ~2.6%. **No hot path is a cheap change**: nothing in play is over 9% of the machine, and the
largest, the windowed VGA conversion, is the one Sets 155 and 156 already reworked (one logical row converted once into both
its device rows, word tables).

**Not changed, and why.** The title's whole present on the XT-VGA (2.10 s, one `W_PAINT` hold) is the windowed colour
conversion of the whole picture, which Set 155 measured and pinned; banding it would add each hold's fixed part (Set 155: 3.28
s banded against 2.18 in one hold) for no earlier first light. The arena build (0.36 s after the key) is `it_rebuild`, one
pass over the 64,000-byte canvas at ~23 cycles a byte (Set 155 took it from 1.84M to 1.49M cycles; 1.50M here); the floor
dots' loop is ~0.06 s of it by count. The image load (~1.4 s, 30 sectors) is the kernel's loader and its lz4 decode.

### Set 160 — WireBall: local serial collisions and pixel movement on the XT (SPEC.md §109.5)

Measured 2026-10-14 with `python3 tests/wireball.py --video`, MartyPC's
cycle-accurate 4.77 MHz 8088, native adapter modes and the ordinary big kernel;
the method and the figures were re-taken on 2026-10-23 (below).
The measurement starts a controlled live practice rally at X=156, Y=39,
VX=8, VY=2 with no serve countdown, then alternates held Down/Up keys over four
exact 0.45-second CPU advances, with 10 ms advances to deliver each key release.
Rates use the actual elapsed guest cycles. It includes the AI paddle and actual wall/paddle collisions;
paused-screen frame rates are not the price of movement.

| Adapter | Display frames/s | Physics steps/s | Drawing |
| --- | ---: | ---: | --- |
| VGA | 59.1 | 72.5 | Mode X, two VRAM pages |
| CGA | 59.6 | 72.7 | One page, masked byte/word spans |
| Lone Hercules | 48.8-49.5 (one rally: 46.7-50.5) | 72.3 | Two 32KB VRAM pages |
| Hercules + CGA | 49.8-50.4 (one rally: 48.8-51.0) | 72.7 | One Hercules page; color VRAM unchanged |

**THE FIGURE IS A MEAN OVER EIGHT RALLIES, and a single rally is not a
repeatable number on Hercules.** The first version timed one rally from
wherever the host-paced lead-in left the game and read Hercules anywhere from
44.1 to 49.0 fps on one build, which failed the 45 fps floor in a soak. Three
things moved it. Two were the harness's and are gone: the unpause before the
window redraws the HUD on each VRAM page at two to three refreshes apiece, and
a host-paced wait decided whether that landed inside the window; and each
half-second hold raced the keyboard's 500 ms typematic delay, so which of the
repeat and the break reached the 8255 first was the keyboard model's 5 ms scan
phase. The third is the machine's: a Hercules frame is close enough to a
20 ms refresh that one missed retrace hands the next frame a physics backlog,
so the count hangs on where the 582 Hz rate clock's motion steps fall against
the CPU and the raster. Restored from one MartyPC snapshot a rally is bit-exact
(three restores, 90 frames each); moved by 1 to 20 INSTRUCTIONS against the
clock the same rally read 86 to 93 frames. The debugger pins the clock to the
CPU exactly (PIT channel 0 restarted on the anchor instruction) and the CPU to
the raster only to within one poll of the retrace wait, so each rally now
starts from the same scene launched at a retrace, rally *k* owes its first
motion step *k* rate periods early, and the eight cover a whole motion step
against the frame. Five runs gave 49.1, 49.1, 48.8, 49.5 and 49.1 on Hercules;
VGA and CGA repeat to the frame.

The renderer keeps overlapping paddle pixels, clears only
exposed strips and paints newly covered strips. It caches each page's HUD
state before building strings or comparing glyphs. One/two-byte mono sprite
spans combine the end masks into byte/word operations and advance through
scanline banks by addition instead of multiplying on every row. Mode X groups
neighboring pixels into one plane-mask write per VRAM byte. The app draws
ahead of retrace and advances physics separately at 72.8 Hz; fractional ball
coordinates contribute whole pixels where the adapter scale allows it.

There is no whole-frame copy or heap-backed framebuffer. Mode X and lone
Hercules use OSAPI_FSX_PAGE; CGA and dual-card Hercules use the existing
vertical-retrace wait followed by small writes. The latter preserves the
second card's aperture. Original 8250 RX/TX is serviced by a 582 Hz FSXF_RATE
callback across retrace waits, then decoded in the foreground. The small
kernel keeps the text court and foreground UART polling.

`--video` checks the complete sprite mask after movement, quarter-row paddle
steps, page counts, UART/PIC restoration and a mean of at least 45 display
frames/s and 68 physics steps/s over its eight rallies. CGA's exact mask is read from banked VRAM because the
emulator raster includes red diagnostic pixels during subcycle status-port
catch-up; sprite centers are also checked in the rendered raster. Hercules
raster checks account for its documented (-16,+2) porch displacement. The
Mode X raster capture is cropped to 200 logical rows in MartyPC; the separate
two-PC QEMU serial regression captures the full 320x240 court.

`--physics` measures four production collision microsteps at **18,216 CPU
cycles**, within one 2400-baud byte period (19,886 clocks). Its swept-contact
fixtures save both upper and lower paddle ends on both sides when the ball
would have passed vertically by the end of the step. The real serial test
also saves a right-side hit with a deliberately stale paddle on the left PC
and confirms that duplicate ownership grants cannot rewind or score twice.
These are emulator measurements; they do not replace a physical XT/null-modem
run.

### Set 161 — the LEMMINGS raster, on a 4.77 MHz 8088 (SPEC.md §116.4, §116.7.1)

**What it is.** `tests/lembench` times the SHIPPING raster - its shim
`%include`s `apps/lemmings/lemmask.inc`, `lemblit.inc` and `lemfont.inc`
rather than carrying a copy, so a change to either half cannot leave them
measuring different things. `tests/lembenchmarty.py` runs it under MartyPC,
which models the 8088's instruction timing, its prefetch queue and its bus
contention, and writes a PNG of the bench's own screen
(`build/port-shots/wave2-lembench-os8088_xt_vga.png`).

**IT WAS TAKEN TWICE.** The first pass is what wave 2 shipped on; the four
panel-side rows were re-taken after the wave's review rebuilt that side
(SPEC.md §116.4.4), and both figures are given because the difference is the
whole content of readings 4 and 7.

**Machines**: `os8088_xt_vga` and `os8088_xt_hdd` — both an IBM 5160 at
4.77 MHz, one with a VGA in mode 0Dh and one with a CGA in mode 4. Every 5150
machine in `tools/martypc/configs` refuses in this tree (`ROM set
ibm5150_82_v4 not found in ROM set map`); an XT is the same 8088 at the same
clock. Hercules is not measured — it needs a two-card machine AND a
`VIDEO=herc` kernel, and the shadow backend is one composer with two
presenters, so the CGA column bounds it to within the blit. **Under QEMU every
row reads 0 µs**, which is what that emulator is for.

| primitive | VGA it/ticks | VGA | CGA it/ticks | CGA |
|---|---|---|---|---|
| `lem_has_pixel` — ONE terrain probe, through the SmallerC cdecl boundary | 4,000 / 14 | **192 µs** | 4,000 / 14 | **192 µs** |
| `lem_probe4` — FOUR of them in one call | 4,000 / 41 | **563 µs = 141 a probe** | 4,000 / 41 | **563 µs** |
| one 32×16 terrain piece → the solid mask | 100 / 16 | **8.8 ms** | 100 / 16 | **8.8 ms** |
| ...and → the picture | 50 / 49 | **53.8 ms** (4 VGA planes, RMW per byte) | 3,200 / 8 | **137 µs** (nothing to do) |
| the whole world derived out of the mask, 32,000 B in | — | — | 4 / 101 | **1,388 ms** |
| a scroll step | 1,600 / 7 | **240 µs** (Start Address + pel pan) | 200 / 300 | **82 ms** (12,800-byte compose) |
| a scroll step and the present with it | 800 / 11 | **755 µs** | 100 / 325 | **178 ms** |
| one minimap cell — `lb_rpix`, no batch (FIRST pass: 583 / 549) | 1,600 / 21 | **721 µs** | 1,600 / 19 | **652 µs** |
| ...104 of them inside ONE `lem_r_batch()` | 20 / 21 | **57 ms = 548 µs a cell** | 20 / 21 | **57 ms = 548 µs** |
| the view rectangle's outline, ONE `lem_r_rect` (176 plots) | 100 / 49 | **26.9 ms = 153 µs a plot** | 100 / 51 | **28.0 ms = 159 µs** |
| a five-cell status field — `lem_f_run` (FIRST pass: 393 / 349 ms) | 160 / 25 | **8.6 ms** | 160 / 47 | **16.1 ms** |

**Seven readings, and five of them contradict the design that produced them.**

1. **THE BATCHED PROBE SAVES 27%, NOT 75%.** `lem_probe4` was built on the
   argument that a SmallerC cdecl call — the caller's pushes, the callee's
   `push bp` / `mov bp,sp` / `leave` / `ret`, the caller's `add sp` — dominates
   a probe's body. Measured, the call is about a quarter of it. The batch is
   still worth having (27% of the tick that sixty lemmings' 360 probes cost is
   18 ms), but the reason it is worth having is not the reason it was built.
   At 141 µs a batched probe, 360 a tick is **51 ms of a 55 ms tick**, which
   is what sizes `LEM_STEP_MAX` at about twenty lemmings a frame.
2. **COMPOSING A LEVEL IS ~25 SECONDS.** 400 terrain pieces at 8.8 ms into the
   mask and 53.8 ms into the four VGA planes. The plane loop is four passes of
   read-modify-write per byte with the Read Map Select and Map Mask set once
   per pass — no port I/O in the inner loop, which was the design — and it is
   still 6.7× the mask's cost for the same pixels, because eight VRAM accesses
   a byte on an 8088 is eight VRAM accesses a byte.
3. **A STILL VGA FRAME IS FREE AND A SCROLLING ONE IS NOT**: 755 µs of a
   55 ms tick for the scroll and the present, which is the whole argument for
   the mode 0Dh backend — the scroll is the CRTC's work and not the CPU's, and
   it is the one number that came out as designed. But one scroll step in four
   moves the VIEW RECTANGLE (a minimap cell is sixteen world pixels and
   `LEM_SCROLL_STEP` is four), and THAT frame is **8 `lem_r_rect` calls and 76
   plots ≈ 12.7 ms** off rows 9 and 10 — a quarter of a tick, 3.2 ms averaged.
   The first version of this reading said "free" full stop while row 8 of the
   table above it said 583 µs a cell: the same move was then 76 unbracketed
   cells plus a whole-outline redraw that iterated 400 times to plot 76,
   **~123 ms, with 84 of its 86 cells written twice** — PERFORMANCE.md Part 1's
   double-draw flash, on the rectangle's own edges, and invisible in every
   screendump of it.
4. **THE STATUS LINE WAS 393 ms AND IS 8.6 ms.** The first pass measured
   `lb_rpix` at ~570 µs a pixel — VGA write mode 2 with a per-pixel Bit Mask is
   eight `out`s plus a read-modify-write, the CGA arm a shifted
   read-modify-write into the shadow — and `lemfont.inc` PLOTTED A GLYPH
   THROUGH IT, 128 times a cell. A five-cell delta of the status line, which
   the original redraws every tick, was **393 ms on VGA and 349 on CGA**: six
   or seven ticks for the OUT count, the IN count and the clock. The cell is
   now written as BYTES — the glyph's three planes ARE VGA planes 0..2 and a
   cell column is `col*8`, so it is four map-mask writes and 64 stores; on the
   shadow backends the three planes OR to one ink mask a row that `lb_dbl`
   doubles into the two bytes both cards want. **8.6 ms and 16.1 ms, 46x and
   22x.** The header that priced the plot at "~50 cycles" and the field at
   "~7 ms" was wrong by 58x, and it now carries the measurement with a
   cross-reference in both directions.
5. **THE SHADOW BACKEND'S SCROLLING FRAME IS 178 ms — 5.6 fps BEFORE ANY
   MECHANICS** — 82 of compose and 96 of blit, because a scroll dirties all
   160 rows of the view and nothing else it could dirty. A STILL frame costs
   nothing at all (`hosttest/lemtest.c` asserts exactly that: a frame that
   changed nothing writes zero screen pixels), so this bounds SCROLLING and
   not playing. It is also why `LEM_SCROLL_STEP` is four world pixels rather
   than one on those cards.
6. **A SEVEN-ARGUMENT cdecl CALL THAT DOES NOTHING IS 137 µs.** That is the
   CGA column's `lem_r_piece`, which returns at its first compare against
   `lb_kind`. It is the floor under every number in the table, and read beside
   row 1's 192 µs — a TWO-argument call that does real work — it is the whole
   explanation of why the batched probe only saved 27%: the boundary is
   expensive, and the body is not free either.

7. **THE `out`s WERE NOT THE MINIMAP'S PROBLEM; THE CALL WAS.** Taking the VGA
   state out of every pixel — ten `out`s to two — moved a bracketed minimap
   cell from 583 µs to **548**, six per cent. The same plot inside ONE
   `lem_r_rect` is **153 µs**: three quarters of a per-cell minimap call is the
   SmallerC cdecl boundary and `_lem_r_rect`'s own prologue, not the card. So
   the panel side draws RUNS — `lem_mm_row`/`lem_mm_col` coalesce spans of one
   colour out of the minimap's 260-byte shadow — and the view rectangle's move
   is **8 calls** where a cell at a time is 38 (the host harness asserts the
   count), while `lem_mm_draw` is ~0.4 s where a cell at a time was 1.0. It
   also prices the batch honestly: an isolated single-pixel `lem_r_rect` got
   **138 µs worse** (721 against 583 — two extra calls for one pixel) and every
   pixel in a run got 3.8x better. Read beside reading 6, this is the same
   sentence twice: on this compiler and this CPU the cdecl boundary is the
   budget, and every design that beats it does so by making one call do more.

**Harness**: `make lembench`, then `python3 tests/lembenchmarty.py --machine
os8088_xt_vga`. Each row sizes itself — it runs its primitive until the BIOS
tick has moved at least six times, growing the count eightfold up to three
times — which is what lets one bench be readable on a 4.77 MHz 8088 and on a
host a thousand times faster. Two arithmetic traps were paid for on the way:
`ticks * 54945 / iters` overflows sixteen bits for any row with thousands of
iterations (14 ticks over 4,000 printed **12 µs** for a probe that is 192 —
every row wrong and every one plausible), and the iteration count itself
overflows if the growth is allowed a fourth doubling.

**Wave 3's readings (2026-10-20), same machine, same instrument**
(`build/port-shots/wave3b-lembench-os8088_xt_vga.png`; SPEC.md §116.7.2 and
§116.7.3 carry the argument):

| row | VGA mode 0Dh, 4.77 MHz 8088 |
|---|---:|
| one probe, re-measured on the wave-3 build | **178 µs** (192 at wave 2) |
| four batched | **549 µs** |
| a 32x16 piece → the mask, in RAM | **7.7 ms** |
| a 32x16 piece → T (four world planes in RAM) and the mask | **22.0 ms**, x odd or x a multiple of 8 alike |
| T → VRAM, the whole world | **330 ms** |
| a packed-nibble world → four planes through a 256-entry table | **7,810 ms** |

8. **THE PACKED WORLD LOST TO ITS OWN CONVERSION.** The design proposed for
   the 25-second compose — compose packed 4bpp nibbles in RAM, then one table
   pass to the planes — spends 7.8 s on the table pass alone, because
   splitting a packed pixel into four planes is a shift, a mask and a table
   read for every pixel however the table is shaped. Composing PLANE-MAJOR in
   RAM keeps every piece already in the card's form, and the one copy is four
   `rep movsw` under four map masks. A piece is **22.0 ms against wave 2's
   62.6** and Fun 1 loads in **~8.9 s against ~16**; the largest level in the
   set in ~13.5 s against ~29.
9. **THE MECHANICS' PROBES ARE ~0.4 ms A LEMMING A FRAME**, counted by the
   host replay over three fixture levels (22-29 calls a frame at worst for
   10-12 lemmings) and priced at 178 µs a call — a floor, the handlers' own C
   uncounted. Sixty lemmings is ~25 ms of probes, inside one tick, which is
   what `LEM_STEP_MAX` = 20 spreads a crowded frame around. The frame RATE on
   a busy and a quiet level is the final pass's MartyPC row and is not
   quoted until it is taken.
10. **WAVE 3'S REVIEW: WHAT THE LIVE FRAME TAKES OFF THE GLASS** (counted by
    the host harness, not timed; SPEC.md §116.4.6's table is the argument).
    A changed object or a dug rectangle on VGA is composed in a VRAM scratch
    and latch-copied on in one pass — **0 background rectangles onto the
    glass in 300 drawn frames**, where the first build wrote every one there
    as bare terrain; a pointer parked away from everything is redrawn on **0
    of 300** frames, where taking it off around every frame was 300; a
    shadow card's tick that both scrolls and draws a game frame draws its
    sprites ONCE (it was a full sprite pass and a full restore more, on the
    178 ms tick of reading 5); and a minimap cell the mechanics clear is a
    bit in a bitset until the frame's end, where it was a 721 µs plot from
    inside the mechanics on every dig row of one cell. The costs it adds are
    a VSYNC wait (≤ 14 ms of a 70 Hz refresh) on a VGA tick that draws or
    scrolls, the latch copy of each composed rectangle, and one
    `OSAPI_MOUSE` far call per sixteen rows a shadow compose or present
    moves. None of them is timed yet; the final pass's MartyPC row takes
    them with the frame rate.
11. **WAVE 3'S SECOND REVIEW: THE LEMMINGS WERE STILL OFF THE GLASS, AND
    NOW THEY ARE NOT** (counted by the host harness, not timed). Reading 10's
    frame still restored every VGA save-under onto the glass and drew the
    frame there, so each lemming was off the glass from its restore to its
    draw — in reverse order, so the first one off was the last one back and
    its window was the whole frame — and the pointer went with them whenever
    a lemming was near it. The frame is now COMPOSED: every rectangle it
    changes (each lemming's last box with its new one, each crater, each
    moved object, merged where they overlap) is built in a 125-row VRAM band
    — T, the objects, every lemming once, the pointer — and latch-copied on,
    so the glass only ever receives a finished picture: **0 draws onto the
    glass outside a compose in 300 frames**, the lit pointer whole after
    every one, a pointer parked over walking lemmings redrawn only when its
    shape changes, and a pointer resting on the skill panel or the minimap
    taken off by **0 of 30** frames (any panel change took it off before).
    The VSYNC wait on a non-scrolling VGA frame is gone (the compose races
    no beam). Two overlapping animated objects are **one rectangle and one
    draw each** where they were ~3. What it costs — a T copy and a latch per
    rectangle where a lemming used to cost a latch save and a latch
    restore, and ~250 module-to-resident crossings a frame at 80 lemmings —
    is the final pass's to time, with the off-glass fraction `flicker()` and
    `pace()` give on `xt_vga` (SPEC.md §116.7.3's table).

**Re-taken ONCE on the SHIPPED build (image 31,668, bss 20,421, after the third review) in the Finish (reading 18), same instrument, same levels, no spray in flight: VGA quiet 3.80 game frames/s (a glass update 327.6 ms, compose 280-286 ms a pass, 51 crossings a frame), busy 0.60 (1,046.2 ms, compose 1,391-1,417 ms, 126 crossings) - the button latch's share is inside the ~40 ms the busy compose grew by; CGA quiet 4.60 (263.3 ms), busy 0.90 (710.4 ms), a pass while scrolling 564.8 ms; a launch 24 / 23 `int 13h` calls, the preview picture 1,653 / 366 ms, a retry inside the bracket 2 calls. The spray's cost stays priced: the instrument plays, it does not nuke.**

**The final pass's readings (wave 6, 2026-10-20), on the PRE-REVIEW build**
(`image=31116 bss=20425`, part 0 32,664 - NOT the shipped line, which is
SPEC.md §116.6's `image=31668 bss=20421` after wave 6's three reviews; the
heading said "FINAL build" until the third review) - `tests/lemplaymarty.py`, which
PLAYS the shipped package off `build/lemmings360.img` on `os8088_xt_vga` and
`os8088_xt_hdd` and reads the game's own state by symbol (SPEC.md §116.7.4 is
the table and the argument). Taken once each; nobody re-takes them to confirm.
The "glass update" rows time `lem_r_present` to `lem_r_present`: a pass of
the loop that changes nothing returns before the present and is not counted,
so a figure may span several passes (it said "a pass" until wave 6's review,
which is why the busy VGA compose, 1,326-1,379 ms, could read longer than
"a pass", 1,100.9 ms - the mean takes in short undrawn updates). The pointer
moves once a glass update. **These readings predate wave 6's two reviews**,
which added the explosion's spray (decision 5) and the VGA compose's button
latch (~3 far calls a lemming, VGA only). A frame with a spray in flight
costs more, PRICED and not measured: on VGA its rectangles are one a 16-row
band since the second review, 828 byte-rows in 76 rows a game frame per spray
on the real table (`lemtest`; one box was 2,961 in 128), ~40-50 ms of a drawn
frame on a 4.77 MHz 8088 by the loops' instruction counts (one box ~75-100
ms). **The bins have a price of their own** (the third review, SPEC.md
§116.4.6): two 80-pair walks a spray a frame at ~9 ms each (~45 instructions
a binned pair, ~550 cycles, ~44K a walk) and up to ten `ovl_rc_add` calls for
one box's one, ~9 ms each on a full list - so a lone spray on a short list
nets ~20-25 ms from them and a NUKE, which keeps up to 52 in flight on a list
the crowd has already filled, would have paid ~2.2 s of a game frame for
14% of compose area (52 walks and 194 adds a frame against 0 and 26.5 as one
box each, `lemtest`'s nuke leg). `ovl_spray_rects` takes the bins for one
spray on a list with room and one box otherwise. A reading of it is the
Finish pass's. SPEC.md §116.6 has the shipped build's line, `image=31668
bss=20421`.

| | VGA mode 0Dh | CGA mode 4 |
|---|---:|---:|
| quiet, Fun 2 (6-7 out): game frames a second | **3.85** | **4.60** |
| ...between two glass updates (`lem_r_present` to `lem_r_present`) | 330.6 ms | 256.4 ms |
| ...module crossings a frame (`cc_ovthunk`) | 51 | 41-42 |
| ...the compose a drawn pass | 263-270 ms | — |
| busy, Fun 9 (60-61 out, rate 99): game frames a second | **0.60** | **0.90** |
| ...between two glass updates | 1,100.9 ms | 701.4 ms |
| ...module crossings a frame | 182 | 110-111 |
| ...the compose a drawn pass | 1,326-1,379 ms | — |
| between two glass updates while scrolling, busy (an arrow held) | — | **544.7 ms** |
| the preview picture (`lem_p_mini`'s rows) | **1,652 ms** / 80 rows | **366 ms** / 64 rows |
| int 13h calls: a launch / the in-bracket retry | 23 (20 busy) / **2** | 22 (19) / **2** |

12. **THE XT IS ~4 FRAMES A SECOND QUIET AND UNDER ONE BUSY.** Reading 9 put
    sixty lemmings' probes inside one tick and left the frame RATE to this
    pass; the rate is 0.60 (VGA) and 0.90 (CGA) on a busy level, because the
    probes were never the frame - the DRAWING is.
13. **THE VGA COMPOSE IS THE BUSY FRAME, AND IT LOSES TO THE CGA.** ~1.35 s
    a drawn pass at ~60 lemmings, ~22 ms a lemming, is ~80% of the VGA's
    1.67 s frame: every lemming is a rectangle whose T is copied through four
    planes into the scratch and latched back, and readings 10-11 bought that
    for correctness (no lemming or pointer pixel ever absent between two
    latches). The CGA's shadow backend, which draws a sprite in RAM and blits
    dirty rows, is 1.5x faster on the same level. This is the next lever and
    the final pass records it rather than pulling it.
14. **THE CROSSINGS ARE NOT THE LEVER.** 182 a frame at 61 lemmings - about
    three a lemming, under reading 11's ~250 at 80 - is a few milliseconds of
    a 1.67 s frame; the sprite path stays in the module.
15. **THE PICTURE IS 18-22% OVER ITS ESTIMATE**: 1,652 ms on VGA against
    ~1.4 s and 366 ms mono against ~0.3 s. It is drawn a row at a time with
    the input asked every eighth row (SPEC.md §116.4.3.1).
16. **THE NEXT LEVEL INSIDE THE BRACKET IS TWO DISK CALLS**, ~0.8 s at the
    ~400 ms a call MartyPC does not model (it is cycle-accurate, not
    disk-accurate - the CALLS are exact); a launch from the window is 19-23.
17. **`flicker()` CANNOT PRICE CONTINUOUS PLAY.** Over 240 displayed frames
    of busy VGA play the glass changed on 6 (a drawn frame lands in ~3
    refreshes, a band a refresh) and `transient` counted 118 frames and
    123,676 pixels - but Part 3.1's metric assumes ONE operation between two
    still states, and a lemming's walk cycle returning to its first pose is
    "transient" by that arithmetic. The off-glass claim stays the harness's
    structural count (reading 11); what the clock adds is ~50 ms for a frame
    to land.

**Harness**: `make lemmingsdisk && python3 tests/lemplaymarty.py --machine
os8088_xt_vga` (and `--machine os8088_xt_hdd`), ~2 minutes a machine, writing
`build/lemplay-<machine>.txt`. Hercules is not measured (reading 8's reason,
SPEC.md §116.7.1).

### Set 162 — XTMP3 end to end on the XT, and its ladder from the XT to the Pentium (SPEC.md §121.11; docs/xtmp3/FIELD.md)

**What it is.** The SHIPPED XTMP3 (`feature/xtmp3` 55a051b4), with its real
FRONT and XT parts, doing a user's whole job. `tests/xtmp3xt.py` (soak row
`xtmp3xt`) runs it on MartyPC's `os8088_xt_vga_hdd_sb`: a 5160, 8088 at
4.77 MHz, 640 KB, VGA, XT-IDE and a DSP 2.01. The row drives the machine
with `advance` in pseudo-random 20,000-40,000-cycle steps. Each stop's IP is
a sample uniform in GUEST cycles, and exec breakpoints on the engine's procs
are the stamps.

A HOST-timed sampler was tried first and gave the same shares to within a
point. That is the evidence that MartyPC's host cost per guest cycle is flat
enough not to bias a sampler, and the row keeps the guest-uniform one anyway.

The ladder on 86Box's XT, 286, 386, 486 and Pentium comes from the
`-DX3REPORT` build's report file (`tools/x3field.py`).

| AFTERHRS.MP3, 11,025 Hz mono, 10.09 s | XT Standard | XT Fast | XT Speech |
|---|---:|---:|---:|
| the job: Decode and Play to the WAV playing | 182.81 s | 169.30 s | 118.34 s |
| ...the part's fetch and OPEN | 1.05 + 3.32 s | 1.05 + 2.61 s | 1.05 + 2.36 s |
| ...finalisation | 5.84 s | 5.83 s | 5.83 s |
| **end to end, audio s a wall s** | **0.0552x** | **0.0596x** | **0.0853x** |
| the part alone (XT.md) | 0.166x | 0.183x | 0.297x |
| cycles a granule in the loop | 4,240,973 | 3,926,027 | 2,678,730 |
| the part's share / FRONT's / **the face's** | 38.1 / 8.0 / **44.5%** | 37.3 / 8.6 / **44.6%** | 33.9 / 12.6 / **44.9%** |
| X3S_PEAK | 395,264 B | 346,112 B | 317,440 B |
| WAV against tools/x3simxt.py, bit for bit | exact | exact | exact |

C128.MP3 (44.1 kHz stereo) converts on Quarter, because a DSP 2.01 cannot
play an XT rung's 44.1 kHz. It runs at 0.0117x end to end, against the
STANDARD part's 0.027x alone. The WAV is exact to x3sim.py's model.

Calibration to the decision is 16.10 s on the 11 kHz track (three probes,
each 4.7-5.8 s with the part's fetch and OPEN) and 4.32 s on the 44.1 kHz
one. On 86Box's floppy-only XT it is 27.0 s.

READINGS.

1. **THE FACE COSTS AN XT CONVERSION MORE THAN THE DECODER DOES.** Per
   granule:
   - the face takes 1.89 M cycles;
   - the XT part takes 1.62 M;
   - FRONT takes 0.34 M.

   One needle redraw on the VGA XT is 136-187 ms at the median, and the
   needles move every 5 ticks while the VU follows the decoded audio. One
   knob redraw is 400 ms. With the face's share removed, the same loop
   would run at about 0.105x on XT Standard. That is an estimate from the
   shares, not a measurement.
2. **WHILE A FINISHED WAV PLAYS, THE FACE TAKES 54-74% OF THE XT.** That
   costs nothing audible: no underrun in four plays, no GRANULE reached.
3. **THE TWO INSTRUMENTS AGREE ON THE XT'S PROBES.** MartyPC reads ORIGINAL
   0.03, XT STD 0.11 and XT FAST 0.11; 86Box reads 0.03, 0.11 and 0.12.
   That 0.11-0.12 straddles `x3l_offpick`'s 1/8 threshold, so the two pick
   different conversion rungs.
4. **THE LADDER, 86Box**:

   | machine | 11 kHz mono | 44.1 kHz stereo 128k |
   |---|---|---|
   | 286/12.5 | Decode first (XT FAST 0.80x) | Decode first |
   | 386DX/25 | live XT STANDARD (2.21x), stepped to XT FAST on one underrun | Decode first |
   | 486DX2/66 | live Original (2.99x) | XT STANDARD at 1.48x, then **Out of memory** |
   | Pentium/133 | live Original (4.65x) | live Quarter (Half 1.18x) |

5. **THE PROBES PASS 400,000 BYTES**: X3S_PEAK through calibration is
   411,648 bytes on MartyPC. A conversion stays inside the budget.

**Harness**: `make && python3 tests/xtmp3xt.py`, about ten minutes, writing
nothing into build/ but its scratch VHDs. For the matrix:
`make xtmp3field && python3 tools/x3field.py`, about fifteen minutes.
