# How the wide Control Panel was built

A diary, kept as the work happened, for later reuse. Observations are
marked as such; intentions are marked as plans. The contract is SPEC.md 135
and the story list is [docs/plans/CPWIDE-PLAN.md](plans/CPWIDE-PLAN.md).

## 2026-11-21 - the brief, and why a second face

The owner asked for a Control Panel redesign for VGA and VESA, loaded
modularly "without bloat", with a much better Drivers view (the driver
library will grow), a more powerful video mode changer and a richer theme
changer.

What we found first (observed, at main 528648017):

- The panel is 320x151 because CGA is 200 rows; SPEC.md 31.1 pins 151 as
  the minimum that holds nine list rows. Its page pane is 221x132.
- `CTRL.DRV`, the on-demand module that IS the panel, was 16,200 bytes on
  `kern_big` and 16,431 on `kern_mega`, against a 17,408-byte module cap. A
  wide face could not live inside it.
- The pages' click procs are hit test, state change and redraw in one body,
  and on `kern_big` the same body is re-run as the probe that finds the
  control under the pointer. Rewriting that logic for a second face would
  have been the bloat the owner ruled out.

So the design (SPEC.md 135) is a SECOND module loaded beside the first only
on a colour display of 640x480 or more: `CTRL.DRV` keeps every state change
and every compact page; `CPWIDE.DRV` draws the wide chrome and three pages
natively, hosts the rest at an origin inside its larger page area (the
compact page contract already takes its origin in registers), and reaches
the logic through one gate entry. Any refusal opens the compact face.

## The mockups and icons

Codex CLI's image generation drew three full-screen mockups at real
resolution and two icon sheets in the 16-colour palette, from the prompts
kept in `docs/cpwide/MOCKUP-PROMPT.md` and `kernel/cpwart/ICON-PROMPT.md`.
Each run took about five minutes. The mockups came back pixel-exact, in the
8x8 font and the EGA palette, which made them directly buildable rather than
mood boards.

![Drivers](cpwide/cp-drivers-vga-640x480.png)
![Display](cpwide/cp-display-vesa-1024x768.png)
![Theme](cpwide/cp-theme-vga-640x480.png)

## Wave 1 - foundation, three agents in parallel (2026-11-21)

Three agents worked at once, each in its own worktree, while the lead
integrated each branch as it finished:

- **art** (Sonnet) wrote `tools/cpwdat.py`, which turns the two icon sheets
  and `drivers/catalog.toml` into `CPWIDE.DAT` (14,642 bytes, 5,290 packed),
  and the `t_cpwdat` gate. The catalog is what makes the Drivers page scale:
  a new driver gets its icon, category and description from one TOML entry,
  and a driver with no entry still shows. The gate first failed because the
  agent had marked the data file hidden like a boot file; the image gate
  wants it ordinary.
- **vxinfo** (Sonnet) added `VXV_INFO` to `VESA.DRV`: the card's VBE version,
  memory and every offered mode in registers (`drv_call` leaves the driver no
  buffer to write into). It kept `VX_ABI_VER` at 6, because the verb is
  additive the way `VXV_PM` was; stepping it would have refused older
  drivers for nothing. It checked the verb against QEMU's real VBE table
  through the gdb stub: VBE 3.0, 16 MB, ten modes.
- **shell** (Opus) built the module `CPWIDE.DRV`, the open-time choice of
  face, the wide window, hosting of every compact page at an origin, the
  22-opcode gate into `CTRL.DRV`, and the widget kit. Its first cut crossed
  `kern_emu`'s memory rung by 17 bytes, which had 28 bytes of slack. Moving
  the app launch into the gate made the resident open path 2 bytes SHORTER,
  so no rung moved on any kernel. `kern_small` stayed byte-identical.

Observed on the glass after wave 1: the wide face opened on VGA and VESA,
every compact page worked hosted inside it, and CGA still got the compact
panel unchanged. Deleting `CPWIDE.DRV` from a VGA disk gave the compact
panel with no message, which is the designed refusal.

## Wave 2 - the three pages (2026-11-21/22)

- **drv** (Sonnet), the Drivers page: category tabs, a table of 10 rows at
  616x408 and 16 at 760x520, coloured status badges, a Start-at-boot column
  that toggles only the want bit, and a details box with Load, Unload,
  Settings... and Ports.... It added 1,621 bytes and needed no new gate op.
- **thm** (Sonnet), the Theme page: four preview cards drawn in each theme's
  own pens, and the eight Color presets applied with one click.
  `CPWIDE.DRV` writes the preset row and one gate op applies it, so
  THMPAL.DRV's ABI did not change. Its look found a clobbered register that
  stopped Customize... firing.
- **vid** (Opus), the Display page: a mode table read through `VXV_INFO`
  with depth filters, a monitor preview, Apply, a 15-second Test with
  Keep/Revert/Esc and a revert on timeout, the startup-mode box, and an
  information box. The countdown needed a tick on a page other than
  Date/Time, which cost 3 resident bytes (`cp_tickp`) with no rung crossed.
  Building the table found a real `VESA.DRV` bug: a class picked the first
  mode at a resolution, so the compact page's cycle stuck on the 16-colour
  mode. It now picks the deepest. The page came in at 4,707 bytes against a
  3,300 allocation. The lead accepted the overrun because the other two
  pages came in near 1,600 each.

**The 360KB disk.** With all three pages, the 360KB system disk needed 708
clusters of its 706. The owner decided (2026-11-22) that the 360KB system
disk keeps the compact panel, because a 360KB machine is an XT. The wide
face's files ride every other system disk.

**Merging.** The three pages each added a line to the same three dispatch
points (paint, release, key) and padded the gate's opcode table for the
others' reserved numbers. The lead resolved those merges by hand. Reserving
opcode numbers per agent in the brief meant no two agents took the same one.

| | before | after all waves |
|---|---|---|
| `kern_big` resident | 248 left in rung | 262 left (no rung crossed) |
| `CTRL.DRV` big / mega | 16,200 / 16,431 | 16,705 / 16,944 |
| `CPWIDE.DRV` (image + bss) | - | 13,573 (cap 17,408) |
| `CPWIDE.DAT` | - | 14,642 (5,290 on disk) |

## QA, the fix round and the final pass (2026-11-22/23)

**One QA pass, in emulation, after everything was in.** A single Opus agent
drove the merged head on QEMU: VGA, VESA 800x600 and 1024x768, EGA, CGA,
Hercules, kern_mega, a 360KB disk, and three broken disks (no `CPWIDE.DRV`,
no `CPWIDE.DAT`, a corrupt `CPWIDE.DAT`). The broken disks all opened the
compact face with no message, as designed. It found ten defects. The three
that mattered:

- **QA-1:** a Dock on the left or right of a 640x480 screen left a band 608
  wide. The window was clamped to 602, the face showed only "Close and
  reopen", and reopening chose wide again. The Dock page, the only way out,
  could not be reached. The open now tests the work area, the band windows
  are placed in, rather than the screen.
- **QA-2:** in that clamped state presses still reached the controls.
- **QA-3:** the wide pages shared one 80-byte page block, and Theme's state
  landed on the Drivers page's filter and selection. The block now belongs
  to whichever page is showing; the Drivers page keeps its two bytes apart.

Two agents fixed them in file-disjoint groups. One of them went quiet twice
with its builds green and its edits uncommitted. After the second stall the
owner chose to let the lead finish it: the lead read the diff, committed it,
and checked QA-1, 2 and 3 on QEMU by hand. The other fixed Force Color on a
VESA desktop (it loaded the EGA palette into an 8bpp desktop's DAC), the
run-time VESA notice, a label that touched a frame, and the tick glyph.

**Main moved underneath.** Borat Teaches Typing merged while the soak ran
and took SPEC section 134, so this one became 135; 239 references in lines
this branch added were renumbered, and no other lines were touched.

**The soak union found the rows 135.13 predicted.** 199 rows ran: 168 passed.
Of the 30 failures, 13 were host-starved timeouts (load above 30 on 8 cores)
and 7 were a stale MartyPC machine list in this worktree (`make marty`).
The rest were rows that click the compact panel's coordinates on a desktop
that now opens wide. Each row could have read the wide geometry or been pinned
to the compact face. Most of them test a page's LOGIC, which the wide face hosts
unchanged, so `tests/cpface.py` pins them: it writes 0 over the first byte of
the module's file name, which is the kernel's own mark that `CPWIDE.DRV` was
refused, and the open takes the compact face. No image changes and no kernel
byte is spent.

**And a row for the wide face itself.** Before this pass no emulator row
opened the wide face. `tests/cpwide.py` drives it on QEMU: the open size,
the page list, QA-3 as a pixel compare (Drivers redrawn after Theme and after
Display against Drivers drawn first) and QA-1 as a round trip (Dock left,
then compact; Dock bottom, then wide). It was run against the pre-fix
commit and failed on both QA-1 and QA-3, then passed four runs in four on
the fixed head. Its first version opened the panel with a raw
press-drag-release on the menu and missed about one boot in two. It now
uses the menu driver that confirms each step against the guest's state.

**The pinned rows found a regression in the product.** On kern_mega,
`megamodcache` counts the disk reads a Control Panel open makes, and a
re-adopted panel had to make none (SPEC.md 2.8.3, the owner's "0 reads"). The
wide branch made one on a VGA machine whose system disk has no `CPWIDE.DRV`,
such as an XT booted off the 360KB disk. An A/B on MartyPC's XT with VGA
showed it: main made 0 `int 13h` on the second and third opens, this branch
1 each. A trace showed `mod_need MOD_CPW` asking for the missing file every
time; the read was the media check of a drive with no change line. The first
fix remembered the refusal in a byte of `CTRL.DRV`'s own bss. The trace
showed it doing nothing, because a re-adoption zeroes that bss by design. The
fix that holds writes 0 over the first byte of the module's resident file name
when it is refused, and tests that byte before the lookup. That costs no byte,
and the test pin uses the same mark.

## 2026-11-28 - standard controls, and a thumb that drags

The owner, after living with it: some of the wide panel's buttons and
controls were "behaving oddly, or looking non standard", and the scroll bar
should "live scroll". An audit of every wide control against `os88ui`
(SPEC.md 13) found five departures, all now gone (plan QA-11):

- **Nothing tracked the pointer.** `cpw_edge` dropped every `W_ONDRAG` for a
  wide control, so a pressed button stayed black after the pointer slid off -
  it still cancelled on the release, but the glass said the opposite. Every
  wide page now answers a drag (`cpd_drag`, `cpv_drag`, `cpw_thm_drag`), and
  one gesture byte, `[CPW_W_LIT]`, means a pointer moving inside or outside a
  control costs a compare and no pixels.
- **Start at boot acted on the press.** It now arms, draws pressed, tracks and
  toggles only on a release over the same row, as every check box does.
- **The check boxes were a private bitmap.** QA-8 had settled "filled square
  vs tick" in favour of a 12x12 tick drawn by `cpd_blit12` - but the solid
  square IS the system's check box (13.16.2.1), so the private one is gone and
  both pages draw `os88ui_glyph` through `CPG_GLYPH`.
- **Window animations was an On / Off tab strip.** It is a check box now, like
  every other on/off setting.
- **The tables' thumb did nothing.** `cpk_tbclick` takes it with
  `os88ui_sbgrab`, and `cpk_tbdrag`/`cpk_tbdrop` follow the hand at one commit
  a tick (the Disk window's rate), landing where the hand stops.

Seen on QEMU's VGA at 640x480: Ports... pressed, slid off (up), back on
(down), released off (nothing); a Start at boot box slid off (unchanged) and
clicked (toggled); the thumb dragged mid-gesture with the rows following; the
same on Theme's two buttons and box and Display's Force Color. What was not
seen: the Display page's VESA mode table scrolling - QEMU offers 8 modes and
they all fit. The group boxes and the filter tabs stay the kit's own: the
library has no element for either.

## 2026-12-05 - the drag cache, a speed pass and a size pass

The owner noticed that the 2026-11-28 controls work had never been brought
in, and asked for four more things: the wide panel "is not using the drag
cache/saveunder, and it could on any panel except the clock probably";
a repaint "probably doesn't always need to redraw everything"; another
drawing-speed pass; and a size pass, "primarily on disk".

**Bringing the controls work in.** `claude/ctrlpanel-wide-controls` was
cherry-picked onto this branch. It collided with the Wallpaper page, which
had landed since: the pressed-state byte (`CPW_W_LIT`) sat on Wallpaper's
own bytes and moved, and the Wallpaper page's drags would have fallen into
the Drivers page's handler, so they got one of their own.

**Why there was no cache.** It was not the clock. The wide content is
121KB at four planes (191KB at 760x520), past the 64,512-byte save-under
claim, so the raise cache and the drag cache were refused every time.
Nothing the clock could do would change that. The fix is the one Paint
uses (SPEC.md 135.3.2): the page list and the header are named as BANDS,
which the kernel caches and restores, and everything else is repainted
only where the damage reaches. The promise now holds on every page,
Date & Time included, because the clock is in the body and the body is
never banked. A band edge that is not on a byte costs a merge on every
restore. That was about 100 ms of a move, so the left band was widened
from 121 to 128 pixels.

**What a move cost, and where it went.** Every number below is MartyPC's XT
with VGA (4.77 MHz), the Drivers page moved 8 rows by its title bar, from
the release to the last drawing call. The raise is from under a Disk window
and is pixel-compared against the panel before it was covered:

| step | move | raise |
|---|---:|---:|
| before | 1,816 ms | - |
| bands (left at 121) | 1,571 ms | - |
| left band ends on a byte (128) | 1,469 ms | 1,270 ms |
| each region drawn only where damaged | 1,376 ms | 1,104 ms |
| white rows drawn without padding cells | 1,338 ms | 1,070 ms |
| every text run on a byte | 1,179 ms | 925 ms |
| icons on a byte, drawn planar | 918 ms | 689 ms |
| DETAILS lines unpadded, planes by table | 844 ms | 621 ms |

Two findings did most of it. A trace of every `font_run_x` during a move
showed all 50 runs starting off a byte, and `font_run`'s fast path needs a
byte (SPEC.md 6.1.1). Moving the table 3 pixels and making the tabs 8 a
character fixed that, and so did small moves of the status line, the list
names and the header title (SPEC.md 135.3.3). The other was the icons.
BLIT4 is priced by colour runs, so a 16x16 icon cost about 17 ms. On a
byte, the planar blit copies bytes. The icons stay 4bpp in the file,
because stored planar they packed 950 bytes worse. At draw time a 256-byte
table in bss turns each stored byte into four 2-bit plane fields, and two
swaps transpose four of those into eight pixels' planes. A Python model
of the transpose was checked against every icon on four grounds before
the assembly was written.

What is left, measured: about 260 ms is the kernel's own band save and
restore plus the window frame, then 200 fills and 50 runs. The compact
pages hosted inside the wide face still draw their text off the byte grid,
because their offsets have mixed residues and they are `CTRL.DRV`'s code.

**The size pass.** Three agents worked file-disjoint, each on its own
worktree, and were integrated one at a time:

- the icon format, with a key colour replacing the masks and the 32x32 block
  first: -3,034 bytes of image, -585 on the disk;
- the Wallpaper and Theme pages, with shared button tracking: -558 / -282;
- the Display page: -122 / -76.

Earlier, the kit's pass had taken -252 / -175, and a fourth agent later
took the shell itself (`cpwide.inc`): -176 / -76. It found that the module's
file is packed with LZB, an aPLib-style coder, not LZ4. Repeated code
already costs LZB only a few bits, so folding a duplicate saves far less on
the disk than in the image, and it measured every change against the disk
figure. `MOD_MAX_KB`, which the cherry-pick had pushed to 32, is back at 31.

The speed work spent some of that back on purpose: the planar path and its
table, the aligned layouts, and a fourth agent's byte-grid pass over the
Display, Theme and Wallpaper pages. Where it all landed:

| | after the bands | final |
|---|---:|---:|
| `CPWIDE.DRV` on the disk | 19,797 | 19,154 |
| image + bss | 32,430 | 29,160 (256 of it the plane table, built at open) |

**How much smaller could it be?** Not much, without changing what it
looks like. Every icon uses 5 to 14 colours, so a palette per icon cannot
beat 4 bits a pixel. A run-length block and planar storage both packed
worse. The agents' lists of savings seen but not taken add up to roughly
100 bytes of code on the disk. The one large lever left is the art: the
fourteen 32x32 icons pack to about 2.4KB (7KB in RAM). Drawing the 16x16
icons doubled instead would bring the file to about 17KB, at the cost of
blocky headers. That is the owner's choice to make, not a size pass's. One rule held throughout:
the pixels are the specification. Every pass was checked by a QEMU tour
of every page against a build of its base, and only the clock and the
free-memory figure were allowed to differ.

**A further cut, the same day (kern_mega size pass 3).** A parallel size
pass had reached many of the same savings independently, and was merged on
top of this round, which kept every feature and speed path above. Two of its
items still applied. The first is in `CPWIDE.DAT`: the 16-byte header (the
module read only its catalog count) and the catalog's 44-byte records, which
became 16 bytes each with the long name moved beside the description lines.
The second is a few dispatch and copy loops. The key-colour icons and the
planar path are unchanged. On kern_big the image went from 29,160 to 28,900
bytes and the file on the disk from 19,154 to 19,069. Of the 260 bytes, the
data accounts for 232 and the code for 28. `docs/plans/completed/msp3/modcpw.md`
has the account.
