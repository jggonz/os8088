# Regulus Run on an MCGA (IBM PS/2 Model 25 / 30) - a study, 2026-12-08

The owner's question: *"Can you check if MCGA will run this in its 'VGA'
mode? There is no second page on that; can we do that without another huge
renderer? Small double stacked renderer?"*

A study. No game code was changed. The tree read was
`claude/space-combat-sim-plan-ghcnlx` at `f3133732d`. Sizes come from that
tree's `build/` (06:53 today), packed here with `tools/os88lz.py`'s LZ4 the
way `os88pkg.py` packs. Nothing was booted: see *What was verified* at the end.

## The answer

1. **Regulus already runs on an MCGA, and it needs no new code to do it.** It
   runs in the **CGA build**: R3DC and VIDC in BIOS mode 4 (320x200, 4
   colours), drawn into COMPOSE in RAM and copied to the card by dirty
   rectangles. That is the same path a real CGA takes. I read this from the
   code and have not booted it.
   - The kernel answers `OSAPI_FSX_CAPS` on an MCGA with `0x004F` and
     `DL = VID_MCGA`.
   - Regulus's door sees no `FSXM_VGA0D` bit, no `FSXC_PAGE1` and no
     `FSXM_HERC`, so it picks R3DC and VIDC.
   - VID's `PICK` asks for `FSXM_CGA320`, and the caps offer it.
   - No Regulus code on that path writes a port that an MCGA lacks.

   The Model 25/30 is an 8 MHz 8086, about 2.5x a 5150, so this should run
   well above the 5150's ~15 frames a second. That figure is predicted, not
   measured.
2. **The "VGA" build (VP, mode 0Dh) cannot run on an MCGA, and the game never
   tries it.** Mode 0Dh is planar: it needs the Sequencer and Graphics
   Controller, which an MCGA does not have. The kernel does not offer the
   mode there (SPEC.md 39.35, `fsx_capstab`), so there is no garbage and no
   failure, only the CGA look. The MCGA's own "VGA-like" mode is **13h**
   (320x200, 256 colours, one page, chunky bytes). The OS already offers 13h
   to a bracket on an MCGA as `FSXM_VGA13`. Regulus has no 13h build.
3. **A 13h build does not need a second page, and it does not need a fourth
   whole renderer.** Regulus's CGA and Hercules-beside-colour paths already
   double-buffer in RAM (COMPOSE plus a dirty-rectangle copy), and that is
   exactly the answer for a one-page card. An 8 bpp COMPOSE format would
   ship as **one more delta** against `rr3dh`, the same way R3DC, R3DP and
   R3DH do, with VID's 13h build as a delta against `rrvid`.
   - **Disk:** about 8-12KB packed, which is 8-12 of the 360KB disk's
     clusters.
   - **Memory:** COMPOSE grows from 16KB to about 34KB, about +18KB of
     launch claim on every machine.
   - **Speed:** the copy is four times the CGA's bytes.

   That reads as "a small renderer stacked on the existing one". If that is
   what "small double stacked renderer" meant, the shape works.
4. **The other reading, two half-height pages stacked in the 64KB with a
   CRTC start-address flip, I cannot recommend.**
   - Two pages fit 64KB only at 320x100, or 256x128 with the cockpit gone.
   - It needs non-BIOS CRTC timings on the MCGA's own CRTC.
   - It needs a new kernel FSX arm, because CLAUDE.md forbids private CRTC
     flips.
   - Nobody here can verify an MCGA CRTC's behaviour in 13h: no emulator in
     this tree models it with known fidelity, and there is no real Model 25
     or 30.

**Recommendation:** ship the CGA path as the MCGA answer now. It costs
nothing beyond a test row. If the owner wants the 16-colour look on an MCGA,
build **R3D8 + VID8 as deltas** (option b2 below) and price it against that
+18KB of launch claim. Do not build a page-flipping MCGA path.

## 1. What an MCGA has (hardware - recalled and cited, not measured here)

The **IBM PS/2 Model 25 (8525) and Model 30 (8530)**, 1987, have an **Intel
8086 at 8 MHz** with a 16-bit bus. That is about 1.7x a 5150's clock and
about 2.5-3x its throughput on word-wide work. The MCGA is on the planar
board. (The later Model 30 286 has a VGA, not an MCGA.) The drives are
**720KB 3.5"**, so on this machine the 720KB image is the disk that counts,
not the 360KB one. The Model 25 shipped with 512KB as standard and the Model
30 with 640KB.

The **MCGA** (SPEC.md 39.35 is the tree's own statement of it, and the
summary below agrees with it):

- **64KB of video memory at A000:0000.** The CGA modes see it through
  B800h, and B800 is an alias into the same 64KB.
- **BIOS modes 0-6** (the CGA's), double-scanned to 400 lines on a 31.5 kHz
  analogue monitor. Text is 8x16 cells at 640x400.
- **Mode 11h:** 640x480 at 2 colours, linear, stride 80, 38,400 bytes.
- **Mode 13h:** 320x200 at 256 colours, one byte a pixel, linear, 64,000
  bytes. That is **one page**: 1,536 bytes of the 64KB are left over.
- **A 256-entry, 18-bit DAC at 3C8h/3C9h**, as on a VGA. IBM documents the
  pel mask at 3C6h as unsupported.
- **None of the VGA's Sequencer, Graphics Controller or Attribute
  Controller.** So there are no planar modes (0Dh, 0Eh, 10h, 12h), no Mode X,
  no write modes, no pel panning and no line compare.
- **It keeps the CGA's 3D8h** (mode control and video enable), **3D9h**
  (colour select, which in modes 4-6 and 11h selects DAC entries) and
  **3DAh** (status; bit 3 is vertical retrace). os8088 relies on all three
  (SPEC.md 39.35.2, 39.35.4).
- **Its CRTC at 3D4h is its own register set**, not a 6845 programmed for
  CGA timings, and B800h does not wrap at 16KB. That is why 1942 and
  Excitebike scroll an MCGA through a RAM ring rather than by the start
  address (SPEC.md 39.35, 39.35.4, §101.1.1).
- **The DCC (`int 10h AX=1A00h`) answers BL = 0Ah, 0Bh or 0Ch** for an MCGA.

**Not known here (unverified):**

- Whether the MCGA's CRTC start address (R12/R13) moves the scan-out in mode
  13h, and in what units.
- Whether its vertical display and max-scan-line registers can be
  reprogrammed for a 100- or 128-line display.

A web search turned up only VGA material (FreeVGA's CRTC pages, Wikipedia's
Mode 13h), which does not apply: the VGA's mode 13h is chain-4 through
planes, and the MCGA's is not.

## 2. What os8088 does on an MCGA today (read from code)

**Certain (code):**

| question | answer | where |
|---|---|---|
| detection | DCC answers, BL 0Ah..0Ch -> `VID_MCGA` (5); BL 01h (mono active) classifies BH | `kernel/viddet.inc` ~585-672, SPEC.md 39.35 |
| desktop | mode 11h, 640x480, `[vid_mono]`=1, `[vid_planes]`=1, kern_big only (kern_small keeps an MCGA in CGA mode 6) | SPEC.md 39.35 table |
| `[vid_avail]` | `VID_A_MCGA` + the CGA bit (mode 6, unprobed) | `kernel/vidsel.inc:31` |
| `OSAPI_FSX_CAPS` | `AX = 0x004F` (ids 0-3: TEXT80, TEXT40, **CGA320**, CGA640; and **6, `FSXM_VGA13`**), `DL = VID_MCGA` - and still the MCGA row when the user has put the desktop in mode 6 (`fsx_kcard`) | `kernel/fsx.inc:215-279` |
| `FSXM_VGA13`'s info | A000, 320x200, stride 320, 8 bpp, linear, **1 page** | `fsx_mtab`, `kernel/fsx.inc:1415` |
| `OSAPI_FSX_PAGE` | refuses every mode but Mode X and Hercules | SPEC.md 39.35, 53.10 |
| `FSXW_VSYNC` | polls 3DAh bit 3, which an MCGA has | `kernel/fsx.inc:1124`, `:1367` |

**What Regulus does with that (code):**

- **The door** (`apps/regulus/regulus.asm:265-282`):
  - VP and R3DP are taken only if caps has `FSXM_VGA0D` **and** the kind is
    VGA or EGA. On an MCGA they are not.
  - Next it checks `FSXC_PAGE1` (no), then `FSXM_HERC` (no), so it lands on
    **R3DC with VIDC**.
- **VIDC's `PICK`** (`rrvid.asm:104-133`, `vid_cand: db FSXM_CGA320`) tests
  the caps bit, which is set, and the kernel sets BIOS mode 4. The geometry
  is the CGA row: B800, 2 banks of 2000h, view 256x128 at (32, 8).
- **No port write on that path an MCGA lacks.** The only `out`s in Regulus
  outside the PIT and PIC are 3C4h/3CEh writes inside `RRF_PLANAR16` arms
  (`regulus.asm:2365`, `rrstn.asm`, `rr3d.asm` under `R3_P16`). Regulus does
  not write 3D9h, so mode 4's palette is the BIOS default, as on a CGA.
- **`rr_kind` is never used as an index.** It is compared once, with
  `VID_HERC` (`regulus.asm:3516`), and stored for the debugger
  (`RRI_KIND`), so kind 5 changes nothing.

**Inference, not verified:**

- The game will look exactly as it does on a CGA: the same four colours,
  through the MCGA's DAC.
- It will run faster than on the 5150: roughly 2-2.5x by the CPU, if MCGA
  memory writes are no dearer than a CGA's.
- One caution about memory: the launch claim is 385KB of the 454KB ceiling
  (`rrbudget`, the latest build logs in this session's scratch). A **Model 25
  at its standard 512KB** has about 128KB less arena than the 640KB machine
  the ceiling was measured on, so it may refuse the game.

**Emulators:**

- **MartyPC has no MCGA machine** (`tools/martypc/configs/os8088_machines.toml`
  holds 8088 machines; `make VIDEO=mcga` on `os8088_xt_vga` forces the kind on
  a VGA and runs the same byte paths, but not the MCGA's hardware).
- **86Box has the real Model 30**, `vm/ps2-m30` (`machine = ibmps2_m30`,
  8086 at 8 MHz, internal MCGA, the 720KB images; rows `box-mcga` and
  `box-mcgaext`).
- **I did not boot it.**
  - 86Box is not built in this container (`build/86box/` is absent; `make`
    fetches it with ~250MB of ROMs).
  - The root filesystem had **830MB free**: `git worktree add` of the scratch
    tree failed with *No space left on device* and was cleaned up.
  - The load average was **17.7** on 4 cores, from other agents' builds.
- That boot is the first thing to do when there is room:
  `tests/mcga.py --detect` on `ps2_m30`, then Regulus from `regulus720.img`
  as B:.

## 3. Options

The costs below:

- **Frames** are relative to REGULUS-SPEC 6.4's measured CGA frame on the
  5150: 313,662 cycles, 15.1 a second, of which the raster is 139k and
  `V.PRESENT` 37-64k.
- **Packed bytes** are LZ4 over this tree's `build/`. The existing deltas
  are VIDC **2,740**, VP **4,126**, R3DC **4,712**, R3DH **5,973** and R3DP
  **7,037** packed. The whole builds are each 8.2-8.7KB (VID) and
  21.6-22.9KB (R3D) packed.
- **Clusters** are 1KB on both the 360KB disk (242 of 354 used) and the
  720KB disk.

| option | image bytes (disk, packed) | bss / claim | clusters | frame on a Model 30 (estimate) | looks like |
|---|---|---|---|---|---|
| **a. the CGA build (today)** | 0 | 0 | 0 | the 5150's 15/s x ~2-2.5 = **~30/s**, capped by the sim's 36.4 Hz tick | CGA mode 4, four colours, the CGA cockpit |
| **b1. 13h, R3D drawing straight to A000, one page** (VP's existing "flip refused" shape) | R3D8 delta ~6-8KB + VID8 delta ~3-4KB = **~9-12KB** | COMPOSE unchanged (16KB, header only used); bss as R3DP's ~10KB in W2 | ~10-12 | raster like VGA's (no copy): a little faster than (a) | 16 colours as on VGA, but **the erase and the draw are visible**: the moving objects flicker and tear |
| **b2. 13h, an 8 bpp COMPOSE in RAM + dirty-rect copy** (R3DC's shape at 8 bpp) | the same ~9-12KB | **COMPOSE 16 -> ~34KB on every machine** (the claim is not per adapter, REGULUS-SPEC 2.2.1): launch claim 385 -> ~403KB of 454 | ~10-12 | spans' middle bytes x4 against 2 bpp, the copy x4 bytes: about 1.3-1.7x (a)'s cost, so **~18-25/s**; a full-view copy (32KB) ~35-45 ms at 8 MHz before MCGA wait states | 16 colours as on VGA, no flicker: what VP shows, minus the page flip |
| **c1. "stacked half-frames": 320x100 x 2 pages in 64KB, CRTC start flip** | a new 8 bpp R3D page build (as b1) + a cockpit/art layout at 320x100 + a **kernel FSX arm** for an MCGA 13h page (kern_big `.text`) | as b1 | ~12+ | b1's | half the vertical resolution everywhere; needs non-BIOS MCGA CRTC timings: **unverifiable here** |
| **c2. two 256x128 view-only pages (exactly 2 x 32KB)** | as c1, and the cockpit/HUD moved inside the view | as b1 | ~12+ | b1's | no cockpit; the same CRTC unknowns plus a non-BIOS display width |
| **d. mode 11h 640x480 mono via the 1bpp path** | a new geometry row and art layout for 640x480, and `FSX_CAPS` has **no id for 11h** (it is the desktop mode: a same-mode bracket, SPEC.md 53.7.1, which Regulus does not do) | COMPOSE 1bpp larger view | ~8+ | a 1bpp view as large as Hercules' (448x208) costs Hercules' ~12/s on a 5150 x 2.5 | mono, high resolution - **worse than (a)** |

Notes on the estimates:

- **The delta size for b.** A delta carries what the listings do not align
  (REGULUS-SPEC 7.5). An 8 bpp format changes the same sites a format
  change always does: the cores' spans and patched immediates, the dust
  plot, the line walks' plot, the erase, the by-x and pixel tables. R3DC
  (2 bpp, COMPOSE) came to 4.7KB and R3DP (planar, card) to 7.0KB, so an 8
  bpp build lands in that range. An 8 bpp pixel has no mask, so its code is
  simpler than either.
- **VID8 for b2** is VIDC's shape with a linear row table: `vid_rge`, the
  "generic" row loop, already exists. The cockpit art can be the mode 0Dh
  art's 16 colours written a byte a pixel. That needs either a third arm in
  the composer (`rrckl` already composes for CGA and 0Dh) or an 8 bpp
  expansion in VID8. The DAC set-up is VP's (Regulus-16 in entries 0-15),
  so call it 3-4KB packed, like VP's 4.1KB.
- **Is the span writer the only part that differs?** No. Every place that
  turns a colour into bits differs: spans (both ends and the middle), dust,
  line plots, marks and flash, and erase. The transform, the polygon
  set-up, the clipping, the backdrop logic, the models and the tables are
  shared source, and the delta mechanism already exploits that. The
  per-format part is still the 5-7KB the existing deltas show, not a
  22KB renderer.
- **W2.** rr3dk already sits at 45,169 of 46,080 bytes (`rrbudget` WATCH).
  The slot is derived from its largest occupant (REGULUS-SPEC 2.1), so a
  bigger 8 bpp build grows W2 rather than failing. Check that against the
  64KB segment, not against a fixed number.
- **The copy for b2.** Excitebike priced a CGA VRAM word at ~60 clocks
  (SPEC.md 39.35.4). Nobody has measured the MCGA's memory wait. On an 8086
  a `rep movsw` is 17 clocks a word before waits, so 16,384 words (the
  whole view) is ~280k clocks, ~35 ms at 8 MHz. A typical dirty-rect
  frame copies a fraction of that.

## 4. Recommendation

1. **Now, free:** declare the CGA build the MCGA answer. It is what runs
   today. Add a row (or extend `box-mcga`) that boots `vm/ps2-m30`, enters
   Regulus and asserts the geometry is `FSXM_CGA320` with R3DC and VIDC in
   the slots and frames advancing. Take one frame-rate number from it,
   remembering that 86Box is not cycle-accurate (docs/86BOX.md). Cost: one
   row, no game bytes.
2. **If the owner wants the 16-colour MCGA look:** build **b2**:
   - R3D8 as a delta against `rr3dh`, and VID8 as a delta against `rrvid`.
   - Door rule: on `DL = VID_MCGA` with `FSXM_VGA13` in caps, load
     R3D8 and VID8; VID8's `vid_cand` is `FSXM_VGA13`, then `FSXM_CGA320`.
   - Cost: ~9-12KB of disk, about 10 clusters; +18KB of launch claim
     unless COMPOSE becomes the door-time claim REGULUS-SPEC 2.2.1
     describes, about 60-100 spine bytes, which makes it +18KB on the MCGA
     alone.
   - It is a mid-sized wave with `rrrender` exactness work for the new
     format (`tools/rrexact.py`).
   - b1 is cheaper at run time but flickers. It is the one-page fallback
     VP already has, so it is worth only as a stepping stone, not as the
     product.
3. **Do not** build c1, c2 or d. c needs hardware behaviour nobody here can
   check, plus a kernel arm. d is worse than what already runs.

## 5. Questions for the owner

1. What did "small double stacked renderer" mean? (i) A small renderer
   **stacked on** an existing one as a delta, double-buffered in RAM. That
   is b2, and it works. (ii) **Two pages stacked** in the MCGA's 64KB and
   flipped. That is c, and I advise against it.
2. Is the CGA look on an MCGA acceptable, or is 16 colours there worth
   ~10KB of disk and ~18KB of claim, or the door-time COMPOSE claim?
3. Should a Model 25 at **512KB** run Regulus? The ceiling assumes 640KB.
4. Is there room (disk and load) for an 86Box build in a later session, so
   the `ps2_m30` boot can confirm (a)?

## What was verified, and how

- **Read from code:** the kernel's MCGA detection, caps row, `fsx_mtab` row
  and VSYNC port. Regulus's door choice, VID's pick, the absence of
  MCGA-missing port writes on the CGA path, and every use of `rr_kind`. The
  module headers (image and bss) and the packed sizes of every R3D and VID
  build and delta, computed here from `build/`.
- **Read from the tree's docs:** SPEC.md 39.35 (the MCGA), 39.35.4
  (Excitebike's mode 4 choice and its 13h pricing), 53. REGULUS-SPEC 2.2.1,
  2.3, 6.4, 7.5, 8 and 11.5.
- **Recalled hardware facts:** the Model 25/30's CPU, clock and drives, and
  the MCGA mode list. These agree with SPEC.md 39.35, which the tree's
  86Box rows exercise on the real Model 30 BIOS.
- **Not known:** the MCGA CRTC's behaviour in 13h, and its VRAM wait states.
- **Not run:** any emulator. There was no 86Box build, the disk was full
  (830MB free) and the load average was 17.7. No soak or `make` was run.

Sources consulted for the 13h/CRTC question (VGA-only; they do not settle
the MCGA case): [Mode 13h](https://wikipedia.com/wiki/Mode_13h),
[FreeVGA CRTC registers](https://web.stanford.edu/class/cs140/projects/pintos/specs/freevga/vga/crtcreg.htm),
[Vogons thread](https://www.vogons.org/viewtopic.php?p=1396631).
