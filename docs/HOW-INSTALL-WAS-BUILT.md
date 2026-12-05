# How INSTALL was built

A diary kept while the work happened, for later reuse. Observations and
intentions are kept apart; anything called *tested* names what ran it. The
contract is SPEC.md §117 and the stories are `docs/plans/INSTALL-PLAN.md`.

## The ask (2026-10-20)

A *smart install* package called INSTALL, on the system disk's root, that
switches the hard-disk driver on, finds the drives, and walks a person through
putting os8088 on one — or upgrading what is there — using the same flow the
Control Panel's installer already runs.

## Day 1 — reading before designing

**Observed.** The Control Panel's installer is not a thin dialog over a small
routine: `drivers/hdd/inst.inc` is 4,385 lines and §52.10 is about two
thousand lines of SPEC, most of it closed field defects — a booted-from volume
offered as a target, a kernel written behind another build's boot sector, an
apps copy that threw away a finished system install, images that could not be
used as sources. Any second implementation of that walk would have to
rediscover every one of them.

**Observed.** Every drawing call in the installer goes through `hd_iorg`, which
answers *no window* and draws nothing when the Install window is not on
screen. The engine was already headless; it only lacked a caller.

**Observed.** Two doors were missing. A package has no way to switch a driver
on — the Drivers page's tick runs `cdl_load` inside `CTRL.DRV`, and the attach
half of a load is deliberately not resident. And `HDD.DRV`'s package door
reaches two XMS verbs and nothing else, in a driver whose last byte of data is
at 4,092 of a 4,096-byte rung.

**Decided.** INSTALL owns pages and words and nothing else. It reaches the
engine through one new kernel cell (`OSAPI_DRV_USE`, the tick as a door) and
one new `HDD.DRV` verb (`HDV_TOOL`, a forwarder into `HDDTOOL.DRV`), and the
forwarder's bytes are found inside the driver rather than paid for with a
fifth kilobyte on every hard-disk machine.

**Decided.** The door loads and does not record: no `SYSTEM.CFG` answer is
written for a user who never answered the Drivers page.

## The doors, built (wave 1)

**Measured.** `OSAPI_DRV_USE` is a six-byte rare cell and a `.cold` body;
kern_big paid 77 bytes at first, no rung crossed, and kern_small six (the cell
alone). `HDD.DRV` stayed at 4,096 bytes: its XMS arm had been turning a
segment into a 32-bit linear address with two shift pairs, and keeping the
segment and letting the 386 half do the shift in one instruction paid for the
forwarder with bytes to spare. `hd_mbr_end` did not move.

**Learned on the way.** `.cold` may not name a segment at all, its own
included — `push cs` and `call COLD_SEG:` were both refused, by
`os88ovlchk` and then by the ROM builder, because cold code can run from ROM
or the HMA. The way to call a far-returning cold routine from cold code was to
give it a near body (`drv_cp_closed`) under a four-byte far entry.

## The first look (wave 2)

**Observed, QEMU, blank 32 MB disk.** The desktop showed no C:: `HDD.DRV` had
loaded itself at boot because the BIOS knows a disk, found nothing to mount,
and taken itself back down — the commonest install target is exactly the case
the driver door exists for. The wizard's first Next switched it on through
`OSAPI_DRV_USE` and `HDI_DEVS` found `Disk 1  31 MB  BIOS drive 80h`.

**Two defects the first boot found.**

1. *The window never appeared and the machine spun on one `div`.*
   `OSAPI_VOL_SYS` answers in BL and the page builder uses BX; between them
   they replaced the window handle, `os88ui_btninit` installed callbacks on a
   window that did not exist, and `wm_ptr2idx` divided a garbage pointer by
   the record size. The register contract was in the SDK comment; the entry
   proc had not read it.
2. *The install stopped on `KERNEL.SYS`, after the format.* The engine ran,
   formatted the slot, mounted it as C: — and wrote `KERNEL.SYS` into
   INSTALL's own folder on the floppy. §19.2.1 resolves every file name in
   the CALLING INSTANCE's folder, and a call through `OSAPI_DRV_CALL` is still
   INSTALL's call. The kernel's own entries into a driver have cleared that
   stamp since §51.2.3; the package door never needed to. Fixing the door for
   everyone would have changed what SOUND.DRV's, the sockets', EMS's and the
   RAM disk's verbs are answered as, so the fix is a third verb on the new
   cell, `DRVU_CALL`: the door, asked as the machine, and only by the task
   that owns the stamp. The wizard's own KERNEL.SYS probe had the same defect
   in miniature and now uses `OSAPI_FILE_GOTO_QM`, which moves the instance.

**Then it worked, end to end, in QEMU:** erase-install from the 1.44 MB pair
(the apps disk in B: was found by the engine, one confirm); boot from C:;
INSTALL from C: offered the UPGRADE — `C: FAT16, Booted From`, Erase greyed,
*os8088 is on it already* — kept the files, and Restart came back up from the
upgraded disk; on CGA every page fits the 640 × 157 band and the greyed
choices read as the 1bpp checkerboard; Escape cancels and closes; with no
apps disk in the machine the wizard stops on its Apps page, and swapping the
apps disk into A: and pressing Continue put 22 programs and 15 games on the
disk (112 paths, read back on the host with `tests/instdeep.py`'s reader).

**Open, and recorded rather than chased.** Swapping the apps disk into **B:**
in QEMU (`change floppy1`) was not seen: the apps phase found no apps disk,
fell back to the banked volume as §52.10.5.1 says it must ("a miss may not
become a refusal"), and copied the system disk again. Every image here carries
the same pinned volume serial (`os88disk.py`), which is one candidate; it is
the engine's behaviour from the Control Panel as well, and the real
single-floppy flow swaps A:, which works — so the wizard says *drive A:*.

## The gate (wave 3) and the final pass

**Built.** `tests/install.py` drives the wizard on MartyPC's XT-IDE XT by its
own buttons, reading the page after every click out of the package's memory
(the build now writes `build/install.map`): Erase over the DOS fixture with
the Down key, both disks copied, the partition read back on the host; Close,
and HDDTOOL.DRV's claim given back; a user file planted with mtools; boot C:,
the wizard again - UPGRADE, os8088 found and picked, Erase greyed - and with
no apps disk in the machine, Skip; the file kept, the kernel the floppy's,
the MBR rewritten; boot C: again.

**Measured, the final pass (2026-10-20).** 16 of 17 soak rows passed,
`install` among them; `instimg` failed before its emulator started, because
its fixture cannot add a file to an `apps360.img` that is full on `main` too.
`test-full` 60 passed, 1 skipped (no C compiler here). Budgets exact on all
three kernels.

**A small joke kept.** README.TXT must pack to exactly 8,088 bytes; the new
hard-disk paragraph was tuned until it did.

## Wave 4 — "so that we can see everything" (2026-10-21)

**The ask.** The owner installed onto 86Box's ST-225 XT (`make xt-mfm`, a
blank 20MB image) - it worked, 40 files and an active partition read back on
the host - and then asked for the Installing step to be verbose: *"so that we
can see everything that is happening behind the scenes."*

**The constraint that shaped it.** The install is ONE call. `HDI_GO` runs the
whole system phase - and the apps phase too when the apps disk is already in
B: - inside the wizard's button handler, under the frozen interface (§52.10.4).
Nothing the wizard draws after the call returns can show what happened during
it. So the engine has to hand the wizard each line *as it starts the step*,
and the wizard has to draw it there and then, from inside the engine.

**The decision: a callback, not a drawing engine.** The package boundary
already has a shape for "call a package proc": far to `segment:PKG_DISP` with
BP = the proc and DS switched (§20.2) - which is how the kernel calls every
`W_PAINT`. The engine uses exactly that, with the line copied into the
package's own block so no pointer crosses a segment. The alternative - the
engine drawing into the wizard's window - was rejected: the wizard would not
own its pixels, and a repaint after the call would have nothing to repaint
from.

**What the Control Panel pays: nothing it can see.** Its Install window runs
the same engine and never arms the hook; every log site is a compare and a
branch, and the hook is cleared at the end of every verb, so a Control Panel
run can never reach a package's code.

**Two defects on the way, both found by looking.**

- *Every file in a folder was 32 KB.* The indent routine left `' '` (32) in
  AL - the register holding the size. Root files were right only because
  they have no indent.
- *The first fix did not run.* `build/hddtool.bin`'s rule never listed
  `ipkg.inc`, the file wave 1 added, so `make` kept the old tool - and the
  floppy carried it - while every check stayed green. The rule names it now.

**The page.** Nine lines of 41 cells in a frame, each line one opaque run
padded to the band; once the box is full, one `OSAPI_GFX_SCROLL` and one run
a line. When the verb answers, the wizard adds its own last line, the heading
becomes *Finished - click Next* (or *It stopped*), and Next goes on to Done,
the apps-disk page or Stopped. That extra click is the point: the end of the
log is what the owner wants to read.

**Measured.** An erase-install on MartyPC's XT-IDE XT logs 67 files, 711 KB.
`HDDTOOL.DRV` grew 672 bytes, which crosses its claim from 17 to 18KB (only
while the tool is loaded); INSTALL grew 385 bytes of image and 428 of bss;
no kernel byte.


## Wave 5 — one face (2026-10-24)

The question came first as arithmetic: *if the Control Panel's Install
button opened INSTALL.O88 and the window went, what would HDDTOOL.DRV save?*
Stripped in a scratch copy and assembled, the answer was about 1.25 KB, and
the owner's reply was the brief: *no point in having two interfaces that do
the same thing.*

**What was the window's alone** turned out to be a clean cut, because wave 1
had already made the engine headless - every draw went through `hd_iorg`,
which drew nothing when the window was not up. The window, its drawing layer,
the Erase box and its captions came out whole; what needed thought was the
bookkeeping that existed only because there were TWO faces: the `0FDh`
answer, *Close the Install window first*, and `hd_ipkg`, a byte that told a
wizard's run from the window's and is now always the same fact as the stage
byte.

**The launch was the one real design question.** `OSAPI_PKG_START` wants the
UI task with the gfx lock free, a Control Panel click holds it, and the
kernel's own posting (`inst_launch_post`, `ui_post_cmd`) is not reachable from
a driver. A WAKE is, and a wake needs a window - so the button makes one that
is never shown and lives exactly until its own wake. Two things follow and
both are in the code: `HDT_BUSY` must answer busy while it exists, or a
Control Panel close frees the image the wake is about to call into; and
`HDT_SHUT` destroys it if the wake never came.

**Where the wizard stands matters.** It records the folder it was started
from as its floppy source (§117.10.5), so the button starts it from the BOOT
volume's root - where §117.6 ships it, and on an installed machine that is
C:, which the engine already refuses as its own source. The old window took
its source from wherever the user stood; the wizard's equivalent is to be
started THERE, so `tests/httpinstall.py` - an install off a hand-mounted
HTTP drive - now double-clicks `INSTALL.O88` on that drive.

**Measured.** `HDDTOOL.DRV` 18,327 → 17,038 bytes, its claim 18 → 17 KB, and
13,130 bytes on the floppy where it was 14,100: 13 clusters of a 360 KB disk
instead of 14. About 1,490 bytes came out and the launcher put about 195
back.

**The tests moved with it.** Nine rows drove the window. Most did so through
`instdeep`'s `open_installer`, which now presses the button and returns the
wizard, so they changed by a line each and now also test the button. The
wizard driver that `tests/install.py` had grown became `tests/instwiz.py`,
transport-neutral so the two QEMU rows share it. `instrest` was about the
window's Restart caption and went with it.

## Dedicated Setup floppies (2026-12-02)

Booting a Setup disk passes `SETUP` to INSTALL through a self-volume startup
link. Desktop and Control Panel launches open the same borderless surface. Both use
HDDTOOL for discovery, partitioning, formatting and copying. Setup leaves its startup link on the source so the first hard-disk boot
reaches the desktop.

The [fullscreen design study](setup/design/fullscreen.png) uses the system
chip and inverse selection from the os8088 desktop. The final face uses a
single brand and edition line above the page heading. The
[floppy artwork converter](../apps/install/art/convert.py) fits the source
silhouette to the physical dimensions of the available rail on each adapter.
The selected source and [prompts](setup/design/prompts.md) travel with the
code. INSTALL blits the resulting tiles at their designed size. The copy
indicator advances on actual file activity and touches only its own band.

The hardware page shows the live video adapter, which drivers are present
on the source and which devices a running driver actually found. Keep, On
and Off apply to the installed system. A blank disk booted with the selected
Sound setting in both QEMU and Bochs. The [VGA capture](setup/shots/vga.png)
shows an ISA network card that answered the optional probe. The
[Bochs capture](setup/shots/protected-mode.png) shows detected sound hardware.

QEMU copied a system-only install and a system-plus-apps install to separate
32 MB disks. After the second install, The Wire listed 62 packages from the
public catalog. Add to Disk wrote Hello into the installed disk's MEDIA
folder. All 633 bytes matched the published package. Both disks booted with
the floppies removed. [The Wire after adding Hello](setup/shots/wire-installed.png)

Bochs exposed a disk fault while verifying the 286+ install. The first FAT
was intact and the second contained unrelated data starting at cluster 256.
The same install on unchanged main reproduced the mismatch. At the two FAT
writes, the LBA, count and offset were correct. The temporary transfer through
low memory had left ES pointing at the wrong buffer. Saving and restoring ES
at the protected transfer boundary made both copies agree. The host verified
129 files, their chain lengths and the absence of loops or cross-links after
the install. The installed kernel matched the floppy and the disk booted
independently. The existing `megainst` regression now checks the whole disk.
[Protected-mode desktop after setup](setup/shots/installed-desktop.png)

MartyPC exercised the 640×200 CGA and 720×348 Hercules layouts, 86Box the
640×350 IBM EGA display, and QEMU the 640×480 VGA and 1024×768 VESA
layouts. On VESA, clicking the bottom driver row changed the ATAPI choice
and its help text. On an IBM XT with EGA and an MFM disk, Setup copied 44 files (355 KB)
and saved the selected EMS driver setting. [CGA](setup/shots/cga.png) · [Hercules](setup/shots/hercules.png) · [EGA](setup/shots/ega.png) · [VESA](setup/shots/vesa.png)

## Installing from USB and CD

Each edition combines its Setup floppy and matching apps disk on a 32 MB
FAT16 disk. The CD wraps that same disk in an El Torito hard-disk emulation
catalog. The local wizard can install both sets in one pass. It disables
the source drive in the disk list and checks the boot device's BIOS
identity again when the user confirms a write.

QEMU booted real-mode Setup from a USB storage controller and a read-only
ATAPI CD. Each installed onto a second disk and booted from it with the
source removed. A third run forced a confirmation against the source.
The driver refused the write and both disk hashes stayed unchanged.
The `setupfixed` regression repeats all three runs.

The adapter rasters occupy 3,441 bytes in the compressed `SETUP.ART`
file on dedicated media. Keeping this file off the ordinary system floppy
leaves its 360 KB edition 16 free clusters and its Setup counterpart eight.
The installed system omits the art pack and the reserved startup link.

On macOS the Imager can build all ten Setup images from its opening menu,
identify the edition in a build or an extracted release, and write the
selected floppy, USB disk or optical medium. [Imager guide](IMAGER.md)

The original timer-based implementation exposed the ordinary installer
before taking over the screen. Bochs stopped at the first paint on that
build and recorded a 346×155 window at (143, 24) on a 640×480 display.
Setup now reserves fullscreen geometry while its window is still hidden.
The loader registers the instance before showing it. Desktop and Control
Panel launches follow the same path. Once a successful installation hands
off to The Wire, Setup closes and the user can restart from the System menu.

With the borderless launch in place, the first real-mode CGA draw started
at (0, 0) and covered 640×200 pixels. Both captures came from CGA memory
immediately after the first draw. [Earlier first frame](setup/shots/cga-first-before.png) ·
[Borderless first frame](setup/shots/cga-first.png)

The first Bochs protected-mode paint
on each floppy, USB-HDD and CD started at (0, 0) and covered 640×480
pixels with the opening animation disabled. The protected USB and CD each
installed 128 files on a separate disk and booted it with the source
removed. Both FAT copies matched. The package and kernel bytes on the
destination matched their sources. [Booted from CD](setup/shots/cd-installer.png) ·
[USB install complete](setup/shots/usb-finish.png)

### Type, color and spacing on the installer screens

The first driver page used the same 8×8 cell for its title, choices and help.
The revised face trims each active system glyph to its ink and gives it a
proportional advance. Setup composes each enlarged line in package RAM and
submits one opaque blit. The 200-line page uses a 12-pixel title and an
8-pixel body. EGA and Hercules use 16 and 12 pixels. VGA and VESA use 24
and 16 pixels. Driver names, probe results and startup settings have their
own column positions. The default button and the selected choice retain
visible outlines in monochrome. [CGA](setup/shots/cga.png) ·
[EGA](setup/shots/ega-drivers.png) · [VESA](setup/shots/vesa.png)

The package carried the desktop wordmark in four physical-aspect cuts
(616 bytes); a size pass on 2026-12-05 replaced it with the plain text
`os8088 Setup` and split the Setup-only pages into an edition of their own
(SPEC.md 117.11.6). The same pass replaced the proportional scaler: its
1.5× body and up-to-3×-tall headings looked rough on the glass and cost 805
bytes. Headings are now the glyphs at exactly 2×2 on fixed cells, and body
text is the native 8×8 grid, because at 2×2 a 640-wide screen's work pane
holds 27 cells and 56 of the installer's 134 lines are longer (SPEC.md
117.11.2). The standard rail also lost its Drivers stage, which only a
`SETUP` boot reaches.

The fullscreen face had also hidden the file-progress bar: `fpg_arm`
refuses under any fullscreen window, and the face drew an animated
*Copying . . .* instead, which says the machine is busy but not how far it
has got. `OSAPI_FULLSCREEN` gained AL = 2 (`FS_FPG`, SPEC.md 12.8.11): the
window lends the widget the top-right of its strip and keeps it blank, and
the kernel paints the widget there and blanks it again at teardown - 37
resident bytes on kern_big and kern_small. INSTALL moved its edition line
to the footer, dropped the four *Copying* frames, and the `install` row now
asserts the bar on the CGA framebuffer during the copy; entering with AL = 1
turns it red (the widget never arms).
ImageGen supplied the color floppy illustration. The host converter fits
it to each display, maps it to seven hardware palette entries, and keeps the
one-bit illustration for CGA and Hercules. Only the selected floppy tile
stays in memory. The compact 3,802-byte pack on 360 KB media uses the VGA
cut on square-pixel VESA. Larger media carry the 5,674-byte pack with a
larger VESA cut. The system and Setup 360 KB images retain 17 and 8 free
512-byte clusters respectively. [Artwork prompts](setup/design/prompts.md) ·
[VGA driver page](setup/shots/vga.png) · [Hercules media page](setup/shots/hercules.png)

On MartyPC both a Setup boot and a desktop launch first painted at
(0,0,640,200). 86Box exercised the 640×350 EGA driver page through Review.
On QEMU VESA the last driver row responded to a mouse click at (302,245).
On QEMU VGA an ISA Ethernet probe reported Detected, and the installed
system used The Wire to add the 633-byte Hello package to the target disk.
