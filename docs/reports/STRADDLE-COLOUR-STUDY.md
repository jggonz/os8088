# Straddle colour: who can take the colour answer - measured 2026-12-07

**A MEASUREMENT** (docs/README.md): true of the tree at `0a0b2df97` plus the
`straddle-colour` branch and of no other. A later census is a new file.
The **Wave 2** section was added on `straddle-wave2`: it records what was
adopted from this study and where the census was wrong, against the same
census rather than a new one.

## What is being asked

SPEC.md 39.16.4.4 gives `OSAPI_WM_DISPLAY` a new output: **CF = 1** when
`DH` is 1 but the window's frame also reaches a colour display. It is
OPT-IN. `DL`, `DH` and the size keep the restrictive display's meaning for
every caller that does not test CF. The owner's instruction:

> "Have anything that won't break on it use this - and do a study on the
> things that WOULD break, and how hard it would be to fix them to be
> compliant."

Two packages adopt it on the branch: Paint (SPEC.md 42.23) and Missile Command
(SPEC.md 48.27.1). This report covers the rest.

## What "breaks" means here

A package that treats CF = 1 as "I am on a 4bpp display" draws colour into
a frame that is cut by the seam. On the one-bit half the kernel reduces
every drawing slot to black, white and the 50% dither (SPEC.md 39.4). The
Paint screenshots in the branch's evidence show that. So colour drawn
**through the drawing slots** is always safe.

Three things are not:

1. **`OSAPI_GFX_BLITP` (planar blit) is REFUSED** across a seam and on a
   one-bit display (SPEC.md 5.4.3, `tests/dispblitp.py`). A package that
   picks the planar path for 4bpp and **ignores the carry flag** draws
   nothing there. Today it never sees a 4bpp answer on a straddle, because
   `DH` is the restrictive display's.
2. **Reading the screen back** and decoding it as four planes. The
   one-bit fragment holds one bit a pixel.
3. **Writing video memory directly** in a layout chosen by depth or kind
   outside an FSX bracket. Inside a bracket the machine is one display
   (SPEC.md 39.18), so FSX code is out of scope.

A fourth class is not a breakage but a refusal to adopt: a package whose
**metrics are chosen by kind** (`DL`), such as card sizes or layout
records. It must not swap `DL` for `VID_VGA` the way Missile does. Missile
can, because its `mc_depth` reads `DL` only for depth. Such a package must
take only the depth from CF.

## Wave 2 - adopted, and what this census got wrong (branch `straddle-wave2`)

The tables under **Census** are the study as it was written; this section
is what the next wave did with them. Every adopter takes the opt-in through
one SDK macro, `OS88_WM_DISPLAY` (apps/os88api.inc, SPEC.md 39.16.4.4.1):
`call`, `jnc`, `mov dh, 4`, four bytes a site, DL untouched.

**Adopted**, each dragged across a VGA | Hercules seam (`os8088_xt_vga_herc`,
Right) and wholly onto the Hercules on MartyPC, with both cards captured:

| package | image bytes | colour on the VGA half | mono half |
|---|---|---|---|
| arkanoid | +4 | bricks, 5,483 px; `ark_bw` unchanged (DL kept) | bricks in white/dither |
| pacman | +4 (on-demand disk) | 3,672 px | legible |
| tamegram | +4 | frame and HUD | legible |
| stiknote | +4 (absorbed by padding) | paper colour when chosen | legible |
| xtmp3, cdrack, waverack, modplug | +4 each | LCD faces | CDRack clean; XTMP3, WaveRack and ModPlug put some black text on a dithered grey there - readable, noisier than their mono face |
| tracker | +8 (the site and the os88ui button) | panels | legible; the hint line sits on a dither |
| wireball (front), cyclone, tank | +4 each | inks | legible |
| syscheck, inputchk | +4 each | the few colour cells | legible |
| arcade (front) | +4 | banner and list | legible; dark red buttons reduce to black, captions stay |
| gorillas | +4 | 61,704 px; the band's BLITP is probed, refused at the seam, BLIT4 draws | the city reduced |
| wirefleet (windowed) | +4 | the blue board; `wf_planarprobe` takes the BLIT4 path | legible |
| pixelstein | +8 (two sites) | the title screen is grey, so nothing to see at rest; WIN4's refusal draws BLIT4 rows | legible |
| drmario, excitebike, 1942 (fronts) | +4 each (on-demand disks for the first two) | the splash in colour | the splash reduced, coherent across the seam |
| wirechat | +4 | Wired only when chosen; LEDs fall to their shape | legible |
| os88ui (`OS88UI_BIMG`) | +4 in every user of the button macro (Video, Pixel, Tracker, MIDIRack) | colour button pictures | reduced |
| ~~midirack~~ | adopted, looked at, **taken back** | the colour face | every light-grey caption strip and button caption a solid black bar: the grey ring round a caption reduces to black with the ink |

Screenshots: one straddle composite (VGA part, a gap, Hercules part, x2)
and one wholly-on-Hercules crop a package, in the evidence folder of the
session. `tests/dispcolseam.py` is the gate: Arkanoid, Gorillas and Tracker
in the row, every adopter's pixels under `--all`; with the macro's two
added lines removed it goes red on all three depth bytes.

**What the census got wrong**, found by reading the sites again:

- **WireChat, Gorillas, WireFleet, BreadXT and Desk Clock were not "would
  break".** Each one's planar blit is either preceded by a BLITP *probe*
  that refuses on a straddle (Gorillas' band, WireFleet's
  `wf_planarprobe`, BreadXT's `bx_nop`, Desk Clock's `dk_mode`) or
  followed by a caller that tests the carry (WireChat's `wc_led` returns
  BLITP's CF to `jnc .out`, then draws the one-bit shape). The heuristic
  looked three lines after the call and missed both shapes. WireChat,
  Gorillas and WireFleet are adopted with no conversion.
- **"Refused across a seam" is not the whole refusal**: BLITP also refuses
  a block wholly on the mono half (a 1bpp adapter). So a fallback has to
  draw the WHOLE mono half, not one seam column.
- **The fixes proposed for Browser and WireFleet were wrong.** Both fall
  to a path whose data is not the planar store: WireFleet's `.packed` is
  only correct because the probe already chose it, and the Browser's
  `.deep` is the depth copy of SPEC.md 120.24, not its planar cells. The
  Browser is NOT adopted: a refused planar image cell has nothing to draw
  it from, and fixing that is a planar-to-packed fallback, which is a
  design, not a site.
- **A fourth class breaks: colour TEXT on a colour ground.** The reduction
  sends colours 1-6 to black, so a console's red-on-black is invisible on
  the mono half. Telnet (`con_mono`), DOS (`con_mono`), Frotz
  (`@set_colour`) and 2BASIC's console keep the plain call. The census
  rated Telnet and Frotz safe and DOS "probably safe"; all three were wrong.
- **Desk Clock and isoTron gain nothing.** Their colour face is a planar
  band chosen by a probe that refuses on a straddle whatever DH says.
  Desk Clock would lose its one-plane wallpaper sample (`dk_dbpp` = 4
  against `[ck_np]` = 1 sends it to `ck_gwhite`). Neither is adopted.

**Left as studied**: WIN16 (the read-back and DDB format work is past the
~80 bytes it was given), the C packages (no C package wanted colour on a
straddle this wave, so `os88_wm_display_cf` is not added), Boratype,
PacCMan and DotDel (unread), and the Browser above.

**Seen in passing, not this work's**: in every capture MartyPC's
Hercules raster starts 16 px into the card's row (a window frame at local
x 15 reads at -1), so the seam column reads blank in the composites, title
captions included. That is the emulator's raster, not a lost cell: the
gap is the same for kernel-drawn chrome as for package pixels, and
SPEC.md 39.14.11's seam cut is measured by `tests/dispseam.py`.

## Browser - the planar-to-packed fallback (branch `browser-straddle`)

Added after Wave 2, against the same census. SPEC.md 71.34.18 is the design
and the account; in short:

- **Done**: a refused image slice is transposed into packed rows (Paint's
  `pt_topacked` arithmetic, looped) and put up through `OSAPI_GFX_BLIT4`, a
  row and at most 192 pixels a call, through `br_stylebuf`. +140 bytes of
  image, no BSS; 6 bytes of `APP_MAX_SIZE` are left.
- **Seen on 86Box** (an XT with a VGA, a Hercules and an NE1000): a picture
  cut by the seam is in colour on the VGA half and the 50% dither on the
  Hercules half, and whole on the Hercules once dragged there.
- **The Browser still does not adopt the CF**, for a reason this census did
  not give: its picture format follows the primary, so the fallback alone
  puts colour pictures on the colour half; the CF would only re-colour the
  PAGE, and a lime-on-black page adopted on 86Box lost its text on the
  Hercules half - the colour-text class above.

## Method

A census script (its logic is below) visits every
`apps/` directory that calls `OSAPI_WM_DISPLAY` or `os88_wm_display`. For
each, it records:

- which of `DH`, `DL` and `DX` is read in the ten lines after the call;
- every `OSAPI_GFX_BLITP` call, and whether a `jc`, `jnc` or `jb` follows
  within three lines ("checked");
- every literal `A000h`, `B800h` or `B000h` (direct VRAM);
- whether the package has an FSX bracket.

A site the script calls "unchecked" was then read by hand. Some pass the
carry up to their caller, which counts as handled. The heuristic finds
candidates and does not prove anything; each row below names the line that
was read.

## Census

### Adopted on the branch (verified on MartyPC, `os8088_xt_vga_mda`)

| package | what CF changes | rows |
|---|---|---|
| paint | `[pt_mono]` = 0 on a colour straddle: colour canvas and swatches, and the planar canvas meets 42.13.1's conversion | `blitcut`, `dispblitp`, `paint1bpp`, `dispprefer` |
| missile | `mc_wdisp` reads `VID_VGA`, so `mc_mono` = 0 and the colour pens are used; the CPU tier still picks the coarse ramp on an 8088 | `dispmodex` (its straddle oracle updated), `dispapps`, `dispmcfs` |

### Safe to adopt (draws through slots, or handles the BLITP refusal) - not yet adopted

Each would be a few bytes: read CF after the call and treat it as `DH = 4`,
as `pt_screen` does. Before shipping, each still needs a look on MartyPC
across a seam, with both halves in a screenshot, because "safe" here is
the census's judgement. These are not adopted on this branch, because each
one is a separate visual verification. They are the next wave.

| package | depth used for | BLITP | effort | row to prove it |
|---|---|---|---|---|
| arkanoid | `ark_bpp`: palette and brick fills | none | ~4 bytes, low | `dispapps` (straddle leg to add) |
| pacman | `pm_bpp` fills | none | ~4 bytes, low | a straddle leg in its own row |
| tamegram, stiknote, xtmp3, modplug, cdrack, waverack, telnet, tracker, wireball (windowed half), cyclone, tank, frotz, syscheck, inputchk (UI only) | palette choice for fills and text | none | ~4 bytes each, low | per-package straddle screenshot |
| pixelstein | `px_bpp`; the BLITP refusal is handled (`jc .rearm`, pxwin.inc:384) | checked | ~4 bytes, low-medium: the refusal path is a row of BLIT4s, slower on the seam | `pxperf`-style straddle leg |
| drmario, excitebike, 1942 | front-end art; BLITP refused leads to a row-at-a-time conversion (front.inc) | checked | ~4 bytes, low | each game's front-end row on a straddle |
| midirack | `mrui.inc`: BLITP refusal draws the bevel | checked | ~4 bytes, low | screenshot |
| isotron | three BLITP sites, all checked | checked | ~4 bytes, low-medium | `isotron` straddle leg |
| byteopoly, xmastree (C) | `bpp` for fills | none | C thunk (below) | screenshot |

**The C packages need an SDK change first.** `os88_wm_display()` fills a
five-`int` struct, and `CF` is not in it. Adding a sixth field changes the
struct's size, so a package built against the old `os88.h` would have the
thunk write past its struct. The compliant form is a **second thunk**,
`os88_wm_display_cf(win, &v)`, which returns CF as its value and fills the
same five fields. It is SDK source and not a slot, so the owner's "no new
slot" stands. Cost: about 20 bytes of `os88thunk.asm`, gated per package by
`CC_GATE`. Risk: low.

### Would BREAK if they took the colour answer - and the fix

| package / site | what breaks | fix to be compliant | effort | row that would prove it |
|---|---|---|---|---|
| **wirechat** `wcband.inc:881` | the 8x8 LED pictures go through BLITP with the carry ignored; at the seam they are refused and the LEDs stay blank | after `call OSAPI_GFX_BLITP`, `jnc .out`, then draw the one-bit glyph through `OSAPI_GFX_BLIT1` (the mono path already exists: `wc_ledgl`) | ~6 bytes, ~4 lines, low risk | a WireChat straddle screenshot; LED pixels on both halves |
| **deskclok** `dkwid.inc:425` | the widget face's BLITP ignores the carry. `[ck_np]` = 4 is decided by a probe (`dkwid.inc:351`) that is itself refused on a straddle, so today it is safe by accident. Taking CF would set `[ck_np]` = 4 and the seam would blank the face | `jc` to the `.one` arm (BLIT1 from the one-bit slab), or keep `[ck_np]` from the probe and ignore CF | ~3 bytes, low | `stik*` rows plus a widget straddle leg |
| **gorillas** `grdraw.inc:533`, `gorillas.asm:2337` | the ape cache and city bands go through BLITP unchecked; across the seam the apes and buildings are missing on both halves | `jc` to the existing `.blit4` packed path (gorillas.asm:2331 already has it) | ~8 bytes, 2 sites, low-medium: the packed path is slower | `gorillas` row with a straddle leg |
| **browser** `brimage.inc:1195` | image cells go through BLITP unchecked, so pictures vanish at the seam | `jnc .drawn`, then fall to the packed `.deep` path (SPEC.md 120.24's composer) - **wrong, see *Browser* below**: `.deep` reads a depth copy, not planes. Done as a planar-to-packed fallback, SPEC.md 71.34.18 | ~4 bytes, low (as done: 140 bytes) | `brcover`'s `noplane` leg |
| **breadxt** `draw.inc:1391` | the same shape, through BLITP with no check | `jnc .done`, then `.packed` | ~4 bytes, low | breadxt's own rows |
| **wirefleet** `wfvideo.inc:852` (windowed arm) | the row buffer goes through BLITP unchecked | `jnc .done`, then `.packed` (BLIT4) | ~4 bytes, low | `wirefleet` windowed straddle leg |
| **boratype** `bt_native.inc:598` | the carry is returned to C as `sbb ax,ax`; the C caller must test it. Not read: unverified | read `bt_face.c`'s use of the return; if it falls back, it is safe | 0-10 bytes, unknown | boratype straddle screenshot |
| **paccman** `pmc_draw.c:181` area | one of three BLITP sites returns a value no caller reads | test the return and take `os88_gfx_blit4` | ~10 bytes of C, low | paccman straddle |
| **dotdel** `ddrend.inc:401` | passes the carry up (`.out`), so whether it is handled depends on `ddrend`'s callers | read the callers; if any ignores CF, give it the BLIT1 fallback | 0-6 bytes, unknown | dotdel straddle |
| **pixel** `pxfull.asm:206,2945` | these are inside the FULL-SCREEN bracket (one display), so they are out of scope. The windowed sites (pxview, pxui) are all checked | none | 0 | - |
| **WIN16** `w16rgn.inc:1163` (flood fill), `w16bmp.inc`, `w16gdi.inc`, `w16draw.inc` (`w16b_pl` from DH) | (a) the flood fill READS THE SCREEN BACK (`w16r_snap`) and decides black and white off `DH = 1`; with 4 it would decode the mono fragment as planes. (b) `w16b_pl` sizes device-dependent bitmaps (DDBs) and BitBlt formats to the planes; a 4-plane DDB blitted across the seam is a BLITP that is refused | (a) keep `DH` for the read-back: the screen is what it is. (b) take CF only for the DIB->screen colour mapping (`w16_mcol`), never for `w16b_pl` | medium-high: four files, the GDI's format tables; ~40-80 bytes; needs SPEC.md 124's reference screenshots | `win16*` rows plus a straddle leg; the reference-machine comparison (`win16-reference` skill) |
| **dos** `dosw.inc:881,2045` (`con_mono`) | the windowed console's text attribute path renders by `con_mono`. The VRAM literals are the text-mode handoff, not the window. A colour console on a mono half is legible through the slots | probably safe; read `dosw.inc` before adopting | 0-4 bytes, low-medium | `dos*` window rows across a seam |
| **redline**, **realdmg**, **arcade**, **video**, **pagedesk**, **taskmgr**, **inputchk** (VRAM literals) | the literals are hardware probes (redline, inputchk), FSX-bracket renderers (realdmg, arcade, video), or a text-mode/ROM read (pagedesk, taskmgr). None found writing a window by card layout | none expected; confirm per site before adopting | 0 | - |
| **kind-keyed metrics: solitaire** (`sol_onresize`, DL picks the card metrics), **taskmgr**, **bounce**, **arkanoid's layout record** | NOT a breakage of the flag, but such a package must not do Missile's `DL = VID_VGA` substitution: the 39.16.4.2 mismatch (a VGA face in a CGA frame) returns | take only the DEPTH from CF and keep `DL` for metrics | the adoption is ~4 bytes; doing it wrong is the bug | `dispapps` (it reads `sol_cw`, `ark_bw`) |
| **os88ui buttons** (`os88ui.inc:249`, `OS88UI_BIMG`) | the cut picture's polarity is chosen by `DH`; the slot reduces a colour picture correctly on the mono half | safe to adopt in the include, and every package that includes it gains it at once | ~4 bytes per including package, low | `glyphbn`/button rows across a seam |

## Things that are not a package's

- **The latch.** CF is computed from the frame's live geometry
  (`wm_strads`), not from 39.16.4.2's latch. Inside a landing notification,
  the resize may already have taken the frame off the colour card. CF = 0
  is then the truth about the pixels.
- **A worker asking.** `mc_dispck` calls the cell every frame from Missile's
  worker. The span is answered inside the same `EXT_DISPLAY` call this cell
  already made from that worker, so there is no new `EXTD.DRV` entry. That
  call has no `cli` round it. `fsx_caps` brackets its own `EXTD.DRV` call with
  `pushf`/`cli` against a module drop by the Control Panel. If that window is
  real, it was open on this path before this change.
- **Old kernels.** On a kernel before this one, CF out of this cell is a
  by-product. kern_big's Hercules/CGA path leaves 1, so an adopter on an old
  kernel draws colour on a plain mono card, through the reduction. That is
  legible and loses the pattern tiles. The Wire's cell fence (SPEC.md 92.2)
  cannot see a contract change at an existing cell. If a Wire-distributed
  package adopts, its record should name the kernel build, or the fence
  should take a row for it.
- **kern_small**: one display; the cell now clears CF (+1 byte).
  **kern_mega**: the same `wm_display` and `EXTD.DRV` arms as kern_big (+7
  resident, `os88rdiff`). Its rows are kern_big's on `make mega`'s disks;
  no kern_mega-only path reads the flag.
