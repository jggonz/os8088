# Field notes — what real hardware found that the harness did not

Bugs reported off period machines (docs/FIELD-MACHINES.md says which) and off
period-accurate emulators, one entry a report. An **OPEN** entry carries the
symptom, the machine, what has been ruled out and on what evidence, and what
to try next. A **CLOSED** entry is a paragraph naming the fix and the SPEC.md
section that owns it, kept because other files cite the number; numbers
missing from the sequence were closed with nothing left to keep, and `git log`
has them.

Two rules the entries exist to serve:

- **QEMU is exact about how much work the guest does and useless about how
  long it takes** (PERFORMANCE.md) — and it runs SeaBIOS, which hides a whole
  class of bug: anything a real ROM does differently (notes 5, 7, 10, 31, 35,
  36). MartyPC with a period ROM is the instrument for an 8088
  (docs/TESTING.md).
- **Ask which machine a report came from** (docs/FIELD-MACHINES.md). A Tracker
  audio report sat here for months as a 5150 report and had come off PCem;
  the 5150 has no sound card.

**Still open:** 3 (mechanism D), 10, 14, 19, 24.2, 28, 32, 43, 61, 63, 64, 66, 68, 69, 70, 74, 75, and one residual
each in 33 and 37.

---

## 2. Heap fragmentation: a second Tracker load says "Out of memory" (CLOSED — two bugs, both fixed)

On a 384KB machine, load `BEVERLY.MOD` (116KB), play, close Tracker, open it
again, load again: refused, with the Task Manager showing ~104KB of heap free.
The total said there was room; the **largest run** said otherwise, because two
long-lived claims had been left in the middle of the heap:

1. `DSV_RELINST` released only the OPL half of the sound driver, so a package
   that had streamed left the driver's 20KB staging pool (`SBL_POOLKB`) claimed
   for the rest of the session. It is `snd_release_both` now, published by
   either half attaching.
2. Tracker held its ring grant for its whole lifetime, so even a stopped
   Tracker kept the pool claimed. It frees the grant in `trk_stream_close`.

What stands from it: §50.3's rule that a long-lived data claim mid-heap splits
the heap, which is why `OSAPI_MEM_AVAIL` reports the largest run and why
Tracker sizes its request from that figure. §66's compactor came later and
moves only claims whose holders opted in, which is exactly the class the two
offenders here were in. (This used to add *"a region's base is its CS and never
moves"*; §66.6.1 refuted it — a region moves when it is frameless, and
`mem_region_reloc` is the kernel's half of it.)

---

## 3. Disk access is horribly slow (OPEN — mechanism D only)

**Symptom.** Navigating the file manager on a 5150 feels far slower than the
work justifies. Four mechanisms, all *work* rather than timing, so QEMU can
count them (`DISKCNT=1` compiles the counters; §18.94 is the published
instrument).

| | what | state |
|---|---|---|
| A | `dsk_chdir` is a full `disk_mount` (`dsk_chdir_x` sets `[dsk_keepcwd]` and calls `disk_mount_x`), so a folder change re-validates the BPB and re-reads the FAT | **declined** |
| B | the FAT window (`DSK_FAT_SECS` = 9 sectors on kern_big) is re-read on every one of those | **declined** |
| C | one `int 13h` per sector | **fixed** — §18.91 batches a run, §18.91.1 bounds it at the cylinder |
| D | the icon harvest reads the first sector of every package in the folder, on every mount — `APPS/` costs its package count in extra revolutions every time it is opened | **open** |

**Why A and B are declined** (docs/plans/completed/DISK-PERF-PLAN.md §4): the
only honest media-change test is `int 13h AH=16h`, and a 5150 with a Tandon
TM100 has no change line — a FAT window reused across a swapped disk gives a
file manager that lists correctly and reads garbage. `dsk_chdir_q`, the
file-I/O path, gets §18.9.1's "already standing here" shortcut; the listing
path does not.

**D is designed and not built**: docs/plans/completed/DISK-PERF-PLAN.md §5.5
(hit skips, miss harvests, one buffer), and
docs/plans/completed/DISK-PERF-PLAN.md §5.5.3 lists what has to be decided.
Count first — `DISKCNT=1` through two folder opens — so the harvest is priced
against the mount around it before anything is written.

---

## 4. "Bad package" on a file that is perfectly good, until the Disk window is refreshed (CLOSED — SPEC.md §22.8)

On the 5150: run a package from an open Disk window, have it write a new file
into that folder, close it, double-click another package in the same window →
**Bad package**, every time, until Refresh. Nothing was corrupt. The window's
per-window listing cache (§22.1) was stale: `dskw_write` remounts, the global
snapshot gains the new name sorted into place (§19.4), the window's cache does
not, and a double-click hands `loader_run` a directory INDEX that now names the
file *after* the one the row shows. It needs a new name that sorts before the
one launched, which is why it was rare and read as damage.

**Fixed** by §22.8: `dskw_sync` marks `FS_DIRTY` on every window showing the
folder that changed, and `fm_focus` re-lists when that window next comes to
the front. Reproduced under QEMU before and after with Note Pad's Ctrl-S; it
never needed the iron. The general rule the citing sites lean on: an index
resolved against a snapshot that can have moved is this bug, whatever the
route.

---

## 5. Multi-sector floppy reads returned the wrong sectors (CLOSED — SPEC.md §18.92, §18.93)

With §18.91's batching, every package froze the machine as its window drew, on
PCem and never under QEMU. The IBM PC/XT ROM's diskette parameter table
(`int 1Eh`) ships **EOT = 8**, a DOS 1.x number every DOS overwrites at boot
and os8088 never did. A single-sector transfer never consults it; a
multi-sector run reaching sector 9 flipped to the other head and returned head
1's sector 1 with `CF = 0` and the full count — correct opening sectors, wrong
bytes in the middle, a header that validated, a window that drew, a machine
that died on the substituted code.

**Fixed**: `dsk_dpt_init` copies the ROM's table, patches EOT to the mounted
volume's SPT before every transfer and installs the vector; the boot sector
does the same into `0000:0580` (§18.93). `make FLOPPY1=1` forces `AL = 1` in
both loops for an A/B. SeaBIOS never reads the table, so no emulator here can
show this class of bug at any speed.

---

## 6. The cursor washes out to white while the mouse is moving (Hercules) (CLOSED — SPEC.md §7.1.2)

On the 5150's Hercules the whole arrow flashed white for an instant while
moving. Not the two passes coming apart — `cur_put_mono` writes halo and body
in one store — and not a wrong cell: a checker rebuilt `(saved | white) &
~black` from the kernel's own tables at sixteen positions and matched the
framebuffer every time. It was the **erase-then-draw gap**: between `cur_get`
restoring the old cell and `cur_put` drawing the new one the cell holds the
background, `ffff` inside a window, and the ~1.3 ms pair against a 20 ms frame
is a beam crossing a white blob a couple of times a second.

**Fixed** by `cur_move_mono` writing every byte once: pass 1 skips the bytes
pass 2 will write, pass 2 takes its background from the save buffer. A dense
walk parks and compares at 0 differing pixels of 237,600, and breaking pass
2's source back to the screen leaves 98. **VGA is still erase-then-draw**
(`cur_move`, `mouse.inc`): its save is four planes through Read Map Select and
cannot take a background from a buffer; its draw is one store (§7.1).

---

## 7. The floppy is 6x slow because int 13h answers AL = 1 (CLOSED — measured 3.9x on the 5150)

§18.91's batching measured **slower** than one sector a call on the 5150
(PERFORMANCE.md Sets 11–13), and DOS copied the same disk on the same drive at
~12,700 B/s against our 2,161. `sysbench`'s raw `int 13h` block (Set 14) cleared
the drive, controller and BIOS — a whole track in one call streams — and the
§18.94 call counter then showed a 32-sector file costing **148 sectors of
traffic in 34 calls**. The (LBA, run) trace (Set 16) named it: `dsk_xfer` asked
for nine, the BIOS moved nine and answered **`AL = 1`**, the short-count
handling believed it, and every sector cost its own revolution.

**Fixed**: `CF = 0` means the whole request completed; `dsk_xfer` and the boot
sector's `read_run` both advance by the request now, and `make DISKAL=1` puts
the old behaviour back. A 16KB read went 8.29 → 2.09 s (Set 17) and the boot
726 → 181 ticks (Set 18); the data check (`BENCH.DAT` holds its own sector
numbers) passes on the 5150 and a Compaq Portable III. The last 2.2 s of the
gap was the track bound, which §18.91.1 took (note 31). Two corrections worth
keeping: the media is 1:1 and not 2:1 — the second revolution a track read
costs is the IBM ROM's own head-settle loop, once per call (Set 37) — and
`sb_verify` was first written inside the `DISKCNT=1` block, so the check that
licensed the change did not run on the build that shipped it.

---

## 8. `GFX_UNLOCK+LOCK` was 9x dearer on the 5150 (CLOSED — it was neither the mouse nor the machine)

The one `gfxbench` row where the 5150 and MartyPC disagreed (2,241 µs against
246) measured **290 µs** on the next field build with the pointer provably
parked, and 369 with it moved continuously — so the mouse is worth +27% there,
never 9x. What changed between the two builds is the kernel and which commit
did it is not established. `tests/benchlib.inc` now samples the pointer
outside every timed span and prints whether it moved, so the operator half of
any such reading is answered in the report.

---

## 10. A package cannot safely call int 13h (OPEN — structural, not fixable from a package)

`sysbench`'s raw `int 13h` block hard-froze the 5150 on the first run after a
cold boot and ran normally after a reboot. A real BIOS runs its disk handler,
and the IRQ6 nesting inside it, on the **current task stack** (`SCH_STACK` =
384 today, §8), on top of the benchmark's own frames; and the kernel's
`dsk_xfer` holds `sch_lock` across every `int 13h`, which a package has no slot
to ask for. Whether it dies depends on where the tick lands inside the BIOS's
wait loop, so it is intermittent. SeaBIOS services interrupts on a stack of
its own, so QEMU can never show it; `tests/stackprobe` exists for that reason.

Kept with the hazard written at the top of the block: it is the only
instrument that could answer note 7. **Nothing shipped may copy it.** If a
BIOS-direct number is ever wanted routinely it belongs in the kernel behind a
knob, holding `sch_lock` like every other transfer.

---

## 11. Freehand circles in Paint come out as long straight chords (CLOSED — SPEC.md §42.8)

On the 5150's Hercules, a fast freehand circle collapsed into chords. Not the
mouse: `pt_seg` issued one `gfx_fill` per pixel, ~933 µs each, so the pencil's
ceiling was ~1,000 px/s and a hand passes that on the fast part of an arc.
**Fixed** by §42.8: a width-1 segment is one `OSAPI_GFX_LINE` (576 calls → 66
over one stroke), and the fullscreen bracket's per-sample floor is gone on
1bpp. The sample rate and the wide nib were separate defects (§42.8.1, note
37).

**Gotcha that survives it:** `gfx_line` does not rasterize the same on every
adapter — `gfx_line_raw` sends mono to `gfx_line_mono` and VGA to
`gfx_line_runs`, and a canvas walked with the mono arithmetic differs by 663
bytes on VGA. Nothing depends on the two agreeing, so Paint's fast path is
gated to 1bpp rather than the kernel changed.

---

## 13. The mouse is detected, moves exactly once, then freezes (Compaq Portable III) (CLOSED — SPEC.md §9.5.2.1)

§9.5.2's machine, not §9.5.2's symptom. The mouse is at 0x2F8 and pulls
**IRQ4**; `mou_lockon` retired the losing 3F8 row with the 8259 mask its base
implies, which is the mouse's own line. Eight clean packets, one movement,
silence. **Fixed** by masking the line the winning packets arrived on
(`[mou_line]`) instead of the base; `make test MOUSEPORT=com2irq4` is this
machine and reproduces it. Confirmed on the Compaq: `winning row 2` beside
`winning IRQ hex 10`, and `packets needed COM1 8 / COM2 1`, the first
real-hardware confirmation of §9.4.1's identify burst on a two-port machine.

---

## 14. The 5150's clock was not detected once, and has not failed since (OPEN — instrumented, one observation)

**Symptom.** Once, the 5150 (AST SixPakPlus, MM58167) came up on the fallback
date. The next boot, with §37.92's block in the kernel, answered `tier that
answered 2`, `NS probe stop hex 00FF` — rung 4, every gate passed — and it has
not failed since.

**Ruled out** by the passing card: `NS 0D wr AA rd = 0A`, the strict test
`clk_ns_probe`'s own comment nominated as the first suspect, passes on this
card; `NS reg 00 = 90` is the largest value gate 2 accepts and is simply the
top BCD digit of a tens-of-milliseconds counter.

**Standing theory: gate 4, the RP5C01 veto, depends on the time of day.**
`clk_rp_fields` reads the low nibble of each port and refuses the MM58167 if
they spell a plausible RP5C01 page 0 — but on an MM58167 those ports are its
own counters:

| port | RP5C01 wants | MM58167 has there | passes when |
|---|---|---|---|
| 0x01 | 0..5 | hundredths of a second | units digit ≤ 5 — changes 100x/s |
| 0x03 | 0..5 | minutes | units digit ≤ 5 |
| 0x05 | 0..3 | day of week, 1..7 | ≤ 3 |
| 0x06 | 0..6 | day of month | units digit ≤ 6 |

A genuine SixPakPlus looks like an RP5C01 a few percent of the time, and the
first row makes it non-reproducible boot to boot. The veto stays — it is what
stops two writes landing on a TC8521's MODE register — and one observation is
not enough to trade it away.

**Next**: when it recurs, read `NS probe stop hex`. `04` → the veto fired and
the fix is to make gate 4 time-invariant; anything else → the named gate is
the lead; `00` → an earlier rung claimed, which on an XT is something stranger
than a clock fault.

---

## 16. The scroll runs about three rows ahead of the music (CLOSED — SPEC.md §45.15.3)

Off PCem with a Sound Blaster and `CLICK.MOD` (`make clicktest`): the row on
screen led the click by a consistent ~3 rows. `TRKLOG.TXT` showed `PLAY-CONS`
riding ~800 bytes high and peaking past the 2,048-byte ceiling: §45.15.1's
estimator had no downward correction, so a starve on a real machine displaced
it and nothing pulled it back for 20 s. §45.15.3 closes a loop on the report
edge (6 reports, 2.2 s). Confirmed on the field machine: +1.20 rows → −0.21,
the same −0.2 MartyPC reads at every rate.

Two things worth keeping: the `K` key on the `clicktest` build moves XT mode's
rate through 4,000/5,500/11,000 Hz without leaving the text screen, which is
the discriminator between a guest-side offset (fixed bytes, so rows scale with
the rate) and a host-side one (fixed milliseconds) — leaving XT mode with `X`
changes the surface too and destroys the measurement. And **a single capture
of an uncontrolled quantity is a sample, not a size**: "exactly three rows"
being almost exactly one DMA block at the XT rate was a coincidence that
survived a capture, a mechanism and a designed experiment.

---

## 17. Four reports off the first `combo.img` field run (CLOSED)

The 5150 run that confirmed §18.97's probe on iron (`ST3 0021` twice, `probe
stop 03`, `verdict 0`, drive B gone) brought back four formatter reports. Two
things about the probe's block first: with `drives int 11h claims 2` the
external-pair loop (§18.98) correctly never runs — to exercise units 2 and 3
the switches must claim three or four — and `fdd_dbg_*` (§57.5) is one row per
unit now with `probe ran` a bitmap, where it used to describe only the last
unit asked.

### 17.1 The format prompt does not clear on Escape (CLOSED)

§22.12's prompt became two lines at §26.4 and the cancel path repainted one:
line one stayed on screen and read as corruption. Mode 5's cancel takes the
full-repaint exit now. It never showed on the Enter path, which is the only
path every test here had pressed.

### 17.2 Format Disk stays greyed on a disk it just made (CLOSED)

§22.12's predicate was live only while the mount had failed, so os8088 could
format any disk except one of its own. `fm_fmt_ok` asks the different question
instead — `ERASE and format A: as 360K?` on a mountable volume. Three traps
that the greying had been hiding are closed with it: `dskw_fmt_probe` restores
the caller's live geometry rather than forcing 9/2 on a cancelled prompt;
`fm_fmt_home` sends sibling Disk windows on that drive back to the root with
§22.8's deferred re-list; and §18.96.2's 360K fallback after a failed 720K
reach test is kept on its own merits, with a toast.

17.3 (720K on the field machine came back 360K) is §18.96.2 working on a
40-cylinder Tandon: 354K free on a 360KB volume is correct. 17.4 (the size
toggle) was `fm_fmt_sizeable`: `Spc=size` appears for units 2 and 3 only on
a 9-sector drive. SPEC.md §18.96.4 replaced the routine with the probe's own
answer (`[fm_fmtalt]`) and offers the HD drives' pairs too; the unit rule
stands for the 9-sector drive.

---

## 18. The switches were flipped and no external drive appeared (CLOSED — not a bug, and a machine fact)

On the field 5150, `int 11h` claimed **two** drives with SW1 set for one and
again with it set for three: bits 7:6 of the equipment word were not tracking
the switches at all. That is why drive B appeared on a one-floppy machine
before §18.97's probe existed, and the probe removing it is the only thing on
that machine that can answer the question. `sysbench` prints the raw equipment
word and, on a 5150, SW1 read straight off the 8255, so "the count did not
move" and "the switches did not reach the chip" are separable in one run. The
arithmetic trap: J1's first external drive is physical #2, so one internal
plus one external is a claim of **three**.

---

## 19. The 765 cannot see the external drive that DOS reads fine (OPEN — routed around, SPEC.md §18.98.1)

**Symptom.** The field 5150's IBM 4865 on the 5.25" adapter's 37-pin connector
mounts, lists and reads through `int 13h DL=2`. `dsk_fdd_probe`, driving the
FDC directly, reports it absent:

```
  --- unit 2
  ST3 motor off hex     0022      bit 4 (TRK0) CLEAR
  ST3 after seek hex    0022      ...still clear after a RECALIBRATE
  ST0 drained hex       0072      IC 01, SE, EC - Equipment Check
  probe stop hex        0003      ABSENT
```

The unit-select bits in both answers say the commands addressed unit 2.

**Ruled out**: the drive, power, cable and select jumper (DOS and `int 13h`
use it), and **media** — the capture was taken with a formatted disk in the
drive, in the boot that mounted it, so TRK0 is not gated on media here.

**What note 21 added**: the Packard Bell 286's present, working unit 1 answers
the identical `ST3 = 21` twice, but `ST0 = 21` — IC 00, SE, **EC clear** —
where the 5150's genuinely absent unit 1 answers `ST0 = 71`. ST3 cannot tell a
present drive from an absent one on these controllers; ST0 can, in one
direction (§18.97.3). On this 4865 ST0 says EC set, so it is the harder case:
the controller issued step pulses and never saw track 0 through a drive that
DOS reads.

**Routed around**: units 2 and 3 trust the equipment word (§18.98.1); the
probe still runs and publishes, which is the only reason any of this is
diagnosable. Unit 1 is still contested on tier 0.

**Next**: disassemble the 27 Oct 82 ROM's motor-on/select/seek sequence and
diff it against `dsk_fdd_probe`'s — the ROM image is in hand. Carry two
questions into the read: whether the IBM adapter decodes DOR bits 4–7 as motor
enables for units 2 and 3 the way a stock FDC does, and whether the drive
needs something asserted before it will drive TRK0.

---

## 20. A window dragged from BEHIND another lands at the covered rect's corner (CLOSED — SPEC.md §11.96.10.1)

Found by `tests/dispsave.py`: the dropped window landed 130 px from where the
pointer asked, at exactly `wm_cov_x2`/`wm_cov_y2`. `ui_dispatch` holds the
mousedown point in `CX`/`DX` across `wm_front`, `wm_front` saves
`AX`/`BX`/`BP`/`DI` — what `wm_raise`'s contract says it clobbers — and
§11.96.10's arming site loads a rect into all four. Two pushes. It hid because
it needs a window that is not already frontmost, and on a 16 px cascade the
error reads as drag imprecision.

---

## 21. No Drive B on the Packard Bell 286, and a 1.2MB drive sitting right there (CLOSED — SPEC.md §18.97.2, §18.97.3)

§18.97's probe read a present 1.2MB drive as absent (TRK0 clear before and
after a recalibrate — note 19's signature) and removed it. The fix is about
the **claim**: on a 5150 the drive count is the SW1 default and worth
disproving; on an AT it is CMOS setup, somebody's decision. The probe still
runs everywhere and the verdict is acted on **on tier 0 only** (`[cpu_tier]`).
No emulator here can produce a real absent verdict — MartyPC and QEMU both
synthesize TRK0 set — so `make FDDABSENT=1` forces it and the four cells
(knob × MartyPC 5150 / QEMU 386) are the gate. Confirmed on the machine with a
1.44MB `combo` disk: drive B back on the desktop. The `sysbench` run that
followed produced the ST0 finding recorded in note 19, and §18.97.3 consults
ST0 before anything is removed, only ever to change the answer to *keep*.

---

## 22. Tracker "hardlocks" at the end of a large module (CLOSED — the module says stop)

`banana split` ends order 48 with `F00`, ProTracker's stop; `mp_playing` goes
0 and the FT2 text screen legitimately has nothing to draw. Inside §53's
bracket there is no clock, cursor or chrome, so a finished song looks exactly
like a dead machine — the status line's `Stopped  ENTER play  F/ESC exits` is
the whole diagnostic surface. Reproduced on MartyPC: Esc exits. If it comes
back, ask whether Esc exits and whether the last pattern carries `F00`. The
locator worth remembering: `Pos 30/30` can only come from the XT-mode text
screen (`trktxt.inc` prints `songlen − 1`; the windowed splash would say
`30/31`), so a readout formatted differently in two places names the screen.
`BPM 125` on every module is correct — a MOD carries no tempo, and `TEMPO.MOD`
(`F96`/`F3C`) proves the field tracks `Fxx`.

---

## 23. A black dash on the desktop after mounting a hard drive (CLOSED — SPEC.md §51.2.4)

One 16-pixel black run on one scan line, PCem 286/VGA, deterministic within a
boot and different between boots — uninitialised memory, and an address that
lands harmlessly on the other two adapters. QEMU hands the guest zeroed RAM
and the bad value was 0; **`make DIRTYRAM=1`** fills the claim heap with 0xAA
before anything claims from it and reproduced it on the first try. A gdb
watchpoint on the framebuffer byte stopped on `pop word [snd_inst]` in
`drv_call` with `DS` = a heap segment: a restore 0xD5F9 bytes past the driver's
base, into VGA memory. The rule: anything banked in kernel memory across a
call that changes `DS` is pushed before `DS` and popped after it is back.

---

## 24. The VGA's colours corrupt after a few minutes (CLOSED — oxidised sockets on the card)

**5150 #2** (docs/FIELD-MACHINES.md): a PVGA1A-JK primary, Hercules beside it.
After minutes of use the whole screen recoloured — dither to lavender, white
frames to cyan — with every shape still exactly where it belonged. That
picture rules out the video RAM by itself: a RAM fault moves *pixels*, and
only the stages every pixel shares (attribute registers, DAC, output) recolour
a correct picture uniformly. §39.21 put the readback of the first two into
`sysbench`'s video block. os8088 never writes the attribute controller or the
DAC; the only palette write on the machine is the BIOS mode set.

### 24.1.2 The trigger is drawing volume, not time and not the disk

The first correlation was with disk activity (every action that corrupted it
mounted something) and the Picomem was suspected. A window **drag** — an XOR
outline and nothing else — corrupted it instantly; sitting still never did;
mode 6 at 640x200 never did. So the provocation is VGA memory traffic and the
damage lands in the DAC, which no sequence of Graphics Controller or Sequencer
writes can reach: hardware.

### 24.1.3 Fixed — and the instrument was flawed

Four socketed chips pulled, sockets cleaned, reseated: no corruption for a
whole session. And the `dac SHOWN 16 sum` row did not order with the screen
(057E less corrupt, 044B more, 0441 clean, against a known-good 05D3), so the
"DAC contents moved" reading of the earlier pairs is withdrawn.

### 24.1.4 The double read fired on its first outing

The row now reads the sixteen entries twice and prints both; on the repaired
machine they read `0433` and `03D2`, milliseconds apart. **DAC readback on
this card is unreliable outside vertical retrace**, which is why period
software programs the DAC during retrace. Fixing the instrument means reading
inside the retrace window, and it is worth doing only if the row is ever
needed again.

### 24.2 The Hercules destabilised too (OPEN — hardware, nobody here can see it)

With the desktop extended onto it the Hercules went wavy at the edges and
"out of phase". A Hercules has no palette, so it cannot be the same fault as a
palette fault: either two faults, or a common cause upstream of both cards.
5150 #2 carries 384KB of ISA RAM, a Picomem and two video cards on a 63.5W
supply. The tests are physical — pull cards, measure +5V under load, try other
slots — and no software change is the answer.

---

## 25. An XMS RAM disk "corrupted" what was copied onto it (CLOSED — two defects, neither the extended-memory store)

An 86Box 386 with 4MB: 1024 typed into the size box corrected itself to 264,
and a 297KB module dragged onto the drive arrived truncated and "not a mod".
**`rd_kb_max` gated the extended store on conventional room instead of
subtracting it** (§62.9.10.3), so a 4MB machine offered 264K. And **a copy that
ran out of room left a truncated file with its truncated length in the
directory and no error left on screen** — a defect of the copy engine on any
volume, not the RAM disk. §22.5.2 refuses a copy that will not fit before it
starts and `fcp_undo` deletes a partial destination when one fails after
creating it. Ruled out on the way, and fixed anyway: `drv_fs_call` not clearing
the dispatch stamp (§62.9.10.4), which broke a package's own save onto an XMS
volume and nothing else. A drag between Disk windows is a copy, not a move
(§22.3).

---

## 26. A window dragged onto the second monitor comes back smaller (CLOSED — SPEC.md §11.100, §39.16.3, gated by tests/dispsize.py)

Hercules beside a CGA: a Disk window dragged across the seam and back came
home 320x140 instead of 320x200, because `ui_drag`'s release ran the straddle
clamp `wm_strad_fit` **before** `wm_nat_bank`, so the bank recorded the cut and
nothing could put the size back. §11.100 gives a window a preferred size per
adapter kind and a minimum the kernel may not cut through, and the drag banks
its position and re-derives its size from the bank (§11.100.3).

### 26.2 …and a window dropped clear across the seam is not cut at all (NOT A BUG — SPEC.md §39.16.3.2)

Solitaire at 258x303 dropped wholly onto the 200-row CGA hangs 104 rows into
§39.2.1's dead zone, and a first fix clamped it. The second field report
reversed that: a window may hang off the bottom of the primary and is left
alone, so it may hang off the bottom of the secondary too — rows nobody has a
display for are not a hole in the desktop. The clamp is gated on the frame
actually reaching the other display. The finding that survives: a rule derived
from the union's bounding box treats regions no display owns as though the
desktop did.

---

## 27. A window that draws every frame starves the pointer (CLOSED — three defects, SPEC.md §7.3, §10.1, §10.2)

`apps/wire` on the 5150: "I could not even click to close the window, after
over a minute of trying." Reproduced on `os8088_5150_herc`, and it was three
defects at once: **`gfx_lock` had no fairness** — a worker that releases and
immediately re-takes beats a UI task that has to be scheduled first, so the UI
task ran once a tick (18 passes/s against 650 idle); **the UI task drained one
event a pass**; and **a full ring dropped the newest press**. The queue
arithmetic then decided which half of a click survived: with one record a
pass, refusing the newest delivered sixty `EVT_MDOWN`s and no `EVT_MUP`, and
refusing the oldest did the opposite — either way the close box was never both
armed and spent. §10.2 (drain) is what fixed the click; §10.1 (drop oldest)
is kept for bounded staleness. `tests/evqfull.py` measures the ring.

### 27.4 Defect 1 was nearly thrown away on a measurement taken at the wrong moment

Counters on `gfx_lock` sampled per guest second read **0 blocks** at every
draw order, so a fairness handover was built, found to fire zero times, and
reverted. They were sampled with no input pending, when the UI task never asks
for the lock. Counted across the click instead — a memory breakpoint on the
press being queued and one on the menu going up — the same counters read
1,382–14,722 ms and 26–268 blocks; §7.3's handover takes that to 37–70 ms and
1 block. **Contention is a property of the moment a click lands.** The
quantum (`make QUANTUM=2|3|4`, §53.2.1's sub-tick armed system-wide) is real
and measured — 54 passes/s against 18 — and with §7.3 in place it moves
nothing, so it stays a knob and stays off. Paint's version of the complaint
was a separate defect, `pt_stroke`'s own wait aliasing a 40 Hz mouse to the
tick (§42.8.1).

---

## 28. CURFIX still reads wrong to the eye (OPEN — second report)

**Symptom.** §7.1.4.4 left §7.1.4.2 + §7.1.4.3 behind `make CURFIX=1` because
the instruments and the eye disagreed. Judged twice by the same reader on an
`os8088_5150_herc`-class machine, both times a qualified no: *"slightly weird
— almost like the acceleration is wrong, and it flashes just as much with wire
running as no-curfix."*

**What the two claims mean.** Nothing in either section touches `mou_isr`'s
deltas — §7.1.4.3 stores `[ticks]` into `[cur_mvt]` and reads it in
`cur_lazyck` — so "acceleration" is about *when* the arrow is redrawn, not
where: an arrow hidden through a draw and put back at the new place reads as a
jump. The wire half cannot discriminate: the ISR does not move the arrow while
the lock is held (§7.1), and wire holds it for nearly the whole frame (note
27), on both builds.

**Ruled out**: the disks — both were built at one commit differing in the knob
alone, with a marker file in each root.

**Next**: an instrument that reads a MOVING pointer. Every pointer instrument
in `tools/` parks it (§7.1.4.4), which is why the eye and the instruments
disagree. The default does not move until one exists.

---

## 29. The 5150 hard-freezes on an FTP upload to the hard disk (CLOSED — two faults, and a stack margin that is now a design)

FTP server with its root on `C:/`, client connects, `CWD`, the machine stops.
Ruled out early: `rep movsb` (§72.16 — a build that predated it froze too),
the profiler, the report save, the client sequence (clean under QEMU), a
cross-linked chain (`DSK_DIRW_MAX` caps a walk). Root on the floppy: no
freeze; mount the hard disk: instant. **The disk was not corrupt** — an ST-11M
controller reserves the front of the drive, so raw sector 0 is its geometry
block and the real MBR is 68 sectors in; `tools/os88disk.py --verify-hdd` is
the check that reads it right.

**Fault 1** (§77.31): `fd_stage`, the server's 8KB `int 13h` buffer, sat 51
bytes into a sector; §72.13's 37KB claim moved every region above it onto a
64KB page boundary. A `%error` beside the offset holds it. `apps/cyclone` had
the same violation; `apps/cc/os88thunk.asm` has it structurally and is
recorded rather than patched. **At least one "freeze" was the machine busy**:
`bl_save` held the gfx lock through several 400 ms `int 13h` calls with nothing
on screen, and `bl_progress` now says so before the write.

### 29.6 The instrument answered, and there were two faults wearing one symptom

`KFZ=1` paints fifteen bytes of kernel state into the menu bar from IRQ0 twice
a tick (mono only), and `tools/kfzread.py` decodes a photograph of it, because
a watchdog printed by `sch_isr` cannot report a freeze that took the timer
with it. Two captures, both called "hard freeze":

- **The dots stopped**: `sch_stkdie`'s bar. A task overran its slice —
  the FTP server's worker at 196 of a 256-byte slice before the tick
  arrived, and the ROM's `int 08h` chain then ran through the canary.
  `tests/ftpd.py --kfz` reproduces it under QEMU at 232 of 256, and
  `tests/stackprobe` on the 5150 read **220 of 256** during a 300KB upload.
  This is what moved `SCH_STACK` to 384 (§8.5, §9.10, §8.7: the ROM chain and
  both mouse ISRs run on private stacks now, and slots are classed).
- **The dots kept going**: task 1 spinning in `menu_bpadc`'s pad loop holding
  the drawing mutex, because §12.8's progress widget lowered `[menu_bn]` from
  another task mid-loop. Both halves fixed (§59.7.1, §12.8.3).

The instrument had also broken the mouse — 10 ms per paint with `IF` clear
against a byte every 7.5 ms from a 1200-baud mouse — and it composes the row
once and blits it now (§9.6.5). An instrument that changes what it measures
cost a round.

---

## 30. A window drag during an FTP upload kills the transfer, permanently (CLOSED — SPEC.md §74.1.1)

A kernel bug that presented as a network one, and two rounds went into
`ETHER.DRV` before the control experiment — the unmodified build, one drag —
placed it. `ui_drag` drained every event that was not an `EVT_MUP`, `wm_wake`'s
per-slot coalescing flag stayed set with no record behind it, and the window
never received another wake: ftpd's commit never ran, its worker waited on a
handshake byte forever, and `NET_SOCKS`'s handles were gone. Any package built
on `OSAPI_WM_WAKE` across a worker boundary was one drag away from the same
silence. Confirmed on the 5150; the `ETHPUMP` experiment it had been blamed on
was removed (§72.19).

---

## 31. A 286 clone loads a scrambled kernel and freezes at 92% (CLOSED — SPEC.md §18.93.1, §18.93.2)

86Box `mr286`: `make rdiag`'s self-naming payload reported **92 of 206 sectors
never written, first at file sector 15, each holding 0000** — the BIOS stops at
the head boundary and answers `CF = 0` for the whole request, so §18.91.1's
cylinder-bounded run left the back half of every crossing run unwritten. Note
7's hazard (a short transfer taken as complete) through a different door than
note 5's. **Fixed** by §18.93.1's canary — the loader verifies the transfer
against a word read out of the image and reloads track-bounded — and
§18.93.2's XT gate. A second door was found and closed before shipping: the
loader published its final run bound as a number the kernel compared against
the **mounted** volume's SPT, so a 286 that booted a 1.44MB disk (18) and then
mounted a 360KB one (9) switched crossing back on; the word is a boolean now,
written only on the path where a crossing run passed the canary.

**The BIOS survey** (`build/rdiag360.img`, one boot each; the clone ROMs are in
`tools/martypc/roms/`, untracked). Taken while stage 1 read that payload in
cylinder runs; its loop is track-bounded now, so `rdiag360.img` crosses no head
and cannot repeat this survey (tests/rdiag.asm's header, note 68):

| BIOS | class | result |
|---|---|---|
| IBM 5150 / 5160 | XT | crosses a head correctly |
| GLaBIOS 0.2.6 | XT | crosses a head correctly |
| Compaq Deskpro Rev H (11/10/86) | XT clone | crosses a head correctly |
| Eagle PC Spirit 1.9 | XT clone | crosses a head correctly |
| Columbia MPC 1600 3.02 REVB | XT clone | untestable — halts at 0000:0407 on MartyPC before the loader |
| MR BIOS 286 (86Box `mr286`) | 286 clone | **will not cross a head** |
| Packard Bell 286 (86Box `pb286`) | 286 clone | errors twice, then lies (note 36) |

Two 286 clones fail and every XT passes: that is the evidence §18.93.2's gate
rests on, and the canary runs underneath it for the XT that turns out to be
the exception.

**§18.91.1 measured on the 5150: 2,197 ms.** `boot + early init` 7,416 ms
cylinder-bounded against 9,613 ms `TRACKRUN=1`, the second figure identical
across two runs; MartyPC predicted 1,923. The other row that moved, mouse_init
at 591 against 1,195, is §9.4.5's identify window ending early or running to
its full length (`MOUIDSLOW=1`), not the disk. A first revision of this A/B
blamed `TRACKRUN=1` for not booting at all; the disk had been written by
os8088's own `Write Img...` and DOS refused it afterwards — note 32.

---

## 32. os8088's own `Write Img...` left a floppy whose low-level format was damaged (OPEN — reported once, not reproduced, not reproducible on any emulator here)

**Symptom.** One physical 360KB floppy: `Write Img...` (§18.99.8) wrote an
image to it and it did not boot; DOS's `dskimage` then **refused the same
disk** — *"unable to use sector 22"* — until a DOS `FORMAT` recovered it, after
which `dskimage` wrote it and it booted. A write tool refusing a sector number
is being refused by the ID address marks, which a format writes and a write
never does. Severity: media the user did not ask us to touch the format of,
recoverable only under another OS.

**What the source says.** Every floppy `int 13h` this system issues is
`AH=02h`/`03h` (`[dsk_op]` takes exactly those two values), `AH=00h` on a
retry and `AH=08h` in `diskops.inc`. There is **no `AH=05h` format-track call
anywhere in the tree** and no `AH=17h`/`18h` set-media-type either. The
geometry comes from the image's size, which was right. The diskette parameter
table is the ROM's own with only EOT rewritten (§18.92).

**Candidates, ranked by the evidence:**

0. **The disk was already failing.** The front-runner: the owner had written
   this exact disk with this tool before, so only one write went wrong.
   *Test:* write a fresh, DOS-formatted, known-good disk and read it back with
   `dskimage`.
1. **`int 1Eh` frozen at the boot media's parameters.** §18.92 points
   `0000:0078` at `dsk_dpt` permanently; a BIOS that swaps tables per media
   (360KB media in a 1.2MB drive) is prevented from doing so, and a write under
   the wrong gap length can run the write gate over the next sector's ID mark
   — documented µPD765 behaviour and exactly the damage seen. *Test:* which
   drive, and is the BIOS AT-class? A genuine 360KB drive on an XT BIOS nearly
   rules it out.
2. **No set-media-type before writing** — candidate 1's twin (a 96-tpi head
   over 48-tpi tracks leaves old ID fields under the new ones;
   docs/FIELD-MACHINES.md warns of the same thing). The same test separates
   them.
3. **`diskops.inc`'s window arithmetic writing off a track.** Weak: §18.91.3
   bounds every write run at the track. A `DISKCNT=1` clone with every write's
   CHS logged against the image's geometry is the cheap check, and the only
   one an emulator can run.

**No emulator here can reproduce it**: 86Box, QEMU and MartyPC present a
floppy as an array of sectors, so a write with the wrong gap, data rate or
track width lands in the right slot. A green `make test-full` says nothing
about this note.

**Next report needs**: which machine and which drive (a 360KB drive or a 1.2MB
one), whether the disk was freshly formatted, and whether it recurs on a
known-good disk — at the same sector number (arithmetic) or a wandering one
(media/timing). Until then treat `Write Img...` as unsafe on media anyone
minds losing.

**Update, 2026-09-29 - "Not a disk image", and what is now ruled out.**
Returning to reproduce this, the owner could not get as far as a write: every
image was refused as *"Not a disk image"*, off a 720KB floppy and off the hard
disk alike, on an image `dskimage` writes fine. That was a **separate
regression and is fixed** (SPEC.md 38.6.2): since the dialog's listing became
transient, `fdlg_commit` looked the chosen name up *after* `fdlg_close` had
freed it, so every Open dialog reported a size of 0 and Write Img - which
sizes the geometry off that figure alone - matched no layout. Reproduced on
MartyPC with the reporter's own image, fixed, and gated by
`tests/wimgtrip.py`, which is also **the first round trip this command has
ever had**: the image as a file on a 720KB B: (`os8088_5150_cga_720b_gla`),
written over the 360KB A:, and drive 0 read back is the image to the byte.
So candidate 3 - the chunking, the CHS arithmetic, sector 0 last - is now
measured dead on a write of a whole disk, not only on the cloner's.

**A previous session's work never landed** and is on
`claude/disk-image-corruption-o7d5b2` (commit `3bcc91e`, cut from a tree
several squashes back). It is **section 18.101 of that branch's SPEC.md**: from the 27 Oct 82
ROM, a WRITE waits for spin-up only if it is the call that started the motor,
so a read that starts it licenses an immediate write into a slow platter -
which the cloner's same-drive identity check does (`clo_issrc` then
`clo_wr`). It adds a guard (`dsk_spinup`), a shorter write retry ladder, and
on a `DISKCNT=1` field kernel a toast carrying the failing transfer - BIOS
status, CHS, unit, direction, the ROM's motor byte and count, EOT and the
attempts left. **Write Img has no such read** - `clo_imgrun` alternates a
file read on the OTHER end with a write, and the ROM restarts (and waits for)
a motor whose bit it cleared - so that session's own conclusion stands: a
real defect, probably not this one. Its field toast is still the most useful
thing anyone has built for this note, because the next failure could then
say what it was.

**...and a failure said NOTHING, which is the second fix of the day.** Porting
that toast found why this note never had one to photograph: `clo_key` handed
back `CLA_ERR` with the carry still set, the resident side read the carry as
"the module could not be loaded" and repacked the answer as error 83h, and
`toast_say` refused that as past its table (SPEC.md 18.99.7). **Every clone
and Write Img that failed on a disk error just ended its mode in silence.**
Both verbs clear the carry now, and a shipped kernel says *Disk error*.

**The toast is ported, re-cut to fit** (SPEC.md 18.99.10): a `DISKCNT=1`
kernel says `S80 14/1/07 W0 n09 01FE` - BIOS status, C/H/S as issued,
direction and unit, the sectors in that call, and the ROM's motor byte and
motor-off count. The original was 35 characters and a toast holds 24, so it
would have been cut at the motor byte. `tests/wimgtrip.py` makes a write
fail on purpose and reads it back: `S80 00/0/02 W3 n01 8825`. The spin-up
guard itself is NOT ported - the toast is what says whether it is wanted.

**What the next report needs**, all of it on that one line: the status (80h
a timeout, 04h sector not found, 10h a CRC, 08h a DMA overrun), whether the
sector is the same on a second attempt with a fresh disk, and the motor
byte - bit 7 set is the ROM mid-write, and bit 0 clear on a write to A: is a
motor the ROM believes is stopped.

**Field run, 2026-09-29, on the build carrying all of the above** (build
218, the `DISKCNT=1` system disk, the reporter's own 5150): the image
written onto the very floppy it booted from, and then **eight more Write
Img runs, every one clean** - the written disk mounting and `README.TXT`
opening. It was reproducible before only in "several tries", so eight is
not a close. The owner's reading, and the one this note carries: the
hardware still fails a transfer now and then, and the question is what we
do when it does - `dskimage` recovers from something that we turn into
damage, and today the drive did not produce it. **So the note stays OPEN,
waiting on a repro**, and the next one arrives with the diagnostic line
on the glass instead of silence. Two things are different from every run
before today and either could be why the failures stopped showing: a
failed transfer is now SAID rather than swallowed (18.99.7), and the
Write Img path had been unusable since the dialog lost its size
(38.6.2), so the last month of intended repro attempts never reached a
write at all.

**What is ruled out**: the chunking, CHS arithmetic and sector-0-last on a
whole-disk write (`wimgtrip`, both GLaBIOS and the 27 Oct 82 IBM ROM);
the read-then-write spin-up race on Write Img's own path (no read of the
target precedes a write). **What is still a candidate**: the retry ladder
itself - three resets (recalibrate) per failed write run before a
per-sector fallback, where `dskimage` presumably retries differently - and
the spin-up race on CLONE DISK's same-drive path, which the lost branch's
18.101 addresses and which is still unported.

---

## 33. A hard-disk install writes the whole volume to the wrong place, because SYSTEM.CFG carried another machine's geometry (CLOSED — drivers/hdd/cfg.inc, boot/boothd.asm)

Both 5150s, not reproducible in 86Box on the same images. Diagnosed from the
two dumped 20MB images alone: the newer install's structures were where a
**17/4** geometry puts them on a **63/16** drive — four runs of seventeen
sectors at a stride of 63, then a jump of 1,008 — and `SYSTEM.CFG`'s `HD` blob
carried `cyl=613 heads=4 spt=17`, the previous stop's ST-225. `hd_cfg_apply`
restored a saved geometry over the probe's on a key (`BIOS/80h/0`) that is the
same on every machine, and the file travelled on the install floppy from
86Box to the ST-225 to the Picomem, refreshed at every stop. **Fixed**: a saved
geometry is restored only when the probe could not determine one or the record
carries `HDC_F_TYPED`; the mount bit still travels.

**The `G` was a second fault, also fixed.** `boothd` asked `int 13h AH=08h`
for the geometry where the kernel's own `dsk_bpb_check` reads it from the BPB
— the geometry that *wrote* the volume is the only one that reads it back, and
a drive the card created minutes earlier has no ROM answer to give. `boothd`
takes spt and heads from the BPB now, eight bytes smaller, and both field
images boot with the new sector without reinstalling.

**Residual, open**: a *typed* record travelling the same route is still
restored. `hd_page_adjust`'s `+`/`-` are live on every drive; greying them on
a probed drive (§47) would close it and has not been taken.

**Worth keeping**: read the image first. Every prediction about where a
structure would be found came true off the platters, with no hardware.

---

## 34. The mouse cursor gets written into save-unders, most often out of the File Manager (CLOSED — SPEC.md §12.8.4, §11.101.2)

286/VGA under 86Box: an arrow-shaped hole in a Disk window's listing, carried
forward by the raise cache, worst when launching a package.

### 34.1 What it is

Two defects, one symptom. **The file-operation progress widget drew with the
gfx lock free, and a clear lock is the one state in which the mouse ISR
draws** — `fpg_arm` refused when another task owned the mutex and proceeded
when nobody did. `make GFXAUDIT=1` counts primitives entered unlocked and named
seven call sites, all this module's, twelve per unlocked file operation. Fixed
(§12.8.4, 38 bytes): `mou_apply` defers on `[fpg_on]` and `fpg_arm` takes the
arrow off the glass first. The more general fix — the widget taking the mutex
around each burst — is written down there and not shipped at 141 bytes.

The second report ("almost 100% now, and only when the window opens above the
cursor… Cyclone was causing it every time") was **`OSAPI_WM_SHOW` not taking
the lock the SDK said it took** (§11.101.2): `wm_su_precover` banked the
arrow off the glass as the window's content. The first fix made it
reproducible by freezing the pointer where the reader used to move it away.
`tests/gfxlk.py` (soak) counts the ISR reaching its draw while the widget is
up: 6 before, 0 after. A pixel test would have passed on the broken kernel
nearly every run.

What made the second one findable: the reader's exact recipe (park the mouse,
open with Enter), `GFXAUDIT=1`'s cursor event ring (six lines: `W` and `P` at
`lvl=0` with no `L` above them), and three comments that said `WM_SHOW` takes
the lock, written from the contract and not the code.

---

## 35. A boot that reached the desktop with a corrupt kernel — 86Box XT, 360KB (CLOSED — four defects, five gates)

86Box `ibmxt86` (the October 1982 IBM XT ROM), VGA, ST-11M, testing the
splash-evict branch (§2.9.4–§2.9.7). Four defects, each invisible to every
instrument here for a different reason:

| | what | why nothing saw it | gate |
|---|---|---|---|
| bar parked at 44% | `mov ds, KERNEL_SEG` went through the register holding `spl_tick`'s argument: 96/214, and 96 is 0x60 | nothing watched the bar MOVE | `tests/splashbar.py` |
| banded dashes behind the dialog (VGA only) | the ROM sets 12h without clearing plane 2, which holds the mode 3 font (§39.23) | every BIOS here clears mode 12h | `tests/vgadirty.py`, `VGADIRTY=1` |
| freeze at 92% | `SPLCALL` rewrote only the offset half of a retired far pointer; every disk access after the desktop called `cold_entry`'s padding | every boot row stops at the first frame | `tests/postboot.py` |
| `Loader checksum 589C` | stage 1's own multi-sector read lost sector 9 of the track: the IBM ROM's EOT is 8 and the patch ran in stage 2 (§2.9.8) | no other ROM says 8 | `tests/blobsum.py`, §2.9.7's checksum |
| silent | moving the text-mode set put `int 10h AH=01h` above the run bound: it takes the cursor shape in `CX`, which held SPT (§18.93.3); §18.93's reload rescued every boot and §18.91.1 was paid for and never collected | the boot works | `tests/cylrun.py` (`boot_cylrun != 0`) |

Two lessons. A bisect over a feature switch on a corrupt image is a bisect
over **code size** — every RTC configuration that reached `.found` failed and
every one that fell to `.none` booted, and none of it was a clock finding. And
a stamp-tracked knob is two lists: `VGADIRTY` went into `$(KNOBS)` and not
`$(VIDSTAMP)`, so its first two runs tested a kernel nobody built.

---

## 36. A handful of 86Box BIOSes have said `Disk error` since day one, and the BIOS never set DL (CLOSED — SPEC.md §2.9.11)

86Box `pb286` (Packard Bell 286, BIOS 09/17/86), 360KB disk, since the first
commit. `make bootdiag` (§2.9.10) answered it in one boot — `bootdiag360.img`
reached its report through its own paranoid loader and `bootdiagx360.img`
printed `Disk error` through the shipped one:

```
DL at boot 61  used 00  <== THE BIOS DID NOT SET DL. Fell back to 0.
```

`boot/boot.asm` believed the register. Fixed with a range check (a floppy VBR
cannot have come from a unit above 3) and the same clamp the other way in
`boot/mbr.asm`; `make test DLJUNK=0x61` is this machine and `tests/dljunk.py`
the A/B. The same report cleared the ROM's EOT patch, `0000:0580` and the
top-of-RAM relocation, and found this ROM answering a head-crossing run with
status `04` twice and then `CF = 0` **with two of four sectors wrong** — note
31's behaviour on a second 286 clone, already harmless because §18.93.2's gate
keeps a 286 track-bounded.

---

## 37. Paint's wide pen draws a snake (CLOSED — SPEC.md §42.8.3; a lag remains)

Third report of one complaint and the first with the right cause. With the
walk sampled at the live pointer on every turn (§42.8.1 had fixed the rate),
the stroke still wandered 9 px against a hand that wobbled 1: `pt_seg` kept the
Bresenham denominator in **CX, which `loop` decrements**, so the minor axis
stepped ever more often towards the end of each chord and the ink went
somewhere the hand never went. It scaled with chord length, so with speed; a
faster machine "fixed" it with shorter chords; a thin pen was not this code
(`pt_lineseg`). No harness had seen it because `os88mouse`'s injection costs
~0.5 guest seconds a report, so scripted chords are one or two pixels long;
pacing packets on the **guest** clock at 25 ms reproduced it first try, and
`tests/paintwalk.py` asserts the walk (each axis steps exactly `|d|` times).

**What is left**: an 8 px nib at 640 px/s finishes ~46 px behind the pointer
on a 4.77 MHz 8088; 63% of a step is `pt_rect`'s fixed preamble.
docs/plans/completed/PAINT-STROKE-PLAN.md prices the sweep primitive that would
take it.

---

## 38. A swimmer at the RIGHT edge lights a pixel at COLUMN 0 — 86Box 5150 + Hercules (CLOSED — the emulator's, SPEC.md §79.5.9; hidden by §79.5.10)

The mark is real in the recording and it is on **row y+1**: cross-correlating
the left-hand mark against the right-hand columns over every frame gives +1
and nothing else. On Hercules row *y+1* column 0 lives in another bank, 8,103
bytes from anything a row-*y* write touches; the byte after row *y*'s last is
row *y+4*. Scanlines are adjacent only in the display. MartyPC on both 1bpp
adapters is clean in the framebuffer and in its own rasterised field over
~2,500 forced straddles, the previous renderer measures identically, and
86Box's `hercules_plus` is clean where its plain `hercules` is not — a
horizontal filter reading one pixel before the scanline starts. The desktop
dither masks it (column 0 of an even row is already lit), which is why only
the black sea shows it. §79.5.10 reserves eight columns at the right on
Hercules so the copy has nothing to carry (`NOHEDGE=1` is the A/B,
`tests/fishedge.py` the gate).

Two traps: the capture's column 0 was image column 9, not 10 — calibrate an
origin against a feature the guest controls before reading a pixel — and
`os88marty.vram()` returns one entry per **pixel**, not packed bytes; read as
bytes the dither looks like a stipple and a wrong answer was published on it.

## 39. Every key types a different character on a 286 — 86Box `mr286`/`ami286`, AT 8042, serial mouse (CLOSED — SPEC.md §9.9.7)

`f` typed `\`. The PS/2 probe (§9.9) is gated on `[cpu_tier]`, so it never
runs on an 8088 and the same disk was clean there; `NOPS2=1` was clean on the
286 and `NOCHAINPRIV=1`/`NOMOUPRIV=1` were not, which put it on the probe in
three boots. `MOUDIAG=1` then gave the two bytes: **`cm1 55`** (the command
byte as read) against **`cmd 65`** (what `.fail` wrote back). The only bit
that moved besides 4 is **bit 5, 0 → 1**.

Bit 5 is the auxiliary clock on a PS/2 controller and **PC MODE** on an AT
one, and in PC mode an 8042 stops translating set 2 to set 1. The keyboard's
set-2 `f` is `0x2B`; set-1 `0x2B` is backslash. One bit, latched for the
session, and every key on the machine is wrong.

`.fail`'s own comment said it restored the byte "exactly as the BIOS had it"
and it did not — `[mou_p2cmd0]` is banked with bit 5 forced set for
`mou_p2_off`'s sake, which is right on a controller where a mouse answered
and wrong on one where nothing did. `[mou_p2cmdr]` is the raw byte and is
what the failure paths write now.

**Step 2's evidence test is ALSO wrong here and deliberately stays** (bit 5
clear reads as "the port is clocked" and on this controller means "AT mode").
Taking it out sends every machine whose BIOS left bit 1 clear down the `0xA8`
road — the road that stopped on the **Phoenix 8042** §9.9.1 step 3 records,
which the reporter confirms is their Packard Bell 386 (`vm/386-ps2`, the only
machine here with a PS/2 mouse) — and a differential
`0xA8` is worse still, because asking that question means writing bit 5 SET,
which is the PC-mode bit itself. Both were built and reverted. With the
restore fixed, being wrong at step 2 costs a probe that fails at step 5 and
puts the controller back, and nothing else.

**It could not be gated at runtime by anything in the tree**, which is why
`tests/unit/t_p2restore.py` asserts it over the source: the probe succeeds on
QEMU so no failure path runs there, and QEMU does not model the translate bit
either — measured, by clearing it on purpose and watching `ps2mouse` stay
green. Confirmed fixed on both machines: the 286 types correctly and the
Packard Bell's mouse is untouched.

---

## 40. A line of the PREVIOUS horizon survives in the view (CLOSED — SPEC.md §88.3.1.1.3)

**Reported from play, and the report was a diagnosis**: banking one way left
*"a blank line in the ground"*, banking the other *"a filled line in the sky"*,
both **carried from where the horizon was on the previous frame**, both
sporadic, and both **sticking around until some object drew where they were**.
Two photographs, four seconds apart at the same flight state, put it at **view
row ~56 — the CENTRE row of a 112-row view** — as a horizontal run of 8 to 13
bytes; in one it is sky-black stranded in the ground and in the other a dashed
run of ground dither floating in empty sky, detached from the terrain.

**It is the narrow span of §88.3.1.1 meeting a SIDE SWAP.** A band row is given
the crossing's byte and one either side, on the argument that the rest of the
row is what it was; when the roll changes SIGN the two sides exchange, the fill
lays the row's whole width mirrored about a crossing that has barely moved, and
the argument fails everywhere the span does not reach. Every other row is
repaired by `cs_hzrows`' kind arm as the band sweeps past it — the band always
contains the view's centre and at roll 0 it is that row alone, so the centre
row is the one row in the band on both sides of the crossing. That is why it is
exactly one line, and why the field's *"until something draws over it"* is the
same fact from the other end: nothing repairs a band row's outer bytes but a
mark. §88.3.1.1.3 keeps last frame's side pair in one word and forces
`cs_fullspan` for the band when it changes — 18 bytes of `.text`, 2 of `.bss`,
one compare a frame.

**`tests/skiesstale.py` is the gate and it needed no model**: after `cs_blit`
returns the card must equal the shadow over the whole view, which is the
blit's one job. `--clobber` restores the old behaviour and reads the artefact
being **born at roll +0.0** — the frame the wings pass level — and surviving
every frame after.

**One thing worth keeping from the hunt.** A first instrument reported "1 to 3
bytes a frame that differ and are not carried" by reconstructing `cs_blit`'s
union rule host-side. That looked like confirmation and was **the model
disagreeing with the machine at the edges**; the real bug is 3 bytes wide in
the same place, which is exactly how a wrong instrument survives scrutiny.
Assert against the thing itself — the card against the shadow — not against a
second implementation of the code under test.

## 41. Ink from a road survives on the GROUND after a bank (CLOSED — SPEC.md §88.3.2.3.4)

*"Stale pixels originate from roads or lines drawn on the ground, below the
horizon. A few pixels from the line stick around, pretty often, until the
line recrosses them. Happens after banking only. Again only on the right
side of the screen."*

**FIXED.** `tests/skiesink.py` is the instrument, and it reads **8 of 60
frames leaking on the build before and 0 of 60 on the build after**, over
`rollsweep`, `bank` and `slightbank`. It costs no per-row instruction at all
— the row body it lands in is two bytes SHORTER than the one it replaces —
and `tests/skiesspan.py` is the gate that came out of getting it wrong once
in between.

### What it is

**The erase IS the span.** For a row whose KIND is unchanged from last frame,
`cs_hzrows`'s `.r` arm refills exactly the bytes LAST frame's span covers —
*"what last frame drew on the row IS the erase"* (SPEC.md 88.3.1). So ink laid
outside its row's recorded span is never erased, and it sits there until
something marks that byte again. That is the report, exactly.

The under-mark is **SPEC.md 88.3.2.3's stepped mark**, and it is one clamp:

    mov cl, [cs_wb0]        ; the ENDS are pulled CS_MKD_SLOP inside the view
    add cx, CS_MKD_SLOP     ; so the byte arithmetic below cannot wrap

Pulling an end **moves the interpolated line**, by up to the clamp itself,
all the way along it — and the `±CS_MKD_SLOP` widening was sized for the
divide's truncation, not for the clamp's own displacement. A segment whose
end sits at the view's edge, which a bank puts there constantly, marks up to
**3 bytes short of its own ink**, always on the side that got clamped.

Modelled host-side over 40,000 segments against the true Bresenham range:
**3,558 rows leak, worst 3 bytes.** Example — segment (516,99)→(167,108),
row 101: ink in bytes 52..57, mark `[44,54]`.

### The evidence

`tests/skiesink.py` checks a **single-frame** invariant and so needs no A/B
and can run in FLIGHT: on a whole-ground row (`cs_rowkind` = 1), every byte
differing from the row's ground pattern must lie inside `cs_spcur`'s pair.

| profile | roll | result |
|---|---|---|
| `rollsweep` (2 deg a frame) | moving | **11 of 60 frames, 62 bytes, ALL right of span** |
| `bank` (decaying) | moving | **10 of 60 frames, 61 bytes, ALL right of span** |
| `slightbank` | held | clean |
| `turnhold` | held | clean |
| `rollsweep`, `cs_mknostep=1` | moving | **clean** |

The roll must be CHANGING, never a byte to the left, and the box mark is
clean — which is the diagnosis three ways.

### Three detectors that could NOT see it, and why

1. **`tests/skiesstale.py`** compares the CARD with the SHADOW. Here the
   shadow itself keeps the ink and the card faithfully matches it.
2. **Incremental shadow against a forced full repaint** measures
   `cs_rowkind`'s own refill rule, not the marking — it reports the FULL arm
   having MORE ink, the opposite sign to the bug.
3. **Consecutive frames** are not the same scene by right: 88.5.2's cull
   carries SKIP COUNTERS across them, so an object can be absent from one
   frame and present in the next with nothing wrong.

### The fix: the clamp is DELETED, and a second bug was under it

**Widening alone can never work**, which is the arithmetic worth keeping: the
widening must exceed the clamp to cover the displacement AND the divide's
truncation (`W > C`), while keeping the stored low byte at or above `wb0`
needs `C >= W`. Both cannot hold, so every value of the pair is either short
of the ink or below the view.

**`cs_seg` CLIPS to the view before it marks**, so both ends are already
inside it: the clamp was a no-op on geometry and a bug on placement. It is
DELETED, `CS_MKD_SLOP` goes 3 → 4, and the setup gets six instructions
SMALLER. Modelled over 40,000 segments against the true Bresenham range,
unclamped needs W = 4 for **zero** leaks (W = 3 leaves 64, worst 1 byte).

**And the 20x regression the first attempt hit was a real latent bug**, not a
consequence of the widening. `cs_hzrows` computes the refill's start as `sub
cx, [cs_wb0]` after `xor ch, ch`, and a span starting left of the view BORROWS
— leaving `CH` = 0xFF. The byte count below it is `mov cl, dh / sub cl, dl /
inc cx`, which never touches CH, so the `rep` ran ~65,000 bytes instead of
twenty: **`cs_skyground` 25.13 ms → 490.52**, and a write far past the row. One
`xor ch, ch` in the right place fixes it — DI moving backwards is correct, the
refill may legitimately start in the row's left margin. **It was unreachable
before**, because the old clamp guaranteed the low byte never fell below
`wb0`; deleting the clamp is what exposed it.

### …and a clamp of the STORED interval was needed after all

The first build of the fix carried a reading that was wrong twice over —
*"a pair reaching `wb0−4` and `wb0+wbn+3` is inside the row on every backend
and lands in a margin that is never blitted."* It is inside the row only
while the view HAS a margin, and `cs_wx0` is `((vw − ww) / 2) & 0xF0`, so at
`CSZ_FULL` — the DEFAULT on CGA and Mode X — the view is the whole box and
there is none. And the margin is not un-blitted: `cs_blit` copies whatever
byte range the span names.

`tests/skiesspan.py` is the row that says so, and it is one line of
invariant: a stored pair must name a byte of the view. On the build with the
clamp merely deleted it reads **17 frames of 30 storing a pair outside it**,
and on `slightbank` — 33 m up, so most of the view is ground — **1,428 bytes
of ground pattern laid into the box border**. `cs_mknostep=1` is clean, so it
is the stepped mark's widening and nothing else. It runs at `CSZ_FULL`, where
the view is the whole 80-byte row and there is no border to absorb an escape:
with the clamp taken back out it stores a span reaching byte **83**, which is
three bytes of the NEXT ROW.

**The two clamps are different quantities.** Clamping an ENDPOINT moves the
interpolated line, which is this entry's defect; clamping the widened OUTPUT
moves nothing, because `cs_seg` clips the ink to the view before it is
marked, so a span has nothing to cover out there. SPEC.md §88.3.2.3.6 is the
second one: it rides inside the widening as a pair of 256-entry tables built
once a bracket, which makes the row body **two bytes shorter** than the
`sub`/`add` it replaces — and on an 8088 that loop is fetch-bound, so the
correctness fix took it from 130 clocks a row to 121.

### What the first attempt got wrong

Widening alone is **REFUSED, measured**: at clamp 3 the model needs a
widening of 6 to reach zero leaks (4 leaves 273 rows, 5 leaves 13). Built,
it sends a row's low byte to `wb0 − 3`, and `cs_hzrows` computes the refill's
start as `dl − wb0` **unsigned** — so the fill runs backwards off the view
and `cs_skyground` goes **25.13 ms → 490.52 ms**, a 20x regression far worse
than the defect. Reverted; `skies.bin` is byte-identical (`12c7b9ec`).

The instrument needed one correction of its own: it took a row's ground byte
as the row's MODE, which is the ground only while ink is a minority — a solid
polygon covering more than half a row made the mode the INK, and every ground
byte then read as a leak (54 of them on one row of `rollsweep`). The ground
byte comes from the bytes OUTSIDE the span now, which were not written this
frame by construction, and a row with fewer than eight of them is not judged.

## 42. Cyclone overflows its task stack (FIXED — its class was 192 and it is a 256 program: SPEC.md 8.7.5)

Reported as *"Cyclone is overflowing its stack… performant, near as I can
tell, until it overflows."* Paint, Missile Command and Tank were exercised
alongside it and none of them does it.

**The mechanism is already known and already written down, in
`apps/cyclone/cyclone.asm`'s `cy_kbdrain` header.** A held key refills the
BIOS's 16-entry buffer at ~10/s; the UI task takes exactly ONE key per pass
(`kernel/ui.inc`); two keys held is ~20/s against a pass rate this game's own
lock holds put near 18. A full buffer makes the BIOS **beep**, and the beep is
`call F000:E8C0` — two `loop $` delays run with **interrupts enabled** — so
every IRQ1 arriving inside it nests another `int 09h` and another beep on
whichever task stack is current. Measured on a cycle-accurate 5150 when it was
first chased: the buffer went 0 → 9 → 15 pending inside one second of held
arrow-plus-fire, and the machine halted in `sch_stkdie` with **seven nested
copies of the same 26-byte beep frame** — 182 bytes. `cy_kbdrain` is the fix
and it takes every repeat of the three keys every time it looks, because
§`cy_kbdrain` establishes there is no safe threshold.

**…and the owner reports NO BEEPS — "just sudden death" — while holding exactly
the pair this game asks for (one arrow and space).** That is the datum that
matters most in this entry, because **it eliminates the mechanism above rather
than confirming it**: the beep is what a FULL buffer produces, so silence means
`cy_kbdrain` is doing its job and the buffer never fills. The nesting cannot be
happening, and 42.2's first question is answered before it is asked.

**So something else is running away, and there is no evidence yet for what.**
What is left in the frame: a real recursion or an unbounded loop reached only in
play; an ISR path that is not the keyboard's; or simply that 1.28× is not enough
margin for the ordinary deepest chain plus a normal interrupt on a bad tick —
which the numbers below make a live possibility rather than a fallback.

**PARKED at the owner's direction** ("one thing at a time"), with the three ways
out named as the owner named them: lower Cyclone's stack usage, move it to the
256 class, or catch whatever is running away.

### 42.1 …but this branch made the margin 32% thinner, and that is measured

`docs/plans/completed/GFX-EMBEDDABLE-PLAN.md`'s wave 5 (`94dd890`) moved
Cyclone's resumable walk into `apps/os88gfx.inc`. `cy_dsc_run` used to push two
registers and far-call `OSAPI_GFX_LSTEPV`; it now pushes five and calls
`gfxe_wstepv` → `gfxe_wstep` → `gfxe_padd` → `gfxe_pput` → `OSAPI_GFX_POINTS`,
four app-side frames where there was one far call.

`tools/stkdepth.py` on the package either side of that commit:

| | before | after | |
|---|---:|---:|---|
| `cy_worker` (the slice this runs on) | **66** | **86** | +20 |
| `cy_onkey` / `cy_onclick` (deepest roots) | 76 | 96 | +20 |
| `cy_fsx_main` | 70 | 88 | +18 |

`tests/unit/t_stkclass.py` reads the consequence in one line — **`thinnest
cyclone 1.28x (86 + 64 in 192)`**. Before the conversion the same slice was
`66 + 64 in 192`, which is **1.48×**. So Cyclone went from comfortable to the
thinnest margin in the tree, level with Frotz's 1.26× (docs/plans/completed/STACK-SLOTS-PLAN.md
§12), and it did so on this branch.

**Twenty bytes is not 182**, so the beep chain remains the mechanism that can
actually exhaust a slice. But 20 of a 62-byte margin is a third of it, and a
nesting failure is exactly the shape that turns "nearly enough headroom" into a
halt — so this is a contributing cause and must not be written off as
coincidence because the other number is bigger.

### 42.2.0 THE PANEL DECODED, and it says the SP is HEALTHY

Two reproductions photographed (2026-09-09 and 2026-09-10, Hercules 720x348)
both read **`STACK OVERFLOW  TASK 04  SP 1788  CYCLONE 88`** — the same slot and
the same SP to the digit, on builds a day and several kernel changes apart.

`sch_diepanel` prints `sch_dphex4`, so **SP is HEX: 0x1788 = 6024**, and it is
the PARKED SP out of the task record, not the live one. Against the slice
table, on `kern_big`:

| | |
|---|---:|
| `sch_stacks` | 5,590 |
| slots 1–3, 128 each | 5,590 – 5,974 |
| **slot 4, 192 — Cyclone's** | **5,974 – 6,166** |
| its canary, a word at the BASE | **5,974** |
| **the parked SP** | **6,024** |

**So the parked SP is 50 bytes ABOVE the base, comfortably inside the slice**,
with 142 of 192 used. Nothing about SP is wrong. What died is the canary word
at 5,974, and `sch_switch` tests that and not SP —
`cmp word [ss:bx], SCH_MAGIC` / `jne sch_stkdie`.

**That changes the shape of the bug.** It is not a runaway and not a slice that
is simply too small for its resting depth: it is a **transient excursion below
the base that had already unwound** by the time the switch looked. The SP in
the panel can never show it, and the same SP twice says the excursion happens
at a repeatable point rather than at random.

**And it is why the symptom keeps changing.** Below 5,974 is slot 3's slice.
What the excursion destroys is whatever lives there, which differs per build
and per session — so one build panics on a clean screen, the next panics on a
corrupted one, and the third does not panic at all but **reboots with a full
BIOS memory count**. That last one is not a third bug: an 8086 has no fault to
triple, so "hard reboot" means execution reached `F000:FFF0`, which is what a
`ret` into a corrupted return address eventually does.

### 42.2.1 What was ruled OUT here, and the term that is still missing

Measured on MartyPC (`os8088_5150_herc_gla`), Cyclone launched and **played
with the arrow key and the spacebar HELD** — the control docs/FIELD-NOTES.md 40
is about, `key(down=True, up=False)` so the BIOS repeats them:

| | |
|---|---:|
| slot 4 high water, 21 s of held keys | **114 of 192** |
| …and it is FLAT: it reaches 114 and stays | |
| slot 1 (the idle task) | 54 of 128 |
| slots 2, 3 and 5–13 | never spawned |

So **78 bytes were still free and nothing here can spend them.** The static
chain agrees: `tools/stkdepth.py --from cy_worker` is 86 bytes to the
`OSAPI_GFX_POINTS` far call, and the kernel below that call measures **26**
(`gfx_points`' cost to its caller, SPEC.md 5.6.9.3) — 112, which is the 114
observed.

Ruled out with it: **no indirect dispatch** for `stkdepth` to miss (Cyclone's
tables at `cy_sh_*`, `cy_pn_*` and the window template are data and callbacks,
not a state machine's jump table), and **`Z` and `J` in the status line are
inventory** — a held zapper and a held jump — not states with code behind them.

**The missing term is worth ~80 bytes and this box cannot produce it.** The
candidates, in the order they are worth spending a field run on:

1. **The interrupt floor on the machine that reproduces.** MartyPC's is ~32;
   docs/plans/completed/STACK-SLOTS-PLAN.md §9 measured **118 on a real 5150,
   100 with `MOUPRIV`**. `make stkdiag` answers it on ANY machine — boot it,
   touch nothing for 30 seconds, photograph the panel — and that one number
   either closes this or eliminates the whole line.
2. **A stack UNDERFLOW in slot 3's task**, which would write AT 5,974 rather
   than below it: slot 3's slice TOP *is* slot 4's canary address, so one `pop`
   too many next door kills this canary and leaves Cyclone's SP innocent —
   which is exactly the evidence. Slot 3 is unspawned on this box, so nothing
   here can test it.
3. Only then the ones docs/FIELD-NOTES.md 42.2 already lists.

### 42.2.2 The reproducing machine is now IN THE TREE, and it is not the one this was reasoned against

`vm/pc5150` (`make pc5150`, docs/FIELD-MACHINES.md) is the reporter's own
86Box config, and reading it moves both candidates above from *"spend a field
run"* to *"of course"*. It is an **IBM PC 5150** on the 10/27/82 ROM with, all
at once: a **Sound Blaster 2.0**, an **NE1000**, an **AST SixPakPlus** whose
MM58167 makes it a §37.90 **rung-2** machine, and an **ST-225 on an ST11M with
an option ROM at IRQ 5**. The container's MartyPC has **none** of the four and
boots an XT ROM.

That matters twice over, and in the two places the reasoning was weakest:

- **Candidate 1 is no longer a guess about a floor.** Four devices the model
  does not have is four chances for an ISR the floor was never measured with.
  The ST11M's ROM in particular puts a live IRQ 5 on a machine whose stkdiag
  reading — on the *iron* 5150, which has the same controller — was taken with
  the drive idle.
- **Candidate 2 stops needing slot 3 to be hypothetical.** SOUND.DRV and
  ETHER.DRV are both refused by default (§51.3), but this machine's A: floppy
  is **writable**, so a Control Panel tick from any earlier session persists in
  `SYSTEM.CFG` and the next boot mounts the driver — and a mounted driver is
  exactly the thing that puts a task in a slot the container never spawns.
  **So the first question to ask the reporter is what `SYSTEM.CFG` on their
  boot floppy says**, and it is cheaper than any run.

Neither is confirmed. What is confirmed is that the box this was diagnosed on
differs from the box that reproduces by four devices.

### 42.2.3 Candidate 1 is MEASURED, and it is a quarter of the term

**`make stkdiag` has been run on the reporting machine**
(`docs/reports/STKDIAG-PC5150-2026-09-10.md`, arm 1, Hercules 720). The floor
is **52 against the container MartyPC's 32** — and the BIOS is controlled, the
reporter having supplied the genuine `27 OCT 82` ROM so that MartyPC ran the
same 8,192 bytes: `ROM int08` reads **17 on both** and the floor did not move
with it.

**So the machine costs a slice twenty more bytes than the box this was
diagnosed on, and twenty is not eighty.** `cy_worker` read **114 of 192** on
MartyPC with both keys held, flat; +20 is ~134 and leaves 58 free. Even
against the **iron** 5150's 64 — the deepest floor any machine here has
recorded — it is ~146 and 46 free.

**Candidate 1 is therefore closed as the explanation and kept as a term.**
Which is what the run was for: it was the cheapest of the three and it was
going to either close this or eliminate the line, and it eliminated it.

Two things the same panel rules out on its own rows, both on a third machine
now: **the mouse** (`+mouse` is +2 here, +0 on MartyPC — SPEC.md 9.10 working,
and the ISR's own stack reads the 30 STACK-SLOTS-PLAN §9.9.1 predicts for a
1bpp adapter) and **the keyboard** (`+keys` +0, which is §9.4's finding again).

### 42.2.4 What is left, and it is the sound card

The reporter runs **fresh OS disks every time**, so no `SYSTEM.CFG` survives a
session and **no driver is ever ticked** — the hard disk is present and never
mounted, the NIC never brought up. The one exception is `SOUND.DRV`, which
**auto-mounts** because the Sound Blaster 2.0 is real on that machine and the
boot probe finds it.

That is the term nothing has measured, and the reason is structural rather
than an oversight: **`stkdiag` never plays a note.** The 52 above is the sound
driver *resident and idle*. Cyclone plays sound continuously. A driver frame
landing on `cy_worker`'s slice mid-walk is something that

- the panel cannot see, because the panel is silent;
- the container cannot produce, because **no machine in
  `os8088_machines.toml` pairs Hercules with a Sound Blaster** — all seven SB
  machines are CGA or VGA; and
- no arithmetic off these numbers can bound, because it is a nesting depth and
  not a constant.

It also fits the varying symptom better than the floor does: a sound IRQ is
**asynchronous to the walk**, so whether it lands inside the deepest chain is
a race — which is a clean account of why the same build panics cleanly one
time, corrupts the screen another, and reaches `F000:FFF0` a third.

**The next run is therefore a Hercules + Sound Blaster machine**, which has to
be written before it can be booted (four lines of TOML, plus its GLaBIOS twin
— `tools/martypc/configs/os8088_machines.toml`'s own rule), and then the
repro re-taken with Cyclone actually making noise.

**That run has been taken and 42.2.5 is it.** Two things in the paragraphs
above are wrong and are corrected there rather than here, because how they
were wrong is the useful part: this was written as an **IRQ 7** completion,
and it is IRQ **0**; and the *"114 of 192"* every one of these sections
reasons against is **the title screen**.

**A note on this branch's own contribution.** ~~SPEC.md 5.6.9.3's first
version made `gfx_points` cost its caller **34 bytes where the routine it
replaced cost 26** — a `push ds` and a wrapper. On a margin this thin that is
material, and the reboot symptom appeared on that build.~~ **MEASURED WRONG —
42.2.5's sweep reads `189c8c7` and HEAD at 164 alike**, so those 8 bytes never
reach the maximum and `gfx_points` is not the bottom of this chain. Struck
through rather than deleted because it is the obvious inference and the next
reader will draw it too. What is left standing is the branch's *other*
contribution, wave 5's +20 to `cy_worker` (42.1) — and the same sweep makes
that one **bigger** than it looked, since the inlining has since given 18
back.

### 42.2.5 REPRODUCED — and it needs the card

**`os8088_5150_herc_sb` now exists** (the first MartyPC machine here pairing a
1bpp adapter with a sound card) and the reporter's own procedure reproduces on
it. Full account and provenance:
`docs/reports/CYCLONE-STACK-2026-09-10.md`.

| MartyPC, IBM `27 OCT 82`, Hercules 720 | slot 4 (`cy_worker`, 192) | outcome |
|---|---|---|
| **no card** | **164 / 192** — three runs, identical to the byte | **survived 3/3** |
| **SB 2.0** | 184, 188 sampled before the panel | **PANIC 3/3** at 12 s, 10 s, 23 s |

`STACK OVERFLOW  TASK 04  SP 172C`.

#### Two harness faults had to be fixed first, and one invalidates this document's own arithmetic

**The repro was never in the game.** Cyclone's title screen says
`PRESS ENTER TO START`; the script pressed Space and sat on the title for the
whole of every run. **So "114 of 192, flat" in 42.2.1 is the TITLE SCREEN**,
and every piece of arithmetic in 42.2.1 and 42.2.3 built on it — *"+20 leaves
58 free"*, *"+32 leaves 46 free"* — was subtracting from the wrong number.
In play and with no card it is **164**, and the machine is **28 bytes** under
the canary before anything else happens. That is why this document kept
hunting for eighty bytes it did not need.

The reporter's procedure named the step (*"Enter game"*) and the script
skipped it. **A repro that does not perform every line of the report is not
the repro**, and it fails silently by producing plausible numbers.

**And the machine did not exist.** Seven MartyPC machines carry a Sound
Blaster and every one is CGA or VGA.

#### The mechanism, from the driver's source

An SB 2.0 carries an OPL2, so `drivers/sound/sound.asm`'s attach publishes
**both** halves — `DSV_TONE = opl_tone` and `DSV_TICK = sbl_tick` — and both
are entered **from inside IRQ 0 at IF = 0, on whichever slice the tick
interrupted**:

- **`DSV_TICK`** is called from `snd_tick` **every tick, playing or not**
  (`drivers/os88drv.inc` says so at its definition), so it is a constant
  addition to every slice. It is what the idle floor sees: 32 without a card
  and 52 with one.
- **`DSV_TONE`** turns `snd_tone_out`'s *near tail jump* to `spk_tone` into
  `drv_svc_call`, **a far call into the driver**, on a path its own comment
  says is *"reached from `snd_tick`'s expiry path, so this can run INSIDE IRQ0
  at IF=0."* Cyclone fires a tone every few frames.

**So it is IRQ 0 and not IRQ 7.** Cyclone plays no stream and the card's own
interrupt is not on this path at all; what changes is that two service
pointers which are null on a cardless machine are not null here.

The second one is **asynchronous to the walk**, which is the account of the
varying symptom this document has wanted since it opened: identical starts
panic at 12 s, 10 s and 23 s, and a clean panel, a corrupted screen and a hard
reboot are **three landing sites rather than three bugs**.

#### The two SPs are one event at two moments

Slot 4 runs **5,974 … 6,166**. The field panel's `0x1788` = 6,024 is **50
bytes above** the base and this repro's `0x172C` = 5,932 is **42 below** it —
`sch_diepanel` prints the *parked* SP, so whether it reads healthy is a matter
of when `sch_switch` looked. 42.2.0 decoded a healthy SP off a machine that
had just died, and that is why.

#### Both service calls are terms, and neither alone is enough

`snd_rt_card` tests `cmp byte [snd_route], SND_RT_SPK`, so writing **1** to
`snd_route` sends tones back to `spk_tone` while `snd_tick` keeps calling
`DSV_TICK` every tick. One byte at run time, no build:

| HEAD, Hercules 720 | slot 4 of 192 | free | outcome |
|---|---|---|---|
| no card at all | **164** ×3 | 28 | survived 3/3 |
| SB 2.0, `snd_route = SPK` — `DSV_TICK` only | **180** ×2, identical | 12 | survived 2/2 |
| SB 2.0, both | 184, 188 | — | **PANIC 3/3** |

**`DSV_TICK` costs 16 bytes of every slice, always** — 28 of margin becomes
12 — and **`DSV_TONE` costs more than the 12 that are left**, arriving
asynchronously. `snd_route = SPK` is reachable from Control Panel → Sound and
is a **diagnosis, not a fix**: 12 bytes is thinner than any declared class
margin in the tree, and it takes the FM tier from everything else.

#### The history sweep: the inlining took 18 bytes OFF, and the 34-byte build is invisible

`cy_worker`'s peak on the **no-card** machine — a deterministic number where
the SB machine is a coin toss. One worktree per point, each given the same
period ROM so the BIOS is held fixed.

| point | commit | slot 4 of 192 | free |
|---|---|---|---|
| wave 5 — the walk moves into the apps | `94dd890` | **182** | 10 |
| the commit before the `gfx_points` inlining | `0d43c61` | **182** | 10 |
| the inlining, 34-byte caller cost | `189c8c7` | **164** | 28 |
| HEAD, caller cost back to 26 | `e6f6fc0` | **164** ×3 | 28 |

Between `0d43c61` and HEAD **the only code change in the whole tree is
`kernel/vga12.inc`**, so the attribution is clean: the `gfx_points` inlining
took **18 bytes off Cyclone's deepest chain**, by removing the nested
`gfx_ls_addr` / `gfx_rowbase` / `gfx_ls_box` frames *below* it.

**And that corrects this document about its own branch.** 42.2.1 ends with a
worry that SPEC.md 5.6.9.3's first build cost its caller 34 bytes where the
old routine cost 26, *"and the reboot symptom appeared on that build"*.
Measured, `189c8c7` and HEAD are **both 164**: those 8 bytes never reach the
maximum, because **`gfx_points` is not the bottom of Cyclone's deepest
chain**. A frame added at its entry is not on the critical path. The worry was
reasonable and it was wrong.

What the sweep does confirm is the reporter's observation that pre-inlining
builds *"seemed to do it more often"* — **10 bytes of margin against 28**, and
a card asks for 16 before a tone is played.

#### THE FIX: the class was 192 and Cyclone is a 256 program

**Declared `OS88_STACK_256`** (SPEC.md 8.7.5). Measured on the machine that
reproduces — SB 2.0, Hercules, the same held keys:

| Cyclone's class | slot | peak | free | outcome |
|---|---|---|---|---|
| `OS88_STACK_192` | 4 | 184–192 of 192 | — | **PANIC 3/3** |
| **`OS88_STACK_256`** | 10 | **184, 188, 192 of 256** | 64–72 | **survived 3/3** |

**192 was short by a handful of bytes**, which is why the symptom needed a
sound card to appear at all and why it looked stochastic: the true peak sits
*on* the old canary.

The reporter's framing is what found it — *Cyclone is a worker-heavy app that
takes over the whole machine* — and the tree already said so twice. **SPEC.md
67.5.5's stack analysis is written against "a worker gets 384 bytes"**, from
before the classes existed, and **Missile Command, PacMan, Tank and TameGram
all declare 256 already.** Cyclone was the outlier among its own siblings, and
the declaration had disagreed with its own design record since the day the
classes landed.

How it got there is worth keeping, because no step is a mistake alone: the
class was set at `b9bb040` when `cy_worker`'s chain was **66** (66 + 64 = 130,
1.48×); wave 5 took the chain to **86** (150, 1.28×); `t_stkclass` printed
*thinnest in the tree* on every build after that and it was read as tight-but-
passing rather than as a class to revisit. And the gate could not have caught
it — it compares a static chain against a documented 64-byte floor, and both
terms were right. **The floor is a property of the machine's configuration,
not of the kernel**, and `DSV_TICK` alone moves it 16.

#### What it does not settle

- **The margin without a card.** 164 of 192 was the *good* case, and it is
  still 162 of 256 now — the class change buys headroom, it does not make the
  chain shorter. 42.2's item 2 (give the walk chain its 20 bytes back) stands
  on its own merits, it is simply no longer urgent.
- **The Wire is the new thinnest** at 1.30× (84 + 64 in 192), on the same
  optimistic floor. It is a network app rather than a game, so it is unlikely
  to meet a mounted `SOUND.DRV` under load — but that is an argument, not a
  measurement.
- **The old framing, kept for the record:**
  `cy_worker` runs at **85% of its class with no card in the machine**, and
  the card is a further 16 before anything is audible. That is a margin
  question first and a driver question second — which puts 42.2's item 2
  (give the walk chain its 20 bytes back) at the top rather than the bottom,
  and makes wave 5's +20 the single largest lever on the table.
- **What `t_stkclass` bills.** It reads `cyclone 1.28x (86 + 64 in 192)` — an
  86-byte app chain on an assumed **64-byte floor**. Measured in play with no
  card the slice reads 164, and slot 1 under load reads 70 rather than its
  idle 32. **The gate's floor term is optimistic before a card exists and
  models no driver at all**, so it was never going to catch this.
- **P0.** `b9bb040`, before wave 5, cannot be run with this harness at all:
  `tools/os88ui.py` did not exist yet, and hand-rolling clicks at remembered
  coordinates is what that layer exists to stop. Dropped rather than faked.

### 42.2 Where to look, in order

1. ~~**Does `cy_kbdrain` still run on every path?**~~ **ANSWERED NO by the
   absence of beeps** — see above. Left here struck through rather than deleted,
   because it is the obvious first guess and the next reader will have it too.
2. ~~**Give the walk chain its 20 bytes back.**~~ **DONE, and it was SIX, not
   twenty.** The chain is **82 -> 76 bytes** and `tools/stkdepth.py` now reads
   *"0 bytes of 76 are pushes the routine never needed to make"*. What was
   actually there, against what this line claimed:

   - **`gfxe_padd`'s flush frame, +10 -> +6.** It banked AX, CX, DX and SI
     across `gfxe_pput`; only CX and SI needed it. `gfxe_pput` clobbers those
     two - its own `mov`s - and `OSAPI_GFX_POINTS` beneath it **preserves
     every register** (SPEC.md 5.6.9), so AX and DX were dead saves. **This
     one is in the shared library**, so it is 4 bytes off the deepest frame of
     every walk in the tree - Cyclone, Missile, Tank, Paint and wire - and
     four instructions off the flush path.
   - **`cy_web_repair`'s `push si`, 2 bytes.** Dead exactly as named: the
     routine never writes SI and `cy_web_lane` restores it.
   - **The tail `jmp` does not work as written.** `.full` re-enters
     **`gfxe_padd` itself** after making room, so it cannot tail-jump to
     `gfxe_pput`; the saving had to come from the bank list instead.
   - **`cy_dsc_run` is REFUSED, and the claim was wrong twice.** It is
     **seven** pushes today rather than five, and all seven are required:
     `gfxe_wstepv` documents *"clobbers everything but the segments"*. Moving
     them to the callers would gain nothing either - the same bytes are on the
     stack when the bottom of the chain is reached, which is where the maximum
     is taken.

   **The lesson is that `stkdepth` cannot see a dead save whose callee is
   outside the image.** It flagged `cy_web_repair`'s 2 and not `gfxe_padd`'s
   4, because `OSAPI_GFX_POINTS` is *"not in this image - API/kernel"* and a
   tool must assume the worst there. The published contract is what finds the
   other one, and only a person reads that.
3. ~~**Only then consider the class.** Cyclone is on 192; the next class is 384
   and `SCH_STACK` is the ceiling. Moving it is the expensive answer and the
   one that hides both of the above.~~ **THIS WAS THE ANSWER, and the sentence
   is wrong twice.** The classes are 128/192/**256**/384 (SPEC.md 8.7), so the
   next one up is 256 and not 384 — *"the expensive answer"* was an artefact of
   a ladder with a rung missing from it. And it hides nothing: items 1 and 2
   are worth 22 bytes between them against a slice that needed ~28 more, so
   neither would have fixed this and the pair of them together would not
   either. **Reclassifying was the cheap answer and the correct one**
   (SPEC.md 8.7.5); items 1 and 2 stand on their own merits and are not
   urgent.

`tools/stkwater.py` measures what a slice actually reached, and
`tools/cyunwind` is Cyclone's own unwinder from the first investigation —
neither needs an emulator run to be set up specially.

---

## 43. Prince of Persia will not start under the WHOLE-MACHINE arm (CLOSED — three causes, and the third was `kern_dos` crossing a head on a ROM that cannot: SPEC.md §96.44.14)

Reported off an 86Box 286 with an OTI-067 VGA, three floppies and a 128MB VHD
(so the third floppy lands on D:, §18.7.1): *"Prince, when run from a
subdirectory, goes back to `Please Insert Disk in Drive D:`. The drive is
right — but I think the CWD being given to it probably doesn't have the
subdirectory."*  And separately: *"I'm also unable to launch it through our
console, it just prints `Bad command or file name`. I tried it from B: and
D:."*

**THE SUBDIRECTORY IS NOT THE VARIABLE, and that is measured four ways.** The
report's shape points straight at the folder and the folder is innocent:

| | windowed | whole machine |
|---|---|---|
| launched from the volume ROOT | runs | **"Unable to find necessary files"**, exit 1 |
| launched from a SUBDIRECTORY | runs | **"Please insert Prince of Persia Disk 1"** |

What made it look like the folder is the `.LNK`: a shortcut records the arm,
so double-clicking it takes the third one while opening `PRINCE.EXE` directly
fits windowed and takes the first. On the reporter's machine the game is in a
subdirectory AND has a shortcut, so the two moved together.

**TWO CAUSES FOUND AND FIXED.** Both are §96.44 seam defects and each is
reproduced by a registered row now:

1. **§96.44.2.1** — the core and the window laid the shared bss out four bytes
   apart, because `DBSS DOS_B_DVCWD, 2 * DVOL_MAX` sized a core table from a
   per-host constant. That is the console half of the report, entirely: every
   program typed at the parted DOS's prompt answered `Bad command or file
   name`, root or subdirectory. `tests/unit/t_dosbss.py` rule 4.
2. **§96.44.10** — `OSAPI_FILE_PATH` is an X cell, so `api_x` puts the
   caller's DS in ES; `kern_dos` bound the door with a far call straight at
   `dsk_path_x`, which writes to ES:DI and never reloads ES. The program's own
   path in the environment came out as `B:` — the drive and nothing after it.
   `tests/kdcwd.py`. With it fixed, Prince opens `B:\PRINCE\prince.dat`
   correctly and still fails.

**WHAT IS RULED OUT for the third**, each on a measurement rather than on
reasoning, all taken on one machine with one disk and the two arms as the only
variable (`os8088_5150_herc_sb_720_gla`, `build/os8088-720.img`):

- **the file's BYTES** — `RDSUM.COM` reads `PRINCE.DAT` whole in 512-byte
  chunks and answers `len=00000CCE sum=BB77` under both arms, which is what
  the host computes off the image;
- **the SMALL read Prince actually makes** — `tests/dostrap/rdsmall.asm` reads
  six bytes at offset 0, six more, six after a rewind and 512 after a rewind,
  and prints every one: `DC 0A 00 00 F2 01` under both arms, identical;
- **the current directory, the drive, a bare-name open and the program's own
  path** — `tests/kdcwd.py`, all four identical since fix 2;
- **the command tail, the environment and its count word** — `DOSARGS.COM`
  under both arms: `COUNT 0 / ARGS (none) / TERM 0 / SET BLASTER=… / MYPATH
  B:\DOSARGS.COM`;
- **the registers a program is handed** — `cs:ds`, `ss:sp` and `PSP:0002`
  printed at entry: a `.COM` gets `DS:FFFC` on both, and the only difference
  is the block top, which is memory it has more of;
- **the amount of memory** — capping the arena to 200 KB on the Memory page
  (`dos_memkb`, which rides the handover) changes nothing;
- **the drive's CYLINDERS** — `os88fat.py reach` says the machine reaches the
  whole image, and `PRINCE.DAT` is at cylinder 16 either way.

**WHERE IT DIVERGES, to the instruction.** Both arms make the same fourteen
calls and then part company on the fifteenth. Prince opens `prince.dat`, reads
six bytes — `DC 0A 00 00 F2 01`, which is the words `0x0ADC`, `0x0000`,
`0x01F2` — and then:

| | windowed | whole machine |
|---|---|---|
| `AH=48h` paragraphs | `0x0026` (38) | `0x0179` (377) |
| `AH=42h` seek to | `0x0ADC` = 2780 | `0x1733` = 5939 |
| `AH=3Fh` read | `0x01F2` = 498 | `0x1728` = 5928 |

2780 + 498 is **3278, the file's exact length** — the windowed arm takes the
two words straight out of the header and reads the index off the tail. The
whole-machine arm's two numbers are **nowhere in the file**, and 5939 is past
the end of it. So the six bytes are right and what is computed from them is
not.

**THE INSTRUMENT WAS WRONG, AND FIXING IT IS MOST OF WHAT THIS ROUND ADDED.**
`os88intmon`'s `--time` computed the return site as `CS:IP + 2` — but
MartyPC's INT breakpoint stops INSIDE the handler with the vector already
fetched, so `cs:ip` is the handler's entry (the same `05C9` for every call in
both arms, which is the tell) and `+2` is two bytes into the handler. Every
`--time` figure it ever printed was ~20 cycles, and the TD3 run that reported
`0.0 ms in-BIOS` was the same defect on `int 13h`. The return site is the
three words the CPU pushed at `SS:SP`. With that right, the stop is already
being made, so the ANSWER costs one `regs` call — and an entry-only trace
cannot see this family of failure at all, which is the point: the answers were
what needed comparing.

**AND THE ANSWERS ARE IDENTICAL THROUGH THE SIX-BYTE READ.** Fourteen calls,
both arms, every return register and flag:

    AH=30h 1E03 · 4Ah 4A5A · 30h 1E03 · 35h/25h · 44h A0C0 80C0 80D3 80D3 80D3
    19h 1901 (drive B) · 47h AX=0100 CX=0001 CF=0 · 3Dh AX=0005 (the handle)
    3Fh six bytes, AX=0006, CF=0

Then `AH=48h` asks for 38 paragraphs on one arm and 377 on the other, with no
call in between. **The ruled-out list above is now exhaustive over everything
`int 21h` can say**, and what is left is not a DOS answer.

**THE THREAD IS `SP`, AND IT IS NOW EXACT.** Single-stepping the program
itself — stop at an `INT 21h`'s return, which `do_time` already runs to, then
`step` — puts a number on what was a shape. At the open's return, before the
six-byte read:

    windowed   SP=756E  BP=75C0   and every buffer at 75B8, 7574, 75DA
    kern_dos   SP=757A  BP=75CC   ...and at 75C4, 7580, 75E6

**`SP` differs by exactly 12** — six words — and every "twelve-byte pointer
shift" in this entry is that one fact seen through `BP`. Prince's data
pointers are `[bp-n]` locals, so they move with it and nothing is corrupt:
the program is simply **six pushes deeper** under `kern_dos` than under the
window by the time it opens its data file, and the numbers it then computes
come out of different locals.

`dos_exe_setup` takes `SS` and `SP` straight from the MZ header with no clamp,
so the loader hands both arms the same stack. Six words is a CALL DEPTH, not a
loader difference: somewhere between the program's first instruction and its
`AH=3Dh`, one arm takes a branch the other does not — three nested calls, or a
retry.

**So the next step is bounded and mechanical**: step from the program's entry
(a breakpoint at the `CS:IP` in its own MZ header) and find the FIRST
instruction where `SP` parts. Every `INT 21h` answer before that point is
already known identical, so whatever the branch tests is something the program
read without a call — and §96.21.4 is the list of those.

**What it is NOT**, and this cost a run each to establish: not the PSP (all 256
bytes diffed, and the eight fields §96.21.4 fills are correct on both arms —
`[PSP:0002]` is `PSP + 0x2B13` on both after the program's own resize, and
`[PSP:0008]`'s far-call segment lands on `PSP:0050` on both, by 8086
wraparound on the low one); not the BDA (9 of 128 bytes differ and they are
the tick count, the floppy motor state, the cursor and `MEM KB`); not the
environment, the command tail or the program's own path; and not the file
layer — `tests/dostrap/rdsmall.asm` reads the same six bytes into a POISONED
buffer and reports the span actually written, which is 6 on both arms, from
the real disk at LBA 300.

**A THIRD instance of §96.44.10's CLASS was found looking for this and is
fixed** (§96.44.12), though it is not this bug: `dos_k_find` binds
`dsk_find_x` directly and so passed it **whatever `AL` the core was holding**,
where `AL` is §19.6.1's fence between a package and a driver — a stray 1 shows
a DOS program `SYSTEM.CFG` and the kernel's own files — and left
`[dsk_fdraw]` at whatever `api_file_find_raw` last set, which reports a
compressed file's PACKED size where the program will be handed its expanded
one. The Prince disk has neither a hidden file nor a compressed one, so it
changes nothing here; it is in the tree because the CLASS is what keeps
costing this program, and §96.44.12 is the class written down with the gate
that would catch the fourth.

**To reproduce**: `make kdostest`, then `build/os8088-720.img` in A: and a
720KB Prince disk in B: on `os8088_5150_herc_sb_720_gla`; open DOS, Setup
→ Memory → the third arm, Return, type `B:\PRINCE.EXE` in the path box, Run,
Proceed. `tools/os88intmon.py` armed right after Proceed catches the whole
startup in 114 calls.

### 43.1 …and the cause on the reporter's own machine is the BIOS, not the disk (SPEC.md §96.44.14)

**The reporter narrowed it, and the narrowing is the finding.** A photograph
of the screen settled what the message was — `Please insert / Prince of Persia
Disk 1 / into Drive B: / and press <ENTER>`, which names **the right drive**
and is that program's *retryable* prompt rather than its `Unable to find
necessary files` bail-out. So it is an open or a read failing while Prince is
standing exactly where it should be. Then, one variable at a time on the same
286:

| changed | result |
|---|---|
| ENTER at the prompt | comes straight back — **consistent**, not a transient |
| `PRINCE.EXE stdsnd` (PC speaker instead of the Sound Blaster) | same prompt |
| the same disks and program on an **IBM 5150**, three floppies and the disk | **works** |
| 286, one 360KB + one 720KB drive, no third floppy | same prompt |
| 286, **both drives 720KB** — media and drive matched | same prompt |
| 286, hard disk removed | same prompt |

That leaves the CPU and the ROM, and this file already knew which: **note 31
measured MR BIOS 286 (86Box `mr286`) as a ROM that will not cross a head** —
it answers `CF = 0` for the whole request and transfers the first half only.

`kern_dos` was crossing one on every machine, with nothing behind it:
`boot_cylrun` is a WORD the loader writes after §18.93.1's canary, and in
`kerndos/kdshim.inc` it was declared **`resb 1`** with `kd_top` — the bump
allocator's ceiling — declared next, so `dsk_geom_check`'s `cmp word` read the
byte plus `kd_top`'s low byte. Measured inside a live `kern_dos`: `kd_top` =
`9DC0`, the word = `C000`, `[dsk_cylrun]` = **1**. Fixed as `resw 1`, with
§96.44.14.1 carrying the kernel's own verdict across in `KDL_CYLRUN` so the
machines that earned §18.91.1's cylinder run keep it; `soak -k kdcylrun` is
the gate and it goes red both ways.

**CONFIRMED ON THE MACHINE**: *"That was it - confirmed loading prince on the
286 mrbios machine works!"* No emulator here can show the symptom — GLaBIOS,
SeaBIOS and MartyPC all cross a head correctly — so the row reads the CELL
rather than looking for corruption, and the 286 is what closed it.

**What is worth keeping either way**: `PRINCE.EXE` carries a 25-entry table
mapping each data file to a disk number, so *"Disk 1"* is exactly
`PRINCE.DAT`, `DIGISND1.DAT`, `DIGISND3.DAT`, `IBM_SND1.DAT` and
`MIDISND1.DAT` and nothing else — every video set is Disk 2. And it takes
command-line switches, which is what made the sound arm above a one-word test:
video `vga mcga tga ega hga herc cga`, sound `stdsnd adlib covox gblast ibmg
sblast tandy`, plus `bypass` and `megahit`.

## 44. A WHEEL mouse can never win the packet contest — its fourth byte broke the run (FIXED: SPEC.md 9.5.4, and `MOU_IDMAX` on the way: SPEC.md 9.4.1.1)

Reported on a **100 MHz Pentium**. The mouse is a PS/2 part with a passive
PS/2-to-serial adapter on it — a "combo" or "hybrid" mouse, which chooses its
protocol at power-up. os8088 does not find it. A plain serial mouse on the
same machine is found and works.

**The reporter's own workaround is the finding, and it is worth more than the
symptom:**

> "If I plug in that [plain serial] mouse first and then plug in the hybrid
> mouse later, the hybrid mouse does work in that case."

So the part is not broken, the adapter is not miswired, and the port is fine.
What differs is the STATE OF THE PORT the mouse is plugged into. A port the
kernel has settled — `mou_lockon` has run, `[mou_seen]` = 1, `[mou_hpst]` = 2 —
differs from a port it is still hunting on in exactly three ways (SPEC.md
9.4.6.5 enumerates them and the round below does each in turn):

1. **DTR/RTS are up and STAY up.** Until a packet arrives, `mou_hotplug`
   power-cycles every port every `MOU_REPOLL` — §9.4.1's own arithmetic is
   **12 ticks of every 58 with the mouse dead**, for ever. A part that needs
   more than the ~2.85 s of stable power each cycle leaves it to finish
   powering up and choosing a protocol is reset before it can ever speak.
   **This is the candidate the report fits best**, because the workaround
   removes it completely.
2. **The low hold is `MOU_RSTLOW`, ~165 ms** — a constant sized for the period
   parts §9.4 names, not for a part that makes a mode decision at power-up.
3. **The contest is over.** A settled port needs no packets; an unsettled one
   on a two-port machine owes `MOU_LOCKN` = 8 clean ones in a row, and every
   reset edge calls `mou_newround` and throws the run away.

**Not yet ruled out, and only the machine can say**: that the part chooses
**PS/2 mode** and drives the serial RX line not at all. Nothing on a UART can
tell that from a dead mouse — SPEC.md 9.4.6.5's `msr` column is the only hint,
and it is a hint.

### 44.1 What was built for it, and why the old table could not answer

`make MOUDIAG=1` was the obvious instrument and **it would have said nothing
loudly**: every row of it is about the identify window, which is 1.2 s into a
boot and never runs again, and `idn 00 / b0 00 / ident 0` on both ports is
exactly what it prints for a machine with no mouse plugged in at all.

SPEC.md 9.4.6.5 adds the half that is about the WIRE and the rest of the
session — `rx`, `err`, `msr`/`mcr` read live, the last four bytes and `dt`,
the ticks from our own rising edge to the port's first byte — plus a **round**
that removes the three differences above one at a time, 15 s each, and freezes
the moment a packet arrives so the phase left on the glass is the verdict.

**`rx` is the fork the whole report turns on.** 0000 on both ports after a
full round says the mouse has never put a byte on the wire and the fault is
electrical or is the part's own mode choice; anything else says it talks and
this kernel does not believe it, which is a different investigation with a
different fix.

### 44.2 The trap this must not fall into

`mdb_pin` raises DTR/RTS through the poller's own state 3 and arms the drain
exactly as `.low` does, so **a phase change can never strand DTR low**. That is
§9.4's trap in the one shape that would leave the reporter worse off than the
bug they reported: a mouse unpowered for the session rather than merely
unfound.

### 44.3 DIAGNOSED — one photograph, and it is the documented degradation

`MOUROUND=1`'s panel came back off the reporter's machine and named the cause
outright. **SPEC.md 9.4.1.1 is the reading**; the short form is that the mouse
is on **COM2**, it answers our rising edge with **`'M'`**, and it then sends
**69 bytes** where `MOU_IDMAX` was **8** — so `mou_idjudge` threw out a mouse
that had already passed rule 2, `[mou_idany]` stayed 0, and `mou_hotplug`
power-cycled it every `MOU_REPOLL` for the whole session (`cyc 000A` — ten
edges by the time of the photograph).

**It was written down as acceptable before it was a bug.** SPEC.md 9.4.1 said
in as many words: *"a mouse whose burst is longer than `MOU_IDMAX` (a verbose
PnP ID) fails rule 3 and gets exactly today's behaviour — no stand-down, no
threshold drop."* The degradation had a name, a mechanism and a predicted
symptom, and none of that made it visible until a panel printed `idn 45`.

**What made the photograph conclusive was that its numbers check each other.**
69 bytes at 1200 7N1 is 9.42 ticks of line time, and the panel's own `last`
column independently put the final byte at tick 10 — so the count is real
bytes at the programmed rate, which `err 00` over all 667 then confirms from
the UART's own error bits. Neither figure alone would have carried it.

**And the instrument found a defect nobody was hunting**: `MOU_DRAINT` was 9
ticks against that 9.42-tick burst, so the drain ceiling expired before the ID
finished and its last ~3 bytes reached the packet decoder as fake motion.
Both constants are now cut from one quantity - the line time of `MOU_IDMAX`
bytes - so they cannot drift apart again.

**Still open**: whether this part streams at all once the resets stop. The
round pinned DTR/RTS for 138 seconds with `[mou_need]` at 1 and saw no byte
(`dt FFFF`, cursor still homed), but it is not known whether the mouse was
moved in that window. `rx` on row 2 answers it in one number.

### 44.4 …and the SECOND photograph, which is the actual defect

The `MOU_IDMAX` build went back and the reporter moved the mouse. **It still
did not work — and the panel said why in one column.**

```
row  base  idn  b0   last   idt  nd  run      row   rx   err msr mcr   b0 b1 b2 b3    dt
  0  03F8   00  00   FFFF    0    8   0         0  0000   00  00  0B   00 00 00 00  FFFF
  2  02F8   45  4D   000A    1    8   0         2  00A9   00  20  0B   00 00 3F 43  0000
idany 1  port 0  seen 0  hpst 0   cyc 0000      win open 0003  used 000E of 0013
```

**9.4.1.1's fix worked exactly as designed** — `idt 1`, `idany 1`, `hpst 0`,
`cyc 0000`: the port identified, the poller never fired once, and the window
closed early at 14 ticks against the ceiling's 19. **And the mouse was never
the problem**: `rx 00A9` is 169 bytes against the boot burst's 69, so **100
bytes arrived while the reporter moved it**. It streams perfectly.

**The last four bytes are the whole answer.** Newest first they read
`00 00 3F 43`, so in arrival order: `43 3F 00 00`.

| byte | | |
|---|---|---|
| `43` | `0100 0011` | bit 6 **set** — a packet header. Buttons up, Y high 00, X high 11 |
| `3F` | `0011 1111` | bit 6 clear — X low = 63. With the header, **dx = -1** |
| `00` | | bit 6 clear — Y low = 0, **dy = 0**. A complete, perfect Microsoft packet |
| `00` | | bit 6 clear — **A FOURTH BYTE.** Wheel delta 0, middle button up |

It is an **IntelliMouse-compatible wheel mouse**: four bytes to a packet, the
fourth with bit 6 clear like the two before it. `mou_byte` returned to phase 0
at the third byte, so the fourth fell through `.chk2` to *"a byte with bit 6
clear arriving between packets is a thing the protocol cannot produce"* and
**zeroed `[mou_run]`. Every packet.** The run could never exceed 1, `[mou_need]`
was `MOU_LOCKN` = 8 on this two-port machine, and **the contest was unwinnable
by construction** — 100 bytes of flawless mouse data discarded as fast as it
arrived. `run 0` is in *both* photographs and neither time did it mean
"nothing arrived".

**And it is exactly why the hot-plug workaround works.** With the port already
settled `mou_claim` returns at its first compare, the run is never read again,
and the fourth byte costs nothing. Nothing about the wheel mouse changes when
you swap it in — what changes is whether the run still matters.

**SPEC.md 9.5.4 is the fix**: a fourth phase, so the byte is recognised by
position and consumed without breaking the run. Verified by injecting the
reporter's own four bytes into `mou_byte` **in the guest** — five packets take
`[mou_run]` to 5 where the kernel before it capped at 1; a plain three-byte
mouse is unchanged at 5; and a genuine stray byte after the wheel byte still
zeroes the run, so the rule it relaxes survives.

**The near miss worth recording**: raising `MOU_IDSTRICT` was considered and
declined in 9.4.1.1 on the grounds that the reporter needed nothing from it.
That reasoning was wrong — it assumed the run could accumulate — but the
*decision* was right for a reason it did not know: dropping `[mou_need]` to 1
makes one packet enough, so it would have **masked this defect rather than
fixed it**, and left every one-port machine with a wheel mouse still broken.

## 45. A live DOS hibernate restore freezes for ever on an 8088 (FIXED — `kd_stageseg` could never answer B000: SPEC.md §96.49.2)

**Reported off the fork owner's own 86Box `pc5150` profile** — an IBM PC 5150,
4.77 MHz 8088, 256KB + a 384KB SixPakPlus, **Hercules**, serial mouse, an
ST-225 on a real ST11M. Boot clean, mount the hard disk, run Prince of Persia
off a 720KB floppy under §96's whole-machine arm, quit with Ctrl-Q. The
machine stops on

```
os8088: putting the session back...
```

and never moves again. It is not frozen in the ordinary sense on the way in —
the reporter could type in the DOS window throughout the session — and normal
hibernation, on the same machine, resumed fine.

**THE FIX IS ONE LINE MOVED AND IT COSTS NOTHING.** `kd_stageseg` reads the
BDA's video mode into AL and then loaded `AX` with 0xB800 *before* testing it,
so `cmp al, 7` compared the constant's own low byte, was never equal, and the
`mov ax, 0xB000` under it was unreachable code. Every mono machine staged
§87.5's resume stub into B800 — which on a Hercules primary is not decoded at
all — and then far-jumped into it. SPEC.md §96.49.2 is the entry.

### 45.1 The photograph was the diagnosis, and the blank rows were the finding

One screenshot came back: the message on row 2 of an otherwise **clean**
screen. That is the whole answer and it took a while to read. `kd_resume`
`rep movsb`'s ~440 bytes of stub to **offset 0** of the staging segment
immediately after printing that line, so rows 0 and 1 of the visible page
*must* be garbled if the copy landed where the machine can see it. They were
empty. The copy went somewhere that is not the screen.

The message itself renders because `kd_puts` is the ROM's teletype and the ROM
resolves the segment from the same BDA byte — correctly. So the two readers of
one byte disagreed, and only one of them was wrong.

### 45.2 Three things were suspected and none of them was it

The reporter's own framing was *"no idea if it was this change, or the size
changes, or a merge or something older"*, and a two-point bisect settled it
before any of it was read: **build 576** (both of §9.4.1.1/§9.5.4's mouse
fixes, no size pass) and **build 574** (neither, no size pass) **both froze**.
Prince of Persia is not in it either — `tests/kdreturn.py` reproduces the
freeze with `DOSHELLO.COM`, a 40-line `.COM` that prints and exits.

What made it look new is that it is not: the reporter had been testing the
286 and 386 profiles for a cycle, and **both are colour machines**, where
B800 is the right answer by accident.

### 45.3 It was a hole in the MACHINE LIST, not in the rows

A hibernation needs a fixed disk (`hb_pick` is the predicate on both sides)
and the adapter picks the staging segment — so the two have to be on **one**
machine before that line runs at all. Every MartyPC profile in this tree with
an `[machine.hdc]` was a CGA or a VGA. `kdreturn`, `kdreturnf`, `hibernate`
and `mouresume` all drive this exact path, all four were green, and all four
were staging at B800 where B800 is right.

`os8088_5150_herc_hdd_gla` (and its IBM twin `os8088_5150_herc_hdd`) is that
hole closed. It went red on its first run, with the reporter's screen.

### 45.4 `DOSRMARK=1` is what should have been reachable for

The resume is the one path here that nothing can watch — no kernel, no task,
no debugger hook — so every stage of it looks the same from outside and the
investigation was arithmetic against a still photograph. SPEC.md §96.49.3 is
the knob that ends that: an info line with every number the far jump depends
on, `stg` first, and then one character per stage of the stub onto row 7 of
whatever page it is standing in. On this defect the first field of the first
line is the answer.

### 45.5 The other half of the hole, measured rather than argued

The ORDINARY resume had never run on a mono machine either, for the same
reason: `tests/hibernate.py` was `os8088_xt_hdd`. That route is the one that
*cannot* have this defect — `hbm_stageseg` compares a byte in memory
(`[vid_kind]`) where `kd_stageseg` held its answer in AL — but that is a claim
about the source, and the point of the machine list is that claims about the
source were what everyone had. It is green: **29 checks on
`os8088_5150_herc_hdd_gla`, the same 29 its CGA twin passes**, and `hibernatem`
keeps it that way.

## 46. Microsoft Works: `Too many files open`, with one file open (FIXED — `CON` was resolved through the directory: SPEC.md §96.11.7)

**The first program anyone ran on this DOS from outside the project**, and the
first report from upstream. An IBM PC 5150 on the fork owner's `pc5150`
profile — 4.77 MHz 8088, Hercules, Sound Blaster — with Microsoft Works 1.00
(`WORKS.EXE`, 313,702 bytes) on a 360KB floppy in B:. Works **launches and
draws its splash screen**, then puts up

```
                          FILE ERROR
                         B:\WORKS.INI
                     Too many files open.
                            <  OK  >
```

The handle table had **one slot of eight in use** at that moment — `WORKS.EXE`
itself — and **our DOS never returns error 4 at all** on that path: `.fmany`
is reachable only from `dos_fh_new` refusing a full table. So the message was
about a condition nothing had reported, and `DOS_NFH` was never the question.

**Only a reference trace could have found it** (docs/DOS-DEBUGGING.md's whole
premise: our side looked right, and it was right). Traced under this DOS and
under a real IBM DOS 3.30 on the same disk, one call site diverges:

| | | |
|---|---|---|
| `os8088 43` | `AH=3D AL=02 → 0002 CF` | `@+0BD1:082A` |
| `dos 41` | `AH=3D AL=02 → 0007 ok` | the same site |
| `dos 42` | `AH=3D AL=02 → 0008 ok` | …and again |
| `dos 43` | `AH=3D AL=02 → 0009 ok` | …and again |
| `dos 44` | `AH=3D AL=02 → 0004 CF` | **DOS itself answers 4** |
| `dos 45` | `AH=3E close BX=0007` | and Works hands them all back |

The name is **`CON`**. Works opens the console over and over at one site until
DOS refuses, to count how many handles it has left, then closes them. Under
DOS it counts three. Under us the first open answered *file not found* —
because our DOS resolves every name through the directory and `CON` is not a
file — so it counted **zero**, and every open it wanted after that it refused
by itself. The error text is Works being right about what we told it.

**THE FIX IS THAT A DEVICE IS NOT A FILE NAME** (SPEC.md §96.11.7). `AH=3Dh`
tests `CON`/`NUL`/`PRN`/`AUX` before the directory and hands out a real slot
marked `FHF_DEV`; reads answer end of file, `CON` writes take the teletype,
and the other three accept their bytes and write none. **A real slot is the
requirement and not a detail**: answering with one of the five standard
handles would give the counting loop the same number for ever and it would
never end.

The same trace named two more, both refusals DOS does not make: **`AH=44h
AL=08h`** — is this drive removable — which is the *first* differing answer
of the run (§96.22.2), and **`AH=0Dh`**, disk reset (§96.11.8).

**What it cost was a kilobyte of the DOS core**, on the owner's call —
*"raise the image by a kb for now, and we will optimize afterwards. Working
at all is most important."* `CORE_MAX` had 30 bytes of slack and the device
path is 192; `KD_IMG_KB` goes with it, so it is also a kilobyte off the DOS
program on the shut-down arm. Task #27 is where both come back.
`tests/dostrap/condev.asm` and the `dosdev` row are the gate, and they assert
the property the loop rests on — **two opens, two different handles** — and
not merely that `CON` opens.

## 47. Microsoft Works: `Cannot write file`, on a floppy with 42 free clusters (FIXED — two defects, and the second one shipped the day before: SPEC.md §96.11.6.3, §96.11.10)

The same 5150, the same Works 1.00, one error behind the last. With §96.11.7's
`CON` fix in, Works reaches its New dialog and its word processor. Type
something, `Alt`, `File`, `Save As`, take the default name, and:

```
                          FILE ERROR
                          B:\WORD1.WPS
                      Cannot write file.
                            <  OK  >
```

Choosing another drive fails the same way. The disk has **42 free clusters**.

**IT IS TWO DEFECTS AND ONE MASKS THE OTHER.** Works's Save As is one shape,
and it is the shape of every format whose header depends on its body:

```
3C02 create WORD1.WPS      -> handle 6
4202 seek END              -> 0
4200 seek to 0180          -> 0180      the file is still EMPTY
40   write 011D bytes      -> ax=0005 CF=1     <-- the error the user saw
4200 seek to 0             -> 0
40   write 0180 bytes      -> 0180              the header it left room for
3E   close                 -> 0
```

**One**: `.fwrite`'s append-only guard was `jne .fhacc` twice, which is not an
ordering test at all — it refused a write *past* the end in exactly the same
breath as one *behind* it, and those are opposite cases. Behind is §96.11.2's
real refusal; past is a **gap**, which `dos_fh_wiloop`'s `.ihole` already lays.
Three answers now, on an unsigned 32-bit compare.

**Two**: with that fixed, the save *succeeded* — `write 011D -> 011D`,
`write 0180 -> 0180`, `close -> 0`, no dialog — and `WORD1.WPS` came off the
floppy **669 bytes with the right body and a header of 384 zeroes**. Works was
told it wrote 384 bytes and nothing was written. That is §96.11.10: `FHF_DEV`
had been given bit 5, which `FHF_WROTE` already owned, so the **first `AH=40h`
on any handle** made that handle read as a character device for ever after —
every later read answering end of file, every later write accepted and
discarded with its full count reported. It went in with entry 46's `CON` work
the day before, seven `equ` lines from the value it collided with, with four
unrelated `DOS_DEV_*` codes sitting in the gap.

**Three things are worth more than the fixes.**

`tests/unit/t_bits.py` (fast tier) now derives every flag family from the
**code that uses it** — a `test`/`or`/`and`/`xor` against a memory field
enrols its constant in that field — so nothing enumerates the 43 families in
this tree and a flag added tomorrow is covered tomorrow. Grouping by name
*prefix* was tried first and reports **81 false positives**.

`os88dosdbg trace --flush-disk` writes B: back before the machine closes. The
instance runs on a private clone and nothing persists it, so a successful save
and a silent no-op look identical on the host — which cost a wrong conclusion
about a fix that worked.

And `tests/dostrap/wrgap.asm`'s step **C2** is what placed the second defect:
it reads the header back on the same handle *before* the close. The source had
been read three times by then and said the write could not be lost.

## 48. Microsoft Works has a mouse and it does nothing (FIXED — it installs an EVENT HANDLER and never polls: SPEC.md §96.10.4)

Reported with entry 47 and in the same sentence — *"works is supposed to have
a mouse, and there is none"*. Functions 3, 5, 6 and `0Bh` were all exact
throughout, which is why reading the code found nothing: DOS's `INT 33h`
answers the position and the buttons correctly and always did.

**The `DOSTRACE` histogram (§96.10.3) answered it in one line.** The ring
cannot carry `INT 33h` — every host-side decoder in `tools/os88dosdbg.py`
reads an entry as an `INT 21h` call — so a program that never calls the mouse
and one whose calls are answered wrongly both come back as a trace with no
mouse in it. Thirty-two saturating bytes, one per function, and Works reads:

```
INT 33h: 00h reset/installed? x1, 08h set y range x1,
         0Ah set text cursor x1, 0Ch SET EVENT HANDLER x1
```

Four calls, then nothing. **It never polls function 3.** A DOS that answers
`0Ch` with `not supported` and makes no callbacks has told a program a mouse
exists and then never mentions it again, which a program cannot tell from no
mouse at all.

§96.10.4 is what it takes to make that real on a machine whose kernel owns
both mouse ISRs: chain IRQ0, because every other moment DOS gets control
is the program calling *us* and a program with a handler installed has stopped
calling. 18.2 Hz against a serial mouse's ~40, 398 bytes, and `dosmouevt`
reads `events 000F move 000D press 0001 release 0001`.

**The debugging cost four A/B builds and none of them was the bug.**
`os88mouserel.Rel` paces by FRAMES by default and `m.advance(frames=)` leaves
the emulator **paused**; a test that moves the mouse and does not resume stops
the guest, freezes the BIOS tick at `0040:006C`, and reads exactly like
*moving the mouse hangs the machine*. The callback was removed, then the host
read, then the IRQ0 hook — each one **keeping** the symptom, which is what
should have named the cause several builds sooner. The row uses `pace="wall"`
and its docstring carries the corpse.

## 49. Dual-screen Herc/CGA: leaving DOS's full screen turns the CGA GREEN and flickering (FIXED — the kernel was reading the ROM's ONE mode shadow for a machine with two cards: SPEC.md §39.18.1.1)

Reported off 86Box, an `ibmxt` with a CGA and a Hercules Plus in it and the
**Hercules made primary** in the Control Panel, the dock on bottom/auto and
only `SOUND.DRV` mounted: *"opening dos.o88, pressing alt-enter to go
fullscreen, then exiting fullscreen, with the dos window on the herc primary
display caused the second cga display to turn green and flicker and have
corrupted gfx."*

**Reproduced first try on `os8088_5150_both_gla_mono`**, which is that machine
— a Hercules primary with a CGA beside it — and the mechanism is one byte.
`vid_unblank_kind`'s CGA arm sourced 3D8h from **40:65h, the BIOS's shadow of
the CRT mode register**, and a BIOS keeps exactly one of those: it describes
whichever card the ROM last set a mode on. `fsx_mode(FSXM_TEXT80)` on a
Hercules display is `int 10h AX=0007h`, so the byte the CGA was handed on the
way out was **mode 7's `0x29`** — 80x25 text, video on, **blink on** — written
to a card whose 6845 still carried mode 6's timings.

The three symptoms are three bits of that one byte. The desktop ground is
§39.4's 50% dither, so decoded as character cells every other attribute byte
is `0xAA`: background green, foreground light green, blinking. **66.0% of the
card measured RGB (0,170,0)** and `video(card=1)` read `Mode3TextCo80` where it
had read `Mode6HiResGraphics`. Nothing was wrong with the pixels the kernel
wrote — §53.6's `wm_paint_all` repaints both displays correctly, and after the
fix all 128,000 of them are identical across the round trip.

**Three things it is NOT**, each of which was on the table before the trace:
not the dock (the report mentions it and `fsx_run` drops an open one anyway),
not `SOUND.DRV`, and **not Alt+Enter or DOS** — any BIOS mode set on
any other card of a two-card machine does it, and the blank direction had the
same defect with §64.3's idle blanker as its trigger. So the fix is at the
source of the byte: `[vid_cgamode]`, banked by `vid_setmode` right after the
CGA's own `int 10h AX=0006h`, which is the one instant 40:65h is known to
describe that card. It came out **12 bytes on kern_big and 5 on kern_small**,
because reading a kernel byte needs no `ES`.

`tests/dispfsxcga.py` is the gate and it was **verified to fail** against the
kernel before the fix — leg 3 reads `Mode3TextCo80`, leg 4 counts 115,010 of
128,000 pixels changed — while its leg 2 asserts that the ROM really does move
40:65h, so the row cannot pass vacuously on a BIOS that does not.

## 50. ...and the REVERSE: DOS full screen on the CGA corrupts the HERCULES (FIXED — `vid_text` never got §39.19.4's `vid_cga_equip`: SPEC.md §39.19.4.1)

Entry 49's mirror, same machine, reported the next morning: *"Move the dos
window over to cga (it won't fully fit because of wm_snap). Go fullscreen.
Return. The herc screen is corrupted, the CGA screen is fine."* The photograph
is the desktop sheared — the menu bar squeezed along the top, the dither
repeating — which is a framebuffer scanned on the wrong timings and not
anything drawn wrongly.

**It is the EQUIPMENT FLAG, where 49 was the mode shadow.** §39.19.4 already
knows that the PC/XT ROM's mode set is equipment-driven: with `40:10` bits 5:4
saying `11b` it forces mode 7 and the 3B4h CRTC *whatever mode was asked for*.
`vid_setmode` was fixed by moving `vid_cga_equip` above its `VID_CGA` test.
**`vid_text` has the identical arm and never got the call** — and an fsx
bracket is what reaches it, because `fsx_mode` on the second display sets
`[vid_kind] = VID_CGA` while the desktop's primary, and so `40:10`, is still
the Hercules. So `int 10h AX=0003h` retimed the **Hercules** for 80x25 MDA
text over its own graphics framebuffer, and the CGA was never touched.

Nothing puts it back, and every step on the way out is individually correct:
`fsx_restore`'s `vid_setmode` runs before `vid_fsx_leave`, so it sets the
*bracket's* display's mode; `vid_fsx_leave` republishes geometry and sets no
mode by design (§39.18.1); and `vid_unblank_kind` writes 3B8h = 0x0A, which
puts the graphics bit back over a 6845 still timed for text.

**THE BYTE EVERYONE WOULD HAVE WATCHED CANNOT SEE THIS.** IBM's mode-register
table gives **mode 3 and mode 7 the same value, `0x29`**, so 40:65h reads
identically whether the ROM honoured the request or forced it — and entry 49's
gate watches exactly that byte. The mono card's own RASTER is the
discriminator: 912 wide with its graphics timings, **882** once the ROM has
retimed it. Measured on `os8088_5150_both_gla_mono`, which is this machine.

**Three things were broken and the report names one.** The Hercules was 134,951
of 252,000 pixels wrong afterwards (1,322 now, and those are the clock, the
pointer and the straddling window's own console). **The FULL SCREEN was also
broken, on the monitor the app was on** — the CGA kept its 640x200 bitmap while
§96.33's teletype wrote character cells into `B8000`, so it showed 20,320
coloured pixels where an 80x25 text screen belongs; it is black-and-white text
now. And `40:10` was left claiming a colour primary for the rest of the
session, which is the flag §39.20's Restart reads.

**The flag must NOT be restored by `vid_text`**: DOS writes through the
ROM's own teletype while it is full screen and the ROM picks the card off that
same flag, so putting it back early would send the program's output to the
monitor it is not on. `vid_fsx_leave` is where it belongs — `vid_disp_init`'s
extend arm already writes that exact `vid_kind` / `vid_apply` / `vid_equip`
sequence.

**A THIRD SITE had the same missing line**: `fsx_setbios`, the `int 10h AH=00h`
behind `fsx_mode`'s plain-BIOS rows, so TANK's `FSXM_CGA320` (§85.3) and Mode
X carry this defect on the same machine. It is fixed by inspection against the
mechanism measured twice here — the ROM forces before it looks at which mode
was asked for, which is why §39.19.4 caught mode 12h and this caught mode 3 —
and what would exercise it is TANK launched from a Disk window already on the
second display.

**3 bytes each, 9 on kern_big and 6 on kern_small**, no rung crossed.
`tests/dispfsxherc.py` is the gate and goes red on four of its five legs
without the fix.

**And it cost two INSTRUMENT findings, both now in docs/MARTYPC-DEBUG.md.**
MartyPC's `fbuf` on a SECONDARY card in a graphics mode is not faithful — the
CGA's memory here is a perfect 50% dither, 8,000 bytes of `0xAA` and 8,000 of
`0x55`, and the rendered frame has black bands and a solid blue block in it —
so entry 49's gate reads the framebuffer BYTES and this one reads the
rasterisation, because this defect never touches a byte and that one leaves
every byte perfect. And a `settle` after a bracket returns **mid-repaint**:
`[fsx_cur]` is cleared before `wm_paint_all` runs and the cards are lit after
it, so the first capture differed from the next by ~4,500 pixels on an idle
box. Both rows converge now instead of trusting one settle.

## 51. CLEAR SKIES: San Francisco will not fly — the Fly button does nothing at all (FIXED — the LAST stream in the file can never fill a cluster-rounded read: SPEC.md §88.10.5.4.1)

*"I'm unable to fly in san fran - clicking the fly button does nothing (no
error, but also, no flying)."* Reported off a 286 with a VGA, and **the machine
is incidental**: San Francisco is the last world in the package file, and that
is the whole of it. Reproduced on the first attempt and on the first shot,
under MartyPC — nine locations poked one at a time, eight fly, SFO reports
`cs_wldnow = FF` with nothing loaded at all.

**A CAPACITY IS WHAT YOU ASK FOR AND A STREAM IS WHAT YOU NEED.** `cs_wldget`
asks `OSAPI_FILE_READ_AT` for the head slack plus the stream **rounded up to
whole clusters**, because §20.14.3 wants a cluster multiple for the capacity as
well as the offset — and then it checked the *delivered* count against that
same rounded number. Every stream but the last has more file behind it, so the
read fills the capacity and the check passes by accident. The last one ends at
EOF and never can.

Measured on the shipped package, 45,255 bytes, the ninth stream at sector 86
and 1,223 bytes long — `44,032 + 1,223` is **exactly** the file's length:

| stream | needs | capacity asked | file has after the base | |
|---|---:|---:|---:|---|
| `csw7` Rio | 1,247 | 1,536 | 2,759 | ok |
| **`csw8` San Francisco** | **1,223** | **1,536** | **1,223** | **refused** |

At a 1,024-byte cluster the capacity is 2,048 and the shortfall is larger, so
**every geometry this ships on fails identically** and no other location does.
`cs_wldpick` returns `CF=1`, `[cs_wldnow]` stays `0FFh`, and `cs_cmd_fly`'s
`jc .out` makes the button a no-op — which is §88.10.5.4's symptom exactly,
reached through the *other* check in the same routine. Both are one mistake in
one shape: **a size handed to a kernel call that verifies it, taken from the
room rather than from the thing.**

**`apps/os88partsbody.inc` already had it right.** `op_load`'s chunk loop
carries `[op_want]` — *"how much of what MUST arrive just did"* — and refuses
on that, so the shared parts reader was never wrong and this is what the
package's own hand-rolled copy of that read lost. Six bytes of the package
image, nothing resident, and `build/skies.o88` is the same 45,255 bytes.

**WHY IT SHIPPED IS THE PART WORTH KEEPING: no row ever flew it.**
`skieswater` visits LBG, LCY and JFK, `skiesgeom` both Paris runways, and every
other skies row takes the default location — so of nine places the suite flew
five, and the one it never picked is the one that was broken.
`tests/skiesworlds.py` flies **all nine** now, one independent full load each
(`[cs_wldnow]` forced to `0FFh` first, so nothing passes on its predecessor's
world), and asserts the world that ARRIVED rather than that the screen changed
— because a silent load failure takes no mode, so there are no pixels to ask
about. Verified to fail on SFO alone against the package before the fix.

## 52. Microsoft Works: `Directory not found` when you pick another drive in Save As (FIXED — `AH=43h` was a FILE lookup, and a root parses to no file name at all: SPEC.md §96.12.4)

Reported the same day as 47 and 48 and, like them, described from the glass:
*"switching to another drive (Directory not Found)"*, then, asked how:
*"I tabbed over to the directory browser and tried to select A: or D:. It
correctly lists the drives we gave it, but trying to switch to one is what
gives the error."*

**The drive switch works and always did.** The trace shows `AH=0Eh` select
A:, `AH=19h` answering `AL=00`, and `AH=0Eh` back to B: — all of it before
anything fails. The refusal is the call *after* them: `AH=43h AL=00h`, which
Works uses to ask *"is this directory there?"* before it writes, answering
`CF=1 AX=0002`.

`.att_get` resolved every name through `dos_fh_stat` — the **file** lookup
`AH=3Dh` opens through (§96.11) — so a name that is a folder found nothing.
Not just the drive's root: **every directory on every disk read as missing**,
which nothing had noticed because nothing else in the tree had asked.

**The root is the sharper half and is why the name recorder had to be
widened.** `A:\` parses to a drive and *no 8.3 name at all*, so the lookup
was for the empty string — and the twelve-slot recorder §96.11.7 had left in
place was full of `CON` long before the interesting name arrived (a program
opens `CON` eight times). At 48 slots the name came back **empty**, which is
the whole diagnosis in one field.

`dos_att_isdir` is `dos_cd_go`'s own `.named` scan with the walk taken out,
and the root needs no scan at all — an empty name *is* the directory we
stand in.

**IBM DOS 3.30 is the specification and `tests/dostrap/attrdir.asm` runs
under both machines unchanged** (docs/DOS-DEBUGGING.md): it answers `\` and
`A:\` with `CF=0 CX=0074`, a subdirectory `0010`, a file `0020`, and only a
missing name `CF=1 AX=0002`. We answer `0010` for the two roots deliberately
— `0074` is bits DOS never set, a root having no directory entry to read them
from, and what every caller tests is `CF` and bit 4. **The probe prints
`ATTRDIR PASS` on both machines**, which is what says the assertion is not
one only this DOS could satisfy.

**The gate's own first version was the near-miss worth keeping.** `ask`
pushed `AX` and `CX` and then did `or bl, bl` between the `int 21h` and the
`jc` — so the judgement read *its own* flag, not DOS's. It printed `FAIL`
beside five correct answers, and the same defect would later have printed
`PASS` beside five wrong ones. The carry is banked into a byte by a `mov`
now, `mov` being the one instruction there that writes no flags.

## 53. Microsoft Works has a mouse, it works, and there is nothing to see (FIXED — in DOS the DRIVER draws the pointer: SPEC.md §96.10.5)

The third of the Works reports and the only one where **the reporter brought
the diagnosis**: *"Apparently we are expected to draw the cursor — including
in text mode, which we never had to do before in our os — unless the program
tells us somehow that it is taking over drawing the cursor itself."* That is
exactly right, and it is the one part of `INT 33h` this DOS had answered with
a shrug: `01h` and `02h` were both `.none`, on the reasoning that the kernel
owns the pointer.

**The reasoning is right in the windowed host and wrong under `kern_dos`**,
where the program owns every pixel and the kernel is not running at all.
There is no compositor and no arrow the machine keeps: `01h` means *put a
cursor on the screen and keep it under the mouse*, and if the driver does not,
nothing does.

It is also the report that came with its own **correction**, and the
correction is the more useful half: *"I went fully into a document and it DOES
work — still no visible cursor of course cause we don't draw one, but if I
push it up to the top and click I can open menus with it."* §96.10.4's event
handler was working the whole time; what was missing was only the drawing.

**The reference is what specified it.** Works under IBM DOS 3.30 with CTMOUSE
loaded (docs/DOS-DEBUGGING.md), read off §96.10.3's histogram:

```
00 0A 0C 08 0A 0A 01 03 02 01 03 02 01 03 02 ...   (x25)
0Ah x3: kind=0000, first 77FF/7700, last 80FF/F000
```

Three things fall out and each decided something. `kind=0` is the **software**
cursor, so the whole drawing rule is `(cell AND screen_mask) XOR cursor_mask`
and there is no shape to draw. The masks are asked for **three times with two
different values**, so they are *state* — a hard-coded `77FF`/`7700` would
draw the wrong cursor for most of a session. And `01 03 02` is show / ask /
hide: **Works takes the cursor off before it draws its own screen**, which is
what a well-behaved DOS application does and is why §96.10.5.3's guard is a
guard rather than the main mechanism.

**`DHK_TXT` is how "`kern_dos` only" is spelled.** The core is assembled once
and joined to either host, so it cannot be an `%ifdef`: `kdentry.inc` fills
the hook and `dos_hk_bind` does not, and in the window the cell stays the zero
a `.bss` arrives as. `tests/kdmcur.py` asserts **both** arms, because a row
that only ran arm 3 would pass just as happily with a DOS that scribbled on
the desktop.

Measured: `doscore.bin` **15,475 → 15,759** (+284, 113 bytes of `CORE_MAX`
left), `kerndos.bin` +52, `DOS.O88` +254 packed. Nothing resident on a machine
that is not running a DOS program.

**The debugging cost one wasted arm and it was the harness's own.** The first
gate ran only `ui.path("B:/MCURSOR.COM")` — which is the *windowed* DOS — and
reported the cursor absent, correctly and uselessly. Reaching arm 3 is
`tests/kdmouse.py`'s sequence: open `DOS.O88` itself, pick the Memory arm,
then name the program. And the probe's own labels had no trailing space, so
`C remasked0741` split as one token and the harness read the label as the
cell — a parse that says *the cursor was drawn* about a machine where it was
not.

## 54. Microsoft Works has a mouse, the buttons work, and the cursor is invisible (FIXED — we answered `08h` with a zero and Works reads that as `no mouse`: SPEC.md §96.10.6)

The fourth Works report and the one that took three attempts, so the failures
are worth as much as the fix.

*"Mouse: Still no cursor. I can still open the menus with it, its just still
invisible."* — and then, asked which arm: *"I tested BOTH under kern dos, and
inside the OS. No cursor in either."*

**It is one instruction of Works's, and it is not a drawing bug at all.**
Disassembled out of `WORKS.EXE` (the mouse module is at file offset
`0x4BE90`, found by `mov ah,35h / mov al,33h` at `0x4C00C`):

```
0004C00C  mov ah,0x35 ; mov al,0x33 ; int 0x21   ; get the INT 33h vector
0004C012  mov ax,es ; or ax,bx ; jz 0xc051       ; 0000:0000 -> no mouse
0004C018  xor ax,ax ; int 0x33                   ; fn 00h reset
0004C01C  or ax,ax  ; jz 0xc051                  ; AX=0 -> no mouse
          ... fn 0Ah 77FF/7700, fn 0Ch handler 0E7:0CEA mask 1F ...
0004C04C  mov ax,0x8 ; int 0x33                  ; fn 08h SET Y RANGE
0004C051  mov [0x98ca],al                        ; *** mouse-present flag ***
```

**Works stores `AL` after function `08h`, which documents no return value.**
A real driver never writes `AX` there, so CTMOUSE comes back with `AX = 8`.
Our dispatcher had no `08h` arm, so the call fell through to an exit that did
`xor ax, ax` under a comment reading *"INT 33h's not supported"* — and `INT
33h` has no such convention. We handed Works a zero at the end of an init
sequence every call of which we had answered correctly.

**It presents as HALF a working mouse**, which is why two rounds of looking at
the drawing code found nothing: the handler installed at `0Ch` is still hooked
and still called, so the buttons work and the menus open, while the program
never asks for a cursor (`01h`) and never polls the position (`03h`).

**Three method failures, and each cost a round.**

1. **The gate was written to the mechanism and not to the application.**
   `MCURSOR.COM` calls `01h` and then holds still — the two things Works does
   not do — so it proved the drawing and could not see the ABI. A probe the
   author writes to exercise their own feature agrees with it by
   construction.
2. **A negative control can encode the wrong premise as a requirement.**
   §96.10.5.1 first refused `DHK_TXT` to the windowed host, and
   `tests/kdmcur.py`'s window arm *asserted* that nothing is drawn there. It
   passed for the same wrong reason the code was wrong. That refusal is
   corrected in the same commit: `dos_fsx_main` puts every DOS program inside
   an `FSXM_TEXT80` bracket, so the window has a text screen for the whole of
   a program's life — and the BDA would have been the wrong source for it,
   `OSAPI_FSX_CAPS` answering the display's own kind off the primary
   (§53.7.1).
3. **`os88dosdbg diff` could not align these two runs at all**, and its
   premise is why: Works executes from dynamically-placed overlays, so
   `CS − PSP` is not stable between machines the way docs/DOS-DEBUGGING.md
   assumes. The IPs matched exactly (`0398`, `0404`, `063C`, `0610`) while the
   segment bases differed (`636F` against `8D7E`). Aligning on `(function,
   IP)` alone found the divergence in one pass.

**And two red herrings, both plausible and both wrong**, recorded because the
next reader will find them too. The reference makes a `SET vector 0Ch` that we
do not — `IRQ4`, the serial mouse's line — but its `CS` is *below* the
program's PSP, so it is CTMOUSE re-hooking its own IRQ inside the `00h` reset,
not a decision of Works's. And the two sides disagree about how many file
handles a program may have (ours grants five more before error 4, DOS two),
which is real and is not this.

The vector's ADDRESS was the other suspect and is also not it: ours is at
575.0 KB where a TSR sits at 52.5 KB, below the program — a genuine
difference, and Works never looks at it beyond the `or ax,bx` test for
`0000:0000`.

## 55. Microsoft Works: the cursor is there, but not over the startup dialog, and not after a redraw (NOT OURS — CuteMouse answers identically: SPEC.md §96.10.5.4)

The fifth Works report and the one with no fix in it, which is the finding.

*"I have a cursor in works! Same issue ctmouse has — which means its probably
a works itself issue — the cursor does not invert or display at all over open
'dialogs' like the one that opens when you first open the program. Also, I
cannot replicate the stationary cursor issue, so likely works does not redraw
in this condition? You might have to make a custom program to test that."*

Two observations, and **the reporter had already done the hard half of both**
by running CTMOUSE beside our DOS on the same machine. That is the control
this whole section of the tree is built on (docs/DOS-DEBUGGING.md), and it is
worth saying plainly: *two independent drivers behaving identically is an
observation about the application, not about either driver.*

### The dialog

Works sets 77FF/7700 and then 80FF/F000 twice more (§96.10.5, measured off
`WORKS.EXE`). The second pair is `(cell AND 80FF) XOR F000`: it keeps the
character and the blink bit, clears every colour bit and forces background
`F`. Over ordinary grey-on-black text that is a bright block and obvious; over
a dialog already drawn black-on-white (`70`) it produces `F0` — the same
black on white, one intensity bit brighter. On a CGA that is close to
invisible, and it is Works's own choice of mask, applied faithfully. CTMOUSE
draws the same nothing for the same reason.

### The redraw, which was investigated as OURS and is not

The second half looked like a real defect of ours and was written up as one: a
software text cursor is an attribute flipped into a cell the driver does not
own, and it gets **no notification** when the application stores over that
cell. `dos_m33_paint` returns early whenever the pointer has not changed
cell, so a program that redraws under a hand holding still takes the cursor
with it and does not get it back until the pointer moves.

`tests/dostrap/mredraw.asm` was written to prove exactly that, and it did:

```
A drawn     7041 want 7041 ok
B redrawn   1E2A want 612A BAD          <- the predicted defect
C restored  1E2A want 1E2A ok
D unmoved   0000 want 0000 ok
```

**Then the same `.COM` was run under IBM DOS 3.30 with CuteMouse 1.9.1 on the
same machine, and it answered all four identically.** A serial mouse that is
not moving raises no interrupt, so a driver whose repaint hangs off its own
IRQ has nothing to repaint from, and neither driver hooks the tick for it.

So there is no fix and the early return stays. `tests/kdmredraw.py` asserts
the **parity** instead — a compatibility ratchet, red if this DOS ever starts
repainting where CuteMouse does not. It was verified to fail by building the
seventeen-byte guarded re-save that would have been the fix, which takes B to
`612A` and leaves C green: a correct cursor, and a worse DOS.

**The lesson is the order of the two runs.** Our own answer was wrong-looking,
reproducible and fully explained by our own code, and every one of those is
true of the reference too. Four earlier Works defects were found by putting
the same program in front of a real DOS and diffing; this is the first time
that method has said *stop, there is nothing here* — which is worth as much,
and cost about fifteen minutes against the day a "fix" would have taken.

## 56. Battle Chess: it runs, and its own cursor never moves (FIXED, TWICE — the 320x200 window it asks INT 33h for, §96.10.7, and the IRQ4 it takes off us and we never took back, §96.45.4)

Reported off the fork owner's machine, with the game on a fixed disk: *"Battle
chess launches and runs, but the cursor (which looks like a program special
one) does not move."* It is exactly that — the board comes up, the hand
cursor is drawn in the top-left corner, and **0 of 256,000 pixels change**
across forty mouse moves.

**Everything on our side measures correct**, which is why this took the
debugger rather than the source:

| asked | answered |
|---|---|
| `tests/kdmouse.py` on the **same machine** (`os8088_xt_vga_144`) | green — `(0,0)` → `(120,40)`, press and release both seen |
| `kdm_base` / `kdm_line`, read out of `kern_dos` while the board is up | `0x3F8` / `0x10` — COM1, IRQ4, exactly what `mouse_init` settled on |
| `kdm_phase`, `kdm_x`, `kdm_y`, `kdm_b0` across 40 moves | `0`, `0`, `0`, `0` — the ISR's body never runs |
| INT 33h traffic, off `tools/os88intmon.py` | **3,894 calls in 12 guest seconds, every one `AX=0003`, all from one call site** |

So the game asks where the mouse is 325 times a second and is told `(0,0)`
every time, because nothing is accumulating. The IVT says why in one line:

```
IVT int 0Ch -> 1BF7:006D   (kd_mou_isr is 0060:513C)
```

**`int 0Ch` is IRQ4, and it is not ours any more.** Reading the handler off
the running machine gives code that is byte-for-byte the routine at image
offset `0x10CBD` of `CHESS.EXE`:

```
sti / push ds / push ax / push bx / push dx
mov ax,[cs:0xb4] / mov ds,ax
mov bx,[0x88d2]                  ; the game's own receive ring
mov dx,[0x23f2] / mov dl,0xfd    ; LSR
in al,dx / and al,0x0e / or [0xa854],al
mov dl,0xf8 / in al,dx           ; ...AND THE DATA REGISTER
mov [bx],al / inc bx             ; the byte goes in the game's ring
...
mov al,0x20                      ; EOI
```

**It does not chain and it does not ask whether the interrupt was its own** —
it reads the byte and keeps it. So every mouse packet is eaten before
`kd_mou_isr` could have seen one, and `kd_mou_isr` is not called at all.

The installer is at image `0x10C73` and it is the game's **modem link**:

```
mov si,[0x23f0] / shl si,1 / shl si,1 / add si,0x20   ; IRQ n -> vector 8+n
sub ax,ax / mov ds,ax
mov word [si],0x6d / mov [si+2],cs   ; the IVT, written DIRECTLY
mov dl,0xfb / in al,dx / and al,0x7f / out dx,al      ; LCR: clear DLAB
mov dl,0xf9 / mov al,1  / out dx,al                   ; IER = 1
mov dl,0xfc / mov al,8  / out dx,al                   ; MCR = 08h
in al,0x21 / and al,~(1<<irq) / out 0x21,al           ; unmask
```

With `[0x23f0]` = 4 that is `si = 0x30`, vector `0Ch`, and `CS:006D` — the
address we read, to the byte. **`MCR = 08h` is the second kill on its own**:
that is OUT2 with **DTR and RTS off**, and a Microsoft serial mouse is
*powered* by DTR and RTS, so the mouse would fall silent even if the vector
were still ours.

It has exactly **one caller**, at image `0x1D3`, in early start-up between two
`inc word [0x48]` — a stage counter the exit path unwinds (`cmp word [0x48],5
/ jl ... call uninstall`). So the link is armed at launch, unconditionally,
and not from a menu.

### ...AND NONE OF THAT IS THE DEFECT. Read this section and §96.10.7

**The serial code above is the game's MODEM LINK and not its mouse.** The
same `CHESS.EXE`, at file offset `11BEEh`, probes for an INT 33h driver and
prefers it — the vector's segment, then `AX=0` and a non-zero answer, then
`07h`/`08h` for a **0..319 x 0..199** window, then `03h` for ever. The
reference trace says the same thing from outside: `00 07 08 03 03 03…`, 255
position reads.

**We answered `07h` and `08h` as no-ops**, so the first `03h` after them was
answered `x=320` — one past the window the program had set two instructions
earlier. A mode 13h game that indexes anything with that is gone, and this
one is: `cs:ip` walks into low memory (`0000:F2xx`, `SP` odd) and the screen
goes black and stays black.

**Which is why §96.45.3's six bytes looked like the cause and were not.**
With `kdm_x`/`kdm_y` starting at `(0,0)` that first read was accidentally
inside the window, so the game survived it and drew its hand in the corner —
the stuck cursor this entry opened with. Centring the pointer, which is
correct and measured, put the first read OUTSIDE the window and turned a
stuck cursor into a black screen. The A/B is exact:

| build | after Space at the title |
|---|---|
| before §96.45.3 | the board, hand stuck in the top-left corner |
| §96.45.3 | **0 non-black pixels, permanently** |
| §96.10.7 | the board, hand in the MIDDLE — `(320,96)` mapped into the game's own window |

**The rule this cost, and it is entry 55's again one turn further on**: the
withdrawn conclusion below ends by naming `[0x23f2]`/`[0x23f0]` as the thread
to pull. That was a reasonable guess and it was the wrong thread, and what
found the right one was not a better guess — it was disassembling the program
until it was clear which of its two serial paths the reporter's symptom was
even about.

### THE VERDICT BELOW IS WITHDRAWN — read this first

**It works under IBM DOS 3.30 with CuteMouse.** The reporter sent two
screenshots of the game in play with the hand cursor at two different board
squares, and the operating instruction that goes with them: *"the mouse
doesn't activate until you are in game — you have to press space at the title
screen then wait for it to load into the game."*

So the measurement below is not wrong, it is **about the wrong moment**. The
`ref` run drove a blind key script — `Enter`, a click, `Space`, a fixed
wait — and the shot it ended on has a board on it, which was taken as *the
game is up*. It has **no cursor on it at all**, and that was the tell:
CuteMouse was installed and the game was polling function 3 two hundred and
fifty-five times, so if the game had been in play it would have been drawing
a hand somewhere. A program that is still loading draws none. The
os8088 side DID draw one — at the `(0,0)` of §96.45.3 — so the two boards
differed by exactly the cursor, and *that* was read as "neither tracks".

**The rule that was broken is the one entry 55 exists to teach**: a reference
run has to be checked for *whether it reached the state under test* before
its answer counts. A board on the screen was taken for it, and the missing
cursor — the one piece of evidence that said otherwise — was written up as
the finding.

What still stands is everything mechanical: the game's IRQ4 handler at
`1BF7:006D` is real and is byte-for-byte its own `0x10CBD`, the installer at
`0x10C73` is real, and `MCR = 08h` is real. What does **not** follow is the
conclusion, because CuteMouse plainly survives all three. So the question is
now **why the game's serial code collides with our mouse and not with
CuteMouse's** — the leading candidate being which port it picks, since
`[0x23f2]`/`[0x23f0]` are read from memory rather than hard-coded, and a
machine whose BIOS data area advertises its COM ports differently would send
that code at a different UART. That is a measurement nobody has taken yet.

### The reference, which is what makes this NOT OURS — WITHDRAWN, see above

Entry 55's method, and the same answer. `CHESS.EXE` was put in front of a real
**IBM DOS 3.30 with the reporter's own CuteMouse** on COM1
(`os88dosdbg.py ref --pre "B:CTMOUSE"`, machine `os8088_xt_vga_mix` — 360KB
A:, 1.44MB B:, VGA, serial mouse). The game's INT 33h sequence there is
**identical to ours**:

```
00 07 08 03 03 03 03 ...        00h reset x1; 07h set x range 0000..013F x1;
                                08h set y range 0000..00C7 x1; 03h x255
```

and after ten `+16,+10` moves the board is up and **no cursor follows the hand
there either**. Diffed against our own board frame: **476 differing pixels in
the whole 640x400, of which 468 are that one cursor in the corner.** The two
machines draw the same board and neither tracks the mouse.

~~So there is nothing here to fix.~~ **This paragraph is the withdrawn
conclusion and is kept only so the mistake is legible.** It reasoned from a
run that never reached the game, and its own last clause is the thread to
pull: *"the game takes only the port its own `[0x23f2]`/`[0x23f0]` name"* —
which is a fact about what those two words hold on THIS machine, and nobody
read them.

**The one real difference the comparison turned up is where the stuck cursor
sits**, and it is ours: `kern_dos` leaves `kdm_x`/`kdm_y` at the zero their
`.bss` was born with, so INT 33h answers `(0,0)` until the first packet and
the game draws its hand in the corner; CuteMouse leaves the pointer somewhere
the game draws nothing, which is what those 468 pixels are. A real driver's
`AX=0` puts the pointer at the CENTRE of the virtual screen and `kd_mou_start`
puts it at the origin.

### THE TWO WORDS, READ AT LAST — and they say the game takes OUR PORT

The withdrawn conclusion below ends by naming `[0x23f2]`/`[0x23f0]` as the
thread to pull, *"a measurement nobody has taken yet"*. Taken now, **in the
game** rather than before it — Space at the title, the board up, then the
guest read:

```
the game's [23F0h] = 0004 (IRQ)   [23F2h] = 03F8 (port base)
int 0Ch -> 1BF7:006D              (the game's own handler, not kd_mou_isr)
kdm base/line 03F8/10  phase 0  x 320 y 96 b0 0    ...unchanged across a
                                                      full sweep of the mouse
8259 mask AC                      (IRQ4 unmasked)
BDA COM table: 03F8 02F8          (two ports; it picked the first)
```

**Battle Chess takes COM1 and IRQ4, which is the port the pointer is on.** It
writes `int 0Ch` directly, does not chain, and `kdm_phase`/`kdm_x`/`kdm_y`
never move again — so INT 33h answers the reset position for ever and the
hand sits wherever that is. §96.10.7 moved it from the corner to the middle
of the board; it still does not track, and now it is clear that nothing a
driver does can make it, because there are no packets left to deliver.

**IT WAS COM1, AND THAT EXPLANATION WAS WRONG** — which is the shape this
entry keeps making. The guess was that the reporter's mouse must be
somewhere else; their own 86Box config settles it in two lines:

```
mouse_type = msserial
serial2_enabled = 0          <- ONE serial port, and the mouse is on it
```

and CuteMouse's banner there reads `COM1 (03F8h/IRQ4)`. So the game takes the
port on their machine too, and the mouse works anyway.

**WHAT A REAL DRIVER DOES IS TAKE IT BACK** (SPEC.md §96.45.4). Same disk,
same game, IBM DOS 3.30 with CuteMouse 1.9.1 on COM1, read off the machine:

| sampled | `int 0Ch` |
|---|---|
| CuteMouse loaded, before the game | `0C52:023C` — the driver |
| the game's title screen | `1DFC:006D` — **the game** |
| in game, after the mode change | `0C52:023C` — **the driver, back** |

CuteMouse hooks `INT 10h` in its own `AX=0` reset, and the game's switch into
its graphics mode is when it re-initialises — vector, `LCR`, divisor,
`IER = 1`, and a 16-bit `out` to `base+3` leaving **`MCR = 0Fh`**: `DTR` and
`RTS` back on, after the game wrote `08h` and left a Microsoft mouse with no
power. `kern_dos` hooked once at boot and never looked again.

`kd_mou_rearm` is the fix and it lives in `kd_mou_read`, which IS
`DHK_MOUSE` — asked on every `AX=3` and every key poll — so recovery costs no
hook, no core byte and two compares when nothing has been stolen.

**THE COM2 MACHINE IS STILL WORTH HAVING**, and it is what proved the rest of
the chain: with the pointer on a port the game does not want, the hand
tracked — 492 pixels of it, bbox `(320,192)-(639,221)` — where the identical
sweep on COM1 moved **0**. That separated *our INT 33h is wrong* from *our
ISR is not being called*, which is why this entry could be closed at all.

### The reset position, which IS ours and is fixed

**That one IS ours and is now measured and fixed** (SPEC.md §96.45.3).
`build/DOSMOUSE.COM` runs under a real DOS unchanged, so it was simply asked:

```
CuteMouse v1.9.1 alpha 1 [FreeDOS]
Installed at COM1 (03F8h/IRQ4) in Microsoft mode
RESET ax=FFFF bx=2
POS1 x=320 y=96 b=0
```

320 is the middle of `0..639`; **96 is not the middle of `0..199`**, it is 100
snapped down to the 8-pixel text cell. `kd_mou_start` sets that pair now, at a
cost of six bytes of `kern_dos`'s image.

**The defect was in the margin of a measurement taken for something else**,
which is the part worth keeping: nothing asked about the reset position. It
fell out of diffing two boards to prove the two machines behaved the SAME.

### ...and the probe's own `1Fh` check is wrong, which the reference also said

The same run printed `FN1F CHANGED AX - the gate has FAILED` against
CuteMouse. `tests/dosmouse/mouse.asm` picks `AX=001Fh` as its "a function
with no documented return value leaves AX alone" case (SPEC.md §96.10.6) —
but **`1Fh` is *Disable Mouse Driver*, which documents `AX = 001Fh` and the
previous handler in `ES:BX`**, and CuteMouse implements it. So the probe
tests the rule with a function that has an answer, and passes here only
because this DOS falls through to `.none`. It is a gate that would go red the
day `1Fh` were implemented properly, and it is not testing what it says.

It asks `AX=0090h` now — above every function this family of drivers defines,
the classic set ending at `33h` and the Logitech and Genius extensions in the
40s — and the reference was re-run to check that the rule actually holds
there rather than to assume it:

```
POS1 x=320 y=96 b=0
FN90 left AX alone, as it should be
```

So §96.10.6's rule is tested with a question that has no answer on **either**
machine, which is what it was always about. The histogram prints that call as
`1Fh disable driver`, which is not a second bug: `DOS_TR33_N` is 32 and
anything above lands in the top bucket, so bucket 31 is a catch-all and the
`IN ORDER` line (`00 03 03 05 06 90`) is the one that names the function.
## 57. Word: Down at the END of a flush-right line redraws the WHOLE window, chrome included (FIXED — the caret SKIPPED the wrapped row below and landed past the walk's bound: SPEC.md 27.11.3)

*"Putting the cursor at the end of the right aligned line, 17, then pressing
'down' once redraws the entire window, including the whole interface."*

Reproduced and traced on a cycle-accurate 5150 (Hercules, 25 visible rows),
`WELCOME.DOC`, caret on the flush-right row, `End`, then one `ArrowDown`.
Counted at `wd_rflush` (one hit per row DRAWN) and `wd_chrome` (which only a
full repaint reaches): **70 row draws and 1 chrome pass**, over **6** walks,
for a caret bar moving one row.

**The arm is `wd_redraw.p1bad`, and it is NOT the scroll path.** Two theories
were tested and both are wrong, which is most of what this entry is worth:

1. *`wd_seecaret` says it scrolled when it did not.* It does not. `wd_scrollto`
   documents *"CF=0 if `[wd_top]` moved"* and keeps that contract, and on this
   gesture `.scrolled` is never reached at all.
2. *`wd_scrollpaint` refuses on `jz .nope` and falls into `.fullpaint`.* Also
   not reached. `wd_scrollpaint` does not run.

What runs is `.p1one`'s bounded one-pass walk, and then:

```
    mov ax, [wd_dr1]
    cmp ax, [wd_1pdr1]
    je .p1ok                        ; ...or the walk's own tail widened the
.p1bad:                             ; range past where the drawing reached
    mov byte [wd_1pass], 0
    jmp .full
```

Read at the breakpoint: `[wd_dr0]` = 18, `[wd_dr1]` = 18, `[wd_ymoved]` = 0,
`[wd_1pdr1]` = **0**. So the test fires on the SECOND condition — and 0 is
not evidence that the range widened, it is `[wd_1pdr1]`'s initial value from
`.seeded1`. The one-pass walk made exactly ONE `wd_rflush` call and that row
took `.justbank`, so nothing ever reached the `mov [wd_1pdr1], ax` that only
a row `wd_rowdirty` calls DIRTY performs.

**So the test conflates two different facts**: *the walk's tail widened the
range after the drawing went past it* (which is what §27.4.6 put it there
for, and is real — a note that SHRANK) and *no dirty row was drawn at all*.
The second is what happens here, and the honest answer to it is not a full
repaint of the window: it is to draw the rows that are still dirty, which is
a bounded walk the machinery already has.

That much was the first session's. **The fix is one level further down, and
it is not in `.p1bad` at all.** Tracing which rows the walk visited, and not
just the arm it took, showed the only dirty row was BELOW the walk's bound:

```
row 16  790..823  "This one is flush right (Ctrl-R).\r"   caret at the end, x=696
row 17  824..907  "This one is double spaced ... as the "  soft-wrapped
row 18  908..953  "shipped product's did.\r"
Down:   [wd_mvbot] = 17 (the row it AIMED at), [wd_cur] = 908, dr0 = dr1 = 18
```

Down aimed at row 17 at x=696, which is past the end of that wrapped row. So
the half-cell rule put the answer after the wrap space: index 908, the first
character of row 18. The caret really did land on row 18, at the left margin.
**The user-visible behaviour was a SKIP**, from the end of the flush-right
line to the start of the row after the one below it, and the screenshots show
it. The whole-window repaint came from that mismatch: `wd_move` bounded the
walk at the row it aimed at, `wd_caretdr` marked the row the caret landed on,
the walk stopped one row short of the only dirty row, and `[wd_1pdr1]` was
never set.

So `.p1bad` was right to refuse. A row that should have been drawn was not.
The sentinel this entry proposed would have turned the slow screen into a
stale one. SPEC.md 27.11.3 moves the answer instead: a query that runs past a
soft-wrapped row's end stays on that row, before the hanging space. That is
**36 bytes**. The first version of this note said 18, off a hand assembly.
Measured after the fix, the same gesture is **1 walk, 1 row
drawn, `.p1ok`, no caret net**, and a click right of a wrapped row got the
same correction. `tests/wdreach.py` legs C to E are the gate, and all three
go red with the call taken out.

`[wd_1pdr1]`'s two meanings are still conflated. But the only way found to
reach the conflation was this defect, and the net is correct to fall back to
the full repaint while nothing else is known to reach it.

## 58. Word: in Courier the scroll bar does not reach the bottom of the note (FIXED — the bar's page and the scroll clamp were two different numbers: SPEC.md 68.6.3)

*"When switching to courier, the scrollbar doesn't represent the actual bottom
of the page — I think it isn't resizing to Courier's different content height?
You can still click or arrow to scroll further down, but it isn't on the bar."*

Reproduced on a cycle-accurate 5150 (Hercules), `WELCOME.DOC`, the disk's
first face picked from the ribbon's Font combo, then paged to the end:

```
   pica          top=  0 drows= 36 vrows=25 hdirty=0 prop=0 gh= 8
   courier       top=  0 drows= 31 vrows=25 hdirty=0 prop=1 gh=12
   at the end    top= 23 drows= 31 vrows=25
   [wd_top] max would be drows-vrows = 6
```

**`[wd_vrows]` is 25 with a 12-pixel glyph band.** `wd_bounds` computes it as
`1 + (band - 7) / 8` — three `shr ax, 1` and a literal `7` — which is the
kernel's cell, and its own comment says what it is for: *"how many whole 8px
rows that is, which is what the signature array is indexed by (§27.2)"*. As an
ARRAY BOUND that is correct and deliberately an over-estimate; `[wd_vfit]` is
the separate, face-aware *"rows GUARANTEED to fit"* number that exists because
of it.

The bug is that `wd_sbset` hands `[wd_vrows]` to `os88ui_sbar` as **word 4,
the page size**, and `wd_scrollmax` computes `drows - vrows` from it. So on a
12-pixel face the bar is told the window shows 25 of 31 rows when it shows
about 13, and `[wd_top]` settles at 23 against a claimed maximum of 6. No
thumb can be drawn sanely from that triple, which is the photograph.

**Not fixed, because the fix is a contract decision and not a line.**
`[wd_vrows]` cannot simply be made exact: `wd_bounds` runs BEFORE any walk and
a row's height is not known until the walk lays it out — which is the whole
reason the 8px upper bound and `[wd_vfit]` both exist. The honest answer is a
THIRD number, the page actually on the glass, which the banked ys already
answer exactly (`wd_lastrowy` walks `wd_ryb` back to the last row whose band
fits `[wd_bot]`) and which the redraw tail could refresh for `wd_sbset` and
`wd_scrollmax` to read. Estimated 40–60 bytes. `[wd_vfit]` is NOT a
substitute: band/24 reads 8 where the truth is about 13, which trades a bar
that over-reports for one that under-reports.

**What WAS fixed alongside this, and is not the cure**: `wd_a_csel`'s
`.reflow` never dropped the height debt or the row index on a face change
(§68.13.1). That is a genuine staleness — a table of where rows BEGIN
describes the face that began them — and `tests/wdcourier.py` leg C gates it.
It is recorded here so the next reader does not mistake it for this entry's
answer: `[wd_drows]` was measured going 36 → 31 across the face change on the
build WITHOUT that fix as well, because the height worker re-counts anyway.

**Fixed, and the first note's reasoning was right about the bar and wrong
about the clamp.** WELCOME.DOC has formats (double spacing, open space), so
`wd_scrollmax` never used `[wd_vrows]` for it: it used `[wd_vfit]`, band/24,
which is 8. The view could scroll to 31 − 8 = **23** while the bar's page of
25 put its end at **6**. The defect is that the two disagree, and the fix is
that `wd_sbset` hands the bar `[wd_vfit]`, the clamp's own number. The *"third
number"* this entry proposed (40–60 bytes) is not needed for that. `[wd_vfit]`
was made face-aware alongside, exact for a note with no formats, and Word's
image came out 38 bytes smaller. What stays is a formatted note's
over-scroll at the very end, which the clamp has always allowed. SPEC.md
68.6.3 says why exact would need a walk at the end of the note.
`tests/wdcourier.py` leg I is the gate.

## 59. Word: a drag that auto-scrolls leaves the rows it scrolled past unselected (FIXED — the rows were never REDRAWN inverted, and two table defects rode along: SPEC.md 27.8.2.4)

*"Click and hold somewhere in the middle of the doc, move the mouse below the
window, wait for it to scroll down — scrolled text is not selected... the
lines at the bottom that have been scrolled already through dragging are
incorrectly not selected."* The photograph shows the inversion stopping four
lines above the bottom of a view with more document below it, in **Pica**,
with the pointer still parked under the window.

**The selection itself is never wrong.** `[wd_sel0]`/`[wd_sel1]` cover the
anchor to `[wd_cur]` throughout and `wd_selq` answers correctly for every
character in them. What lags is `[wd_cur]` — the END the drag moves. Measured
mid-drag on `WELCOME.DOC` (36 rows, 25-row view):

```
  top= 13  cur= 1176  sel1= 1259 | last visible row 19 begins 1316 | cur is row 17
```

so the caret is two rows above the bottom of the glass and the rows between
are drawn and not inverted, which is the photograph.

**TWO THEORIES WERE TESTED AND BOTH ARE WRONG**, which is most of what this
entry is worth.

1. *The view runs off the END of the note, so there is nothing to invert.*
   This is a REAL defect and it is not this one — see below — but it is not
   what the field sees. A hand-speed drag stops at the note's end; the report
   has document below the fold.
2. *`wd_lastrowy`'s fallback names a row above the last one on the glass.* It
   does, in a **chosen face** — §27.8.2.3 fixes that — and in the kernel's
   cell the old and new expressions are **the same number to the pixel**
   (`ty + 24*8` = 302, `bot - gh1` = 302). The report is in Pica, so this
   cannot be its cause. Measured before and after: median lag 1, worst 2–3,
   unchanged.

What is established is where to look next: `wd_hitpt` computes the clamped y
BEFORE `wd_scrollto` and resolves it AFTER, and `wd_scrollto` drops the
banked tables in between (§27.7.2), so every auto-scroll step resolves
through the unseeded path. The lag is between the scroll and the resolve, not
in either alone.

**Fixed, and neither theory above nor the lag was the reported defect.**
Stopping the guest at `wd_dragsel`'s loop head, so the redraw is finished,
and photographing the glass settles it. Every row the drag scrolled IN is
drawn upright while `[wd_sel0]`..`[wd_sel1]` covers it. `wd_redraw` reaches
`wd_scrollpaint` through `.scrolled0` with an empty dirty range, so the rows a
drag step's caret end crossed are blitted across un-inverted and never drawn
again. The lag was real too but it was a separate thing: `wd_hitpt` seeded
from the pre-scroll tables. And a third defect came out while measuring it:
the measure walk banked `wd_rows` between the scroll and the shift, so the
table was a row off the glass after every drag step. That is also why the
first session's "cur is row 17, last visible 19" could not be trusted, being
read off that table. SPEC.md 27.8.2.4 has all three, and `tests/wddrag.py`
is the gate. Word paid for it by factoring thirteen copies of *white pen,
fill*, which bought 128 bytes.

### 59.1 The runaway, which is a separate defect and reproduces on demand (FIXED — a seed on one of the blank rows banked below the end: SPEC.md 27.7.11)

A FAST drag — the harness moves the pointer in one step — shows the other
half. `wd_walk`'s `.stop` raises `[wd_drows]` to a lower bound computed as
`[wd_row] + [wd_top] + 1`, so `wd_scrollmax` can never clamp the view short
of a caret that has just moved past the old bottom. **`[wd_top]` is the
quantity `wd_scrollmax` exists to bound**, so once the view is past the end
of the note each step raises the ceiling by exactly the step that got it
there:

| `[wd_top]` | 12 | 59 | 85 | 114 | 143 | 309 | 337 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `[wd_drows]` | 36 | 83 | 109 | 139 | 168 | 334 | 361 |

`[wd_top]` reached **337 on a 36-row note**, every visible row beginning at
the terminator. It is a positive feedback loop between a clamp and the number
it clamps against.

**A guard on `[wd_stopi] >= [wd_len]` was built and DOES NOT WORK**, and that
is worth recording: the walk seeds at the top of a view past the end, lays
out blank rows, and stops with `[wd_i]` at **1514** of a 1524-byte note — the
last real row's start, inside the note — so the test never fires. It was
backed out. The distinguishing fact is not where the stopped row BEGINS but
whether any row exists below it, and the bounded walk does not currently
answer that.


**Fixed, and PageDown reached it too.** Profiling Up and Down for 5 turned it
up with no drag at all. On WELCOME.DOC in Pica, PageDown to the end went top
24 → 28 with `[wd_drows]` 36 → **48**, then 52, 61, 69, and so on without
limit. That was on `be33f94`, the tree this entry was written on. The walk
that set 48 was `wd_scrollpaint`'s. It seeded at its band's first row out of
the table it had just shifted, and that entry was one of the blank rows `.blank`
draws below the end, banked starting at `[wd_len]` like every row in the
table. So the walk reached `.done` immediately and took its own row number as
the note's height. The guard this entry backed out tested where the stopped
row BEGINS. What distinguishes the case is whether the row ABOVE the seed
also begins at the end, and `wd_seedrow` now refuses on that (SPEC.md
27.7.11). `tests/wddrag.py` leg C is the gate, and the fast drag's one-row
overshoot went with it.
## 60. Word: in Courier, arrowing to the LAST line erases its bottom (FIXED — two defects, and the first hid the second: SPEC.md 68.13.2, 68.6.2.1)

*"Also seems fixed, except for when you arrow down to the very last line in
the file."* That was after 68.6.2 fixed the general Courier erase, with a
photograph showing `Files too.` at the bottom of the view with its lower rows
cut.

**Reproducing it on the glass took a fix first.** On a Hercules 5150 with the
disk's first face (`[wd_gh]` 12, `[wd_ghb]` 14), Down from the top of
WELCOME.DOC **stopped dead at row 12**, the flush-right line: the caret
stayed at 790, the view never scrolled, and the key repainted 28 rows. It
was the same on the tree before this cycle. The trace was short. The
flush-right line had wrapped, and its continuation row came out EMPTY
because the walk wrapped before placing its first character, so the want
query had no row to answer. Behind that, `wd_rowmeasure` was measuring every
character as a space, because it read the advance `wd_penadv` left in AL as
if it were the character (SPEC.md 68.13.2). Every centred and flush right
row in a chosen face was mis-placed by it.

With that fixed, Down walks to the last row and the reported defect is right
there. The blank padding row below the last line stepped a literal 8 in a
12-pixel face, so its erase started inside the last line and took its bottom
4 pixel rows (SPEC.md 68.6.2.1). The descenders of *"Save your own documents
... plain text files too."* were gone, which is the photograph.

3 bytes between them. `tests/wdcourier.py` legs E to H are the gate, and
each half turns its own legs red when taken out.

---

## 61. 86Box 286: the boot freezes at `Loading Driver 1/2 (Sound)`, IRQ0 dead (OPEN — PARKED, cannot currently be reproduced)

**Machine**: 86Box, the owner's 286 profile — `mr286` (MR BIOS), 286 at
16MHz, 4MB, OTI067 VGA, SB16, NE1000, `ide_isa` with a 128MB two-partition
VHD, A: 5.25" 360K and two 3.5" HD drives holding 360K images. Kernel
`kern_big`, the 360KB system disk, build 335e584e / bd6ee56c (kernel size
pass 4).

**Report**: boot clean, SOUND.DRV auto-mounts, mount the hard disk in the
Control Panel, close the panel (SYSTEM.CFG is written), the HDD works;
reboot, hard or soft, with the system floppy still in — the loading screen
stops at `Loading Driver 1/2 (Sound)` and **the spinner stops with it**.
Nothing responds to the keyboard.

**The state, which is the strangest half**: once a boot has frozen, every
86Box *hard reset* freezes the same way, 100%, until 86Box itself is closed
and reopened — and it has also frozen from a cold start of 86Box. Then,
**after the owner rebooted the HOST PC, it could not be reproduced at all,
on any build**, including images that had frozen instantly the day before.
So whatever holds the state lives outside the guest: 86Box's own emulation
state or its timing against the host (86Box does not reset floppy drive
state on a hard reset — the same way drives are sometimes lost across one).

**What the debug builds said** (an IRQ0 front hook installed from the
splash animation, painting a line of state through `ovw_font_run_x` on a
private stack; built from `bd6ee56c` with the code at the tail of `.ovl` so
no resident label moves — recipe below):

- The last tick ever seen landed at **`F000:DC61` / `F000:DC65`, IF=1** —
  the MR BIOS's floppy wait loop, during the SOUND.DRV read. v2, v3 and v4
  photographs all agree.
- **IRQ0 stops permanently**, and the keyboard with it. The IMR read `A8`
  (normal for an AT) and the vector was intact, so it is not masking and not
  an overwritten vector: it is **an IRQ0 left in service without an EOI**
  (which blocks every lower IRQ, the floppy's IRQ6 included, so the BIOS
  wait never ends) or **IF=0 for ever**.
- **Deterministic within a build**: v3 and v4 both died on hook tick
  `0x28`, forty ticks after the hook went in.
- **It is timing and not layout.** v5 ran the SAME resident kernel as v3/v4
  (three two-byte immediates differ) but did ~10x the work per tick —
  paint before and after, `pushf`/`call far` into `sch_isr` instead of a
  jump — and never froze in ~100 resets while the original image froze
  instantly in the same 86Box state. More work inside IRQ0 hides it.
- Hit rate fell as the hook grew: v2 froze first try, v3 ~1 in 12, v4 ~1
  in 30, v5 never.

**Ruled out**, each on evidence in this investigation: the SYSTEM.CFG
contents (the owner's differs from a working one only in `VM=0`); stale RAM
across the reset (simulated on MartyPC); a Sound Blaster left dirty by the
previous session (QEMU SB16, reset mid-play); a 64KB DMA crossing in the
compressed read (`dskw_runmax` stages it); a CMOS write; the disk-change
path; SPEC.md 18.97's FDD probe (bounded, and passed); a driver blob mix-up.
MartyPC (8088, DSP 2.01) and QEMU (SB16, SeaBIOS) never reproduced it.

**What was about to be tried** when it stopped reproducing — one-knob A/B
disks of the PLAIN kernel (no hook, so the timing is the shipped one),
tested with 86Box already in the always-freezes state, where a FREEZE is
conclusive and a pass is only suggestive:

1. `NOCHAINPRIV=1` — the ROM's `int 08h` chain back on the task stack. The
   prime suspect is SPEC.md 8.5's private chain stack meeting the MR BIOS's
   floppy handling inside the ROM's own `sti` window (IRQ6 nesting in the
   `int 08h` chain, or its EOI ordering).
2. The splash animation OFF IRQ0 (SPEC.md 15.3.8) — there is no knob for
   this yet; it is the next one-change build if (1) still freezes.
3. `NOCURDISK=1` (SPEC.md 7.4, the pointer drawn inside `int 13h`).
4. `6519baaa` (before pass 4) and batches 12/13 (`4e804a33`, `26b437fb`),
   batch 13 being the one that moved boot code into the stage-2 blob — but
   a bisect of a race finds the commit that EXPOSED it as readily as the one
   that caused it, so this is the weakest of the four.
5. `make stkdiag` on this machine, to measure the MR BIOS's `int 08h` chain
   depth against `SCH_CHSTK` = 128.

`DRVDIAG=1` (committed) draws `drv_boot`'s progress on the loading screen
and is the first disk to hand out when this comes back. The IRQ0 hook is
NOT committed; to rebuild it, patch `splf_anim`'s first instruction to a
same-length `jmp near` into a routine appended at the END of `.ovl` that
saves and replaces the `int 08h` vector, paints `CS IP FLAGS tick PIC`
off the interrupted frame each tick, and removes itself when `spl_mline`
reads `Starting`; raise `OVL_KNOBGIVE` and build with `NOOVLCHK=1`. Keep the
hook as THIN as possible — v5 is the proof that a heavy one makes the bug
disappear.


## 62. Clear Skies flies with a horizon and nothing else — no runway, no buildings (FIXED — the cull's skip test read ZERO as a tick: SPEC.md 88.5.2.4)

Reported off the owner's 5150 (docs/FIELD-MACHINES.md), every time the
machine was being demonstrated and never reproduced on purpose: boot, install
to the hard disk, show a lot of the OS with the extended desktop on, launch
Clear Skies, default aeroplane, default Paris, Fly — horizon, cockpit and
instruments, and no runway and no buildings. The extended desktop and the
hard disk were the two suspects because they were always on. **Both were
coincidence; the common factor was UPTIME.** `cs_consider` compared an
object's skip tick against `[ticks]` with a signed difference, and 0 — "never
skipped", which every object starts with — reads as in the future whenever
the tick count's top bit is set: from 30 minutes after boot to 60, and every
other half hour after. The runway is a cull object too, so it went with the
world. Worth keeping for how it was found: the runway is exempt from Detail
(SPEC.md 88.13.1), so a missing RUNWAY ruled out the settings and pointed at
the cull, and the cull's only input that grows with a long session is the
clock. `tests/skiesticks.py` sets `[ticks]` and reproduces it in 25 seconds.


## 63. Pentium 4, USB keyboard on a USB-to-PS/2 converter: Space cannot PAUSE MIDIRack's speaker play (OPEN — the keyboard is HELD OFF for the whole bracket: SPEC.md 9.8.1)

Reported by a tester on a **Pentium 4**, keyboard USB through a USB-to-PS/2
converter. The keyboard works on the desktop, types, and **Space RESUMES** a
paused MIDIRack - but while MIDIRack plays through the PC speaker, Space does
not pause it.

That play is an `FSXF_RATE` bracket (SPEC.md 34.11, 105.8.3), and its key path
is not custom: `mrk_input` polls the ROM's own `int 16h`, the same call
`ui_task` makes on the desktop, and `kbm_isr` chains every scancode to the
ROM's `int 09h` exactly as it does outside a bracket. Nothing masks IRQ1. What
the bracket changes is IRQ0: the speaker's ISR owns it at the sample rate and
chains the kernel's tick once a period, so a keystroke's `int 09h` - a long
handler on a late-90s ROM, which `sti`s and talks to the 8042 - runs with
thousands of nested pulses a second. No emulator here is that machine.

`make kbddiag` is the disk to hand out. SPEC.md 9.8.1 says what each of the
three possible pictures means; what to ask the tester for is: boot it, open
MIDIRack, play on the speaker, press Space three or four times, then pause with
a CLICK (or let the song end), touch nothing, and photograph the panel under
the menu bar. Esc and S in the bracket are worth trying too - if they also do
nothing, it is not about Space.



### 63.1 The first photograph: the keys are not lost, they are DELAYED

The machine is a **Compaq Evo D500 small-form-factor** (P4 1.8 GHz, 256MB
PC133, so Intel 845 with an ICH2), PS/2 keyboard and mouse sockets, the
keyboard a USB part through a converter in the purple one. A PS/2 mouse is in
use (`x` = 06: a mouse has spoken, an aux port is present). The tester pressed
Space three times, then Esc, then S, inside the bracket, and paused with a
click. The panel says:

- **`irq1 000A/0000`**: ten keyboard interrupts in the session and **none**
  inside any of the three brackets; `fsx-ticks 06D8` (1,752 ticks, 96 s in
  brackets) with **`obf`, `irr1`, `isr1` and `msk1` all 0**. So it is the
  first of 9.8.1's three pictures and the strongest form of it: the byte never
  reached the 8042's output buffer, the PIC never saw a request, and IRQ1 was
  never masked.
- **The ten bytes are EXACTLY what was typed**, in order - `39 B9 39 B9 39 B9
  01 81 1F 9F`, Space make/break three times, Esc, S - and every one of them
  arrives in the same tick as an `L` row, i.e. the instant a bracket ends. The
  keyboard (or its converter) BUFFERED them while it could not send.
- **The `int 16h` half works inside a bracket.** After the first `L`, Space,
  Space arrive on the desktop; the first resumes the play (`E`, head 20, tail
  22) and the second is still in the BIOS buffer, so the new bracket takes it
  and pauses at once (`L` in the same tick, head 22). A key that is already in
  the buffer pauses MIDIRack as designed.
- **The 8042's status changes within one tick of the speaker starting**:
  `1C` at the bracket's first sample (tick 1423) and **`34`** at the next
  (1424), and it reads `34` for the whole bracket and `15`/`1C` again the
  moment it ends. Bit 3 cleared says the last write the controller saw was to
  **port 60h** - and nothing in this kernel or in MIDIRack writes port 60h or
  64h at run time (`mou_p2cw`/`mou_p2dw` are boot and `mou_p2_off` only) - and
  bit 5 set is the aux/timeout bit. What happens in that one tick is
  `os88spk_go`: the FSX_SPK door turns channel 2 into the PWM, IRQ0's vector
  goes to the speaker ISR and channel 0 is reprogrammed to the sample rate.

So the bracket's own code is not reading the keyboard wrongly: something
outside it **stops the PS/2 keyboard channel** while the PIT runs at the
sample rate, and lets it go when it stops. The mouse channel keeps working
(the click that ended the bracket arrived). The prime suspect is the BIOS's
**USB legacy support**: its SMM handler traps ports 60h/64h on the ICH even
for a PS/2 keyboard, a status read is then the EMULATOR's answer, and a
write to port 60h that no code here made is exactly what an SMI handler would
leave behind. DOS programs that reprogram the PIT losing the keyboard with USB
legacy enabled is a known class of failure on machines of this age.

**Next**: the same disk with USB legacy support DISABLED in Compaq's F10
setup. If Space then pauses, it is the SMM handler and the question becomes
what in the speaker's start upsets it; if not, a second build that records the
status after each step of `os88spk_go` names the step.


## 64. 286, Video Player: Esc, then the close box while the disk still clicks - the machine froze (OPEN - once in seven, not reproduced)

Reported by the owner on their **real 286** (16 MHz AMD, PVGA1A on the
board, laptop IDE disk, no sound card, `EMS.DRV` mounted and measured too
slow, so the bank was XMS's - SPEC.md 98.3.18.8), playing a banked `.V88`
full screen: Esc during the play, then quickly the window's close box while
the hard disk was still clicking. **The machine froze**: the pointer stopped
moving, the disk stopped, no progress bar in the menu bar. The keyboard
lights were not tried. Six more tries did not freeze.

What was running: Esc ENDS the session, and the disk after it is the
window's timer reading the rest of the file into its hold in XMS
(`vp_ontimer` -> `vp_xstep`, a 32 KB `READ_SEQ` and a 32 KB `int 15h AH=87h`
a step). The player had no close negotiator, so the close tore it down with
that load alive.

**Ruled out, on reading the code**: the kernel's teardown reclaims it all
(`inst_rel_rec`: `EMSV_GONE`, `XMV_RELINST`; the region's claims;
`wm_destroy` clears the record `ui_timer_pass` tests, so the timer cannot
fire into a freed segment); `READ_SEQ` keeps no read-ahead and the XMS copy
is synchronous; the speaker's IRQ0 is bracket-bound. Every `pushf`/`cli` on
the close path is balanced. **Not reproduced** on QEMU (XMS, no EMS board)
in 26 tries, and three more per `tests/vidclose.py` run - though those 26
never checked that the hold was still loading at the close, which
`vidclose` now asserts. MartyPC has EMS and no XMS, so nothing here
runs the owner's pairing.

**What shipped** (SPEC.md 98.3.18.10): a close negotiator that stops the play
and gives the hold back before the kernel frees anything. It changes the
ORDER and is not shown to fix this. **What a recurrence on that build should
tell**: whether the keyboard lights still toggle (Num Lock) - lit means
interrupts are alive and the UI task is stuck, dark means IRQ0 or IF is
wedged, entry 61's signature on another 286 BIOS. A kernel race found on the
way, which needs a WORKER and so not this file (the player hires one only
for a Live play): `ui_timer_pass` tested `W_FLAGS` before `gfx_lock`, which can
block while a dying worker frees the window, and called the handler without
testing again - FIXED, SPEC.md 13.9.2, `tests/timerrace.py`.


## 65. 286, Video Player on the PC speaker: a disk-heavy file plays slow, "nothing late" (FIXED - SPEC.md 52.1.1)

Reported by the owner on their **real 286** and reproduced identically on
86Box's `mr286`: PCWolf.V88 (286-pvga, Mode X, 394 KB/s, 8 kHz on the
speaker), booted from floppy with HDD.DRV and the file on a hard-disk
partition, played its 15.1 s in ~17.5 s with the sound breaking up - and the
card said nothing late, nothing stalled, and the ticks on target. Muted it
played normally; held whole in XMS (a smaller encode) it played in time; a
20 KB/s speaker file for the 5150 played fine.

**The cause**: the drive is one the BIOS knows, so HDD.DRV read it on rung 0,
the BIOS's int 13h - and an AT BIOS moves an IDE sector by PIO with
interrupts OFF. Under the speaker IRQ0 is one a sample and the play's clock
is the samples played, so every one due inside a read was lost, and the
kernel tick the speaker's ISR chains with it: a play slow by exactly what
was lost, tick for tick on a clock that was losing too. Ruled out on the way:
the speaker's own cost (SPKBENCH on 86Box: 6.9% at 8 kHz, under the
profile's 9.2%), fragmentation (the files are one run each), and the
player's and the kernel's own interrupt-off windows. **The decisive test was
the owner's**: MR BIOS told there was no hard disk, so rung 1 found the
drive instead - and PCWolf played in 15.1 s with clean sound.

**The fix**: rung 1 takes a drive the BIOS also knows on a 286 or better,
once LBA 0 read through both rungs agrees (SPEC.md 52.1.1), so no BIOS
setting is needed - and the boot partition of an installed machine (a video
disk is one partition) is handed to the driver too (`OSAPI_VOL_TAKE`, now `OSAPI_VOL_ADD` with DX != 0), and
given back to the BIOS when the driver goes. `tests/hdtake.py` is the gate.

## 66. PicoMEM: the Sound Blaster plays nothing, and the NE2000 transmits but never receives - no DHCP (FIXED on both cards — the network, the USB mouse, B: and Restart in os8088; the 1.x's Sound Blaster in its FIRMWARE, branch `os8088-pm114` of Elendilon/ISA-PicoMEM, plus SOUND.DRV masking a racing DMA channel 1; the crackles were two firmware defects and are fixed too: SPEC.md 34.10, 72.2, 18.97.6, 18.100.1, 9.12.7)

Two machines, two cards: a **286 with a PicoMEM 1.x** and **5150 #2 with a
PicoMEM 2.x** (docs/FIELD-MACHINES.md). On both, `ETHER.DRV` found the card,
called it an NE1000, counted transmits, never counted a receive and never got
a DHCP lease; and the `PICOMEM=1` Sound Blaster (SPEC.md 34.10) came up and
played nothing.

**The network was the memory map.** The PicoMEM's emulated NE2000 answers its
PROM un-doubled, so `ne_probe`'s pair test calls it 8-bit and the ring went at
page 0x20 - and the card's packet RAM starts at 0x4000. Transmits went out
from outside the card's buffer (counted, nonsense on the air) and receives
were written outside it (never seen). `ne_memok` now tests the NE1000 map
before using it (SPEC.md 72.2). `tests/picomem.py`'s `ne` leg runs the
driver's own code against a model of the firmware's 8390 and reproduces the
report exactly with the old `ne2000.inc`.

**The sound was IRQ discovery taking the card's own vector.** A 1.x has one
IRQ jumper, hooked by a multiplexer in its BIOS that copies every DMA block
and raises the SB's IRQ as a software `int`; `sbl_f_irqdisc` swapped that
vector for a stub. The PicoMEM build now learns the card's line (PM BIOS
function 0), never offers it, keeps it unmasked, and hooks the SB on the line
it configured without probing (SPEC.md 34.10.1).

**The network is confirmed working on the 286's PicoMEM 1.x** (the owner,
2026-10-10). The Sound Blaster could not be tested there until the card's
firmware was updated. **It has been since, and both it and the USB mouse
WORK on the 1.x**. The sections below are the rounds it took, and *Where it
was left* is the end state. The tier is in every `SOUND.DRV` now (SPEC.md
34.10.3).

**The 5150's PicoMEM 2.x, first run of the fix** (jumpers IRQ 3 and 5, DMA 1):
the Ethernet page said `Ne2000` at address **`AAAAAAAAAAAA`**, tx counting, no
rx, no address; the Sound Blaster tier red. Two separate findings:

- **The `Ne2000` was an EMPTY SLOT.** `AAh` is the opcode of the `stosb` after
  the PROM loop's `in` - on an 8088 an undriven port answers with a byte the
  bus just carried - so the probe accepted the first base in `eth_bases` with
  nothing in it and never reached the card. Fixed: the command register must
  read back on two pages (SPEC.md 72.2). Whether the card is THEN found depends
  on it being up: the PicoMEM's own boot screen names its NE2000 port and its
  Wi-Fi state.
- **The SB is refused by the FIRMWARE, before any of our code matters.**
  `CMD_SBOnOff` answers `CMDERR_NOIRQ` whenever the card detected no IRQ of
  its own, and the 2.x firmware notes say for PM2-6-21-26: *"PicoMEM IRQ is
  still hard coded, Jumper on IRQ7 is mandatory"* - with jumpers on 3 and 5
  only, there is none. PM2-10-4-26 makes the line configurable (`IRQ` in
  `config.txt`) and also first implements the SB's IRQ/DMA command. So: a
  jumper on IRQ 7 as well (the card's own line; 3 and 5 stay for the SB and
  the NE2000), or the newer firmware with the line set in `config.txt`. The
  PicoMEM's boot screen shows the IRQ it found, and it must not read 0.

**Second run on the 2.x, IRQ 7 jumpered as well** (the card's page: `IRQ: 7
All IRQ: 3 5 7`, NE2000 at 320h IRQ 3): **the Ethernet WORKS** - DHCP address
and all - because the probe no longer stops at the empty 300h and reaches 320h.
**The SB was still refused, and the card's Devices page said why**: `CMS >
Port: 220-22F`. The firmware refuses an SB base another of its emulated
devices holds (`CMDERR_PORTUSED`), and we only ever asked for 220h. On DOS the
`BLASTER` variable names a free port; here `pm_snd_on` now walks 220h, 240h,
230h, 250h, 260h on `PORTUSED` alone (SPEC.md 34.10.2), and `tests/picomem.py`
carries the card as its page showed it - the code before this asks for 220h
once and gives up.

**The SB is FIXED and confirmed on the 2.x** (Tracker playing through it) - so
the tier is in every `SOUND.DRV` now (SPEC.md 34.10.3: two port reads and no
heap on a machine without the card). The 1.x's SB waits on that card's
firmware update. Three more reports came with it, all fixed in code and
awaiting the field:

- **B: never appeared with an image mounted on it** - the boot probe asks the
  FDC about TRACK 0 and a PicoMEM floppy is not on the FDC. The card is asked
  first now, its own `FDDn_Attribute` bit 7 (SPEC.md 18.97.6), `kern_big`.
- **Chip -> Restart never came back** while Ctrl-Alt-Del did. On a PicoMEM
  Restart warm-resets through the ROM as Ctrl-Alt-Del does, so POST re-runs
  the card's option ROM (SPEC.md 18.100.1). Not root-caused - no emulator has
  the card - so the fix takes the path the field showed working.
- **The card's USB mouse** is `USBMOUSE.DRV`'s second backend (SPEC.md
  9.12.7): tick **USB Mouse** on the Drivers page (or `make picomemtest`'s
  disks, which want it), with the card's USB host and mouse enabled in its own
  setup. Its reports reach us through the card's IRQ, so the IRQ 7 jumper
  matters here too.

**Third run on the 2.x: B: and Restart are CONFIRMED** - B: appears with an
image mounted, and Chip -> Restart comes back to the card's own floppies.
**Ticking USB Mouse froze the machine** (off `os8088-360.img`). The attach
turned the card's mouse on and THEN hooked `int 33h`, PMMOUSE's order - and
the card's firmware flags a waiting report on every USB report whether the
mouse is enabled or not, so any movement since power-on was an IRQ raised the
instant the enable returned, delivered through an `int 33h` that on a 5150 is
0000:0000. The hook goes in first now, and the card's line is opened as
`SOUND.DRV` opens it (SPEC.md 9.12.7); `tests/picomem.py` reads the vector at
the moment the card is told to enable and goes red on the old order.

**Fourth run on the 2.x: the USB mouse WORKS** (2026-10-10) - ticked on the
Drivers page off `os8088-360.img`, the driver loads and the pointer moves.
That closes the 2.x: network, Sound Blaster, B:, Restart and mouse, all
confirmed on the card.

### The 1.x checklist, before its firmware update (DONE)

**This checklist is finished, and nothing in it is open.** The USB mouse
worked on the first firmware update (2026-10-11). The Sound Blaster took
two firmware rounds and several fixes on both sides. It plays clean on the
1.x since 2026-10-12: see *Where it was left* at the end of this entry. The
firmware with those fixes is in this tree as `firmware/picomem1/`. What
follows is the checklist as it was written on 2026-10-10, kept as the
record of what was checked.

**The firmware.** The 1.x's Sound Blaster first exists in
**`PM_x_11_16_25_x`** (FreddyVRetro/ISA-PicoMEM, `firmware/README.md`: *"Sound
Blaster emulation with DMA emulation (Not working on Slow PC/XT)"* - a 286 is
not slow in that sense). Take the **`PM_W_`** build, the Pico W one, because
the NE2000 that already works on this card needs it. Flashing is the Pico's
BOOTSEL drag-and-drop; a **1.1 board** (not 1.11) must be in a powered PC
while it is done. The firmware tree this work read was `be7b2e6`
(2026-10-06). The card's own ROM, `src/rom/pmbios.bin`, is NEWER than the
`pmbios/*.asm` beside it, which is why SPEC.md 34.10.1's multiplexer was read
off a disassembly - re-read the new ROM the same way before trusting either.

**The disk.** `make picomemtest` builds `build/pmsys720.img` for the 286 (and
`pmsys360.img` for the 5150): `SYSTEM.CFG` wants SOUND, ETHER and USB MOUSE,
so all three come up at boot with nothing to tick. The stock disks work too -
the tier is in every `SOUND.DRV` - but need the rows ticked.

**What to look at, in order, and what each answer means:**

1. **The Sound page's Sound Blaster radio.** Greyed means `SOUND.DRV` found
   no DSP: either the card refused the DSP command before any playback code
   ran, or the tier never reached it. The glass cannot say which; the card's
   own screens can - its boot screen (the IRQ it found must not read 0) and
   its Devices page (what holds 220h: §34.10.2 walks past CMS to 240h, 230h,
   250h, 260h, but a device a new firmware adds could hold the rest). On a
   machine with a debugger, `picomem.inc`'s own record is five bytes:
   `[pm_base]` (0 = the ramp failed), `[pm_pmirq]` (the card's line, 0 =
   unknown), `[pm_irq]` (the line the firmware accepted for the SB, 0 = it
   accepted none), `[pm_sbport]` (the base it took, 0 = none) and `[pm_up]`.
2. **Selectable but silent.** The card's line and the SB's must differ
   (§34.10.1 rule 2), and a 1.x's SB interrupt is a SOFTWARE `int 8+n` the
   multiplexer issues only when line n's 8259 bit is CLEAR - rule 3 opens it.
   So the 8259's mask (port 21h) against `[pm_irq]` and `[pm_pmirq]` is the
   first thing to read, and the second is whether `int 8+[pm_pmirq]` still
   names the card's BIOS segment (anything that took it starves every block).
3. **Plays, but stutters or the clock drifts.** Every 128 bytes of sound is one
   multiplexer interrupt that copies by CPU, so this is throughput, and the
   firmware's own wiki says games' SB detection often fails for the same
   reason (*"one interrupt to do 2 actions"*). One thing of OURS to suspect
   there: `sbl_isr` ends in a non-specific EOI (`out 0x20, 20h`), and on a
   1.x that EOI is a second one - the multiplexer already sent its own before
   it issued the software `int`. With nothing else in service it is a no-op;
   if the multiplexer interrupted a handler that had re-enabled interrupts
   (the ROM's `int 08h` inside `sch_isr`'s chain), it ends THAT one's service
   early. `[sch_chskip]` counting up during playback would be the sign.
4. **The USB mouse** goes through an OTG adapter on a 1.x and uses the same
   backend the 2.x confirmed (SPEC.md 9.12.7). The card's USB host and mouse
   must be on in its setup. A mouse that loads and does not move, on a card
   jumpered to **IRQ 3** with a COM2 UART in the machine, is the gap 9.12.7
   names: the kernel's mouse contest masks IRQ 3 when a driver wins.

### The 1.x after its firmware update (`PM_W_11_16_25`, 2026-10-11)

On the 286: **Ethernet still works, the USB mouse WORKS** (through the OTG
adapter, on SPEC.md 9.12.7's backend unchanged), and **the Sound Blaster is
DETECTED** - its radio is selectable. Played through MIDIRack with the
Sound Blaster synth output: **very loud static for about two seconds, then the
whole machine froze.**

What the session could establish without the card, and what it could not:

- **MIDIRack on a 286 is NOT on the high-speed path.** Automatic picks 16 kHz
  (SPEC.md 105.7.1), so this is auto-init `1Ch` on an external ring (105.8.4),
  the same DSP regime a DOS tracker uses. Every DSP command `sb.inc` sends -
  `48h`, `1Ch`, `90h`, `D0h`, `D4h`, `DAh` - is in the 1.x firmware's
  `sbdsp.cpp`.
- **The 1.x learns where the ring is by SNOOPING our 8237 writes**
  (`dev_dma.cpp`): ports 00-0Ch and 83h, with a flip-flop of its own reset
  only by a 0Ch it sees, and a `changed` flag that restarts its transfer from
  the base whenever a channel register is written. `sb.inc`'s two programming
  sites write 0Ah, 0Ch, 02h twice, 0Ch, 03h twice, 0Bh, 83h, 0Ah - the order
  the snooper wants - and its one READ of the count (`sbl_v_ppos`) is under
  `cli` behind its own 0Ch. The snooping is installed at the card's boot only
  if a register-capture self-test passes, and a card that failed it never
  learns a size and copies NOTHING (`isa_dma_transfer` returns on a size of
  0) - while block IRQs keep arriving on time, because those come from the
  card's SAMPLE clock and not from the copies. What the DSP plays from a
  buffer nobody fills is the open question that would make it static. That self-test's verdict is only on the card's debug console.
- **The ROM's side is sound as read**: the copy is `rep movsw` of the posted
  block under IF=0, the real 8237's channel 1 rewritten behind `BV_DMANoUpdate`
  so the snooper ignores it, and the audio interrupt dispatched through a word
  table the firmware indexes with `irq << 1` - checked, because an undoubled
  index would have been a jump to garbage. CH from function 0 IS the card's
  line on this ROM, so rule 2 of SPEC.md 34.10.1 holds, and the firmware does
  refuse an SB on its own line.
- **Not a candidate, ruled out**: `sbl_isr` runs NESTED inside the card's
  multiplexer on a 1.x (on a 2.x the SB's line is real), so anything in it
  that re-enabled interrupts would let the multiplexer re-enter - and nothing
  does; the underrun path's `sbl_halt` is a bounded poll. The extra EOI it
  sends is harmless: the multiplexer EOIs its own line first, and nothing of
  lower priority can be in service under it here. The stream watchdog (`sbl_tick`)
  STOPS a stream whose IRQs do not come, so the freeze is not ours waiting.
- **The release firmware's logging is compiled out** (`PM_PRINTF=0`), so the
  card cannot say what it copied without a debug build of its own firmware.

The experiments that split it, cheapest first:

1. **Tracker** on the same disk - it played on the 2.x, and it is the DSP and
   its DMA with nothing of MIDIRack's in the way. (NOT the Sound page's Test
   button, which this note first proposed: a tone goes to the driver's
   `DSV_TONE`, which `SOUND.DRV` publishes from the OPL - `snd_tone_out`,
   `kernel/snd.inc` - so on the Sound Blaster tier Test plays FM and never
   reaches the DSP. The owner caught it.)
2. **Audio** playing a WAV, the grant-ring path rather than an external ring.
3. **MIDIRack at 8,000 Hz** (Settings): half the copy rate.
4. For whichever of those fails: whether the pointer still moves DURING the
   two seconds of static (interrupts alive) and after (it froze with them or
   not). The card's line is **IRQ 5** by its own report (a serial/parallel
   card and the board leave no other), so the SB takes **7** - and on line 7
   `sbl_isr`'s `.spur` arm reads the 8259's in-service register, which a
   SOFTWARE `int 0Fh` from the multiplexer never sets.

**Tracker with `BEVERLY.MOD` does the same** (2026-10-11): loud squeal, THE
POINTER KEEPS MOVING through it, then a freeze of about a fifth of a second and
a SOFT RESET. So it is the 1.x path and not MIDIRack's, interrupts stay alive
through the noise, and the end is a reset rather than a hang - not the stack
canary, which halts with a panel (SPEC.md 8.8).

**What the static says.** The card puts a byte in its DSP FIFO only when a copy
has landed (`sbdsp_transfer` reads `buffer_level`), so an empty or never-filled
buffer is SILENCE, not static: static from the first sample means the card is
copying from the WRONG ADDRESS, which it computes from what it SNOOPED. The two
ways that goes wrong, in the order the evidence favours:

1. **It never sees the page register.** Port 83h is a motherboard register; on
   a 286 chipset a write to it need not reach the slots, and the card's own
   boot self-test of its snoop writes and checks the ADDRESS register only
   (`CMD_DEV_Init`'s `PC_SetDMARegs` test). A card blind to 83h copies the right
   offset of the wrong 64KB - the interrupt table, the BIOS data, the kernel -
   which is exactly loud static.
2. **It misses back-to-back writes.** `sb.inc` programs channel 1 with one
   `mov` between `out`s; PMINIT's `setup_dma_transfer` is compiled C with a
   function call between each, and a 16 MHz 286's I/O cycles are 2-3x an XT's.

**The instrument is `tests/pmdma` (PMDMA.O88, on both pmsys disks at the
root).** The card WRITES the source of every copy into its own RAM (BIOS:4364h,
`OFFS_IRQ_PARAM`) and the bytes land at BIOS:5800h, both readable by the PC -
so PMDMA programs channel 1 four ways (sb.inc's sequence; the same spaced by
I/O reads; PMINIT's order; the page first), runs one 64-byte single-cycle DSP
transfer with the speaker off after each, and prints programmed against copied
and how many bytes arrived, then a verdict line. No stream runs, so nothing is
left to crash. Each variant has its OWN 64 bytes, because a card that keeps the
previous address would otherwise hand the right bytes from a stale register -
`tests/picomem.py`'s `pmdma` leg runs it whole against the snooper healthy,
blind to 83h and dropping close writes, and each must name its own fault (a
shared buffer reads RIGHT on the third). Open it, click the window or press R,
photograph it.

**PMDMA's first field run (2026-10-11): every variant "NO COPY", and that was
PMDMA's bug, not the card's.** The DSP answered at **240h** (the CMS holds 220h
again, SPEC.md 34.10.2), version 2.1, card on IRQ 5 - and the last line, the
8237 as the card's ROM had rewritten it, read **address 40BBh, count FFFFh**:
variant D's buffer was 8407:B, linear 8407Bh, and 64 bytes on is 840BBh. So the
card had copied D's 64 bytes from the RIGHT place and finished, and the short
burst of static the owner heard was the test pattern played. What PMDMA got
wrong was WHERE it read the card's parameter block: 4364h is the October 2026
firmware SOURCE's offset, and the November 2025 firmware's own ROM - pulled out
of `PM_W_11_16_25.uf2` and disassembled - keeps the whole shared area 200h
lower (IRR list 4156h, parameter block 4164h, `BV_DMANoUpdate` 400Ch, the
copy loop at ROM 2CE8h). PMDMA now FINDS the block by that copy loop's own
instructions rather than trusting a constant, and the copy's destination comes
from the block's +4/+6. The dispatch table at 1E8h is laid out for the doubled
index the firmware posts (IRQ 7 = 14 -> `int 0Fh`), so the interrupt route
itself is consistent on this ROM.

**So single-cycle copies work, and the question moves to the STREAM.** PMDMA
gains **variant E**: a 2KB ring of SILENCE, auto-init `1Ch` with a 512-byte
`48h` block at 16 kHz for two seconds, its own handler on the SB's line (every
one of 3, 5, 7 bar the card's), counting every copy the card asks for, every
one outside the ring, every copied byte that was not silence, and every block
interrupt - and whether it came as a real IRQ or the multiplexer's software
`int`. That is playback minus everything of os8088's that is not the DMA and
the interrupt. `tests/picomem.py`'s model streams too and must call a card that
reloads auto-init from the wrong place out.

**E's first field run (2026-10-11): one short click, then the machine froze at
once, nothing on the screen.** Nothing on the screen is PMDMA's - it painted
the report only at the end - but A-D had run to completion on the previous
build, so the freeze is E: **a bare auto-init stream of silence, with none of
os8088's sound code in it, stops this machine within moments.** That is the
failure Tracker and MIDIRack showed (their squeal being their data, E's ring
being silence), so it sits BELOW `sb.inc`. ETHER.DRV is not loading the card
meanwhile: it polls only inside a package's own socket calls. And on a 1.x the
CPU runs the multiplexer OUT OF THE CARD'S ROM on every copy - a card that
stalls or answers garbage there takes the CPU with it, which would fit both a
freeze and a soft reset.

PMDMA now paints after every step, and gains **variant F**, run BEFORE E:
the same ring played as CHAINED SINGLE-CYCLE blocks - `14h` per 512-byte
block, the 8237 and the DSP re-armed from our own handler, never auto-init -
which is the shape `sb.inc` already plays for a DSP 1.x. If F behaves and E
freezes, the workaround is to make `SOUND.DRV` take that path on a PicoMEM
1.x. `tests/picomem.py`'s model gives exactly that split for a card that
breaks only auto-init (F behaves, E leaves the ring), and both behave on a
healthy one.

**F and E's field run (2026-10-11): no freeze, several blips - and every copy
LEFT THE RING, in both.** F made 4 copies and E 2, all outside the ring, 512
and 256 bytes that were not silence, and **no block interrupt at all**. The
same run's A-D were the answer: **A (`sb.inc`'s back-to-back order) WRONG
ADDRESS, B (the same writes spaced) RIGHT, C (PMINIT's order) WRONG PAGE ONLY,
D RIGHT** - where the previous build's run had them right. So the card's snoop
**misses 8237 writes that arrive back to back on this 286**, intermittently,
and E and F were programmed A's way: their streams were set up at an address
the card had half heard, which is exactly static and a machine that may or
may not survive what the card then does. The owner adds that under DOS, after
`PMINIT`, the card is as finicky as PicoMEM's own documentation says - many
programs freeze it or play nonsense, the listed ones work - which is this
fault seen from the other side: whether a program works is whether it happens
to program the DMA slowly enough.

The no-IRQ half is PMDMA's: the multiplexer delivers an audio IRQ only on a
line the 8259 has UNMASKED, and nothing had opened IRQ 7.

`SOUND.DRV` was given B's spacing in `sbl_dma_auto` on the strength of that
(+45 bytes) and PMDMA's E and F were programmed the same way, with the SB's
candidate lines opened for the two seconds.

**The next run (2026-10-11) took the spacing back out.** A RIGHT, **B (the
spaced one) WRONG PAGE ONLY**, C RIGHT, D WRONG ADDRESS - the failures had
moved, and F, spaced, made 254 copies of which 188 left the ring, with the
IRQs now arriving (61 of ~63, all the multiplexer's software `int`). It played
a long string of low noise broken by blips, and then froze in E. But the WRONG
VALUES had not moved, and that is the finding. Every wrong copy in both runs:

| run, variant | programmed | the card copied from | what it heard |
|---|---|---|---|
| 2, A | 8F7D5 | 8F7**02**, len 128 | address low **02** - port 02h |
| 2, C | 8F855 | **3**F855 | page **3** - port 83h in a 20-bit space |
| 3, B | 8BD4D | **3**BD4D | page 3 |
| 3, D | 8BDCD | 8BD**02**, len 128 | address low 02 |
| 3, F | 8BF0D | **3**BF**02**, len 128 | both |

and the 128 is a copy capped by a count heard as 0303h - port 03h, twice.
**The card records the PORT NUMBER in place of the byte written to it**: it
samples the ISA address where the data should be, on some writes and not
others. That is per write and in the card, so no order or spacing of ours
cures it, and it is the same fault behind the owner's DOS report - after
`PMINIT` the card is as finicky as its documentation says, many programs
freezing it or playing nonsense and the listed ones working. The spaced
writes are out of `SOUND.DRV` again (SPEC.md 34.10.4).

PMDMA now measures it rather than reasoning from five copies. **G** makes 32
single copies with sb.inc's writes as `out imm8, al` and 32 as `out dx, al`
and scores each field right, THE PORT'S NUMBER, or anything else - the `dx`
form has no port byte in its instruction stream, so the port number turning
up there too puts it on the ADDRESS LINES and not the prefetch. **E** becomes
a VERIFIED START: it checks the card's first copy against the ring and starts
again until the card heard it (up to 8), printing how many starts that took
and the count the card meant to leave after its first copy (077Fh if it heard
2047 too). If a verified E plays clean, that is the shape of a `SOUND.DRV`
fix; if it still freezes, the misheard field is one a first copy cannot show
(the mode), or the card. F is gone - G measures what it was asking.

**G's and the verified E's run (2026-10-11): G read 64 of 64 right - so the
card is NOT mishearing at random - and E's verified start failed EIGHT TIMES
OUT OF EIGHT**, every start the page heard as 3 and nothing else (the card's
first copy left address BC9F and count 077F behind: it had the address and
the count right). A-D read exactly as the run before - A right, B WRONG PAGE
ONLY, C right, D WRONG ADDRESS - so for one build it is DETERMINISTIC, and a
retry of the same writes at the same moment is misheard the same way. The
blips sounded different on a couple of starts this time. The 286's BIOS setup
has no bus or wait-state options at all, only the hard disk.

Laid side by side, two things line up with every miss across the three runs:

- **The address LOW BYTE's value.** Every wrong low byte was written as C0h or
  more - D5 (run 2's A), CD (run 3's D), DF (run 4's D) - and every right one
  under it: 0D, 15, 1F, 4D, 55, 5F, 8D, 95, 9F. Which variant holds the
  run's C0h-and-up quarter is the buffer's position, which is why it moved
  from A to D between builds and stayed on D between two runs of one.
- **I/O READS just before the page write.** B (four `in al, 21h` before every
  write), run 3's spaced F, and E's spaced starts eight times out of eight
  lost the page; the same writes back to back - A, and G's sixty-four - kept
  it. Run 2's C is the one page loss with no reads before it.

So PMDMA's G becomes a set of SWEEPS, which it can afford because the card
only ever READS a copy's source: the address low byte, the high byte and the
page each through all sixteen high nibbles with the other two held at 5515h
and our page, two copies a value, then sixteen copies at the held values
back to back and sixteen with four reads before the page write - one
character a copy, `.` right, `l h p` that field heard as the port number,
`L H P` wrong some other way, `C` the count. And E goes back to `sb.inc`'s
own order, back to back, with each retry made a little later than the last
(touching no port while it waits), so a verified start is no longer the same
misheard writes eight times over.

**The sweeps' run (2026-10-11) put it on ONE BIT.** The address LOW byte,
swept through its sixteen high nibbles with everything else held: 05-35 and
85-B5 right, **45-75 lost the page, C5-F5 lost two or more fields** (the low
byte and the count, as D always had). The high byte and the page read right at
every value, and so did sixteen copies with reads before the page write - the
reads were never it. **So the card trips on bit 6 (40h) of the FIRST byte
written to a register pair**, which is every miss in every run: B's low byte
was 7E, D's FE, run 2's A D5, and E - whose ring sat at 3E and still lost the
page eight times - writes its count as 07FFh, whose low byte FF is the first
write to port 03h. The same disks reproduce it exactly, run after run.

What that buys is a fix that does not depend on timing at all, and the
question is only which. PMDMA's G now sweeps the low byte under four ways of
writing the same values - plain, ~1 ms of nothing after every write, the
whole sequence twice, the page written again after the rest - sweeps the
count's low byte, and prints what the card actually heard for 45 and C5. E
makes each of its eight starts a different way (`starts until heard` is the
way that worked: 1 plain, 2 slow, 3 twice, 4 page again, then their
combinations). If one of them is clean, it goes into `sbl_dma_auto` on a
PicoMEM; if none is, the way out is VALUES - a ring whose start and length
keep bit 6 clear in both low bytes.

**The cures' run (2026-10-11): none of the four is one.** Plain, slow (~1 ms
after every write), twice and the page again all read the IDENTICAL pattern -
45-75 `PP`, C5-F5 `**` - so it is the values and not the writing, and no
order, delay or repetition of ours will move it. What the card heard: 45 as
`5545 page 0003 len 0040` (the page written as 08, heard as port 83h's 3) and
C5 as `5502 page 0008 len 0080` (the low byte heard as port 02h, the count
wrong). And the COUNT is stricter than the address: its low byte at 0F-3F was
heard, and at 4F and every value above - 8F-BF included, which the address
gets away with - the page was lost. E's eight starts lost both again: ring at
A6, count 07FF, heard as `3AD0:0002` with a count of 037F.

**The firmware says how it can be at all** (FreddyVRetro/ISA-PicoMEM,
`src/isa_iomem_m2.pio`, the 1.x's bus program): the PIO reads the address on
the multiplexed AD pins, switches the multiplexer to DATA, and *"Data is read
after by the Pico core (Not PIO)"*. A core that reads before the data has
settled reads what the pins still hold - the address's low byte, the port
number. `dev_dma_iow` itself is a plain switch with no value in it anywhere.
WHY bit 6 of a pair's first byte decides it is not in the source; the photos
are what say it does, and say it the same way every run.

So PMDMA now asks the question SOUND.DRV needs answered - which VALUES does
this card hear: the low-byte sweep again as the control, the count's low byte
and its high byte swept, a grid of the address's low byte (05 45 85 C5)
against the count's (0F 3F 4F 7F 8F BF CF FF), and E's starts are eight
different RINGS (start low byte / count: as found/07FF, 00/07FF, 00/0800,
00/0820, 20/0800, 80/0800, 00/0400, 00/0200), each verified by address, page
and the count the card leaves after its first copy. The start that is heard
is a ring SOUND.DRV can be given.

**The grid's run (2026-10-11): no ring of values is safe.** The count's
HIGH byte failed at every value but 0 (`count hi n, lo 3F`: `..` then `PP` to
F), so any stream longer than 256 bytes is misheard; E's eight rings all
failed (the last, 00/0200, heard as `39F0:0002`). The grid was not even
consistent with the run before it: the count's low byte now failed from 6F
where it had failed from 4F, and address 45 and C5 were HEARD with a count
of 0F. A values rule that moves between runs is not the mechanism.

**The firmware is.** In the 1.x's bus loop (`src/pm_isa_rp2040_m2_dev.h`,
identical in the 2026-06 source), an IOW to one of the card's ports is
handled `ISA_IO_Addr = pio_sm_get_blocking(...)`, `pio_sm_put(...)`, one
`nop`, then `ISAIOW_Data = gpio_get_all() >> PIN_AD0` - the data is sampled
a few core cycles after the PIO flipped the multiplexer from address to
data, with no wait for the 286 to have driven it. An early sample reads what
SD0-7 last held. **And in both ways PMDMA writes, that byte is the PORT
NUMBER**: `out 02h, al` puts its own immediate on the bus as it is fetched,
and the table emitter reads the (port, value) WORD - its value byte is odd,
so the low lines carry the even one, the port. That is every "heard as the
port number" in five runs, and a sampling race explains a pattern that is
stable within a run (the same code, the same bus) and moves between builds.

So the cure is to make the last thing on SD0-7 before each OUT the VALUE:
store it at an even address and read it straight back, then `out dx, al`.
On any other card it is two moves. PMDMA's G now runs the low-byte sweep and
both count sweeps ECHOED beside the plain control rows, and E's starts mix
echoed rings (as found, 00/07FF, 00/0800, 00/0400, with slow and twice) with
the plain one SOUND.DRV uses today. `tests/picomem.py` models exactly that
card - a write whose value has bit 6 set sampled from the last even byte
read - and the row goes red if the echo is taken out. If the field's echoed
rows read clean, the echo goes into `sbl_dma_auto`.

**The echo's run (2026-10-11): it changes nothing, and that closes the
software side.** The echoed low-byte row reads exactly as the plain one - 45-75
lose the page, C5-F5 lose the low byte and the count - and so did the slow,
twice and page-again rows a run before: five ways of making the same writes,
four builds, one pattern. A-D obey it to the letter this run too: A at low
byte 51 lost the page, C at D1 lost the low byte and the count (`8340:2`,
len 128), B at 91 and D at 11 were right. The count's high byte failed at
nearly every value from 1 up, echoed or plain, so **no DMA cycle longer than
256 bytes is reliably heard** - which is every stream `SOUND.DRV` makes. E froze
the machine before printing anything.

What is established, for whoever takes it further: the card mishears an 8237
write as a deterministic function of the VALUES written, not of their timing,
order, spacing, repetition or what precedes them on the bus; every wrong value
it records is a port number (02h for the address, 3 for the page, 03h in the
count); `dev_dma_iow` holds no value dependence, so it is in the capture below
it. PicoMEM's own documentation already lists which DOS programs work on a 1.x,
and the owner's DOS experience matches - the listed ones work, most others
freeze or play nonsense. On the 2.x, which takes the transfer over real DMA
lines, none of this applies and the Sound Blaster plays.

**Not the card's other work either.** With the USB mouse off (the owner
found it saved unwanted after a reboot) PMDMA read the same; with Ethernet
unticked, the same. So the card's USB host and NE2000 emulation are not what
makes it mishear.

**The USB Mouse tick that will not come off** is a second fault found on the
way: on the PicoMEM 1.x, clicking USB Mouse in the Drivers page leaves the box
ticked and the status line unchanged - with the card's own mouse plugged in the
pointer dies at once (detach turned the card's mouse off), with a PS/2 mouse
nothing visible happens at all - while Ethernet's tick comes off in the same
boot, and the setting IS saved unwanted (it is off after a reboot). The same
untick on the CH375 path frees the row and redraws it under MartyPC, with the
click on the box itself, so the panel and `drv_unload` are not wrong in
general. PMDMA's D key now prints the Drivers page as the kernel holds it -
every row's segment, entry, class, want and error, `[drv_wcnt]`, int 33h, the
pointer class's published segment and USBMOUSE.DRV's own `um_pm`, `um_alive`,
`um_stop` and `um_btn` - with offsets generated from the build
(`tests/pmdma/mkkern.py`). D before the click and after it says whether the
row was freed and only the box is stale, or the row was never freed and why.

**D answered it in one pair of photos (2026-10-11).** Before the untick: USB
Mouse at segment 9140, want 1, int 33h 9140:0155 (the driver's), workers 0.
After: want 0 and int 33h back at the BIOS's F000:D265 - detach had run to the
end - and the row STILL at 9140, workers still 0. So `drv_unload` was not
waiting on anybody; it was handed the wrong row. USBMOUSE.DRV's PicoMEM detach
restored BX before calling `um_release`, which zeroes BX first thing, so the
kernel freed offset 0 as the row (SPEC.md 9.12.7). Fixed by restoring BX after
the release; the unicorn leg now checks BX on both verbs. The fix changes
`USBMOUSE.DRV` only.
**Confirmed on the card (2026-10-11)**: the tick comes off.

**Into the firmware (2026-10-11).** Nothing a driver writes avoids the
mishearing, so the next instrument is the card's own. The PicoMEM firmware
builds here: `Elendilon/ISA-PicoMEM` branch `os8088-pm114` is the 1.14 board
(`PICOMEM_BOARD "PICOMEM"`, `pico_w`, USB host on), built with that fork's
`tools/build-linux.sh` against Pico SDK 2.2.0 and TinyUSB 0.21.0. The reading
of the source that makes it the suspect: the 1.x core reads an IOW's data with
`gpio_get_all()` one instruction after it hands the cycle to the PIO, before
the wait state it asserts can have held the PC, so what it latches can be the
multiplexed bus still carrying the ADDRESS - and every wrong value recorded is
a port number. The diagnostic build re-reads the data lines ~1 us later, while
IOCHRDY holds the cycle, and logs both (port, early, late, sequence) in the
last 1KB of the card's dual-port RAM (`DMALOG1` at BIOS:5C00). A mode byte at
BIOS:5C08 picks which one `dev_dma_iow` is handed: 0 the stock early read, 1
the late one. PMDMA's G page finds the log, sweeps the low byte EARLY, prints
the last ten writes for low bytes 45 and C5 with `<- DIFFER` where the two
reads disagree, then sweeps the low byte, the count's high byte and its low
byte LATE, and leaves LATE on so a player can be tried in the same boot.
`tests/picomem.py`'s `fw` fault models exactly that firmware and checks the
page reads it. A clean LATE sweep is the fix; a LATE that mishears the same is
the capture ruled out and the bus timing next.

**The first two firmwares did not boot, and why (2026-10-11).** Built from the
only source published after the November 2025 firmware - the June 2026
PicoMEM 2 source - a 1.14 never lit its LED and hung the PC after the option
ROM. That source dropped two things a 1.x needs: `CYW43_PIO_CLOCK_DIV_INT=4`
(the Wi-Fi chip, which drives the LED, clocked twice as fast at 280MHz) and
1.20V at 280MHz on an RP2040 (it set the RP2350's 1.15V). With both back and
the 2025 recipe - SDK 2.1.1, wbcbz7's `rp2040-epx-only` TinyUSB - it boots,
connects to Wi-Fi and runs os8088. **The saved PICOMEM.CFG from the November
firmware is not read correctly by it**: ETHER.DRV said no hardware until the
file was deleted and the same settings entered again in the menu.

**What the log said (v1).** The early and late bytes of the card BIOS's own
DMA update (`PCC_DMA_WRITE`: the flip-flop, the address 5585 = 5545 + 64,
the count FFFF) agree and are right. The last four writes PMDMA makes before
the copy - count high, mode, PAGE, unmask - were logged at ports **81, 82, 83,
84** (and 01-04 in the C5 run), each with the port number as its early byte,
so the page write was taken with 83 as its data - the `page 0003` PMDMA
reports. The late read, ~1 us on, was 50 52 A0 56: the bus had moved on to the
next cycles, so the card does not hold the PC for as long as the code
assumes. An incrementing "port" is what the low address byte of byte-wide
memory fetches looks like, so the open question is whether these were I/O
writes at all. Log v2 (the same branch) records, for every DMA-register write,
the full address the PIO latched - an I/O cycle has A19-A10 zero - and 16
samples of the data, command, multiplexer and IOCHRDY lines ~90 ns apart, so
each write is a timeline. PMDMA's G prints the last 16 writes behind a copy
of 45 and one of C5, and PMDMA now saves the whole report to `PMDMA.TXT` after
G (before E, which can freeze), after E and after D.

**Log v2 found it (2026-10-12): the card decodes DMA cycles as CPU writes.**
Every write PMDMA itself makes was heard exactly - stable data, the wait
state held (ctrl 48), the page 08 right. The bogus entries were not CPU
writes at all: their latched address was `0F080`, `0F082`, `0F084` (`0F000`,
`0F002`, `0F004` in the C5 run) with IOW, no wait state and the multiplexer
back on the address - the bus program's path for a cycle taken with AEN
high, which answers the real A0-A7 under a stand-in for A8-A19. The stand-in
left A10 clear, and the I/O decode indexes its table with A3-A10, so a DMA
cycle was decoded as an I/O cycle to its own memory address's low byte. The
8237 really does run channel 1 on this 286 once it is unmasked, so a
transfer from xx45 walks xx45..xx84 and "writes" ports 80-84 - 83 is
channel 1's page, given 83 as data: `page 0003` - and one from xxC5 wraps
through 00-04, the address and count. That is every row of the earlier
sweeps: the page lost from low byte 45-75, the address and count from
C5-F5, every count past 256, and a "port number as data" every time,
because the data IS the address. The fix is one constant in the firmware
(`0x0FFFFF0F0` -> `0x0FFFFF0F4`, A10 set, so the index lands on ports
400h-4FFh, which nothing maps; the memory decode reads A13-A19 and is
unchanged) - Elendilon/ISA-PicoMEM `os8088-pm114` 0bc4680. Nothing in
os8088 could have avoided it: no driver chooses where the 8237 walks. A DMA
read cycle (a floppy's, say) decoded onto a device's IOR would also leave
the core out of step with the bus program, which is a candidate for the
freezes. **Confirmed (2026-10-12)**: with the fix PMDMA reads right on every row, and
the Video Player and Tracker play without freezing.

**What was left: playback at a quarter to a tenth of its speed.** The owner's
recording of BEVERLY.MOD is ~110 ms of sound, then ~600 ms of silence,
round and round - not slow sound, bursts. The v2 log already said why: the
8237 ran channel 1's transfer the moment PMDMA unmasked it, before any DSP
command, so channel 1's request line is HELD on this 286 with nothing
asking (a 1.x drives no DMA line). In auto-init the 8237 then never stops,
and every stream's DMA cycles come off the CPU for as long as it plays. A 1.x
does not need the channel open - its firmware never reads the mask bit - so
`SOUND.DRV` now probes at attach (one byte, single cycle, the DSP idle) and,
where the 8237 completes it unasked, keeps channel 1 masked at every start
(SPEC.md 34.10.5). A 2.x, whose DRQ1 is quiet until its DSP asks, is
unchanged.

**It changed nothing (2026-10-12).** Tracker and the Video Player play in the
same bursts with the channel masked, and the same run's PMDMA E is the
number that says where NOT to look: **250 copies and 62 block IRQs in 2 s**,
exactly a 16 kHz auto-init stream's, every one delivered as the
multiplexer's software `int` (`...as real IRQs 0`). So the card copies and
interrupts at full rate for a stream PMDMA drives, and the gap is in what
`SOUND.DRV` and the players do differently - block size, pause and resume,
direct or double-buffered, the feed. `sbl_isr` was checked for the obvious
suspect, an IRQ 7 dropped as spurious because the 8259 never saw it, and
does not do that while a block is expected. SOUND.DRV now counts its ISR
entries, the strays, resumes and watchdog stops beside the underruns it
already counted, and PMDMA's S key reads them with the stream record - two
snapshots a second apart - while a player runs.

**S answered where the time goes (2026-10-12).** Tracker (22 kHz, direct
ring, 2KB blocks, a 16KB ring) in one second: **2,048 bytes fed, 2,048
played, one block IRQ, one underrun, one resume** - and no strays, no
watchdog. The Video Player (5.5 kHz, 256-byte blocks, external ring) had
ended on the watchdog after 13 underruns. So `SOUND.DRV` and the card play
every block they are given, on time, and the PRODUCERS deliver about a tenth
of what they need: Tracker wakes every tick and may mix six halves a pass,
and the Video Player mixes nothing at all, so the machine itself is losing
most of its CPU while a stream plays. The probe that would have kept DMA
channel 1 masked read the line QUIET (`DRQ1 kept masked 0`) - it asks with
the DSP idle, and the v2 log saw the 8237 walk a transfer only after a DSP
start. The 1.14 schematic carries DRQ1 only as a connector label (the IRQ
lines it uses appear twice, the connector and the jumper), so the card does
not drive it. PMDMA's S now also samples channel 1's live 8237 count and
counts the CPU its own task got in that second, and M / U mask and open the
channel live - with `SOUND.DRV` told to keep it so - for an A/B by ear.

**And that was it (2026-10-12).** S with nothing playing: the count still at
1B3B, **0x1FE01** loop passes in the second. With Tracker playing and the
channel open: the count falling 062F, 05BC, 054B ... ~113 bytes a read, and
**0x311B** passes - **9.6%**. After M: still at 28FF, **0x1E195** passes -
**94%** - and BEVERLY.MOD played smooth, the Task Manager reading 25-80%.
The line is quiet with the DSP idle, so attach cannot see it; `SOUND.DRV`
now watches for it while a stream plays (SPEC.md 34.10.5): `pm_runaway`, on
the watchdog's tick, masks the channel the first time its count falls more
than 32 bytes across ~100 bus cycles. The idle-time probe is gone.

The Video Player still stutters while it reads from the PicoMEM's emulated
hard disk - slow picture, repeated and dropped sound - and plays smooth once
the rest of the file is in RAM, or for a file that fits XMS. That is next,
and it is the disk and the sound sharing one card.

The play is fullscreen, so S cannot be pressed during it. The card BIOS's
int 13h (pmbios.asm, `PM_Int13_MyDisk`) hands each call to the Pico and then
runs the Pico's own copy loop on our CPU - the same PC-command channel and
the same Pico main loop the Sound Blaster's copies use - and HDD.DRV's BIOS
rung reads to the CYLINDER's end, up to **127 sectors in one call**. So the
suspect is one long call with no sound copied in it. HDD.DRV's cap was
made a byte (`hd_runcap`, after the marker `RUNCAP`, 127 by default) and
PMDMA's H key cycled it 127 -> 32 -> 8 live, for an A/B on the same video
(both since REMOVED - the A/B below found nothing, and HDD.DRV is the
constant 127 it was);
the Video Player built with `VPDIAG=1` says after a play, on its info card,
how far the reader led the picture and how often the card ran dry.

**The disk was not the reader's problem (2026-10-12).** Three plays of a
460 KB/s Mode X clip at caps 127, 32 and 8 read the same: 361 of 361 drawn,
no stalls, no pauses, nothing late, the reader never fewer than 6 chunks
ahead, the card dry 0 times - and **356, 357 and 355 ticks for a 273-tick
clip**. S across each play: 649 block IRQs (the whole sound) and no
underrun until the end. So every block arrived and the player was never
short; the CARD's clock ran ~30% slow. In the firmware the SB's virtual DMA
(the copy requests, the FIFO, the block IRQ) is `sbdsp_dma_worker()`, run
only by the Pico's main loop - and an int 13h holds that loop for the whole
call, pumping the mixer per sector but never the SB. The fix pumps the SB
worker in the disk loop too, and while the PC copies each sector
(Elendilon/ISA-PicoMEM `os8088-pm114`, `pm_audio_pump`); PMDMA's P key
flips it off and on for an A/B.

**The pump worked, and left a microstutter (2026-10-12).** The same clip:
**292 ticks of 273**, and its 10 pauses all the STREAM's (`Dry 10/10`, lead
down to 2) - at 460 KB/s the card's disk does not keep up, and a lighter
encode plays in very nearly real time. But both still drop 2-6 ms of sound
several times a second while the disk works (a phone recording: 107 gaps
in 16 s, irregular), and neither does from RAM. The card's mixer abandons an
output buffer the moment the SB's FIFO is empty, so the FIFO is running
dry. The firmware now keeps an audio health record at BIOS:5F80h ('AH01':
FIFO empties and lowest level, the timer's backlog, the longest worker
gap, the longest copy wait, int 13h calls and their time) and PMDMA's A
key reads and clears it: A, play, A.

**What the record said, and the change it led to (2026-10-12).** `CGAWolf2`
from XMS, smooth, against `SnowWolf2` off the card's disk, stuttering: the
longest gap between SB worker passes was **168 us against 42 ms** (an SD
read the pump cannot reach), the timer's backlog **127 samples against
530**, and the longest copy wait the same ~11.4 ms in both. That last one is
the defect under the symptom. The FIFO is filled JUST IN TIME off the sample
timer, so the only sound in hand is what it waits for before it starts -
512 samples, 46 ms at 11 kHz - and the virtual DMA copies **128 bytes a PC
round trip**, single-buffered, which is 11.6 ms of 11 kHz sound per trip of
up to 11.4 ms. While the PC is inside the card's own int 13h the supply
barely matches the play, the cushion never comes back after one SD read,
and the next one empties it. The `AH02` firmware copies **512 bytes a trip**
(a copy of up to 768 fits the 1KB PC buffer, and the card BIOS moves a
16-bit length with `rep movsw`) and starts the SB's FIFO at **1,024
samples** of a 2,048 FIFO - 93 ms at 11 kHz, at the cost of 46 ms more
sound latency. A sound shorter than the start level, which stock already
held back below 512, is played once its DMA has stopped. PMDMA's B key flips
the byte at BIOS:5F85 back to stock for an A/B, and A on that firmware names
which path ran.

**That changed nothing you could hear, and the reason is one level further
out (2026-10-12).** With `AH02` the copies fell from 1,299 to 326 for the
same 166KB of sound and the backlog peaked at 472 samples, well inside the
1,024 held - and it still stuttered the same. The FIFO is not the last
buffer before the speaker. The mixer turns it into 64-sample output buffers
at 49,716 Hz (1.29 ms each), the I2S DMA plays them from an interrupt, and
the mixer runs ONLY in core 0's main loop - and stock keeps **four** in
flight: **5.1 ms**. Every stall of that loop longer than 5 ms (an SD read is
up to 42 ms) left the I2S nothing to play, and it played a silent buffer
per 1.29 ms until the loop came back: the 2-6 ms gaps, and why RAM, where
the loop never stalls longer than 168 us, was clean. The SB FIFO's own
cushion is what the mixer then catches up from, so the `AH02` change stays.
The first `AH03` queued **47** (60 ms) and **froze the card at boot**:
audio starts before the NE2000, the 12.5KB pool took the heap the NE2000's
unchecked 32KB `malloc` needed, and nothing after the option ROM ran. So the
queue stays at the stock 4 and the stall is fixed where it happens: the SD
driver already mixed once per block, but not while it WAITED - for a read's
start token or for the card to come ready, which an SD card can stretch to
tens of ms - and those loops now mix as they poll. The int 13h read path
also waits for the PC's previous sector copy with the audio pumped, where
`PC_MemCopyW_512b`'s own wait (up to 20 ms) pumped nothing. Firmware RAM is
24 bytes over `AH02`'s. A counts silent buffers, the longest run of them,
the mixes run inside SD waits, and the heap never yet handed out; B flips
the SD-wait mixing to stock with the rest.

It booted, and sounds much better - but the A/B says the SD-wait mixing is
not why. Both arms carry the pumped copy wait: os8088's arm fed the speaker
216 silent buffers (longest run 29, 37 ms) and stock's 173 (13), with 1.1
million mixes inside SD waits in the first and none in the second, so the
waits were not where the rest of the silence was, and two plays differ more
than the arms do. The card's heap had 12KB never handed out. `AH04` counts
each silent buffer against what core 0 was running when it was played (the
I2S interrupt runs on core 0, on top of the stall): the main loop, the USB
host, the SB worker, mixing, the 100 ms housekeeping, a PC command, int 13h,
FatFs and the SD transfer, an SD wait, the PC's sector copy, an unpumped PC
command end, a network send.

That build froze os8088 at the desktop, and so did the narrower one and the
last firmware that had booted - so it was the INSTALLED IMAGE, damaged by an
earlier freeze, and it booted again once reinstalled. (Keep a copy of the
image before reinstalling over a freeze; this one was not kept.) The
reading on the narrower build: **236 of 246** silent buffers inside int
13h, outside FatFs, the SD transfer and the pumped sector wait, and 10 in
other PC commands. What is left in there is `Send_PC_CMD` and the `PC_Wait_*`
loops, which spin on the PC - busy in one of its own interrupts for
milliseconds at a time - with nothing mixing. The next firmware pumps the
audio in them for the length of an int 13h, on core 0 only.

**It worked: 246 silent buffers became 12**, and those twelve were ONE run
(15 ms) in a PC-command wait - most likely a command other than int 13h,
where the pump stays off (the reading before had 10 there). `AH05` names
the site and the PM command for the last silent buffer and for the longest
run, and makes `AH_UNDER` count the SB FIFO's dry spells once each and only
while its DMA runs - before, it counted every mixer pass that found the
FIFO empty, the idle after a play included, so it said nothing.

`AH05` on three videos: Bad Apple 320 and 640 **no silent buffer at all**,
Snow Wolf 2 one run of 12 at `0A88h` - PCCMD inside `CMD_Int13h`, which is
`PC_End`'s handshake, after the handler had returned and the pump was off;
the pump now stays on through it. Each play shows ONE FIFO dry spell, which
is the fill to 1,024 at the start. A 420 KB/s video plays clean by ear. What
is left by ear is not silence: **crackles and pops** - continual in Bad
Apple 320, ~4 in the others - which neither counter sees, so they are WRONG
samples rather than missing ones. Open; the first question is whether B's
stock copies (128, a ~190-byte read-ahead against 512's ~768) change them.

**On `PM114_pcend` (2026-10-12) both are gone**: Snow Wolf 2's last dropout,
and the crackles too - including Bad Carrot 320, which had been crackling
**two or three times a second**. Nothing in pcend can account for crackles
(it moves one hook clear past `PC_End`, a silence fix, and silence was
already zero in the crackly runs), and the 512-byte copies were on in both
the crackly runs and the clean one, so the crackles were INTERMITTENT and
state-dependent rather than fixed. One correlation, unproven: the crackly
runs, and both desktop freezes in the same session, came after FTP use -
FTPD listening and the card's Wi-Fi busy, and the card's NE2000 is serviced
by the same core 0 that mixes. If they return, note whether FTPD was up and
replay with it closed. Meanwhile pcend is the firmware to keep: the record
and the A/B switch cost a few bytes and keep A and B useful.

Two things that are true of BOTH cards and are not defects: inside DOS
the USB mouse does not move (DOS owns `int 33h` for its bracket, SPEC.md
9.12.7), and on a 2.x the Sound Blaster cannot DMA from memory the card is
itself emulating (§34.10.1), with the DMA jumper on **1**.



**Where it was left (2026-10-12, the clean-up).** What SHIPS: SOUND.DRV's
`pm_runaway` and `sbl_drqmask` (SPEC.md 34.10.5) and USBMOUSE.DRV's detach
fix; HDD.DRV is back to `elendilon`'s bytes and SOUND.DRV's event counters
(`sbl_n_isr` and three more, PMDMA's S rows) are gone. The firmware's fixes
are on in every build of `os8088-pm114` - the A10 DMA decode, the disk-loop
and PC-command pumps, SD-wait mixing, 512-byte copies and the 1,024 start -
and everything that measured them is behind its `OS88_DIAG` CMake knob, off
by default (its BUILDING.md lists both). `tests/pmdma` stays in the tree and
on the two pmsys test disks: its A, B and P keys answer "no record" or "no
switch" on a default firmware, and work on an `OS88_DIAG=1` one. Tested on
ONE 1.x in ONE 286. The 2.x in the 5150 runs its own firmware, not this
branch, and has not been re-checked: what this work changed for it is
SOUND.DRV's runaway test, which runs on every PicoMEM and must leave a 2.x's
real DMA alone (it moves ~5 bytes in the test's window; `PM_RACE` is 32).

**The crackles, found (2026-10-12).** They came back, and the shape was the
clue: a play crackled from start to end or not at all, cleaner for its first
seconds and worse as it went, and the first play after a boot was always
clean. Neither counter saw them because no sample went missing: SOUND.DRV
was overwriting ring bytes the card had not read yet, with sound ~1.5 s
later, because the card's block IRQ said they had been read. Two defects, one
symptom. The firmware raised the IRQ off its sample TIMER, before the copy
had brought the block in. And a copy is a whole 512-byte block, so a
stopped stream leaves up to 767 bytes of the old ring in the card's buffer:
SOUND.DRV stops with D0h/DAh and no DSP reset, so nothing cleared them, and
the NEXT play fed them to the FIFO first and counted them as its own - every
IRQ of that play early by as much, for the whole play. The IRQ is now sent
when the transfer reaches the block's end, and the leftover is dropped when
the PC programs the 8237 again (`AH08` counts it, PMDMA's A page). Nothing
in os8088 changed for it. **~30 openings of the videos on the drive since,
none crackled.** The fixes are one commit, `pm1x-sb-fixes` on
Elendilon/ISA-PicoMEM, written for upstream, which also carries the
multi-sector disk read (docs/reports/VIDDISK-PICOMEM1-286-MULTI-2026-10-12.md); `os8088-pm114` is that commit
plus the 1.14 build setup and the `OS88_DIAG` diagnostics, rebased onto it
whenever it changes.

## 67. 286, PicoMEM 1.x USB mouse: after a Video Player play the pointer is dead and the keyboard is not (FIXED — a driver move left `int 33h` on the old copy: SPEC.md 66.6.3.1)

Reported by the owner on their **real 286 with a PicoMEM 1.x**, mouse through
`USBMOUSE.DRV`'s PicoMEM backend (SPEC.md 9.12.7), no sound card, the speaker
muted for a banked file. `SnowWolf3.V88` (Mode X, 320x179, 24 fps, 15.1 s)
plays full screen; the desktop comes back with the player's window and the
keyframe, and then **the pointer never moves again**. It looked frozen, but
Space played the video again: the machine was alive and only the mouse was
dead. Any video did it.

**The cause is not in the player.** The player posts a heap compaction
(SPEC.md 66.4.3, `OSAPI_MEM_COMPACT`), and a driver image is a movable claim
(66.6.3). The kernel rewrites every word naming the moved image, and in the
interrupt vector table it rewrote only the hardware IRQ vectors - 66.6.3.1's
contract said a driver hooks its own IRQ and nothing else. This backend has to
hook **`int 33h`**: the card's IRQ multiplexer hands each report to
`int 33h AX=0060h`. So after the move the vector named the vacated copy. Its
bytes were still intact, so the card's next report ran the OLD `um_pm33`,
which fed the report with the OLD segment, and `OSAPI_MOUSE_FEED`'s fence
(`ES == [drv_fseg6]`, already the new segment) refused it, every time. Nothing
crashed and nothing else was wrong, which is what the owner saw. A later claim
landing on the vacated bytes would have turned it into a crash on the next
report.

It "came in with recent work" because the backend is two days old: the
player's compaction is older, and the CH375 backend hooks no vector at all.
Anything that compacts the heap would have done the same - Tracker opening a
large module, a claim that has to pack - and the player was simply the
program this machine ran.

**Fixed** by putting `int 33h` in the compactor's `ES = 0` patch rows beside
the sixteen IRQ vectors: **4 bytes of `.text`** on kern_big (kernsize +6),
kern_small unchanged. `tests/drvmove.py` plants `int 33h` on the RAM disk's
image before the forced move and reads it after; it is red with the row taken
out and green with it.

**On the card: not reproduced since the original report** (the owner,
2026-10-15). Videos have played since without the pointer dying. Whether
that is this fix, or whether the condition simply has not come up again, is
unknown. If the pointer is ever dead after a play again, reopen this entry.

---

## 68. Pravetz 8088: reported as unable to use cylinder floppy reads, and booting "fine but longer" (OPEN - which disk, and which rescue, are not known)

**The report** (the owner, 2026-11-08, in the big review's answers): one known
machine, a Pravetz 8088, cannot use cylinder floppy reads; it boots fine
today, but more slowly. The owner asked whether this meant the boot canary
(SPEC.md 18.93.1) had broken recently.

**What is established** (docs/reports/big-review-2026-11-08/followup-canary.md,
from the code and `git log`, nothing booted):

- **No record in the tree says a Pravetz cannot do cylinder reads.** The one
  Pravetz record is #343 (`974c976d`, 2026-11-06): the Pravetz 16S / CPU12
  Plus ROM answers `int 15h AH=C0h` with IF left clear, and the serial-mouse
  reset then waited for ever (SPEC.md 9.7.2). `tests/pravetzboot.py` boots
  86Box's model of that machine on the 1.44MB disk and reads neither
  `boot_cylrun` nor `b2_cylok`, so it has never asked this question. This
  machine is not in note 31's BIOS survey.
- **"Boots fine but longer" is what a WORKING rescue looks like.** Stage 2 has
  two: `read_run`'s retry catches a ROM that ERRORS on a crossing run (three
  attempts, then `.rerun` reloads at the track bound - it does not depend on
  the canary at all), and the canary catches one that LIES (`CF = 0`, the
  other head's sectors). Both end in one more full load at the track bound,
  `boot_cylrun` = 0 and `b2_cylok` = FE, and the kernel cannot tell them
  apart afterwards.
- **The canary was inert on the 360KB and 720KB system disks** from
  2026-09-05 (KZIP the default) until the big review's BR-1 moved it to file
  sector 57 (2026-11-08, docs/plans/completed/BOOT3-PLAN.md 16.6) - but a LYING ROM
  booting one of those disks would not have booted fine in that window: the
  corrupt tail would have been expanded, most likely hanging the decoder. So
  the report is consistent with an erroring ROM on any disk, or a lying ROM
  on the 1.44MB disk, where the canary stayed live. It is no evidence that
  anything broke lately, and none that the old canary worked on 9-sector
  disks.
- **The instrument note 31 used no longer asks the question**: `rdiag360.img`
  is read by stage 1, which is track-bounded now (tests/rdiag.asm's header).

**Not known, and wanted:**

1. Which disk the reporter boots (360KB, 720KB, 1.2MB or 1.44MB), and which
   kernel (kern_big or kern_small).
2. Whether the ROM ERRORS or LIES on a crossing run. One run settles it on
   86Box's model, if that model matches the field machine (the row says it
   does): `pravetzboot` extended to read `boot_cylrun` and `b2_cylok` at the
   desktop and to catch `.rerun`'s caller - entered from `read_run`, the ROM
   errors; from the canary, it lies - on `os8088.img`, and once more with a
   360KB image on a `525_2dd` drive.
3. The Floppy page's Reads verdict on the machine itself (SPEC.md 31.14).

**What changes with the answer**: an erroring ROM needs nothing; a lying ROM
on a 9-sector disk is exactly what the new canary is for, and is the first
XT-class ROM of that kind on record (note 31 found none).


## 69. STPC 486 SBC: the PS/2 keyboard is dead on some boots and fine on others; only one PS/2 mouse is found (OPEN - fix landed, SPEC.md 9.9.1.1; awaiting the reporter's run of it)

**The machine.** An industrial half-size SBC: ST STPC 486-class SoC, 32MB, a
Phoenix "D486" BIOS, a Winbond W83977AF super I/O whose keyboard controller
runs AMI MEGAKEY firmware (the board has two 8042s, the STPC's and the
Winbond's), a Silicon Motion LynxEM+, an RTL8139C, a DiskOnChip 2000 boot, and
one combined keyboard/mouse mini-DIN. Keyboard plugged straight in, no
splitter; a serial mouse on COM1.

**The symptom.** Under os8088 alone - BIOS, DOS and Windows fine - the
keyboard is sometimes dead for the whole session: no keys and no LEDs. It
came and went across days with nothing changed (a power-input change looked
like a cure and was coincidence). The reporter also has to use one particular
PS/2 mouse for it to be found.

**What the input debug disk showed** (SPEC.md 127.5; two boots, `INPUT01.TXT`
and `INPUT02.TXT` from build 1232, both bad at boot): no LED activity in the
first key window, the keyboard back "before/during" the second, and

- the kernel's probe stopped at step 4, *reset not ACKed* - nothing in the
  aux port - with the BIOS's command byte `67` (IRQ12 enabled) and `int 11h`
  bit 2 clear (the BIOS saw no mouse at POST);
- the controller check found port 64h at `7D` (output buffer full, AUX byte,
  TIMEOUT) and the byte waiting was `FE`, from the aux side;
- every keystroke the BIOS stored that boot came AFTER the check took that
  byte (*Keys the BIOS stored 56*, *After the check 56 stored*);
- Probe PS/2 reproduced it each run: `D4 FF` with nothing in the 2-tick wait,
  then `FE` from the aux side one step later.

**Mechanism.** This controller's own no-device answer to `D4 FF` arrives just
past the probe's 2-tick (55-110 ms) wait. The probe had given up and left
IRQ12 masked, so that aux byte was never read, and the keyboard waited behind
it in the 8042's one output buffer for the rest of the session. A race against
the tick phase per boot - hence "sometimes". The one-mouse symptom is very
likely the same short wait: replies forwarded through this controller are
slow.

**The fix** (SPEC.md 9.9.1.1): `MOU_P2TMO` 2 -> 5 ticks, and `mou_p2drain` on
the probe's failure path, which takes any late byte until the buffer has been
quiet 3 ticks, before the keyboard is handed back. Boot overlay only; no
resident byte. **Held in reserve** (the owner): skipping the probe when
`int 11h` bit 2 is clear, as DOS drivers do.

**To close:** the reporter boots the rebuilt input debug disk several times;
every `INPUTnnA.TXT` should show keys stored before the check, port 64h idle,
and no aux byte waiting - and a PS/2 mouse other than the special one should
be tried through a splitter.

## 70. STPC 486 SBC, ESS ES1868: Sound Blaster PCM plays one ring and goes quiet while its IRQs run on (OPEN - mechanism found, fix landed, SPEC.md 34.5.9; awaiting the reporter's run of it)

**The machine.** Entry 69's STPC 486 board, with an ISA ESS AudioDrive
ES1868F card (a Dream SAM2695 General MIDI daughterboard on it). Sound
Debug: DSP 3.01 at 220h, IRQ 5 by the F2h probe, DMA 1, a CT1345-compatible
mixer, mixer 40h = `18 68 08 00` (ES1868, config port 0800h), E7h = `68 8B`,
OPL3. DOS games and Windows play digital sound on it normally; os8088 plays
FM normally.

**The symptom.** Tracker and the build-323 play test (22,050 Hz, a 16KB
ring, `1Ch` auto-init, 2KB blocks) sound for about 0.7 s - one pass of the
ring, 16,384 / 22,050 = 0.74 s, timed off the reporter's video - and go
silent. The play test's ten rows show 10-11 block IRQs a second for all ten
seconds (108, the right rate), no underrun, no watchdog stop, no spurious
IRQ, no DSP timeout, `D8h` = FF and the mixer steady, and a verdict of
"steady".

**What the numbers say.** The bytes-per-second column reads only 16,384 or
32,768 and the total is 229,375 = 14 x 16,384 - 1. Verb 9 is verb 3's
IRQ-counted total plus the 8237's position in the ring (SPEC.md 34.5.1), and
working it back, **channel 1's count read 0000 at every one-second sample**:
the 8237 moved 16,383 bytes and stood one byte short of its terminal count,
never wrapping, while the card went on raising block IRQs off its own clock.
On a real-mode kernel the driver counts blocks by IRQ alone (SPEC.md
34.5.2.2), so nothing in the driver could see it, and the play test's
"DMA STOPPED" verdict, which waits for a zero row, could not either.

**Ruled out by the photos:** the 8237 setup (mode 59h, page 08h, B400h,
count 3FFFh - no 64KB crossing), the DSP command sequence (`40h D3`, `D1h`,
`48h FF 07`, `1Ch`), the IRQ line and its ACK, the mixer.

**What was sent** (SPEC.md 127.3.1, 127.4.1): record v2. The play test
samples the 8237 every tick and its verdict names a frozen count; the DMA
LAB drives the card sixteen ways - the driver's 8237 order against
Creative's and a slowed one, 4/8/16KB cycles, 8/16KB blocks, demand mode,
no auto-init as a control, `14h` re-armed per block, `90h`, 11 kHz, a buffer
at the top of memory, the 8237 barely read, no ACK - and logs the 8237 at
each block IRQ; the ESS controller registers are read in both modes. All of
it saves itself as benchlib reports `SOUNDAn.TXT` / `SOUNDBn.TXT`.

**What the lab found** (`SOUNDA1/B1.TXT`, `SOUNDA2/B2.TXT`, two boots of
build 1239, 2026-11-18, identical): **at an auto-init terminal count the
board's 8237 reloads channel 1's ADDRESS and not its COUNT.** Every
auto-init run's IRQ log ends `6400/0000/02` - the base address, a count of
0000, TC - and every later sample reads the same, with TC set at each read
and DREQ1 often pending (`:22`): the channel moves one byte over and over.
NOAUTO, the control, stopped where a non-auto-init 8237 stops (`A400/FFFF`,
past the end). Nothing os8088 varied mattered - the driver's register order
and Creative's, slowed, the 8237 before the DSP, 4/8/16KB cycles, 8/16KB
blocks, demand mode, `90h`, 11 kHz, a buffer at 16400h or at 7C000h, the
8237 read one tick in four and never from the ISR, no ACK - all froze at the
first wrap. **SINGLE (`14h` per 2KB block, the 8237 re-armed from the ISR)
played the whole 2.4 s at the right rate** (53,706 bytes, 26 IRQs). The ESS
controller registers are unremarkable (B8/B9 00: compatibility mode,
single transfers).

**The fix** (SPEC.md 34.5.9): `sbl_f_aiprobe`, attach-only, plays a 32-byte
auto-init cycle once a load and looks for exactly this signature; found,
`[sbl_auto]` is cleared and every stream takes the single-cycle path the
SINGLE run proved. What the board loses with auto-init: rates above
22,222 Hz, stereo, ADPCM4 and recording, all greyed through the caps.
Reproduced before it was sent: MartyPC's 8237 patched (scratch, not
committed) to reload the count as 0 gives the field log's every line - each
auto-init lab run `FROZE at 0`, SINGLE `ran` - and with the probe the play
test runs ten seconds through (220,794 bytes, 107 IRQs); unpatched, the probe
keeps auto-init.

**To close:** the reporter boots the rebuilt sound debug disk once more
(page 1 should read `auto no (8237 no wrap)` and the play test should sound
all ten seconds), then Tracker off the ordinary disks.


---

## 71. A later AST SixPakPlus: ASTCLOCK reads its clock, os8088 says `Hardware clock: none` (OPEN - fix landed, SPEC.md 37.90.2; awaiting the tester's run of it)

**Symptom.** On a tester's XT with a later SixPakPlus (MM58167AN, 74LS174/374
beside it), ASTCLOCK v1.21 run with its defaults printed a live time, while
os8088 came up on the fallback date. §37.92's block, read by SYSBENCH:
`tier that answered 0`, `int 1Ah readable 0`, `NS probe stop hex 0001`,
`NS reg 00 hex 00FF` - refused at the first gate, on an FFh.

**Ruled out.** Not the jumper and not the base: ASTCLOCK defaults to 2C0h, and
its time advanced between two runs a minute apart (20:50:45, 20:51:50). Not a
gate stricter than its silicon: nothing at 2C0h behaved like a direct-mapped
MM58167 at all. RTCPROBE (direct reads, inside os8088's DOS) saw FFh on
2C0h-2C7h whatever was left on the bus, and bus residue (E9h/EBh/EDh/EFh) on
2C8h-2DFh and on an empty 2E0h.

**Found.** The board puts its clock behind an index latch: register number
OUT to 2C0h, data through 2C1h. RTCPROB2 (indexed reads) showed a running
MM58167 - 00:26:36, 1 December, 09h = 0Bh, 0Ah = 2Eh, 0Bh = DEh, 0Dh = 0Ah,
the seconds counting 37 -> 39 - one latch away from every signature §37.90
tests. ASTCLOCK has three paths (direct, latched National, latched Ricoh
RP5C15, the last told apart by AST TB-0143's 0Dh test); this kernel had the
first. The FFh's bit 0 is what sends ASTCLOCK down the latched path.

**Fix.** Tiers 5 (`CLK_T_NSX`) and 6 (`CLK_T_RPX`), both chips the later
boards shipped with (SPEC.md 37.90.2). `tests/unit/t_rtcladder.py` runs the
built probe and writer against a model of this card loaded with the dump
above and reads 1 Dec 2026 00:26:36; on main it reads `tier 0, stop 01`, the
field line exactly; and ASTCLOCK v1.21, run under the same harness, reads
our writes back on all three chips.

**To close:** the tester boots the rebuilt system disk. The Date/Time page
should say `Hardware clock: 58167 2C0/1`; a set should survive Ctrl-Alt-Del
and read back under DOS with ASTCLOCK, year included.

## 72. 386, a 1.6GB IDE drive: listed as IDE0 at 75/16/63, 36MB, and the C/H/S fields will not take typing (OPEN - fix landed, SPEC.md 52.1.7 and 52.13.5.1; awaiting the owner's run of it)

**Symptom.** The owner's new 386 with a 1.6GB drive typed into its BIOS setup
as 3,148/16/63; the setup accepts it and shows the size as `***`. os8088
listed no BIOS drive and one IDE drive at 75/16/63, 36MB. Its one partition
(NTFS, 1,549MB) did show. Retyping the geometry on the Hard Drive page was
not an option: the fields only moved with `-` and `+`.

**Found.** 75 is the BIOS's own answer: AH=08h has ten bits of cylinder, and
3,148 less the BIOS's reserved cylinder, modulo 1,024, is 75 - a BIOS that
predates large-disk translation and cannot print the size either. The heads
and sectors are the drive's own, so `hd_at_dup` paired the BIOS row with the
IDE unit, `hd_twins` proved them one disk, and rung 1 took the row with the
BIOS's geometry (§52.1.1) - one IDE row, no BIOS row. The partition showing
is consistent: it is read through LBA 0, which needs no geometry. The fields
were never typeable: §52.13.5 made keys select and nothing more.

**Fix.** A proved pairing takes IDENTIFY's cylinder count when it is past
1,024, with `HDF_XCYL` (SPEC.md 52.1.7); `hdextlba` holds it and goes red with
the take skipped. The fields take digits, Backspace, `-` and `+` (SPEC.md
52.13.5.1); `hddcp` types into the cylinders field and reads the row back.

**To close:** boot the rebuilt system disk on that 386. The Hard Drive page
should list IDE 0 at 3148x16x63, about 1,549MB. Typing a number into a
field should replace it, and Backspace should drop a digit.

**Follow-on, the same day:** a typed geometry could not be taken back - it
was saved TYPED and restored over the probe at every boot. The page now
says where its geometry came from and has a Detect button that restores the
probe's answer and forgets the typed one (SPEC.md 52.13.5.2).

## 73. IBM PS/2 Model 30 (8086, MCGA): no PS/2 mouse is ever found - four mice tried (CLOSED - SPEC.md 9.9.10)

The Model 25 and 30 (8086) have no 8042: keyboard and mouse are two serial
interfaces in the gate array, both on IRQ1, demultiplexed by the ROM's int
09h. SPEC.md 9.9.2's tier gate kept the 8042 probe off the machine, so the
socket was never used (`[mou_p2st]` 0, reproduced on 86Box's `ibmps2_m30`).
On model byte FAh the mouse now goes through the ROM's `int 15h C2xx`
interface into the same decoder (SPEC.md 9.9.10). The owner's Model 30: the
mouse works. `ps2m30` is the row; still not run anywhere is a DOS program
and back on this machine (`mouse_unhook`'s `C200h` BH=0, `HIBER.DRV`'s
re-arm).

## 74. IBM 5155 with an XT-IDE and a PicoMEM 2: every DOS program ends at once with `Exit code 000`; the same programs run under a real DOS (OPEN - mechanism found and reproduced, fix landed, SPEC.md 96.7.5; awaiting the reporter's run of it)

Reported 2026-12-06 through the owner: WordPerfect 5.1, Lotus 1-2-3 and every
other DOS program tried ends under os8088's DOS on the reporter's 5155 (first
reported as a freeze; corrected to `Exit code 000`), while a real DOS on the
same machine runs all of them. A diagnostic disk (the `DOSDIAG=1` build and
`FRZPROBE.COM`, on the `claude/dos-diag` branch) stopped at the first line
feed at the foot of the screen, after the ROM teletype's own
`int 10h AH=06h` had returned; its step 03 gave the ROM as **IBM, 11/08/82,
model FE**.

Under 86Box's `xt-cga` (that ROM, a CGA), the SHIPPED kernel and DOS.O88 and
no PicoMEM, the probe stops at the same step. Single-stepped: the ROM's
`AH=0Eh` returns from the scroll with **BP = 00A0h**, and the INT 21h gate's
`mov sp, bp` then pops SS = DS = 0 and runs the CPU off into empty memory
with its stack descending through the IVT. SPEC.md 96.7.5 is the account and
the fix; with it the probe runs to its end on the same machine. The
PicoMEM, the XT-IDE and EMS are not involved. Not yet shown: that
WordPerfect's and Lotus's `Exit code 000` is that wild return reaching a
terminate door, which the reporter's run of the fixed build answers.

## 75. Regulus Run: a hard freeze on I just after a pick-up, the AdLib holding one note (OPEN - not reproduced; the watchdog OFF for the first release, `RRWATCH ?= 0` since 2026-12-18; REGULUS-SPEC 19.10.9, 19.10.10, 19.10.10.1)

**The machine**: the owner's `pc5150` profile on 86Box (5150, a lone
Hercules, Sound Blaster 2.0 / AdLib, 640KB), kern_big. About once in two or
three hours of play, both times an hour and more into a session.

**The reports.** (1) A full hold of mission crates, cargo dropped to a
pirate, I: frozen. (2) 2026-12-16, with room in the hold: *"slowly moving
forward. Pressed R. Debris field collected. It had just disappeared when I
collect the pod. The pod message showed up. I pressed I. Freeze."* Nothing
redraws, no key answers, and **the AdLib holds one note forever**. The
cockpit stood with CARGO TAKEN on the message line.

(3) 2026-12-18, now a CGA-colour cockpit: *"Froze going into inventory
again ... sitting there playing a single note, unresponsive ... it wasn't
after a debris loot - it was after buying something at a planet. I bought,
exited, then quickly pressed 'i'."* The screen: DRATHA, CR 491, CGO 3/12, the
line `VANERAN PLN 18K`, the flight view (the HOLD never drew) - and **no
watchdog rows after 60 s**, on a build that had the watchdog: the disk's
REGULUS.O88 (340,110 bytes) is 518e50fe5's spine byte for byte but for 21
bytes of its part-size table (a working tree of that afternoon, not a
commit; no commit 518e50fe5..6ce0d1a47 builds it exactly), `RR_WATCH` 1,
`rr_wdfire` in it. The disk's REGULUS1.SAV is stamped 14:59 - the save
written by that LIFT OFF.

**What it means.** Regulus's music is serviced by the FOREGROUND (`rr_sndpt`;
the rate hook only counts periods), so a held note says the frame loop
stopped, not that IRQ0 did: a loop in a module verb, a wild jump, the
kernel's stack-overflow `hlt`, or the frame loop idling because the hook
stopped counting.

**Ruled out, and on what evidence** (REGULUS-SPEC 19.10.9's audit):
interrupts left off (the spine's one `cli`, `rr_clock`, is balanced on every
pass; the kernel's `sch_rhook`, `fsx_wait` and SOUND.DRV's `opl_wrp` checked);
`rr_kpoll`'s re-entry (SND's SERVICE unpacks nothing); a disk read at the
HOLD (every module resident, no read); a 16-bit counter's turn (the
`regulus-hold-wrap` row: `[ticks]`, `[sch_subs]`, RRDB_TICKS, RRDB_FRAMES,
`rr_clk`, `sn_now` across 0FFFFh and 7FFFh with the pick-up and I); task 0's
stack (330 of 512 bytes at the deepest measured on MartyPC's 5150 with the
AdLib, 180 left). Not reproduced in ~300 pick-up-then-I sweeps on MartyPC and
86Box. What those sweeps did find - **cargo taken twice** when the field's
drop moved the pod a place under SCR's pick - is fixed (3255ac599, REGULUS-SPEC
19.10.8, `regulus-hold-race`), and may or may not be the freeze's way in.

**The third report, worked (REGULUS-SPEC 19.10.10.1).** The owner's save
loads in the current build and CONTINUEs to the very moment (`ENTER: LAND
VANERAN`, CGO 3/12: FOD 9, EFX 1, MSN 1; the surface market has NOTHING FOR
SALE left - the owner bought it out). On MartyPC's 5150 CGA with AdLib and SB:
land, LIFT OFF (its save), I after 0-24 ticks (14 tries) and, from a fork
snapshot of the landed machine, I at every 250,000 cycles from the Esc to
1.6 s past it - through the whole save write - 32 tries: the HOLD opened and
ran every time. **Not reproduced.** What the report did settle is why the
corner stayed blank, and it narrows the freeze to two places: (a) a stop
INSIDE that LIFT OFF save's disk transfer window - `rr_hush` had switched
the watchdog off until the next sign of life - or (b) the frame loop idling
with the RATE HOOK SILENT (the kernel no longer calling `rr_hook`, or
`rr_hookon` 0): `fsx_wait` still returns every IRQ0, nothing is drawn, no
key is read and SND is never serviced, so the last note holds - the owner's
picture exactly, and the hook that stopped could not paint it. (c) IRQ0 dead
or an IF = 0 loop paint nothing by nature. Both holes are closed: a stop in a
transfer paints `WT` after 20 s, a silent hook `WH` after 3 s (from the
frame loop), and `regulus-watchdog`'s legs C and D prove both (red on
6ce0d1a47). **The next freeze therefore says which**: `WD`/`WT`/`WH`, or a
corner still blank after 30 s = IRQ0 itself dead - then the 86Box snapshot.

**The stack lead from PR #509's review, measured and ruled out for the I key
(2026-12-22).** The lead: an OPL batch sent from `rr_kpgo` inside `rr_unlzb`,
deeper on task 0's stack than the 330 of 512 measured from the frame loop. An
overrun would halt at IF = 0 with its panel on page 0, which a Hercules showing
page 1 never displays. On MartyPC's 5150 Hercules with the Sound Blaster, with
the unpacker patched so that every match takes the poll:

- opening, working and closing the HOLD never reaches `rr_kpgo` from
  `rr_unlzb` at all. What does run deep there is STN's own poll
  (`RRSV_SNDPOLL`): `rr_sndpt` entered up to **158 bytes** down, against 96
  from the frame loop;
- a service that starts an effect and sends its OPL batch costs **122 bytes**
  below that entry (an effect was requested through `RRSNC_FXREQ` before every
  second service, the period marked due);
- 330 - 96 - 122 leaves about 112 for the IRQ0 on top, so the HOLD's worst is
  about 158 + 122 + 112 = **392 of 510**, ~118 left for a keyboard interrupt.

The sum is a calculation: no single sample caught all three together. And
report (3) was a CGA cockpit, where the panel would have shown. `rr_unlzb`'s
callers outside the HOLD (topics, encounters, props) were not measured.
`sch_rhook`'s busy byte was read again for a way to stay raised and none was
found: it goes up and down at IF = 0 around one call.

**INT 0 on the owner's ROM (2026-12-22): one way into this exact picture,
shown and closed; not shown to be the way it went.** `pc5150` is 86Box's
`ibmpc82`, whose 27 OCT 82 ROM answers a divide overflow at F000:FF47 by
masking the whole 8259. One divide by zero injected in flight on MartyPC with
that ROM: mask FFh, ticks and frames stopped, I ignored, no watchdog possible.
On GLaBIOS, which nearly every sweep above ran on, a fault from the foreground
returns and passes unseen. Regulus now owns INT 0 for its bracket on an
8086-class machine (REGULUS-SPEC 19.10.11, `regulus-divguard`).

Looking for the divide that faults found none:

- 16 Regulus rows and legs on MartyPC with INT 0 recorded: none;
- ~6,300 tries of a pick-up, a drop or nothing, then I, on MartyPC with the
  owner's ROM, random holds and speeds: 2,975 on a fresh run, 3,351 with the
  run's clock, kills, credits, hull and perks and the tick counters set to
  hours in: every one ran on, no fault and no other unowned interrupt;
- the 31 host rows that run the assembled modules under unicorn, INT 0 logged
  (STN's own hook used to swallow it; now it fails the row): none;
- task 0's stack on that ROM, I and other keys pressed while the HOLD opens:
  234 of 510 at the deepest; the ROM chain's 128-byte `sch_chstack`: 48.

So the entry stays OPEN. If it comes again on a build with the guard, a divide
fault is ruled out.

**What is in place to catch the next one:**
- **THE WATCHDOG** (REGULUS-SPEC 19.10.10, build knob `RRWATCH`, ON): 3 s of
  a stopped foreground and the game paints five rows of hex starting `WD` in
  the screen's top left corner. **Photograph all five rows sharply and send
  the photo**; `python3 tools/rrwatch.py "<row 0>" ... "<row 4>"` names the
  mode, the verb and service it was in, and the stopped routine with its
  callers. The rows start `WD`, `WT` (stopped inside a disk transfer: 20 s
  to appear) or `WH` (the rate hook silent). A blank corner after 30 s is
  news too: IRQ0 itself stopped, or a loop with interrupts off.
- **86Box on Windows with a snapshot** (docs/86BOX.md, *Playing on Windows to
  catch a freeze*): `tools/os88box.py ... snapshot` turns a frozen machine into
  one `.tar.gz` - registers, PICs, 640K, a single-step trace - that `analyse`
  resolves here.

**THE WATCHDOG IS OFF** (the owner, 2026-12-18: *"No repro in a bit more
playing, so since we can't find it, we'll have to go out with it
unfortunately ... Set the watchdog to off by default (should not be taking
bytes in the build); we'll turn it back on if we do another development
round."*): `RRWATCH ?= 0` in the Makefile, so the first release ships
without it and the bug still OPEN. **Turn it back on (`RRWATCH ?= 1`) at
the start of the next development round** and keep hunting - a WD / WT / WH
photo, or the 86Box snapshot, is what this entry waits for.

## 76. Regulus Run: the END fight at SPALL froze at the kill once and corrupted the view once (CLOSED - REGULUS-SPEC 11.6.3.1, awaiting the owner's run of it)

**The machine**: the owner's mr286 on 86Box (16 MHz 286, 4MB, OTI-067 VGA,
SB16), kern_big. ISKRA's END MISSION, its step at SPALL (REGULUS's wreck): the
mission ship killed with the lasers - a hard freeze - and, the second time,
with a missile - the view a mash of black spans and coloured streaks.

**Reproduced from the owner's own save, first try**, on 86Box's mr286
(`OS88_EMU=86box`, `at286_vga_sb`, SB16): CONTINUE, J to SPALL, the talk
out, the ship pinned 450 m ahead and shot down - Regulus's ticks stopped at
the kill. The CPU sampled 300 times: every sample in R3DP's `r3_lnext`, its
four-instruction walk; the dump said `r3_fi` = `r3_fend` = `r3_cl`, so
`r3_poly` had been entered with NO corners, from `r3_drawfx`'s flash of
object 0. MartyPC's XT VGA ran the same steps without a stop (a frame whose
mash happens to hold no empty face draws garbage and goes on).

**The cause** (REGULUS-SPEC 11.6.3.1): object 0, the END fighter in its
faction's LIVERY, and object 1, SPALL's wreck (a PROP, model 52), both draw
through R3D's ONE guest slot. The prop's load overwrote the ship's model
under a record made from the ship's layout; the ship was drawn from the
prop's faces - the corruption - and a face of no corners hung the edge
walk - the freeze. Only with both in view at once, so the fight far from the
body never showed it.

**The fix**: `r3_gprop` - a liveried own ship beside a prop draws as
authored (its trim lost, its shape right); the prop keeps the slot.
`rrrender.guest_held` is the host's rule. +40 bytes in each R3D build. On
86Box's mr286, the owner's save: laser kill and missile kill, 40 s each
after the kill, frames running, the talk, the pod and R:SALVAGE DEBRIS
drawn.

**The second fight (the same day): corruption again**, past SPALL, at
TAILINGS with a pod just dropped (the TGT well reads POD, a pod being the
first contact). ISKRA's escort there is a LANTERN - a faction hull, itself
a PROP - beside TAILINGS's body, another prop: two props, one slot, the
case the first fix did not cover. `r3_gpeer`: object 0 keeps the slot, a
different prop in object 1 is culled while object 0 is in view. Seen on
86Box's mr286 with a liveried lantern pinned at TAILINGS: before, the
lantern drawn from the rocks' faces; after, the lantern right and the body
gone while it is in view. (Not reproduced as the full-screen mash: that
is the same collision when a mashed face is wild, as the first freeze's
was.)

**Not shown to be note 75's cause**: note 75's freezes (the 5150, the I key
after a pick-up) stop the frame loop the same way, but nothing there is
known to put a liveried ship and a prop in one packet.

## 77. Avance Logic ALS100+ (AS004, "ASOUND 3D-PnP"): MIDIRack offers OPL2, and no MPU-401 (OPEN - fix landed, SPEC.md 34.12 and 34.13.4; awaiting the owner's run of it)

**Reported 2026-12-22.** Sound works and Mixer has Bass and Treble, so the DSP
answers 4.x and the CT1745-class mixer verified. The FM chip is taken for an
OPL2 and no MPU-401 is found.

**The OPL2 answer is our probe's error, on any genuine OPL3.** It programmed a
timer through the second bank without setting NEW, and out of NEW mode a YMF262
masks the bank bit. 86Box's SB16 showed the same answer.

**The MPU-401 is most likely switched off.** On this card it is a separate Plug
and Play device. Avance's setup program enables it through mixer CAh and
CCh-CEh, and SOUND.DRV now does the same when its own search finds nothing.

**What is not known**, since only the card can say: what this board's FM
answers in status bits 1-2, whether DFh reads 2xh on it (Avance's program
requires it), and what the machine's firmware had set. If the MPU-401 is still
missing, read mixer DFh, CAh, CCh, CDh and CEh first; if the FM is still an
OPL2, read port 388h.
