# Size pass vsp1: the coordinator's record

Branch `claude/mcga-vesa-completeness-plan-b68ijm`. The brief is `BRIEF.md`,
round 2's is `ROUND2.md`, and each agent's note beside them is the authority
on its own items. This file is the merged figure, what ran, what the owner
decided, and what is left. The owner's words: *"a size pass to try to
recover the newly used resident space - given this pass mostly benefits
VESA, and it costs non-VESA. Also a size pass on the modules, with a focus
on ctrl's disk. And a pass on the packages with a focus on disk also."* No
package or driver ABI moved; `VX_ABI_VER` (kernel-internal, VESA.DRV and the
kernel) went 6 to 7.

## BASE AND TIP (assembled, `kernsize --json` on a full rebuild)

The base is `5a9028e81`: the VESA/MCGA work with `elendilon` merged in.

| | base | tip | delta | the VESA/MCGA work had added |
|---|---:|---:|---:|---:|
| **kern_big** `.text` | 39,946 | 39,792 | **-154** | +213 |
| `.bss` | 5,006 | 4,997 | -9 | +15 |
| `.cold` | 37,396 | 37,381 | -15 | +34 |
| `.vga` | 2,213 | 2,213 | 0 | +16 |
| resident | | | **-178** | +278 |
| `KERN_SIZE` | 95,744 | **95,232** | -512 | (was 95,232 before the work) |
| **kern_mega** `.text` | 45,330 | 45,160 | **-170** | +241 |
| `.bss` / `.lowbss` | 5,229 / 5,602 | 5,220 / 5,600 | -9 / -2 | +15 |
| `.cold` | 50,198 | 50,088 | **-110** | +57 |
| resident (and `.mega` smaller besides) | | | **-291** | +321 |
| `KERN_SIZE` at boot / `MEGA_RESIDENT` | 135,680 / 61,952 | 135,168 / 61,952 | -512 / 0 | |
| `tests/megaseg.txt` reading | 3,394 (12 OVER) | 3,378 of 3,382 | | |
| **kern_small** `.text` / `.bss` / `.cold` | 28,955 / 2,798 / 20,464 | 28,883 / 2,795 / 20,442 | **-97** | 0 |
| **kern_emu** | as kern_big | 39,967 / 4,965 / 37,245 | as kern_big | |

`make budget-check` passes all four with no grace: kern_big and kern_emu
95,232 of 100,864, kern_small 56,832 of 64,000, kern_mega resident 61,952
of 68,096. **kern_big's rung is back; 100 of its 278 bytes are not** - the
VESA depth blit and its clip walk (`gfx_blitd`, `gfx_bdwalk`,
`gfx_bdpiece`: 96 bytes, VESA-only, calling near kernel routines a driver
cannot reach), the doors, and `vid_bk`'s arm (below). `r2-move.md` has the
table routine by routine.

**Modules and drivers, packed** (the file on disk): kern_big's **-2,263**
over 30 files, none larger - **CTRL.DRV 18,820 to 17,186** (below), VESA.DRV
4,173 to 4,002, JOYSTICK -93, WALL -73, HDDTOOL -69, CPWIDE -58; kern_mega's
-1,943 (CTRL 19,203 to 17,552, VESA 5,099 to 5,009); kern_small's -22, where
its CTRL.DRV packs 5 bytes LARGER (5,935 to 5,940; its image is 3 smaller -
lz4's parse, not code).

**Packages, packed**: **-28,248** over 56 packages, none larger (1942
226,438 to 201,489, WIN16 -1,426, XTMP3 -421, Browser -261, WaveRack -207,
Sheet -149, WireArena -128, PiXEL -117, Arcade -114); kern_mega's arms
-2,636. About a thousand of it is the host encoder (`p-sdk.md`): lz4 streams
may end on a match, LZB weighs nearer matches; the kernel's decoder is
untouched.

**Disks**: none grew. Free clusters: `os8088-360` 26 to 30, `setup-360` 10
to 14, `apps.img` 3 to 5, `apps120` 12 to 13, `os8088.img` +5,
`os8088-720` +3, `mega.img` +3, the WIN16 disks +1 to +3.

## THE OWNER'S DECISIONS (2026-12-05/06)

* **LZB for package parts: NO** (Arcade -27KB, Browser -10KB, PiXEL -10KB,
  Sheet, RealDMG, Word, Scribe, 1942: about four times the decode time).
  Not to be re-proposed without new facts.
* **Packing CTRL.DRV whole: NO** (it would put ~0.75 s back on a desktop
  gesture on the XT). **The two-part file: YES** at "~30, maybe even ~60"
  resident bytes - built at **+12** `.cold` on kern_big (+20 kern_mega, -2
  kern_small): a plain settings core, then one lz4 stream the core's own
  `modc_unz` unpacks (`m-ctrl2.md`, SPEC.md 2.8.7). The gesture's read is
  the same request. The panel's open pays a 221 ms decode on the XT
  (measured on MartyPC): +214 ms with the file where it was, -37 ms as
  `os88disk` places it now, at a track start. kern_mega's settings core has
  2 bytes left under seven sectors.
* **Heap for disk** (XTMP3 +171 and WaveRack +153 bytes of image + bss for
  -384 and -202 packed: their digit art shipped as segments): fine.
* **FILECP.DRV / FDLG.DRV as modules on kern_big: NO, and not new** - *"the
  user can't have to put in a disk, in order to do disk operations, on any
  system where we expect them to be using more than one disk."* Written
  into CLAUDE.md's module rule.
* **The joystick calibration box's stray dot: fix it** - done (`r3-bk.md`).
* **`vid_bk`'s VESA arm into the driver (kern_big -14): approved at a
  megaseg allowance of +4** - built, and it needed **+10** (3,392: the
  figure the approval was given on predated `r2-big`); **the owner approved
  the +10 (2026-12-06: "If we can do it without a huge test round, this is
  ok") and it is TAKEN** (`VX_BK` = 18, `VX_ABI_VER` 8, SPEC.md 120.12.4).
  Final, assembled: kern_big `.text` 39,792 -> **39,778** and kern_emu
  39,967 -> **39,953** (-14 each, nothing else, `KERN_SIZE` 95,232);
  kern_small byte-identical; kern_mega every section the same size, its
  only changed bytes the two `VX_ABI_VER` immediates (`vx_boot_x`,
  `cp_vx_attach`); **megaseg 3,392** (`tests/megaseg.txt` 3,382 -> 3,392).
  VESA.DRV shipped arm bin 7,896 -> 7,919, image 7,688 -> 7,695, packed
  4,002 -> **4,026**, claim still **8,192**; the kern_mega arm 8,783 /
  5,009, three version bytes apart. No disk moved a cluster. The kernel
  shift moves relocated addresses in four modules' images (same sizes):
  packed CTRL.DRV +1, WIN95.DRV +2, CPWIDE.DRV -1, HIBER.DRV -2. The
  sixteen rows the owner's small round named all green (`dispsaver`,
  `vesashut`, `mega-vesashut`, `vesaext2`, `megaext`, `paintblank`,
  `hdtakeblank`, `dispreboot`, `vesa`, `vesaext`, `vesahiber`, `vesamodel`,
  `dualcheck`, `megabank-attach`, `vesatick`, `mega-vesatick`), and on
  QEMU's VBE desktop the blanker wrote SR01 0x01 -> 0x21 and the wake put
  it back to 0x01.

## WHAT RAN

Agents ran no rows. After the last merge: one scoped soak of the rows the
notes named - **817 rows: 760 ok, 38 failed, 19 skipped** - and every
failure was run again on a full build of the base:

* **2 followed a deliberate change and were fixed**: `kbdlayouts` (it
  copies the module-slot publication code, which gained a near call inside
  its `cli` bracket) and `mega-hibsumbad` (the Bochs harness decoded a
  reset GDTR as a table).
* **35 fail the same way on the base** - 14 of them a Disk window covering a
  drive icon on CGA and 2 a click target past the screen edge (upstream
  #435's layout), 3 stale checks (`dirwsize` looks for a routine `elendilon`
  renamed, `lzbclust` wants a package where HDDTOOL is a driver,
  `megavidtier`'s test arm is 4 bytes over its limit either way), and
  `abicompat` (a released XTMP3 opens no window on this kernel). Left.
* **1 is intermittent at the same rate on the base**: `mcga` (below).
* **The 19 skips**: 13 Game Boy rows for want of `rgbds` - then installed by
  `tools/gbclock.py --rgbds`, and all 13 pass; 4 WIN16 rows that need the
  Windows sample programs; 2 Pac-Man rows that need a host tool.

Then `make test-full`: 83 passed, 1 skipped (`pd360`), after three gates the
pass owed were paid (`cswrites.txt`'s two dead lines, the Arcade's
table-driven refusal in `toastdyn.txt`, six guide pages whose stamps named
commits the merge had re-signed).

**RealDMG on two real cartridges** (the owner's, kept out of the tree): the
pre-pass package and the tip's give byte-identical Game Boy memory, CPU
state and recompiler cache at the same emulated frames, idle and under a
scripted input, in a bare-core harness and through the package under a
deterministic QEMU. On MartyPC's XT one of them runs at 24 to 27 Game Boy
frames a guest second.

**What no guest row covers**, because its rows were already red on the base
or skipped: ZIP.DRV's transport table and shared exits (all ten ZIP rows),
the file manager's thumb and buttons, the status bar, the drag outline and
the progress widget's fill (`fmthumb`, `fmbtn`, `sbar`, `dragui`, `fpgop`),
FSCHECK's name compare and chain-free path (`fsckdisk`), EXTD.DRV's blit
counter (`blitcut`), WIN16's export columns in a guest. Those rest on the
agents' harnesses and reading.

## DEFECTS FOUND ON THE WAY

* **FSCHECK left a lost chain allocated when the root directory was full**,
  while counting it freed (`m-desk.md`): fixed, at no byte cost. A behaviour
  change on that path, and no row drives it.
* **Desk Clock on a 16bpp desktop sampled half its ground as black**
  (`p-office.md`): fixed.
* **The joystick box drew a dot when only X answered** (`d-other.md`,
  `r3-bk.md`): fixed.
* **`mcga`: MCGA to CGA and back sometimes showed a 640x400 raster - on
  MartyPC only, and it is MartyPC's**: its VGA model's display aperture can
  only shrink between clock changes, modes 6 and 11h share a clock, and the
  BIOS writes the Sequencer before Misc Output, so a vsync between the two
  latches 400 lines for good. The card is programmed for 480 either way (no
  register differs); a boot sector with no os8088 in it shows it 15 times
  in 40, with interrupts masked too. The row now asserts the programmed
  line count and re-latches the emulator (15 failures in 40 before, 0 in 40
  after; SPEC.md 39.35 *Testing*). A MartyPC patch is the real cure and is
  not written.
* Package rules did not depend on the encoder, so an encoder change
  repacked nothing: the packing stamp now does.
* Not changed: on Shut Down a Hercules primary's VESA display 1 is darked
  through the Attribute Controller, which may not dark an 8/16bpp mode; the
  logical stick box draws a dead axis at centre where the raw one now says
  "Not connected".

## LEFT, WITH ESTIMATES (the notes' DEFERRED lists hold the rest)

* `gfx_blitd`'s two-display half into EXTD.DRV (about -24 resident) and its
  clip walk into VESA.DRV (about -50): each wants a small new door.
* `VX_STK` 898 to 768 in VESA.DRV: 512 bytes less claimed on every
  kern_mega VESA machine (an older open item).
* About 190 single-caller resident routines `r2-big` listed and did not
  read: 40 to 80 bytes.
* HTTPPAGE.DRV is 60 packed bytes from a cluster on `os8088-360` and
  `setup-360`; Missile, WireFleet, SKIES and Arkanoid are each within 150
  of one on `apps.img`.
