# VESA and MCGA — the completeness plan

**Status: PROPOSED. Nothing in this file is built.** It is a survey of what
`VID_VESA` (SPEC.md §120) and `VID_MCGA` (SPEC.md §39.35) do today, what they
refuse, and a story list for lifting every refusal that is not the hardware's.
The survey was taken by READING the tree at `33356f6` (2026-12-05); nothing
was booted for it, so every "works" below means "no refusal was found in the
code", and the rows that would prove it are named per story.

**The test applied to every refusal** is the owner's: *is this something the
card cannot do, or something we did not write?* A card with no Sequencer
cannot run Mode X. A desktop that will not extend because "this cycle does not
take the arithmetic" can.

## 1. What they do today

### 1.1 VESA (`VESA.DRV`, kern_big / kern_emu / kern_mega)

| | |
|---|---|
| desktop | 8bpp packed or 15/16bpp direct colour, 640x400 to 1024x768, banked through window A; sixteen desktop colours at any depth |
| primitives | all sixteen selectors of §120.3.1 hooked; only `gfx_blitp` refused |
| choosing | Auto (largest, then deepest) or a class byte on the `VM` record; compact and wide Display pages both change it live |
| packages | `OSAPI_VIDEO` DL 4 / DH 8 or 16; `OSAPI_GFX_BLITD` for real depth (one consumer, PiXEL); FSX brackets get the VGA's BIOS modes |
| kern_mega | shipped (§120.3.4): `VXV_PM`, direct bank register on a Bochs/QEMU card, reflected `4F05h` on every other |
| works, no refusal found | wallpaper, saver and blanker, themes, DOCK/DESK/Sticky menu, shutdown, text mode, save-unders, cursor |
| rows | `vesa`, `vesa8`, `vesacp`, `vesashut`, `vesablitd`, `vesablit4`, `vesafsx`, `vesapref`, `vesakbd`, `vesagor`, `vesasu`, `vesabench`, `mixervesa`, `boratypevesa800/1024`; seven `mega-vesa*` ports |

### 1.2 MCGA (kern_big / kern_emu; assembled on kern_mega)

| | |
|---|---|
| desktop | mode 11h, 640x480 at 1bpp through the mono software renderer; detected by DCC 0Ah..0Ch; switchable to mode 6 (`VID_CGA`) |
| packages | DL 5 / DH 1; FSX caps `0x004F` — the CGA modes and `FSXM_VGA13` (mode 13h, 256 colours) |
| blank | 3D8h bit 3 |
| works, no refusal found | wallpaper (1bpp tile), saver, hibernate, Setup's art |
| rows | **none.** No row in any tier names `VIDEO=mcga` or `vm/ps2-m30` |

## 2. Findings

### 2.1 Defects — owed whatever else is decided

| # | what | where |
|---|---|---|
| D1 | **MCGA has no test row at all** — not the desktop, not detection, not the 3D8h blank, not hibernate | `tests/suite.py`, `tests/box86port.txt` |
| D2 | The Display page **offers Single/Right/Below on a VESA primary** with a Hercules present, and Extend then silently does nothing: `vid_dual_ok` never asks about VESA, `ext_extend_b` refuses. An offered control that cannot act (§47) | `kernel/vidsel.inc` `vid_dual_ok`, `kernel/extmod.inc` `ext_extend_b` |
| D3 | The mode filter accepts window A as "exists and writable" (mask 05h) and **never checks READABLE (bit 1)**, yet save-under, scroll, XOR and the arrow all read through A. A split-window card is accepted and read wrongly | `drivers/vesa/vesa.asm`, the `MI_WINA` test |
| D4 | SPEC.md §120.3.1 and `tests/vidext.txt` still say **kern_mega has no hook**; §120.3.4 and the code say it ships | docs |
| D5 | SPEC.md §39.28–§39.29 describe `VBE.DRV`, a banked PLANAR 1024x768x16 renderer, `tests/vbeprobe`, `tests/vbeset`, `VBEDIAG=1` and `make vbebox`. **None of it is in the tree, and none of it ever was**: on the full history no commit in any fetched ref adds `vbe_bank` to `kernel/`, `drivers/`, `tests/` or the Makefile, and the text arrived inside a squash (`073c7ecf5`, 2026-10-22). So it is a contract for code that never merged here, written in the present tense | SPEC.md |
| D6 | Dot Delirium's full screen on VESA: `OSAPI_FSX_SURF` refuses, the fallback keeps the WINDOW's box (read, not seen) | `apps/dotdel/dotdel.asm` |
| D7 | WIN16 on VESA silently draws nothing for `GetPixel`, screen-to-bitmap blits and ROP blits to the screen: the packed save format has no decoder | `apps/win16/w16draw.inc`, `w16bmp.inc` |
| D8 | Colour keyed on the KIND rather than the depth, so VESA takes a mono path in the window: Cyclone (`cy_pal`), Missile Command (`mc_depth`), Tank (attract logo), REDLINE (two workloads and the progress fill) | `apps/cyclone`, `apps/missile`, `apps/tank`, `apps/redline` |
| D9 | The full-machine DOS handoff shares hibernate's park, and only the MENU ITEM is greyed on VESA. Whether `UI_RBQ_DOSRUN` from a VESA desktop is safe is **not known** — no guard was found and no row exists | `kernel/hiber.inc` |

### 2.2 Refusals that are software, not hardware

| # | refusal | kind | editions |
|---|---|---|---|
| R1 | Extended desktop with a VESA primary | VESA | big, emu, mega |
| R2 | VESA as the SECOND display of a Hercules primary (the "other" is always mode 12h) | VESA | big, emu, mega |
| R3 | Extended desktop on an MCGA with a Hercules beside it (a Model 30 has ISA slots, and the Hercules probe already runs there) | MCGA | big, emu |
| R4 | Hibernate greyed as `Hibernate (VESA)` | VESA | big, emu, mega |
| R5 | VESA needs a tick on the Drivers page AND a restart: the attach lives in `.boot3`, which is given back | VESA | all three |
| R6 | Force Color greyed on a VESA primary (its DAC load would overwrite the 8bpp desktop's sixteen) | VESA | all three |
| R7 | `gfx_blitp` refused — and six packages have no colour fallback, so they show a MONO face on a colour display: Desk Clock, isoTron (window), RealDMG, MIDIRack's transport art, WireChat's LEDs, PiXEL's tool art | VESA | all three |
| R8 | `OSAPI_FSX_SURF` refused on the VESA desktop | VESA | all three |
| R9 | No VBE mode is offered to a fullscreen bracket: a package on a 1024x768x16 card can ask for nothing better than Mode X | VESA | all three |
| R10 | Modes above 1024x768 (1280x1024x8 is 1.3MB, inside banked reach) | VESA | all three |
| R11 | 24bpp and 32bpp — a card whose high modes are ONLY those gets no VESA desktop | VESA | all three |
| R12 | 4bpp planar SVGA modes (0102h, 0104h) — the only high-resolution modes a 256KB/512KB card has | VESA | all |
| R13 | The class byte cannot name every mode (four widths x four heights x two depths; 15 and 16bpp share one); `VX_NMODES` stops the table at 16 | VESA | all three |
| R14 | Window geometry: `WinSize` not 64KB, window A not at A000h, a granularity that is not a power of two | VESA | all three |
| R15 | `OSAPI_GFX_BLITD` ignores the clip region (front window only), and on a 15bpp mode shows a 565 block unconverted | VESA | all three |
| R16 | The linear framebuffer on kern_mega. §120.2.3's reason is that real mode cannot reach it; **protected mode on a 386 can** | VESA | mega |
| R17 | On kern_mega every card that is not Bochs/QEMU switches banks by reflected `4F05h` — a CPU reset each on a 286, from the mouse ISR too | VESA | mega |
| R18 | `VESA.DRV` always loads in conventional memory on kern_mega | VESA | mega |
| R19 | The wide Control Panel is never offered on MCGA (640x480 fits its 616x408 face; the kit is colour-only) | MCGA | big, emu |
| R20 | Desktop ink not offered on MCGA (mode 11h's two colours are DAC entries, and the card has a 256-entry DAC) | MCGA | big, emu |
| R21 | Fullscreen games on MCGA: **Excitebike and Arcade's Pac-Man and Q\*bert refuse outright**; Arcade Invaders and WireBall take 640x200 mono; a dozen more play in four-colour CGA320 though the card has a 256-colour mode (Dr. Marco, 1942, Tank, Skies, Pixelstein, isoTron, Lemmings, V-Battle, RealDMG, WireFleet, BoraType); Video refuses C160 and Mode X/VGA12 content | MCGA | big, emu |
| R22 | Packages open at their 640x480 size on 800x600 and 1024x768: `OSAPI_WM_PREFER` folds VESA onto the VGA row (about forty packages and every Sticky App) | VESA | all three |
| R23 | Real depth has one consumer. Video, the browser's images, wallpaper, WIN16 DIBs, Fractal, Paint, C64 and Apple II (windowed), RealDMG and Arcade are sixteen colours on a 65,536-colour display | VESA | all three |
| R24 | Naming: REDLINE's inspector calls an MCGA "unknown" and skips its DCC query; BoraType and Lemmings label it "VGA" | MCGA | — |

### 2.3 Real hardware limits — these stay, recorded so nobody re-opens them

- **MCGA**: no Mode X, no mode 12h/0Dh planes, no page flip (64KB, one page),
  no colour desktop at 640x480, no CRTC-start scroll with the CGA's 16KB wrap
  (Excitebike's and 1942's CGA scroll, Frotz's reader), no C160 (a real 6845's
  timing), no light pen latch.
- **VESA**: the `BLITD` palette form at 16bpp (no DAC); VBE below 1.2 (no
  direct-colour fields; those cards are R12's); the LFB in real mode and on a
  286 (above 16MB); the splash (the driver cannot be loaded yet); the wide
  Control Panel below 640x480.
- **Measured and declined, not refused**: a direct bank register in real mode
  — `4F05h` is 0.2% of a fill on the 486 (§120.8).

### 2.4 Decided by the owner, 2026-12-05

1. **The desktop stays sixteen colours.** Depth reaches the glass through
   packages (`OSAPI_GFX_BLITD`, wave 5).
2. **No MCGA mode 11h on kern_small.** A 128KB PS/2 is an oddity; it keeps
   mode 6 there.
3. **Planar SVGA (R12) is OPEN**: `VBE.DRV` may be a contributor's work the
   owner can ask after. What it would buy is in M5.
4. **A larger preferred size only where it makes sense**, which is not most
   packages (P6).
5. **The linear framebuffer on kern_mega is taken if it is faster** - M6
   measures first and says so.
6. **More colours and higher resolutions only if cheap.** The target tops
   out around a 486 on kern_mega. So modes above 1024x768 (R10) and
   24/32bpp (R11) are DECLINED: the first needs the desk's cell index
   widened and the second a third and fourth packing through a 64KB window,
   and neither is a mode a card of that era lacks an alternative to.
7. **DOS must work from a VESA desktop**, switching modes on the way in and
   out if it has to (S0).

## 3. Stories

Each is a reviewable wave on one branch and one draft PR. SPEC.md is updated
BEFORE each wave's code (§120 and §39.35 own the contracts). kern_mega's part
is named in every story and lands with it — "not on mega" is not an outcome.
Per the Testing rule, a wave verifies on the host and names its rows; the
soak union and `test-full` run once, after the last wave.

### Wave 0 — the truth, and rows for what already exists

- [ ] **T1 MCGA is tested.** `VIDEO=mcga` in a private tree on MartyPC's
  `os8088_xt_vga`: the desktop at 640x480 1bpp, a window, a menu, a
  screenshot. `box-mcga` on `vm/ps2-m30`: detection off a real MCGA BIOS, the
  3D8h blank, the switch to mode 6 and back, hibernate and wake. `mcga` in
  `t_buildmatrix`. (D1)
- [ ] **T2 The documents say what the tree does.** §120.3.1 and
  `tests/vidext.txt` on kern_mega (D4); §39.28–§39.29 marked PINNED ONLY (D5), or
  moved out, so they stop reading as shipped.
- [ ] **T3 The filter tells the truth.** Window A must be readable, or the
  mode is not offered (D3). Driver only.
- [ ] **T5 Interim honesty**: the arrangement radios grey on a VESA primary
  until E2 lands (D2). Dropped if E2 is in the same PR.

### Wave 1 — the extended desktop

- [ ] **E1 MCGA + Hercules.** Both halves 1bpp — the Hercules+CGA shape with
  a 480-row second context. `vid_dual_ok`, `vid_disp_other`, the blank's arm.
  Rows: a new `box-` row on a Model 30 with a Hercules, plus `VIDEO=mcga`
  beside MartyPC's `_vga_herc`. (R3)
- [ ] **E2 VESA primary, Hercules or MDA beside it.** The depth already
  swaps per display (`vid_ctx_act`). Owed: save/restore sized per display
  across the seam, the seam cuts (`ext_bcut`, `ext_fcut`, scroll) calling the
  driver for the packed half, the driver's arrow crossing the seam, the
  blank, the fsx collapse. Mostly `EXTD.DRV` and the driver; resident bytes
  measured by span, not by rung. Row: `vesaext` on QEMU with a second
  (Hercules) card, and its `mega-` port. (R1, D2)
- [ ] **E3 VESA as the other display** of a Hercules primary. (R2)

### Wave 2 — the system's own refusals

- [ ] **S0 DOS from the VESA desktop** (decision 7). The full-machine
  handoff (`UI_RBQ_DOSRUN`) and the DOS window both work with VESA primary:
  leave for the VGA before the park if the park cannot carry kind 4, come
  back to the same class on return - S2's mechanism, built once for both.
  Rows: `vesados`, `mega-vesados`. (D9)
- [ ] **S1 Run-time attach.** The attach moves out of `.boot3` into the
  module that owns the Drivers page; a tick brings the VESA row up without a
  restart. Setup offers the tick when `4F00h` answers. (R5)
- [ ] **S2 Hibernate on VESA**: leave for the VGA before the image, come
  back after wake by re-attaching and re-picking the class. On kern_mega the
  wake re-arms `VXV_PM`. Rows: `vesahiber`, `mega-vesahiber`. (R4)
- [ ] **S3 Force Color at 8bpp**: the driver reloads its sixteen after the
  load. (R6)
- [ ] **S4 MCGA ink** through the DAC. (R20)
- [ ] **S5 The wide Control Panel on MCGA**: 1bpp renderings of the kit, an
  MCGA adapter row. `CPWIDE.DRV` is near `MOD_MAX_KB` — measure first. (R19)
- [ ] **S6 Names**: REDLINE, BoraType, Lemmings. (R24)

### Wave 3 — modes

- [ ] **M1 The class names any mode**: the `VM` record carries the mode's
  geometry and depth rather than a four-by-four code; `VX_NMODES` grows.
  A `VM` record version step (§120.2.3's story once more). (R13)
- **M2 above 1024x768 and M3 24/32bpp: declined** (decision 6).
- [ ] **M4 Odd windows**: `WinSize`, a window not at A000h, any
  granularity. Untestable in the emulators here — a unicorn model, as driver
  size pass 2 used, and a field request. (R14)
- [ ] **M5 Planar SVGA** - open (decision 3). What it buys: 800x600 on a
  256KB card and 1024x768 on a 512KB one, which have NO packed mode at
  those sizes; VBE 1.0/1.1 cards; and a desktop drawn by the kernel's own
  planar bodies, where a fill touches an eighth of the bytes an 8bpp fill
  does - on an ISA card behind a 286 or 386 that is the faster desktop.
  The speed is arithmetic, not a measurement. What it costs: resident
  bytes in every kern_big's planar bodies, where `VESA.DRV` costs a
  machine without the card nothing.
- [ ] **M6 kern_mega: the linear framebuffer on a 386+ - MEASURE FIRST**
  (decision 5). In real mode a bank switch is 7 us and 0.2% of a fill
  (§120.8), so the LFB buys nothing there. On kern_mega a card that is not
  Bochs/QEMU pays a reflected `int 10h` per switch - a round trip through
  real mode - and pays it from the mouse ISR; that cost has never been
  measured. So: time a reflected `4F05h` on 86Box's 386 and 486 with a
  Cirrus card (`vesabench`'s first row, on kern_mega). If it is the tens
  of microseconds it is in real mode, M6 is dropped and recorded; if it is
  hundreds or more, build it. It needs VBE 2.0 and a card that maps the
  buffer, which an ISA card usually does not. `PhysBasePtr`,
  selectors over it, no banking in protected mode — which removes R17's cost
  there and the ISR's `int 10h`. Row: `mega-vesalfb` on Bochs and 86Box's
  386. (R16)
- [ ] **M7 kern_mega: `VESA.DRV` above 1MB** after the real-mode attach.
  (R18)

### Wave 4 — fullscreen

- [ ] **F1 `OSAPI_FSX_SURF` on a packed desktop** answers a descriptor a
  caller can use (or a documented refusal every caller handles); Dot
  Delirium fixed either way. (R8, D6)
- [ ] **F2 VBE modes for a bracket**: new `FSXM_*` ids routed to the driver
  (`VXV_INFO` already lists them) — 640x480x256 first. SDK-additive. (R9)
- [ ] **F3 Mode 13h back ends on MCGA.** One shared 13h surface include,
  then: Excitebike and Arcade's Pac-Man and Q\*bert stop refusing; Video
  maps C160 and Mode X content to 13h; the CGA320 games take 256 colours
  where a Mode X or 0Dh renderer already exists to port from. (R21)

### Wave 5 — packages on the VESA desktop

- [ ] **P1 `gfx_blitp` drawn by the driver** (`VX_BLITP`, a plane-to-packed
  translator). One kernel fix instead of six package fallbacks; the six of
  R7 get their colour faces. (R7)
- [ ] **P2 Depth, not kind**: Cyclone, Missile Command, Tank, REDLINE. (D8)
- [ ] **P3 WIN16 reads the packed display.** (D7)
- [ ] **P4 `OSAPI_GFX_BLITD` honours the clip region**, and a 15bpp mode's
  packing is published. Prerequisite of P5. (R15)
- [ ] **P6 A larger preferred size, for the few it suits** (decision 4):
  an additive fourth `OSAPI_WM_PREFER` row a package may omit. Candidates
  are the ones whose content is bounded by the window - Word, Scribe,
  Notepad, TexPad, Sheet, Paint, PiXEL, Video, DOS and Telnet (more
  columns and rows). Games and device faces keep their size. (R22)
- [ ] **P5 Depth consumers**, in the order a user would notice: Video,
  the browser's images, wallpaper, WIN16 DIBs, RealDMG's shades, Fractal,
  C64 and Apple II windowed. Each is its own wave and may be its own PR.
  (R23)

## 4. Order, and what each buys

Wave 0 is owed now and is small. Wave 1 is the feature asked for by name.
Waves 2 and 5 (P1–P3) remove every refusal a user meets on the machines the
suite can already reach. Wave 3's M6, if its measurement says so, is the largest improvement to
kern_mega. Waves 4 and P5 are where "could do" is longest and should be
taken a package at a time.

## 5. Open questions

1. D5: does the owner have §39.29's `VBE.DRV` on a branch or machine this
   clone cannot see? No fetched ref carries it.
2. M6's measurement.
3. Does an MCGA BIOS carry the mono-sense record Force Color cures?
4. M5: does the contributor's `VBE.DRV` exist, and is it wanted?
5. No real VBE card and no real MCGA has run any of this (VESA-PLAN S8).
   `docs/FIELD-MACHINES.md` is where that request goes.

## 6. Build record

`I` = integrated on the feature branch and `make`/`make mega`/`budget-check`
green; `S` = seen in the QA pass (section 7). Nothing here is `S` until that
pass says so. Each row's detail is its SPEC section.

### Round 1 (2026-12-05, sixteen agents, one branch each)

| story | state | where | what landed, and what did not |
|---|---|---|---|
| T1 | I | §39.35.8 | rows `mcga`, `mcgahiber`, `box-mcga` (ran on 86Box's Model 30: detection and the 3D8h blank on a real MCGA BIOS), `video-mcga` in the build matrix |
| T2 | I | §120.3.1, §39.28 | the two stale statements |
| T3 | I | §120.11.1 | window A must be readable. A split-window card (read through B) is still not served |
| E1 | I | §39.35.1 | MCGA + Hercules, both ways and with the MCGA in mode 6; row `mcgaext`. -6 resident bytes |
| E2 | I | §120.12 | VESA primary + Hercules, seen on 86Box (386, Cirrus GD5428, Hercules); row `vesaext`. Also fixed: the blanker never darked a VESA display, and `mega_vrm` tested the wrong display. Not driven: Below, a bracket on either display, back to Single |
| E3 | open | §120.12.5 | VESA as the other display of a Hercules primary - round 2 |
| S0 | I | §120.13 | DOS from VESA. The live route always worked; the REBOOT route deleted the session ("other build") and is fixed. Row `vesados` |
| S1 | I | §120.14 | run-time attach on kern_big/kern_emu, both panel faces; Setup offers the row (default Keep). Row `vesatick`. **kern_mega keeps the restart** - round 2 |
| S2 | I | §120.13 | hibernate on VESA; the desktop stays in the image and the wake asks the card (4F03h), falling back to the VGA. Row `vesahiber`. `menu_s_hibervx` gone |
| S3 | I | §120.15 | Force Color on VESA (`VXV_DAC16`); row `vesafc` |
| S4 | I | §39.35.2 | MCGA ink through the CGA's 3D9h (the MCGA maps it onto DAC 0..15); row `mcgaink`. Unverified on a real MCGA |
| S5 | I | §39.35.3 | the wide Control Panel on MCGA; row `cpwmcga`. `CPWIDE.DRV` has 12 bytes left on kern_mega |
| S6 | I | §39.35.7 | REDLINE, BoraType, Lemmings name the card |
| M1 | dropped | - | with decision 6 the class byte names every mode the driver offers but a 15bpp twin; not worth a `VM` version step |
| M4 | I (audit) | §120.11.4 | nothing new offered; a unicorn model (`vesamodel`) proves every granularity the filter accepts. Odd `WinSize`/segment/granularity stay refused as untested |
| M5 | owner | §39.28 | planar SVGA: the contributor's `VBE.DRV` was real work (field results off a Satellite 4025CDT) that never reached a fetchable branch |
| M6 | measured | docs/reports/VESA-MEGA-BANK-2026-12-05.md | a reflected 4F05h is 187 us on a 386 and 468 us on a 286 (86Box); a held drag is ~950 switches a second. **The LFB is not taken**: the cards that pay are VBE 1.2 ISA cards with no LFB. A direct bank register per chipset is - round 2 |
| M7 | I | §120.17 | `VESA.DRV` above 1MB on kern_mega (7,680 conventional bytes); the seven `mega-vesa*` rows green on Bochs |
| F1 | I | §120.16 | `OSAPI_FSX_SURF` succeeds on the packed desktop (no caller writes VRAM); Dot Delirium and Gorillas fixed |
| F2 | I | §120.16 | `FSXM_VBE8`, 640x480x256 banked, with a gate package; row `vesafsx8`. Refused inside an `FSXF_REAL` bracket on kern_mega (a gap) |
| F3 | I | §39.35.4-.6 | Excitebike plays (mode 4 over a RAM ring - its art is 2bpp); Arcade plays (Pac-Man, Q*bert in 13h, the Invaders family on mode 11h); Video plays C160 and Mode X through 13h. Rows `excitebikemcga`, `arcademcga`, `videomcga`. Not done: 256 colours for the dozen CGA320 games (each needs an 8bpp engine); Video's OSD on the 13h arm |
| P1 | I | §120.11.2 | `VX_BLITP`; rows `vesablitp`. EVERY `gfx_blitp` prober now goes planar on VESA |
| P2 | I | §39.35.7 | Cyclone, Missile, Tank, REDLINE, XmasTree key on depth. Not yet seen changing a pixel |
| P3 | I | §120.19 | WIN16 reads the packed display; row `win16vesa`. ExtFloodFill on the window DC still reads nothing |
| P4 | I | §120.11.3 | `OSAPI_GFX_BLITD` walks the clip region; 15bpp converted in the driver; row `vesaclip` |
| P5 | open | - | depth consumers - round 2 |
| P6 | I | §120.18 | `OS88_PREFER_GROW`, package-side, 0 kernel bytes; Word, Scribe, Note Pad, TexPad, Sheet, PiXEL; row `vesagrow` |

**Resident cost of round 1 on kern_big** (`tools/kernsize.py`, sections):
`.text` +129, `.bss` +11, `.cold` +34, `.vga` +16 = **+190 bytes**; `KERN_SIZE`
95,232 of 100,864. kern_small unchanged. kern_mega resident 61,952 of 68,096.

**Video's kern_mega arm keeps the old MCGA refusals** (153 bytes of headroom):
recorded, not a gap - the MCGA shipped only in 8086 PS/2s, and no MCGA machine
can run kern_mega.

### Round 2 (2026-12-05, on round 1's merged head)

| story | state | where | what landed, and what did not |
|---|---|---|---|
| E3 | I, S | §120.22 | VESA as the other display of a Hercules primary; seen on 86Box under kern_big and kern_mega (qa-ext, qa-mega). `gfx_blitd` on a second display used the wrong display's coordinates - fixed |
| S1 on kern_mega | I, S | §120.21 | the run-time attach in protected mode, through one reflected `int 18h`; row `mega-vesatick`; the 286 path seen once on 86Box |
| M6's outcome | I, S | §120.20 | a direct bank register per chipset on kern_mega (the `PKG_MEGA` arm only): Cirrus GD542x, Trident TVGA 8900/9000B, TGUI 9440, S3 86C928, Tseng ET4000/W32, ATI Mach64GX. 86Box: a switch 188 -> 7 us on a 386, 470 -> 15 us on a 286. Rows `megabank*`. Never run on real hardware |
| T3's remainder | I, S | §120.11.1 | split-window cards (A write-only, B read-only, the SAME segment) are served: both windows set on every switch. B at another segment stays refused. Rows `vesasplit`, `megabank-w32`, `megabank-mach64` |
| - | I | §24.3.1.6 | `VESA.DRV` is off every 360KB disk (the owner's decision); row `vesa360` |
| P5 Video | I, S | §120.23 | the finding: 256-colour content has NO windowed play; the Preview poster is the clip's own colours at 16bpp. A defect of round 1's F1 fixed on the way (Video wrote planes into the banked desktop) |
| P5 Browser | I, S | §120.24, §71.34.17 | pictures at depth, ON by default after a 182-byte size pass (no user-reachable limit moved). JPEG/BMP/PCX/TGA drew black at depth - fixed |
| P5 wallpaper | I, S | §120.25 | a `.WAL` may carry its own sixteen colours, shown at 16bpp on kern_big and kern_mega inside the unchanged 8,192 module guard. Shipped wallpapers not regenerated (their art is the EGA sixteen) |
| P5 WIN16 | I, S | §120.26 | `SetDIBitsToDevice` of 8- and 24-bit DIBs at 16bpp - a NEW capability: on every other display such a DIB still draws nothing |
| P5 RealDMG | I, S | §120.27.2 | the four shades as the green ramp at 16bpp |
| P5 Fractal, C64, Apple II | costed, not built | §120.27.3 | the cache stores nibbles; the windowed emulators compose 1bpp luminance on every adapter |
| R7's four unseen faces | S | §120.27.1 | isoTron, RealDMG, MIDIRack, WireChat take their colour path; row `vesafaces` |

### QA pass and fix round (2026-12-05)

Four testers drove the merged head: the VESA desktop (QEMU), the MCGA (86Box's
PS/2 Model 30, its own BIOS), the extended desktop (86Box 386 + Cirrus +
Hercules), and kern_mega (Bochs and 86Box). Their reports are the evidence;
what they found:

| defect | where it was | state |
|---|---|---|
| A Browser picture repainted under a clip (a window moved off it, a drag, a scroll) lost its colour - on VGA's first drag too | the Browser's two-colour window claim, not the kernel walk | fixed §71.11.1; rows `brcover`, `blitpwalk` |
| A menu left garbage when two windows were open on VESA (8 and 16bpp) - in the ORIGINAL VESA support | `vxp_restore` never disarmed a sub-rect restore | fixed §5.8, §120.3.1; row `vesamenu2` |
| Desk Clock: a magenta ground at 16bpp, and 32 bytes written into an 8-byte buffer | it decoded packed pixels as planes | fixed §110.14.4; `vesablitp` re-derived against VGA (it had asserted the wrong picture) |
| kern_mega: the glass froze after a run-time tick on a Cirrus | the bank self-check ran with no VBE mode up | fixed §120.20 (`vx_moded`); row `megabank-attach` |
| Model 30 + Hercules: no desktop on either screen | `vid_detect` read only the ACTIVE display of the DCC answer | fixed §39.35.1; row `box-mcgaext`. Restart and Shut Down now dark an extended Hercules |
| 1942 tore while scrolling on an MCGA | the 6845 start address, as Excitebike before it | fixed §101.1.1; row `1942mcga` |
| A pop-up for a window on display 1 opened on the primary (pre-existing, every pair) | `menu_popup` clamped to the primary | fixed §12.4 (`EXT_MENU`) |
| A Hercules display 1 stayed black after a hibernate resume (pre-existing) | the wake re-set only a VESA display 1 | fixed §120.22.5; row `boxhiberext` |
| The mode cycle looped on a card with 15/16bpp twins | `vx_next` | fixed §120.6 |
| The wide Control Panel: no ink control on MCGA; Force Color greyed on VESA | `cpw_vid.inc` | fixed §39.35.2, §120.15 |
| BoraType's selected radio labels black on black (640x480 mono); Missile's Mode X item not greyed; Tracker's full screen laid out for 640x480 on a larger surface; Lemmings' pointer 4% fast at 800x600 | packages | fixed |
| Not defects after all: the "white strip" (the empty dock), Apple II hi-res (QA's keys never ran), "Auto picked 800x600x8" (a click on the chosen row is one cycle step), windows "in the dead zone" (clamped, hidden behind the panel) | - | recorded |

**Open, for the owner:** `build/apps.img` (1.44MB) is at 2,847 of 2,847
clusters - the next byte on it fails the build. `CPWIDE.DRV` has 6 bytes left
on kern_mega. On kern_mega the wallpaper module has 0 bytes under its guard
(the owner has approved the next 512 there). WIN16's 8/24-bit DIBs draw
nothing off a 16bpp VESA desktop.

### Final pass (2026-12-05)

One scoped soak over the deduplicated union of every row the agents named
(621 rows, MartyPC, QEMU, 86Box and Bochs): **562 ok, 45 failed, 14
skipped**. Every failure was run again on the fixed head, and on the commit
this work started from (`33356f648`), with the same emulator binaries.

| what failed | rows | verdict |
|---|---|---|
| Tests and tools that had to follow a deliberate change | `stik`, `deskclock`, `deskclockherc` (Desk Clock's sizes in `tools/os88stik.py`), `megapkg` (driver arms; a part named through a make variable), `redlinehost` (shape hash), `boxhiberext`, `megabank-*` (86Box rows not serial), `buildmatrix` (`VXNOBANK`; `NOVIDEXT=1` did not assemble; WIN16's kern_mega trace build), `mega-vesablitp`, `mega-vesafaces`, `megabank-attach`, `setupwizard`, `vidxipbank*` | fixed; green |
| Rows of this work that were wrong | `arcademcga` (its predicate was met by Q\*bert's credit screen), `vesatrk` (waited for the panel, not the gutter), `mega-videodepth` (an undeclared scratch disk) | rows fixed; each red on a deliberate break |
| **Not this work: upstream #435** ("Use the 200-line desktop more efficiently on CGA", `2549e9a52`, already on the base) - green on its parent, red on it, identical on the base and the head | `dispseam`, `vidlivecga`, `boratypecgamono`, `rdpreserve`, `rdcz`, `dispclose`, `dispclose-small`, `stikmovecga`, `dispcalcx`, `dispdrag`, `dispsave`, `dispmine`, `deskwall`, `dispfit`, `pxsstate`, `pxsmove` | left: the rows need to follow #435's CGA window sizes, the owner's or upstream's call |
| Not this work: older still (red on #435's parent too) | `cpnames`, `dispblitp`, `pxbench` (zoom step 1.05 s against 1.00 s, the same on the base) | left; no ceiling raised |
| Not reproduced | `vesagor` (19 of 19 green after; the one failure's screenshot shows a corrupt palette, not slowness - keep the dump if it recurs), `mega-vesablitp` first run | watch |
| A QEMU defect, not ours | `realdmgdepth`, `vesafaces` (RealDMG's leg): QEMU's translator leaves a 16-bit `jmp rel16` that wraps below offset 0 uncut, 64KB low, and RealDMG's recompiler makes that jump. Stock 8.2.2 and 9.2.4 are wrong; Bochs and one-insn-per-tb are right | `tools/qemu9/jmp16-wrap.patch`; the rows need `qemuvt`. `menu_drop`'s refusal stays |
| Not this work: red on the base too | `kbdlayouthiber`, `mega-kbdlayouthiber` (the Keyboard page is never selected in the second sub-case) | left, not traced |

After the fixes: every row above that this work owns is green on the merged
head; `make test-full` is 83 passed, 0 failed, 1 skipped (`pd360`, no
pagedesk here) - its first run caught five gates this work owed (`hostwait`
in twelve new rows, `cswrite` and `pins` at the run-time VESA attach and the
two MCGA rings, the Video guide page's stamp, stale kern_mega Setup images),
each now paid; `make budget-check` passes all four kernels with no grace
(kern_big 95,744 of 100,864; kern_small 56,832 of 64,000; kern_emu as big;
kern_mega resident 62,464 of 68,096).

**Seen in emulation only.** Nothing here has run on a real VESA card, a real
MCGA or the owner's machines. The bank-register paths were driven on 86Box's
Cirrus, Trident, S3, ET4000/W32 and Mach64 models; the MCGA on its PS/2
Model 30.
