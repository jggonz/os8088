; =============================================================================
; os8088 - viddet.inc
;
; Video adapter detection, runtime screen geometry, and the two addressing
; helpers every drawing path in the kernel goes through (SPEC.md 39).
;
; One kernel binary drives four adapters, chosen at boot in this order:
;
;   VID_VGA    640x480, 16 colours, 4 planes at A000:0000  (mode 12h)
;   VID_HERC   720x348, monochrome, 4 banks at B000:0000   (no BIOS mode)
;   VID_CGA    640x200, monochrome, 2 banks at B800:0000   (mode 6)
;   VID_EGA    640x350, 16 colours, 4 planes at A000:0000  (mode 10h)
;
; VID_EGA is VID_VGA's row of vid_tab with a shorter height and a different
; BIOS mode number - the planar framebuffer is byte-for-byte the same shape.
; Everything in this file that is not detection or the mode set treats it
; exactly as VGA, because [vid_mono] is 0 for both (SPEC.md 39.24,
; docs/plans/completed/EGA-PLAN.md).
;
; The two mono fallbacks are both 1 bit per pixel with a BANKED framebuffer -
; consecutive scan lines do not sit consecutively in memory. That is the
; only structural difference between them, so ONE parameterized driver
; serves both: the bank count, the bank shift, the row stride and the
; segment are the four numbers that differ, and they live in vid_tab.
;
; The mono renderer itself is not in this file. It is softgfx.inc, a latch-free,
; port-free SOFTWARE renderer over the coordinate core in vga12.inc: it does
; the VGA ALU's work with plain CPU instructions, so pointing it at the real
; framebuffer with a plane count of 1 IS the 1bpp driver (SPEC.md 39.3).
; [vid_mono] is what routes drawing through it.
;
; This module is included BEFORE splash.inc because the boot splash calls
; vid_detect/vid_apply/vid_setmode on its first tick, while the rest of the
; kernel is still coming off the floppy. (vid_detect itself is in the BLOB now,
; SPEC.md 2.5.3.3 - which is aboard before stage 2 jumps - so the first tick
; reaches it with no `.text` on the path at all.) Everything here therefore obeys the
; splash's rules: it must be resident inside the first SPL_RESIDENT sectors,
; and ALL its data lives in .text - never .bss, which is not yet cleared and
; holds whatever the machine left there (SPEC.md 15).
; =============================================================================

; A build-time override for the probe, so the fallbacks can be exercised on
; hardware that does not have the card: `make test VIDEO=cga` assembles
; VID_FORCE=3 and the kernel drives a real VGA as a CGA through int 10h mode
; 6, whose framebuffer is byte-for-byte a CGA's. 0 = auto-detect, which is
; what every shipped image is built with (SPEC.md 39.1).
%ifndef VID_FORCE
%define VID_FORCE 0
%endif

; ...AND `VIDEO=vga` IS A BUILD ERROR ON kern_small, not a runtime surprise.
; That build carries no VGA renderer at all (docs/plans/MONO-RECLAIM-PLAN.md 2), so
; forcing VID_VGA would set [vid_kind] to a kind vid_setmode no longer has an
; arm for: the card would be programmed to BIOS mode 6 by the CGA arm below
; while vid_apply loaded the VGA row's geometry over it - 640x480 at A000 on a
; card showing 640x200 at B800. Every pixel would land somewhere else, and
; nothing would say so. The AUTO-detected case is fine and is the whole design
; (2.4): a VGA machine falls through the gated probes to the equipment word
; and comes up as a CGA, geometry and all. It is only the FORCE that lies.
; ...and VIDEO=ega is the same lie one kind along: the EGA is the other
; 4-plane kind (SPEC.md 39.24), driven by the same renderer, and forcing it
; here set mode 10h, loaded the A000 row and then took every primitive's
; no-VGA arm through a planar [vid_rseg] of 0 - the IVT.
%if VID_FORCE == 1 || VID_FORCE == 4 || VID_FORCE == 6
 %ifndef GFX_VGA
%error "VIDEO=vga/ega needs a build with a VGA renderer in it - kern_small has none (docs/plans/MONO-RECLAIM-PLAN.md 2). Auto-detect drives a VGA or EGA card as a CGA there; VIDEO=cga forces the same thing."
 %endif
%endif

; Where the Hercules framebuffer lives. Overridable ONLY so the Hercules
; renderer can be verified under QEMU, which has no Hercules card (MartyPC
; and 86Box model one): B0000 is simply unmapped there, so every write
; vanishes and a wrong stride looks exactly like a right one.
; Point it at spare RAM instead and the whole 32KB can be read back out and
; reconstructed on the host (SPEC.md 39.9):
;   make test VIDEO=herc HERCSEG=0x7000
;   python3 tools/hercshot.py build/qmp.sock 0x70000 out.png
%ifndef VID_HERC_SEG
%define VID_HERC_SEG 0xB000
%endif

VID_VGA     equ 0
VID_HERC    equ 1
VID_CGA     equ 2
VID_EGA     equ 3              ; VGA's planar path at 640x350 (SPEC.md 39.24,
                               ; docs/plans/completed/EGA-PLAN.md). NOT a fourth renderer:
                               ; mode 10h is mode 12h's framebuffer, shorter -
                               ; [vid_mono] = 0, vga12.inc reused unchanged.

EGA_H       equ 350            ; mode 10h's active rows. Only vid_setmode's own
                               ; framebuffer clear needs it as a constant (the
                               ; live height is [vid_ch], 350, from vid_tab);
                               ; that clear runs from the splash, gated on
                               ; SPL_RESIDENT, so it stays on a constant like
                               ; the VGA arm's SCREEN_H (SPEC.md 39.23).

VID_H_MIN   equ 200            ; ...and the SHORTEST row of vid_tab, which is
                               ; the CGA's. EGA_H names the tallest and this
                               ; names the other end, because two build-time
                               ; guards ask "does everything still fit the
                               ; smallest screen?" and both used to ask it of
                               ; a LITERAL 200 sitting next to the table
                               ; rather than of the table: a fifth row shorter
                               ; than this one would leave them silent. The
                               ; guards are the intra-bank assertion at the
                               ; foot of this file and the MENU_POPMAX one in
                               ; menu.inc, and vid_tab's CGA row below is
                               ; written from it.

VID_VESA    equ 4              ; A PACKED-PIXEL FRAMEBUFFER DRAWN BY A DRIVER
                               ; (SPEC.md 120): 8 or 16 bits a pixel in a
                               ; 64KB window at A000, banked by VESA.DRV. Not
                               ; a renderer in this kernel at all - every
                               ; planar body's VIDEXT hands it to the driver.
                               ; Colour to every kind test ([vid_mono] = 0,
                               ; `kind-1 >= 2` planar), which is right: it is
                               ; the same VGA card in another mode

VID_MCGA    equ 5              ; AN IBM MCGA IN MODE 11h (SPEC.md 39.35): the
                               ; PS/2 Model 25/30's card, 640x480 at ONE bit a
                               ; pixel, LINEAR at A000 - the VGA's row of
                               ; vid_tab at the mono renderer's depth. A kind
                               ; only where GFX_VGA is (kern_small runs an MCGA
                               ; as a CGA in mode 6, as it runs every VGA). It
                               ; is 1bpp to every depth test: the `dec`
                               ; class maps it to 4, so each of those tests
                               ; names it beside the 1bpp pair

%ifdef GFX_VGA
VID_KIND_MAX equ VID_MCGA       ; the highest kind there is - vid_avail_test's
%else
VID_KIND_MAX equ VID_EGA        ; the highest kind there is - vid_avail_test's
%endif
                                ; whole range check is one compare against it,
                                ; and a fourth adapter is what raises it.
                                ; **EGA IS THAT FOURTH ADAPTER**, so this line
                                ; moved from VID_CGA when 39.24 landed: left
                                ; at 2 the range check refuses kind 3 and an
                                ; EGA is unselectable, with nothing failing to
                                ; assemble to say so.

VID_REC     equ 18              ; bytes per vid_tab record
VID_LIVE_W  equ 9               ; words in the live block below

; -----------------------------------------------------------------------------
; vid_tab - one 18-byte record per adapter, in VID_* order.
;
; wrapfix is stride - nbanks*0x2000 taken as a 16-bit add, and wrapbit is the
; bit that gfx_nextrow's unconditional `add` carries into once it steps off
; the last bank. Both rely on the whole intra-bank extent staying under
; 0x2000, which the assertion at the bottom of this file proves.
; -----------------------------------------------------------------------------
; THE WIDTH AND HEIGHT ARE LAST, and that is not how this table used to read.
; They moved to the end so the nine columns land on nine words that a DISPLAY
; owns (SPEC.md 39.12): with w and h in the middle, the per-display run was
; broken by the two words that describe the DESKTOP. Here they are vid_cw and
; vid_ch - the active display's clip extent - and the desktop's own vid_w /
; vid_h are derived below, out of the run.
; WHERE IT LIVES (kernel size pass 18). The four rows that never change are
; read by vid_apply and NOTHING ELSE, and vid_apply has no resident copy: it is
; expanded into the boot blob (bvs_apply), CTRL.DRV (vid_apply) and EXTD.DRV
; (ext_apply) - so the rows can go WITH it, one copy per image, emitted by
; VID_APPLY itself (VID_TAB_ROWS), and the kernel keep only the row that is
; WRITTEN at run time: VESA.DRV's, vid_vxrow. That is what kern_small (-36
; resident, two rows), kern_emu and kern_big (-72 each) do. One kernel keeps
; the whole table resident (VID_TAB_RES):
;   * kern_mega, whose switch rewrites the segment column into selectors in
;     place (mega.inc) - an image's copy would still say A000h.
; kern_big was the second until its blob had room: it was FULL TO THE BYTE
; (boot2_end = BOOT2_PAD at 13 sectors) and the copy wants 83 bytes there.
; Kernel size pass 18's sweep3 freed 87 of them in the blob's own code
; (boot2.asm's read_run, spinner.inc, CFG_SHARED/CFG_BOOT), so kern_big takes
; this arm at thirteen sectors (docs/plans/completed/ksp18/sweep3.md) - -72 resident,
; no sector added. kern_emu is the same kernel and was this arm's first.
%ifdef KERN_MEGA
 %define VID_TAB_RES
%endif
%macro VID_TAB_ROWS 0
%ifdef GFX_VGA
    ;    seg     stride bmask bshift rowadd  wrapbit wrapfix    cw   ch
    dw VGA_SEG,      80,    0,     0,     80,       0,      0, 640, 480
%endif                          ; ...AND THE FIRST ROW IS kern_big's TOO, for the
                                ; fourth's reason one row up: kern_small's walk
                                ; ends at the equipment word, so [vid_kind] is
                                ; VID_HERC or VID_CGA there before vid_apply
                                ; first reads it (SPEC.md 39.27.1) and row 0 was
                                ; read by nothing. The NAME stays where row 0
                                ; would be (vid_tab, %1_vtab), so vid_apply's index
                                ; reaches the same rows on both kernels (kernel
                                ; size pass 13, -18 on kern_small)
    dw VID_HERC_SEG, 90,    3,     2, 0x2000,  0x8000, 0x805A, 720, 348
    dw  0xB800,      80,    1,     1, 0x2000,  0x4000, 0xC050, 640, VID_H_MIN
%ifdef GFX_VGA                  ; THE FOURTH ROW IS kern_big's ALONE: a build
                                ; with no VGA renderer never detects an EGA
                                ; (both planar probes are gated out and
                                ; VIDEO=ega is a build error above), and
                                ; vid_probe_avail only ever lights the bit for
                                ; the kind it found - so nothing can put a 3
                                ; in [vid_kind] there
    dw VGA_SEG,      80,    0,     0,     80,       0,      0, 640, EGA_H
    ; ^ VID_EGA: byte-for-byte the VGA row but 350 tall. bmask/bshift/wrapbit
    ;   all 0, so gfx_rowbase is y*80 and gfx_nextrow is `add di,80` with no
    ;   adapter test, exactly as on VGA (SPEC.md 39.3/39.24). 349*80 = 27,920,
    ;   well inside one 0x8000 plane, so nothing here needs the intra-bank
    ;   assertion the two mono rows do.
    dw VGA_SEG,      80,    0,     0,     80,       0,      0, 640, 480
    ; ^ VID_MCGA (SPEC.md 39.35): the VGA's row exactly - mode 11h is 640x480
    ;   at A000 with an 80-byte stride and no banks - but it sits in the
    ;   FIFTH slot of this macro and is kind 5: VESA's row is the kernel's
    ;   (vid_vxrow) and is reached before the index is taken, so an image's
    ;   copy folds kind 5 down onto this slot (VID_APPLY, below). The
    ;   DEPTH is vid_depth_set's, and there it is 1bpp
%endif
%endmacro
%ifdef VID_TAB_RES
%ifdef GFX_VGA                  ; indexed from its first row on a VGA kernel,
vid_tab:                        ; one record before it on kern_small (no row 0)
%else
vid_tab equ $ - VID_REC
%endif
    VID_TAB_ROWS
%endif
%ifdef VID_EXT
vid_vxrow:                      ; row VID_VESA: vid_tab's fifth where the table
                                ; is resident, and the one resident row where
                                ; it is not
    dw VGA_SEG,       0,    0,     0,      0,       0,      0,   0, 0
    ; ^ VID_VESA: WRITTEN BY THE DRIVER at attach (SPEC.md 120.4) - stride
    ;   and rowadd = the mode's BytesPerScanLine, cw/ch = its geometry - and
    ;   read by nothing but vid_apply's copy: no body computes a row offset on
    ;   this kind, every one of them being hooked, and a 16-bit offset means
    ;   nothing above the window anyway. Zero until the driver speaks, so a
    ;   switch that somehow preceded it would publish a 0x0 display and draw
    ;   nothing rather than something. RESIDENT on every kernel: the driver
    ;   rewrites it whenever the depth changes (vesa.asm's vx_geom)
%ifdef VID_TAB_RES
%ifdef GFX_VGA
 %define VID_VXSLOT (VID_VESA + 1) ; MCGA's row is the macro's fifth (39.35)
%else
 %define VID_VXSLOT VID_VESA
%endif
%if vid_vxrow - vid_tab != VID_VXSLOT * VID_REC
  %error "vid_vxrow must be vid_tab's row VID_VESA where the table is resident"
%endif
%endif
%endif
%ifdef VID_TAB_RES
vid_tab_end:                    ; (kern_mega's switch walks the column)
%endif
%ifdef KERN_MEGA
k_vsa       dw 0xA000           ; VSEG's words (kernel.asm): the segments
k_vsb       dw 0xB000           ; themselves in real mode, the selectors
k_vsc       dw 0xB800           ; mega_vfixall made over them in protected
k_vsf       dw 0xF000           ; mode (KERN-MEGA-MEMORY-PLAN MC7.4). HERE,
                                ; beside the table, and not in mega.inc: the
                                ; loader draws its splash through
                                ; vid_setmode while the image is still
                                ; arriving, and only the head of `.text` is
                                ; in memory then
%endif

; -----------------------------------------------------------------------------
; The live geometry block (SPEC.md 39.2). NINE CONTIGUOUS WORDS, in vid_tab's
; column order - vid_apply rep movsw's a record straight over them, so do not
; reorder one without the other. Initialized to the VGA row so that anything
; reading them before vid_apply runs sees the historical constants.
;
; IT IS THE FIRST HALF OF A LONGER CONTIGUOUS RUN, and that is now load-bearing
; rather than incidental. `vid_seg` through `vid_tseg` - the nine live words,
; the six derived ones below them and font_run's composed-row target - are the
; SIXTEEN words A DISPLAY OWNS, and SPEC.md 39.12's per-display context copies
; exactly that span with one `rep movsw`. Everything from `vid_dock_y0` down is
; the DESKTOP's and must stay out of it. `vid_tab` used to sit between the two
; halves, which is why it has moved up here: it is a static table and it was
; splitting a run that wants to be one.
; -----------------------------------------------------------------------------
vid_seg     dw VGA_SEG          ; framebuffer segment
vid_stride  dw ROW_BYTES        ; bytes from a row to the row 1 bank down
vid_bmask   dw 0                ; y & this = the bank number (0 on VGA)
vid_bshift  dw 0                ; y >> this = the row within the bank
vid_rowadd  dw ROW_BYTES        ; gfx_nextrow's unconditional step
vid_wrapbit dw 0                ; ...and the bit that says it overflowed the
vid_wrapfix dw 0                ; last bank; then add this to land on the
                                ; next row of bank 0. Both 0 on VGA, which
                                ; makes gfx_nextrow degenerate to `add di,80`
                                ; with no adapter test - see the routine.
vid_cw      dw SCREEN_W         ; THE ACTIVE DISPLAY's extent, and what every
vid_ch      dw SCREEN_H         ; PRIMITIVE clips to (SPEC.md 39.2.1). Not the
                                ; desktop's - see vid_w / vid_h below.

; --- derived from the live block by vid_apply (SPEC.md 39.2) -----------------
; Precomputed because the sites that want them are inner loops or single
; instructions that have no register to spare for the arithmetic.
vid_bankmask dw 0              ; gfx_prevrow: DI's bank bits, (nbanks-1)<<13
vid_rseg    dw 0                ; the software renderer's target segment:
                                ; 0 on VGA, where nothing routes through the
                                ; software renderer; the FRAMEBUFFER itself
                                ; on mono
vid_cwm1    dw SCREEN_W-1       ; the display's last legal x and y, and the
vid_chm1    dw SCREEN_H-1       ; whole-cell limits font_char and ico_core
vid_cwm8    dw SCREEN_W-8       ; clip against. THE LAST WORD OF THE RUN a
vid_chm8    dw SCREEN_H-8       ; display owns - vidsel.inc asserts it.
vid_tseg    dw VGA_SEG          ; THE SEGMENT A COMPOSED ROW IS WRITTEN TO
                                ; (SPEC.md 6.1.10): [vid_rseg] on the mono
                                ; adapters, where the software renderer's
                                ; framebuffer IS the screen, and [vid_seg] on
                                ; VGA, where vid_rseg is 0 and the planar
                                ; aperture is the target. font_run's prologue
                                ; is charged to every string this system
                                ; draws, so the choice is made ONCE per
                                ; display and not once per run.
                                ;
                                ; IT IS THE LAST WORD OF THE PER-DISPLAY RUN,
                                ; and it EXTENDED that run rather than joining
                                ; it in the middle: vidsel.inc's VID_CTX_W and
                                ; its %error are the second opinion, so a
                                ; seventeenth word put anywhere above this
                                ; fails the build rather than being silently
                                ; left out of the run that gets copied.

; --- THE VIRTUAL DESKTOP (SPEC.md 39.2.1) ------------------------------------
; What the WINDOW SYSTEM lays out in, and on a one-display machine identical to
; the four words above it. The distinction only becomes visible when a desktop
; spans two cards, and it is drawn HERE - outside the per-display run - because
; the alternative was renaming these five at sixty-odd call sites across wm.inc,
; ui.inc, menu.inc, desk.inc and dock.inc. The renderer's side of the same
; question is twenty-two sites and enumerable, so the renderer is what moved.
vid_w       dw SCREEN_W         ; desktop width, px
vid_h       dw SCREEN_H         ; desktop height, px - the word after vid_w:
                                ; vid_apply's homing walks the pair with lodsw
%if vid_h - vid_w != 2
  %error "vid_h must follow vid_w - vid_apply reads them as a pair"
%endif
vid_wm1     dw SCREEN_W-1       ; last legal x
vid_hm1     dw SCREEN_H-1       ; last legal y
vid_wm8     dw SCREEN_W-8       ; the menu bar's right margin. Its twin
                                ; vid_hm8 had no reader in the tree and
                                ; has gone; nothing measures a whole cell
                                ; against the DESKTOP's height

; vid_apply COPIES the display's three derived words onto the desktop's three
; with one `rep movsw`, so the two runs' ORDER is load-bearing and nothing
; else in the tree asserts it. A swapped `wm1`/`hm1` would show on the glass
; at once (w != h on all four adapters); a swapped -8 pair would not - one is
; the menu bar's right margin and the other has no reader at all - so these
; two lines are the only possible gate. font.inc's font_zero run is the
; precedent.
%if vid_chm1-vid_cwm1 != 2 || vid_cwm8-vid_cwm1 != 4 || vid_chm8-vid_cwm1 != 6
  %error "the display's m1/m8 run has moved - vid_apply copies it wholesale"
%endif
%if vid_hm1-vid_wm1 != 2 || vid_wm8-vid_wm1 != 4
  %error "the desktop's m1/m8 run has moved - see the copy in vid_apply. It is THREE words: a fourth writes ch-8 into vid_pw on every vid_apply"
%endif
; --- THE CHROME's extent (SPEC.md 39.16) -------------------------------------
; The menu bar, the dock and the drive column are full-width strips on the
; PRIMARY display, not across the desktop - spanning them over a union would
; put the clock and half the dock on the other monitor. So they measure
; themselves against these four rather than against vid_w/vid_h, which are the
; desktop's. On a machine with one display the two sets are the same numbers.
vid_pw      dw SCREEN_W
vid_ph      dw SCREEN_H
vid_pwm1    dw SCREEN_W-1
vid_phm1    dw SCREEN_H-1

%ifdef DOCK_OPT
vid_dock_y0 dw SCREEN_H-24      ; the desktop band's first row that is NOT
                                ; the band: the strip's top on a bottom dock,
                                ; the screen's height on a side one. dock_geom
                                ; is its writer (SPEC.md 30.5)
vid_band_x0 dw 0                ; ...and the band's x extent, [x0, xe): a
vid_band_xe dw SCREEN_W         ; side strip's reserved columns are outside it
%else
vid_dock_y0 dw SCREEN_H-24      ; dock strip top row (DOCK_H, dock.inc)
vid_dock_ty0 dw SCREEN_H-24+3   ; dock tile top row
%endif
vid_clk_hx  dw (SCREEN_W-(MENU_CLK_W+14)) & 0FFF8h
                                ; menu bar clock cell: the hit band's left
                                ; edge, and the left edge of the clock's own
                                ; SEGMENT (SPEC.md 12.1) - on a GLYPH CELL
                                ; boundary, which is what lets the bar's three
                                ; segments be whole numbers of 8px cells and
                                ; font_run's single-pass path reach them
                                ; (vid_ymax, the lowest y a title bar may be
                                ; dragged to, went: ui_drag computes it from
                                ; the DESKTOP's [vid_h], SPEC.md 39.16.1.1)
vid_popmax  dw MENU_POPMAX      ; pull-down items that fit under the bar, and
                                ; a CONSTANT: vid_apply used to compute
                                ; min((h-22)>>4, MENU_POPMAX) and every
                                ; adapter in vid_tab clamped. It was 16 here
                                ; and 16 is a value the machine cannot
                                ; survive - menu.inc's own save-under guard
                                ; proves 16 items need 28,896 bytes of a
                                ; 20,480-byte claim - which only never fired
                                ; because vid_apply overwrote it on the
                                ; splash's first tick, long before a menu.
                                ; The %error beside MENU_POPMAX is the guard
vid_desk_zx dw SCREEN_W-DESK_ZXOFF ; the desktop grid's cell 0: its left
                                ; edge, and the ONLY word of it that is
                                ; published. The drawn rect either side of it
                                ; is desk_zone_rect's arithmetic over
                                ; DESK_ZW/DESK_ZOVER (SPEC.md 26.4) - two
                                ; further cells carrying zx-2 and zx+50 were
                                ; written here every vid_apply and read by
                                ; nothing at all.

vid_cgaink  db 15               ; desktop mode-6 RGBI (1..15); splash default white
vid_kind    db VID_VGA          ; VID_VGA / VID_HERC / VID_CGA / VID_EGA
vid_mono    db 0                ; 1bpp adapter? This is what routes every
                                ; draw through the software renderer (32/39.5)
vid_planes  db 4                ; 4 or 1 - or the DEPTH, 8 or 16, on VID_VESA
                                ; (SPEC.md 120.4): the three save-under sizers
                                ; multiply by it, and that formula gives the
                                ; packed byte count unchanged
%ifdef GFX_VGA
vid_planes_w dw 4               ; the same, where a word is wanted. A planar
%endif                          ; kernel's alone (kernel size pass 13: see
                                ; vid_depth_set)

; Hercules has no BIOS mode, so vid_setmode programs the 6845 itself.
; R0..R11 for 720x348: 45 char clocks of 16 px across, 87 rows of 4 scan
; lines down.
vid_6845    db 0x35, 0x2D, 0x2E, 0x07, 0x5B, 0x02
            db 0x57, 0x57, 0x02, 0x03, 0x00, 0x00

; ...and R0..R11 for MDA 80x25 TEXT, which vid_text's .mono needs for the same
; reason: on a machine whose int 10h belongs to a VGA there is no BIOS call
; that will program THIS card (SPEC.md 39.20). IBM's own mode 7 values, with
; one deliberate difference - R10 = 0x20 is bit 5, CURSOR OFF, because
; neither caller wants one. The fsx bracket hides it with int 10h and on this
; class of machine that int 10h talks to the other card; the reboot path is
; only ever taken when a VGA is present, so nothing will print here.
%ifdef GFX_VGA                  ; vid_text's .mono alone, and a kernel with no
                                ; VGA assembles no .mono at all (kernel size
                                ; passes 13 and 16)
vid_6845t   db 0x61, 0x50, 0x52, 0x0F, 0x19, 0x06
            db 0x19, 0x19, 0x02, 0x0D, 0x20, 0x00
%endif

; Colour -> ink for the 1bpp adapters (SPEC.md 39.4). 00h = black, FFh =
; white, 01h = the 50% dither class, which reuses the machinery gfx_fill_gray
; already has. The mapping is chosen so that every distinction the shipped UI
; relies on survives: Minesweeper's covered CLGRAY against its open CWHITE,
; its exploded CLRED mine against the CLGRAY ones, Piano's pressed CLBLUE key
; against an idle CWHITE one, and Recorder's CDGRAY disabled text on white.
; Accepted loss: light gray and dark gray both become the dither.
gfx_inktab:
    db 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01
    db 0x01, 0x01, 0x01, 0x01, 0xFF, 0x01, 0xFF, 0xFF

; SPEC.md 39.3.1 - gfx_rowbase's table. 348 rows, WHICH IS EVERY ROW OF A
; HERCULES and therefore every row of both 1bpp adapters: a CGA is 200 and a
; Hercules 348, so on the target machine this table never misses.
;
; It was 128 - what 256 bytes of the image rung would carry - and PERFORMANCE.md
; Set 106 is what moved it. 128 rows is the top 64% of a CGA and the top 37% of
; a Hercules, and the profiles said what that costs where an application
; actually draws: the screen saver spent 2.08% of the machine in
; gfx_rowbase_calc on CGA and 6.39% on VGA, and Missile Command 1.40% and 1.68%,
; because a game's window is in the bottom third of the screen. At 348 the CGA
; miss path is 0.00% - the saver 4.69% -> 3.14% of the machine, Missile Command
; 1.66% -> 0.69%.
;
; 200 AND 348 COST THE SAME 512-BYTE RUNG, which is why this is not 200: the
; low rung rounds either to 9,728 bytes, so covering a Hercules as well as a
; CGA is free once the step is taken.
;
; VGA IS 480 AND STILL MISSES, deliberately. 348 of 480 is 72.5% and takes the
; saver from 8.18% to 4.22%; the remaining 132 rows are a SECOND rung and buy
; VGA alone (4.22% -> 3.13%). The target machine is an IBM PC/XT (PERFORMANCE.md
; Part 1), so the first rung is spent where the target is and the second is
; priced in Set 106 and not taken. A row past the end takes the arithmetic,
; which is why the cap is a number here and not a contract anywhere else.
;
; ...AND IT IS kern_big's ALONE, which is WM_ANIM's and OS88_THEME's shape in
; kernel.asm and for their reason. The step is one 512-byte rung of the low
; rung either way - 200 rows crosses it too - so a smaller table would not
; rescue the small build, and kern_small's is the figure that has to be
; DEFENDED (it is the 128KB machine's). It keeps the 128-row table and its
; budget; the feature is the fast path being wider, not the fast path existing.
;
; SPEC.md 39.27's RECLAIM DOES NOT CHANGE THIS, and the temptation is worth
; naming because it is obvious and wrong: taking the VGA renderer out of
; kern_small returned four 512-byte rungs, so widening this table there looks
; free. It is not. Those bytes are not slack to spend - they are the first
; instalment of a much larger cut that build is under (SPEC.md 39.27.4), and a
; reclaim spent the moment it lands is a reclaim that never happened. This was
; built, measured at exactly the predicted +512, and REVERTED.
%ifdef KERN_BIG
VID_ROWTAB  equ 348
%else
VID_ROWTAB  equ 128
%endif

; ...and HOW MANY of its rows are filled: 0 until vid_apply has built it, and
; VID_ROWTAB after. One word, so gfx_rowbase's "is there a table" and "is this
; row in it" are the same compare.
;
; IT IS ALSO THE SWITCH THAT TURNS THE TABLE OFF ON THE SECOND DISPLAY. Neither
; this word nor the table below is inside SPEC.md 39.12's sixteen-word run -
; one is .text and the other .lowbss - while the stride, the bank mask and the
; bank shift it was built from all are. So vid_ctx_act zeroes this when it makes
; current a display whose adapter is not [vid_kind]'s and puts VID_ROWTAB back
; when that display returns; see there for why the alternative - rebuilding, at
; 23.6 ms - is not affordable under a drawing primitive.
;
; .text with a REAL initialiser, not .bss: .bss is not zero until the load
; ends (under KZIP it holds the packed stream until kz_all), and
; gfx_rowbase is called by the SPLASH - which draws while vid_apply has not run
; and the table is whatever the last boot left in that RAM. This zero is the
; only thing between that and a progress bar drawn at a random offset.
vid_rowmax  dw 0

section .lowbss                 ; LOW_SEG (SPEC.md 2.1), and not .bss - 696
%ifdef VID_EXT                  ; bytes in the image rung would cross a step
 %ifndef NO_MOUPRIV             ; ...and with the external renderer and the
  %define VID_ROWTAB_MOU        ; mouse ISR's private stack, mouse.inc declares
 %endif                         ; it, directly UNDER that stack (SPEC.md
%endif                          ; 120.3.3): a packed display reads no row of it
%ifndef VID_ROWTAB_MOU
vid_rowtab  resw VID_ROWTAB
%endif

section .text                   ; AND spend KERN_CODE_MAX, which is the guard
                                ; that cannot be raised. Here it costs one
                                ; 512-byte rung of KERN_BUDGET and nothing of
                                ; the segment. It costs nothing to REACH
                                ; either: SS IS LOW_SEG for all kernel code
                                ; (SPEC.md 1), so `[ss:bx + tab]` is the same
                                ; one override byte `[cs:...]` would have been.
                                ; font_glyphs is read exactly this way and for
                                ; exactly this reason.

; -----------------------------------------------------------------------------
; vid_detect - decide which adapter is installed (SPEC.md 39.1)
;
; in:       -
; out:      [vid_kind]
; clobbers: flags
;
; Order is binding.
;
; Step 1 (int 10h AX=1A00h, the Display Combination Code) answers for every
; VGA and MCGA - the DCC call is part of the VGA BIOS - so a card that
; answers step 2 (int 10h AH=12h "get EGA info") and NOT step 1 is an EGA.
; An IBM EGA has no mode 12h, only mode 10h (640x350), so it gets its own
; kind, VID_EGA, which is VGA's planar path at that height (SPEC.md 39.24).
;
; The equipment word is consulted LAST because an EGA or VGA driving a
; monochrome monitor also reports bits 5:4 = 11b. Those machines belong on
; the planar path: a VGA on step 1, an EGA on step 2, and only a machine that
; answers neither is a real mono card.
;
; A MONO ANSWER IS A HERCULES OR A PLAIN MDA, AND THEY ARE TOLD APART HERE
; (SPEC.md 39.1, big review BR-6). Hercules graphics CRTC timings on an MDA
; drive a 5151 at about 33 kHz against its 18.4: a dead screen, and possibly
; a damaged monitor. So 3BFh = 1 first - an unconfigured Hercules aliases
; like an MDA (SPEC.md 39.11.1.1) and an MDA has no 3BFh - then the alias
; probe at B000. A Hercules keeps 0 and 1000h apart; an MDA's 4KB aliases.
; An MDA with a CGA beside it runs on the CGA (vid_setmode's vid_cga_equip
; turns the equipment word to colour so int 10h reaches it); an MDA alone
; says so on its own text screen and halts.
;
; Documented scope cut: a VGA whose BIOS does not implement the DCC call is
; classed VID_EGA (640x350) rather than VID_VGA. Such a card is vanishingly
; rare - the DCC is in the 1987 VGA BIOS spec - and VID_FORCE=1 is the
; escape hatch. The target is period XT hardware, where a real EGA is the
; common case this trades for.
; -----------------------------------------------------------------------------
section .boot2                    ; IN THE BLOB (SPEC.md 2.5.3.3): BOTH callers are
vid_detect:                     ; in it - the splash's first tick, and vid_init
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
%if VID_FORCE != 0              ; SPEC.md 39.1: the override is applied at
    mov al, VID_FORCE - 1       ; ASSEMBLY time, so a shipped kernel carries
    jmp short .set              ; neither the test nor a byte to test. The
%endif                          ; 1/2/3/4/6 the Makefile passes are
.probe:                         ; VID_VGA/VID_HERC/VID_CGA/VID_EGA
%ifdef GFX_VGA
    mov ax, 0x1A00              ; VGA/MCGA: read Display Combination Code.
    int 0x10                    ; A pre-VGA BIOS ignores AH=1Ah and leaves
    cmp al, 0x1A                ; AL as we set it, which is 00h.
    je .vga
    mov ah, 0x12                ; "get EGA info" overwrites BL with the card's
    mov bl, 0x10                ; memory size. An XT BIOS leaves 10h alone.
    int 0x10                    ; Step 1 already claimed every VGA, so a card
    test bl, 3                  ; that answers HERE is an EGA - and an EGA has
    jz .equip                   ; no mode 12h, only mode 10h (SPEC.md 39.24).
                                ; BL 0..3 is 64/128/192/256KB, and `test bl,3`
                                ; is "10h OR 0" in the bytes `cmp bl,10h` was:
                                ; a 64KB EGA's mode 10h is TWO planes, which
                                ; the four-plane writer collapses toward black,
                                ; so it goes to the equipment word and runs in
                                ; mode 6 like a CGA (SPEC.md 39.1, BR-56)
    mov al, VID_EGA             ; ...BUT THE SAME CALL SAYS WHICH DISPLAY IT
    or bh, bh                   ; DRIVES, and it is free: BH = 0 colour (3Dx),
    jz .set                     ; 1 monochrome (3Bx). AL is set BEFORE the
                                ; test - `or bh,bh` does not touch it - which
                                ; deletes the two-instruction .ega island the
                                ; taken branch used to land on; on the
                                ; fall-through .equip's own `int 0x11`
                                ; overwrites AL, which is what the code below
                                ; already relies on. An EGA on a 5151 has
                                ; modes 7 and 0Fh and NOT 10h, so claiming it
                                ; would set a mode the card does not have and
                                ; then paint A000 - a BLANK TUBE, not a
                                ; degraded one. It falls through to the
                                ; equipment word instead (SPEC.md 39.1's
                                ; third scope cut).
%endif                          ; WITHOUT A VGA IN THE BUILD there is nothing
                                ; to ask - and that now covers the EGA probe
                                ; too, EGA being the same planar path: a card
                                ; this kernel cannot drive is not a card it
                                ; wants to find. The walk goes straight to the
                                ; equipment word, which a VGA or an EGA in
                                ; colour mode answers 10b - so the machine
                                ; comes up as a CGA and runs the card in BIOS
                                ; mode 6, which every VGA and EGA BIOS serves
                                ; (docs/plans/MONO-RECLAIM-PLAN.md 2.4)
.equip:
    int 0x11                    ; equipment word, bits 5:4
    and al, 0x30
    cmp al, 0x30                ; 11b = a monochrome card at B000
    mov al, VID_CGA
    jne .set
%if VID_CGA != 2
  %error "vid_detect's `dec ax` makes the 3BFh value 1 out of VID_CGA = 2"
%endif
    dec ax                      ; AL = 1: 3BFh bit 0, graphics allowed and
    mov dx, 0x3BF               ; page 1 (B8000, a CGA's) left off - and an
    out dx, al                  ; MDA has no 3BFh, so this writes to nothing
    xor di, di                  ; .mchk's offset base
    mov ax, VID_HERC_SEG
    call .mchk
    mov al, VID_HERC
    je .set                     ; 0 and 1000h kept apart: a Hercules
    mov ax, 0xB800              ; ...aliased: a PLAIN MDA. Is there a CGA?
    call .mchk
    mov al, VID_CGA
    je .set                     ; yes: run there (vid_setmode's cga_equip)
    push cs                     ; no: say so on the MDA's own text screen -
    pop ds                      ; the BIOS is still in mode 7, nothing has
    mov si, vid_mdamsg          ; touched a CRTC - and stop, through the
    jmp read_run.halt           ; loader's own teletype-and-halt (boot2.asm)

; .mchk - AX = a segment; ZF = 1 when RAM there keeps offsets 0 and 1000h
; apart: vid_memchk's two-offset idiom (vidsel.inc), which an empty bus (it
; answers 0xAA or 0xFF) and an aliasing MDA both fail. Nothing is put back:
; every answer is followed by a mode set or by the halt. Clobbers ES.
.mchk:
    mov es, ax
    mov byte [es:di], 0x55
    mov byte [es:di+0x1000], 0xAA
    cmp byte [es:di], 0x55
    ret
%ifdef GFX_VGA
.vga:
    cmp bl, 1                   ; A MONO CARD IS THE ACTIVE DISPLAY (SPEC.md
    jne .act                    ; 39.35.1): a PS/2 Model 30 BIOS that finds an
    mov bl, bh                  ; ISA Hercules POSTs on it and answers BL = 01h,
.act:                           ; BH = 0Ch - and 01h - 0Ah wraps to VGA, whose
                                ; mode 12h an MCGA refuses. Classify the
                                ; ALTERNATE, the colour card the DCC is about
                                ; (a VGA+mono machine: BH = 08h, VGA as before)
    sub bl, 0x0A                ; BL = the ACTIVE display's code: 0Ah..0Ch is
    cmp bl, 3                   ; an MCGA (PS/2 Models 25 and 30) - no mode
    mov al, VID_MCGA            ; 12h, no GC or Sequencer - which runs mode
    jb .set                     ; 11h on the 1bpp renderer (SPEC.md 39.35;
                                ; it was a CGA in mode 6 until then, 39.1,
                                ; BR-55). `mov` sets no flag, so the compare
                                ; still decides. Below 0Ah wraps high: every
                                ; other code is a VGA
    mov al, VID_VGA
%endif
.set:
    mov [vid_kind], al
    pop es                      ; its own epilogue: vid_pop8 is `.text`'s
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    retf                        ; BLOBCALL's far frame. It used to `jmp
                                ; vid_pop8`, the shared epilogue, which is
                                ; `.text`'s and so out of reach from the blob
vid_mdamsg: db 13, 10, 'MDA cannot run os8088', 0 ; SPEC.md 39.1
section .text

; -----------------------------------------------------------------------------
; vid_apply - publish [vid_kind]'s geometry into the live and derived blocks
;
; in:       [vid_kind]
; out:      the whole geometry block; [vid_mono]; the cursor homed to the
;           centre of the new screen
; clobbers: flags
;
; Homing the cursor is not a nicety. [mouse_x]/[mouse_y] are initialized data
; sized for 640x480, and cur_draw computes its bottom clip as an UNSIGNED
; [vid_h] - y: left at 240 on a 200-row screen that subtraction wraps to
; ~65500, the row count stays 16, and the very first cursor draw writes past
; the end of the framebuffer.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; vid_depth_set - publish how deep adapter AL's framebuffer is
;
; in:       AL = a VID_* kind
; out:      [vid_mono], [vid_planes], [vid_planes_w]
; clobbers: flags
;
; THESE THREE ARE NOT IN THE PER-DISPLAY RUN AND HAVE TO FOLLOW A SWAP ANYWAY,
; which is the whole reason this is a routine rather than eleven lines inside
; vid_apply. SPEC.md 39.12's context is the sixteen contiguous words from
; vid_seg to vid_tseg; [vid_mono] and the two plane counts sit above that run,
; are DERIVED from the kind rather than being vid_tab columns, and are what
; every primitive dispatches on. So vid_ctx_act has to publish them as well,
; and if it did so from its own copy of the rule the two could disagree.
;
; IT WAS UNREACHABLE UNTIL THE TWO DISPLAYS COULD DIFFER IN DEPTH. A Hercules
; and a CGA are both 1bpp, so every swap SPEC.md 39.12-39.19 shipped moved
; geometry between two displays that already agreed about all three bytes.
; A VGA beside a Hercules is the first pairing where they do not
; (docs/plans/completed/DUAL-DISPLAY-VGA.md), and the failure is not subtle: [vid_rseg] IS in
; the run, so activating the VGA display while [vid_mono] still says 1 points
; the SOFTWARE renderer at the VGA's rseg, which vid_apply sets to 0 because
; nothing on a VGA routes through it. A white fill then writes 0xFF through
; SEGMENT ZERO - measured, as a wide 0xFF splatter across kernel .text on the
; first primary swap of a VGA+Hercules machine, with [vid_ndisp] among the
; casualties.
; -----------------------------------------------------------------------------
; THE THREE ARE ONE FACT AND ARE KEPT IN ONE PLACE. vid_depth_set is their
; only writer (tests/unit/t_invariants.py checks that from the host) and sets
; all three on both arms, because SPEC.md 39.26 flattened sw_rect_pl,
; sw_fill_pat, ico_pass_bb and font_char_bb on mono and planes AGREEING. Their
; layout is pinned as well as their writer: menu_drop's save-under sizing
; block (menu_save_kb's header, before it was inlined there) records what a word read of [vid_planes] picks up when [vid_planes_w] is the
; byte after it - 0x0404, a thousand planes, and a save-under claim bigger
; than the fixed one it replaced.
%if (vid_planes - vid_mono) != 1
  %error "[vid_mono] and [vid_planes] must stay adjacent, mono first: they are set together by vid_depth_set and read as one fact by the four bodies SPEC.md 39.26 flattened"
%endif
%ifdef GFX_VGA
%if (vid_planes_w - vid_planes) != 1
  %error "[vid_planes_w] must follow [vid_planes]: menu_drop documents the 0x0404 a word read of the byte picks up, and that sentence is only true while the _w twin is the byte after it"
%endif
%endif
%ifdef GFX_VGA
 %define VDS_PLANAR             ; a kernel with a question to ask below
%elifdef VID_EXT
 %define VDS_PLANAR
%endif
vid_depth_set:
%ifdef VDS_PLANAR
    push ax                     ; the header says "clobbers: flags", and AL is
                                ; the argument two callers read back after the
                                ; call (vid_ctx_act's `cmp al, [vid_kind]` is
                                ; the tight one). Two bytes could be had by
                                ; dropping this pair; they are a contract
                                ; change and are not taken.
%endif
%ifdef VID_EXT
    cmp al, VID_VESA            ; SPEC.md 120.4: colour ([vid_mono] = 0), the
    jne .notext                 ; DEPTH for a plane count, and the hook armed
    mov ah, [vx_bpp]            ; - the stores below, one word for the pair
    xor al, al                  ; and the _w twin, as on every other kind,
    jmp short .st               ; THROUGH THE SAME STORES and not a copy:
                                ; SPEC.md 39.26 rests on the pair having ONE
                                ; writer, and tests/unit/t_invariants.py counts
                                ; it. A depth above 4 IS the hook's test
                                ; (vidext.inc)
.notext:
%endif
%ifdef GFX_VGA                  ; **CF IS THE ANSWER AND IT SURVIVES TO THE
    cmp al, VID_MCGA            ; (an MCGA is 1bpp - SPEC.md 39.35 - and `dec`
    jne .notmcga                ; would map it to 4, past the 1bpp pair: so
    mov al, VID_HERC            ; it is named, and folded onto HERC, which
.notmcga:                       ; `dec` takes to 0 and the `jb` calls mono)
    dec al                      ; `jb` BELOW**. WITHOUT A VGA RENDERER THERE
    cmp al, 2                   ; IS NO QUESTION AT ALL: kern_small's kind is a
                                ; CGA or a Hercules on every machine (SPEC.md
                                ; 39.27.1), and its compare could only ever
                                ; answer "1bpp" - so the whole test and its
                                ; jump are a planar kernel's, and AL is not
                                ; read there (kernel size pass 13). EGA is the
                                ; same four-plane 16-colour depth as VGA -
                                ; mode 10h, just shorter (SPEC.md 39.24) - so
                                ; `colour` is VGA or EGA, which vid_bk's `dec`
                                ; map answers in ONE unsigned compare: VGA ->
                                ; FF, HERC -> 0, CGA -> 1, EGA -> 2 (kernel
                                ; size pass 17, -2: it was two compares and a
                                ; jump; VESA, kind 4, is answered above). The
                                ; `mov` between here and the jump sets no
                                ; flag. Do not put a flag-setting instruction
                                ; in this gap.
%endif
%ifdef VDS_PLANAR
    mov ax, 0x0101              ; 1bpp: AL -> [vid_mono], AH -> [vid_planes].
 %define VDS_SRC ax
%else                           ; ...and with no question (kern_small: a CGA
 %define VDS_SRC word 0x0101    ; or a Hercules on every machine) the pair is
%endif                          ; an immediate, and AX is never touched
%ifdef GFX_VGA                  ; (kernel size pass 21, -2 there)
    jb .st                      ; The software renderer IS the direct path
    mov ax, 0x0400              ; there (SPEC.md 39.5); a VGA is 0 and 4.
.st:
%endif
    mov [vid_mono], VDS_SRC     ; ONE word store for the pair the %if above
                                ; pins side by side - so an ISR can no longer
                                ; observe mono=1 with planes=4 between two
                                ; byte writes, which the three stores it
                                ; replaces could show it
%ifdef GFX_VGA                  ; (a planar kernel's: kern_small's planes are 1
    mov al, ah                  ; on every machine it drives, and since kernel
    cbw                         ; size pass 13 nothing there reads the word -
                                ; the save-under, menu_drop's sizing and the
                                ; cursor all drop their x1 multiplies)
                                ; 1, 4, 8 or 16, so the sign bit is clear and AH
                                ; becomes 0. `cbw` is 8086.
    mov [vid_planes_w], ax
%endif
%ifdef VDS_PLANAR
    pop ax
%endif
    ret

; VID_APPLY %1, %2 - %1_apply, WRITTEN ONCE (kernel size pass 14). Nothing
; resident calls it on kern_big: its callers are the boot (the splash's first
; tick, vid_init, and the blob's copies of vid_switch and vid_disp_init), the
; Control Panel (CTRL.DRV's vid_switch and vid_disp_init) and EXTD.DRV's
; fullscreen restore - the population ksp13/dispsw.md moved vid_switch for -
; so kern_big expands it three times, DRV_ATTACH's shape: `bvs_apply` in the
; blob (here, beside vid_init), `vid_apply` in CTRL.DRV (vidsel.inc) and
; `ext_apply` in EXTD.DRV (extmod.inc). kern_small has no EXTD.DRV, so twice:
; the blob and CTRL.DRV - at the owner's word, which took that panel's claim
; from 5 KB to 6 KB to make the room (kernel size pass 14, ksp14/reach.md).
; No kernel has a resident copy any more.
;
; %2 is how a copy reaches vid_depth_set: KSWK/EXK from an image, BSPW from
; the blob - spw_near, the door the splash's first tick
; already uses, because KGO_PAIR's return lands in the cw_ block at the END of
; `.text`, which is not aboard yet on that tick. An image's copy also writes
; gfx_nextrow's three instructions out (its operands are `[cs:]`, the
; kernel's CS) and its own epilogue (vid_pop8's run is `.text`'s). DS = KERNEL_SEG at
; every caller, so ES = DS is KES's answer (on kern_mega too: the data alias).
%macro VID_APPLY 2
%1 %+ _apply:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es

    push ds                     ; rep movsw writes through ES, and the splash
    pop es                      ; calls this with the boot sector's: ES = DS =
                                ; KERNEL_SEG (KES's answer, see above)

%ifdef VID_TAB_RES
    mov al, [vid_kind]          ; AL * 18 -> the record. AH is 0 after the
%ifdef GFX_VGA
    cmp al, VID_MCGA            ; VID_TAB_ROWS' FIFTH row is MCGA's (SPEC.md
    jne %%rk                    ; 39.35) and vid_vxrow follows the macro, so
    dec ax                      ; the resident table holds kind 5 at slot 4
    jmp short %%rv              ; and VESA (4) at slot 5: a swap, one dec
%%rk:                           ; one way and one inc the other. AH is
    cmp al, VID_VESA            ; dead (the mul below writes it), and 4 and
    jne %%rv                    ; 5 move inside AL, so the word forms are
    inc ax                      ; the byte ones a byte cheaper
%%rv:
%endif
    mov bl, VID_REC             ; mul (3 * 18 = 54 at worst), so the two
    mul bl                      ; accumulator forms below are the whole
    add ax, vid_tab             ; index: `add ax, imm16` is 3 bytes where
    xchg ax, si                 ; `add si, ax` is 2 but needs `mov si, imm16`
    mov di, vid_seg             ; in front of it, and `xchg ax, r16` is 1
    mov cx, VID_LIVE_W
    cld
    rep movsw
%endif
%ifndef KERN_MEGA               ; (kern_mega is always VID_TAB_RES: tests/
%ifndef VID_TAB_RES             ; unit/t_cswrite.py reads the gate lexically)
    push ds                     ; THE ROW IS THIS IMAGE'S OWN (VID_TAB_ROWS,
    mov al, [vid_kind]          ; at this macro's foot): read through CS, so DS
%ifdef VID_EXT                  ; follows it for the copy - but VESA's row is
    mov si, vid_vxrow           ; the KERNEL's (its driver writes it), so that
    cmp al, VID_VESA            ; kind keeps DS. Not `cs rep movsw`: an
    je %%src                    ; interrupt inside a prefixed rep loses the
%endif                          ; prefix on an 8086
%ifdef GFX_VGA
    cmp al, VID_MCGA            ; kind 5 is the macro's FIFTH row, slot 4:
    jne %%nm                    ; VESA has none here (it took the branch
    dec ax                      ; above), so the slot is free (SPEC.md 39.35)
%%nm:
%endif
    mov bl, VID_REC
    mul bl
    add ax, %1 %+ _vtab
    xchg ax, si
    push cs
    pop ds
%%src:
    mov di, vid_seg
    mov cx, VID_LIVE_W
    cld
    rep movsw
    pop ds                      ; DS = KERNEL_SEG again for everything below
%endif
%endif

    ; --- the DISPLAY's extent first, then the DESKTOP's from it (SPEC.md
    ; 39.2.1). On one display they are the same numbers, and vid_tab has just
    ; loaded vid_cw/vid_ch straight out of the adapter's row; a desktop that
    ; spans two cards computes vid_w/vid_h from the union instead, and only
    ; these six stores change.
    ;
    ; ONE LOOP FOR THE TWO AXES (size pass 10, -9): x then y, because every
    ; run here is "x word, y word" - cw/ch, w/h, cwm1/chm1, cwm8/chm8 - so a
    ; lodsw down the source and a stosw down the m1 run move both pointers
    ; by the one stride the other two stores share. CX is 0 after the
    ; rep above, ES = DS and DF is clear from it.
%if vid_ch - vid_cw != 2 || vid_h - vid_w != 2
  %error "vid_apply's axis loop walks cw/ch and w/h as x-then-y word pairs"
%endif
    mov si, vid_cw
    mov di, vid_cwm1
    mov cl, 2
.axis:
    lodsw                       ; [vid_cw], then [vid_ch]
    mov [di + vid_w - vid_cwm1], ax ; [vid_w] / [vid_h]
    dec ax
    stosw                       ; [vid_cwm1] / [vid_chm1]
    sub ax, 7
    mov [di + vid_cwm8 - vid_cwm1 - 2], ax ; [vid_cwm8] / [vid_chm8]
    loop .axis

    ; --- the DESKTOP's derived words, and they are the DISPLAY's own. This
    ; is a COPY for the same reason the chrome block below is: the display
    ; block immediately above stored [vid_w] from [vid_cw] and [vid_h] from
    ; [vid_ch], so `w-1` IS `cw-1` and `w-8` IS `cw-8` - identically, on every
    ; adapter, not approximately. `vid_cwm1, vid_chm1, vid_cwm8` (declared
    ; together above) is exactly what `vid_wm1, vid_hm1, vid_wm8` is about to
    ; become, and the %if beside the declarations is what pins that: a
    ; reordered pair would be invisible otherwise. THREE and not four -
    ; vid_hm8 had no reader and is gone, and a fourth word here would write
    ; ch-8 into vid_pw, the chrome width, on every call. ES = DS from the
    ; prologue, DF is clear (the vid_tab copy's own `cld`), and SI, DI and CX
    ; are all dead here.
    mov si, vid_cwm1
    mov di, vid_wm1
    mov cx, 3
    rep movsw

    xor ax, ax                  ; SPEC.md 39.3.1: from here to the table build
    mov [vid_rowmax], ax        ; at the bottom of this routine the geometry
                                ; and the table disagree, so nothing may read
                                ; it - gfx_rowbase computes instead. AX is
                                ; dead across the copy above and reloaded
                                ; immediately below, so the accumulator pair
                                ; is a byte cheaper than `mov word [m], 0`

    mov ax, [vid_h]             ; --- the heights that are NOT the display's
                                ; (vid_ymax, vid_h - TITLE_H, was stored here
                                ; between two subs that are now one: SPEC.md
                                ; 39.16.1.1)
%ifdef DOCK_OPT
    sub ax, DOCK_H              ; the BOTTOM strip's band, which is what the
    mov [vid_dock_y0], ax       ; loading screen and an fsx bracket's borrowed
                                ; geometry want. dock_geom corrects all of it
                                ; for the strip the user chose, and it is NOT
                                ; called from here (SPEC.md 30.5): this runs
                                ; from the splash's first tick, while dock.inc
                                ; is still on the floppy
%else
    sub ax, DOCK_H
    mov [vid_dock_y0], ax
    add ax, 3
    mov [vid_dock_ty0], ax
%endif

    ; --- the CHROME's extent (SPEC.md 39.16): the display this call is
    ; publishing, which for the primary is what every strip measures itself
    ; against. vid_disp_init applies the PRIMARY last, so these end up its
    ; numbers, and vid_desk_union then grows vid_w/vid_h past them without
    ; touching these.
    ;
    ; It is a COPY and not eight instructions because by this point the two
    ; runs are the same four numbers in the same order: `vid_w, vid_h,
    ; vid_wm1, vid_hm1` (declared together above) is exactly what `vid_pw,
    ; vid_ph, vid_pwm1, vid_phm1` is about to become.  That is why the block
    ; sits HERE and not where it used to, three screens up: vid_wm1 and
    ; vid_hm1 are the DESKTOP copy's above, so that copy has to have run.
    ; Nothing between the old position and this one reads any of the
    ; four - the only reader in the routine is the [vid_clk_hx] computation
    ; below, which moved down with it.  ES = DS from the prologue, DF is
    ; clear (the vid_tab copy's own `cld`, and nothing sets it after), and
    ; SI, DI and CX are all dead here.
    mov si, vid_w               ; (DI is already vid_pw: the m1/m8 copy above
    mov cx, 4                   ; ends on vid_wm8, which vid_pw follows - the
    rep movsw                   ; %error below pins it. Size pass 9)
%if vid_pw - vid_wm8 != 2
  %error "vid_pw must follow vid_wm8: vid_apply's second copy starts where the first one's DI stops"
%endif

    mov ax, [vid_pw]            ; ...AND THE CLOCK IS THE PRIMARY'S, because the
    sub ax, MENU_CLK_W + 14     ; MENU BAR is (SPEC.md 39.2.1.2). One subtract:
                                ; w - 8 - MENU_CLK_W - 6, floored to a glyph
    and ax, 0FFF8h              ; cell: the bar's segments are cell ranges
    mov [vid_clk_hx], ax        ; the union once a second display is extended -
                                ; 1152 on a 1360px desktop, which is CELL 144,
                                ; past menu_bcell's MENU_BCMAX cells (menu.inc
                                ; sizes it for the widest PRIMARY bar). The
                                ; overrun wrecks whatever follows it in .bss
                                ; and the machine dies somewhere else entirely,
                                ; with a stack pointer outside .lowbss. The
                                ; primary's own width keeps the clock inside
                                ; the buffer, which is the number this always
                                ; meant

    mov ax, [vid_bmask]         ; gfx_prevrow's test: the bank number lives in
    mov cl, 13                  ; DI's bits 13..14, so the address mask is the
    shl ax, cl                  ; y mask shifted up to meet it. 0 on VGA,
    mov [vid_bankmask], ax      ; which is what makes prevrow a bare subtract

    mov ax, [vid_w]             ; --- the desktop's drive column, right-hung.
    sub ax, DESK_ZXOFF          ; ONE word: desk_zone_rect derives the drawn
    mov [vid_desk_zx], ax       ; rect from it (SPEC.md 26.4). dock_geom moves
                                ; it in off a right-hand strip (30.5)

    ; --- ...AND [vid_popmax] IS NOT COMPUTED HERE ANY MORE. Nine instructions
    ; worked out min((h - MBAR_H - 2) >> 4, MENU_POPMAX) from a [vid_h] that
    ; is always a vid_tab height - the display block above has just stored it
    ; from [vid_ch], and vid_desk_union runs AFTER this routine, never inside
    ; it - and vid_tab's four heights are 480, 348, VID_H_MIN and EGA_H, so
    ; the answers were 28, 20, 11 and 20 against a clamp of 11. The clamp
    ; fired on every adapter there is and the CGA landed exactly on it, so
    ; those nine instructions always computed the initialiser. It is the
    ; DECLARATION's resting value now, and the %error beside MENU_POPMAX in
    ; menu.inc watches the three facts that could stop that being true.

%ifdef GFX_VGA                  ; (kern_small's vid_depth_set reads no AL)
    mov al, [vid_kind]          ; --- the renderer's DEPTH, in one place
%endif
    %2 vid_depth_set            ; (see there: a display swap needs it too)
    mov ax, [vid_seg]           ; font_run's target, [vid_tseg]: see the block
    mov [vid_tseg], ax          ; below for why it is the LIVE [vid_seg]
%ifdef GFX_VGA                  ; (kern_small has no planar kind to set - SPEC.md
                                ; 39.27.1 - so there the target is always the
                                ; screen: kernel size pass 13, -9)
    cmp byte [vid_mono], 0      ; PLANAR (VGA or EGA): the software renderer
    jne .rend                   ; has no target - 0, because nothing routes
    xor ax, ax                  ; through it (SPEC.md 39.5/39.24). Keyed on
.rend:                          ; the DEPTH vid_depth_set has just set and not
%endif
    mov [vid_rseg], ax          ; on the kind - EGA is planar and 0 here too.
                                ; MONO: the renderer draws straight into the
                                ; framebuffer, so its target IS the screen.
                                ; This set a plane STEP and an exclusive END
                                ; beside it until both were found to have no
                                ; reader anywhere (SPEC.md 39.26). [vid_seg] is
                                ; loaded ONCE for both words (size pass 9)

    ; --- font_run's target (SPEC.md 6.1.10), and it belongs AFTER the vid_tab
    ; copy and not earlier in vid_apply. It IS [vid_seg] on every adapter there
    ; is - [vid_rseg] three lines up is `mono ? [vid_seg] : 0`, so the
    ; conditional this used to be read `mono ? [vid_seg] : [vid_seg]` - and
    ; the ordering trap the block below records is why it still reads the
    ; LIVE word rather than a copy taken earlier. A copy taken earlier in
    ; vid_apply is the PREVIOUS display's, which on a one-card machine is the
    ; same number every time and on a two-card machine is the other monitor's
    ; framebuffer. That is not a theoretical ordering: it shipped for the
    ; length of one test run and tests/dispcheck.py caught it as a 249-pixel
    ; solid run on a secondary that should have been nothing but 50% dither.
    ; (It was NOT always [vid_seg]: SPEC.md 32's renderer had an off-screen
    ; target and vidsel.inc's sw_set wrote [vid_rseg] from inside the run.
    ; That renderer is gone, and the cell stays published because font.inc
    ; reads it once per composed row.) The store itself is at the top of the
    ; block above, where [vid_seg] is loaded once for [vid_rseg] as well.

    ; --- gfx_rowbase's answer, laid down instead of computed (SPEC.md 39.3.1)
    ; Every input to a row's base address - the stride, the bank mask and the
    ; bank shift - is decided by the lines above and cannot change again until
    ; this routine runs. So the answers go in a table here rather than being
    ; recomputed on every drawing call in the machine.
    ;
    ; VID_ROWTAB rows and no more - 348, every row of both 1bpp adapters, and
    ; 72.5% of a VGA's 480. A row past it takes the arithmetic path exactly as
    ; before, so this is a fast path and not a new contract.
    ;
    ; IT IS BUILT BY ITERATING THE ANSWER, not by computing each one.
    ; gfx_nextrow IS the step form of gfx_rowbase_calc - SPEC.md 39.3 requires
    ; the two to agree, one being the other's increment - so the table can be
    ; walked with three instructions a row instead of a bank AND, a table
    ; index, a shift and a `mul`. It used to be ~324 cycles a row, 113,000
    ; cycles and 23.6 ms of every vid_apply; the step form is roughly a fifth
    ; of that. Checked against the table's own numbers on all four adapters
    ; rather than assumed: Hercules (rowadd 0x2000, wrapbit 0x8000, wrapfix
    ; 0x805A) gives 0, 0x2000, 0x4000, 0x6000, then 0x8000 trips the wrap bit
    ; and +0x805A truncates to 0x005A = 90 = bank 0 row 1; CGA (0x2000 /
    ; 0x4000 / 0xC050) gives 0, 0x2000, then 0x0050 = 80; VGA and EGA have
    ; wrapbit 0, so `test di,0` sets ZF and it is `add di,80`, with 347*80 =
    ; 27,760 nowhere near a wrap. Row 0 is 0 on all four, which is what lets
    ; the walk start from a bare `xor`.
    ;
    ; ...AND ON CGA THE TWO FORMS PART COMPANY AT ROW 207, which is measured
    ; and not a risk: the whole 348-entry table was read out of a booted guest
    ; on both builders and diffed. Hercules, VGA and EGA are byte-identical
    ; over all 348; CGA differs on 71 entries, every one of them row 207 or
    ; above. The reason is the assertion at the foot of this file - it bounds
    ; the intra-bank extent for VID_H_MIN rows, `(200/2)*80 = 8,000` inside
    ; 0x2000, and row 207 is `(207>>1)*80 = 8,240`, past it. So above row 206
    ; a CGA table entry has been meaningless in EVERY build this OS has ever
    ; had; the two builders merely disagree about which meaningless number to
    ; store, and where they do, `gfx_rowbase_calc`'s 16,432 is 48 bytes past
    ; the end of the card's 16KB aperture while `gfx_nextrow`'s 128 is inside
    ; it.
    ;
    ; NOTHING CAN INDEX THEM. Every primitive clips y to [vid_ch] (SPEC.md
    ; 39.2.1), which is 200 on a CGA; and when a CGA is the SECONDARY of a
    ; two-card desktop, vid_ctx_act clears [vid_rowmax] outright rather than
    ; letting the other adapter's table be read (SPEC.md 39.3.1). The desktop
    ; union grows [vid_h] and never [vid_ch], which is exactly the distinction
    ; 39.2.1 exists for.
    ;
    ; AND ONLY WHEN SS IS LOW_SEG. The SPLASH calls this routine, and it calls
    ; it on the boot sector's stack - boot/boot.asm's `.moved` points SS at its
    ; own relocated segment and stage 2 never changes it, so `.lowbss` is not
    ; reachable until kmain's `mov ss, ax`. Built there, the table is 696 bytes
    ; written over whatever is under the boot stack and [vid_rowmax] is left
    ; ARMED across the switch, so every gfx_rowbase after it indexes a table
    ; LOW_SEG never had. The miss path is exactly what the machine did before
    ; the table existed: [vid_rowmax] is 0 from the top of this routine, so
    ; gfx_rowbase computes, and vid_init's own vid_apply builds it for real.
    mov ax, ss                  ; AX, BX, CX, DX and DI are all dead from
    cmp ax, LOW_SEG             ; here to vid_apply's own epilogue, which is
                                ; what banks them for the caller - so this
                                ; block used to open and close on five
                                ; push/pop pairs that protected nothing
    jne .homed                  ; ...and NOT FROM THE SPLASH'S FIRST TICK
                                ; EITHER, which is the same test (see below)
    mov si, vid_rowtab
    xor di, di                  ; DI = rowbase(0), which is 0 on every adapter
    mov cx, VID_ROWTAB          ; ...and CX may be the counter now: it is
.rowtab:                        ; gfx_rowbase_calc that clobbers CL, and this
    mov [ss:si], di             ; loop no longer calls it. LOW_SEG, like every
    inc si                      ; other reach for the table
    inc si
    add di, [vid_rowadd]        ; gfx_nextrow - the INCREMENTAL form, see the
    test di, [vid_wrapbit]      ; wrap arithmetic above - written out: its
    jz %%nw                     ; operands are `[cs:]`, and a copy's CS is not
    add di, [vid_wrapfix]       ; the kernel's
%%nw:
    loop .rowtab
    mov word [vid_rowmax], VID_ROWTAB   ; ...and only now may anything read it
    ; NOT FROM THE SPLASH'S FIRST TICK - the `jne .homed` above. Everything
    ; below writes PAST the plain head (mouse.inc's pair, cur_shchk, ui_post's
    ; .bss), and on that call the rest of the kernel is still coming off the
    ; floppy as an LZ4 stream lying IN PLACE under where `.text` and `.bss`
    ; will be (SPEC.md 2.9.13) - so a store there lands on a packed byte if
    ; its sector has already been read, and the expansion turns that one byte
    ; into wrong CODE. It did: on the 1.44MB kern_small, `ui_post = 1` became
    ; an 01 in menu_track's first compare, and every bar menu's pick was
    ; lost. Whether a store is harmful is a race between the first tick and
    ; the read, so it is refused rather than timed. THE STACK IS WHAT NAMES
    ; THAT CALL: spl_chrome on stage 2's first tick is the one caller that
    ; runs on the boot sector's stack (the row table's reason above), and
    ; every other call - vid_init, vid_switch and the arrangement code - is
    ; downstream of kmain's `mov ss`, on a whole kernel. It was a second test
    ; of its own, [spl_live] up and [spl_fseg] still 0, for 14 bytes (kernel
    ; size pass 12). Nothing is lost: kmain's vid_init runs this again once
    ; the kernel is whole, and makes every store below then.
    mov di, mouse_x             ; --- home the cursor; see the header.
    mov si, vid_w               ; mouse_x and mouse_y are an adjacent pair
    lodsw                       ; (mouse.inc pins it with an %if), and so are
    shr ax, 1                   ; vid_w and vid_h, so the two stores are one
    stosw                       ; walk off the other - ES = DS and DF = 0
    lodsw                       ; from this routine's own prologue, and SI and
    shr ax, 1                   ; DI are dead on the arm above (-1 byte, kernel
    stosw                       ; size pass 12)
    mov al, 1                   ; ...and the pointer MOVED (SPEC.md 7.2.1.1) -
    mov [cur_shchk], al         ; the geometry under it certainly did - and
    mov [ui_post], al           ; SAY SO once (SPEC.md 13.13). The accumulator
                                ; store is 3 bytes where `mov byte [m],imm8`
                                ; is 5
%ifdef KERN_BIG
    dec al
    mov [cur_disp], al          ; ...onto display 0, which is where the middle
                                ; of the desktop is. Saying so matters: a stale
                                ; [cur_disp] sends cur_move's jump path to
                                ; ERASE a cell on a display the arrow was never
                                ; drawn on, and a save-under put back in the
                                ; wrong place smears (SPEC.md 39.15.2/7.1.2).
                                ; A store to a label in mouse.inc, never a call
                                ; into it - this routine runs from the splash
                                ; while the rest of the kernel is still coming
                                ; off the floppy, which is what the header
                                ; above says about cur_unlazy
%endif
.homed:
    pop es                      ; ...and the other seven are vid_pop8's own run
    pop di                      ; (a copy pops its own: vid_pop8's run is
                                ; `.text`'s)
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
%ifidn %1, bvs                  ; the BOOT's copy is FAR (BOOT3-PLAN 16.17):
    retf                        ; `.boot3`'s adapter switch B2CALLs it and the
%else                           ; blob's two callers BLOBCALL it, so no door
    ret
%endif
%ifndef VID_TAB_RES             ; ...and this image's copy of the four rows that
%ifdef GFX_VGA                  ; never change (see vid_tab's header, above),
%1 %+ _vtab:                    ; indexed as vid_tab is: from its first row on
%else                           ; a VGA kernel, one record before it on
%1 %+ _vtab equ $ - VID_REC     ; kern_small
%endif
    VID_TAB_ROWS
%endif
%endmacro
%ifdef KERN_SMALL
    nop                         ; PARITY, never executed, kern_small only (kernel
%endif                          ; size pass 15 paired kern_big's with vidsel's)
                                ; and came back when pass 14's api work freed an
                                ; odd byte ahead of it - ahead of gfx_rowbase,
                                ; gfx_nextrow and gfx_blit4 either way

; -----------------------------------------------------------------------------
; vid_6845_prog - write R0..R11 of the mono card's CRTC from a 12-byte table
;
; in:       SI = the table, R0 first
; out:      -
; clobbers: AX, DX, SI, flags - DOCUMENTED rather than preserved, because both
;           callers are mode sets that reload everything they use immediately
;           afterwards, and this is an out-loop on a 4.77MHz machine.
;
; Factored out of vid_setmode when vid_text's mono arm needed the identical loop with
; a different table (SPEC.md 39.20). Two tables and one loop rather than two of
; each, for gfxbench's reason: the second copy is the one that does not get the
; fix. It leaves DX = 0x3B4 - AND BOTH CALLERS RELY on DH = 3 there since size
; pass 10: their 3B8h writes after this call move DL alone.
;
; ONE WORD OUT PER REGISTER (size pass 10, 20 bytes -> 15): `out dx, ax` is AL
; to 3B4h and then AH to 3B5h - two byte cycles on the 8088's bus, and the AT
; bus splits a word to an 8-bit card the same way, low byte first - so the
; card sees exactly the index-then-data pair the byte loop wrote, and the loop
; no longer walks DX up and down.
; -----------------------------------------------------------------------------
vid_6845_prog:
    mov dx, 0x3B4
    xor al, al                  ; AL = CRTC register index
.crtc:
    mov ah, [si]                ; AH = its value
    inc si
    out dx, ax                  ; index to 3B4h, then data to 3B5h
    inc ax                      ; the next index: AL < 12, so no carry into AH
    cmp al, 12
    jb .crtc
    ret

; -----------------------------------------------------------------------------
; vid_setmode - put the card into its graphics mode (SPEC.md 39.6)
;
; in:       [vid_kind]
; out:      the framebuffer is cleared
; clobbers: flags
;
; VGA and CGA get their mode - and their clear - from the BIOS. Hercules has
; no BIOS mode at all, so the 6845 is programmed directly and the 32KB clear
; is ours to do; the first desktop paint assumes a
; cleared framebuffer. The explicit `cld` matters: on the splash path this
; runs on the boot sector's flags, and spl_tick never issues one.
;
; THE HERCULES SEQUENCE BLANKS FIRST AND UNBLANKS LAST, and that ordering is
; the whole point of the routine rather than a tidiness (SPEC.md 39.6). The
; obvious order - configure, program the 6845, enable video, then clear - has
; the card DISPLAYING for the whole length of the clear, and what it displays
; is 32KB nobody has written: the BIOS's MDA text page reinterpreted as a
; bitmap, and above it the card's own DRAM as it powered up. That is a bright,
; roughly half-lit 720x348 field, and the clear is a `rep stosw` of 16,384
; words on a 4.77MHz 8088 - tens of milliseconds, several whole frames at
; 50Hz. On an IBM 5151 the step from a mostly-black text page to a half-lit
; screen and back is a beam-current swing the flyback answers with an audible
; pop, and the eye reads as a garbled flash immediately before the progress
; bar. Blanked, the same 32KB is cleared with the tube dark and the first
; thing the monitor is ever shown in graphics mode is black.
;
; Clearing 3B8h bit 3 gates the VIDEO signal only - the 6845 keeps running and
; both syncs keep coming out - so blanking costs the monitor nothing. The
; sync transient while R0..R11 are half-written is unavoidable on a 6845 (its
; registers are not double-buffered; every mode set in the machine's history
; has one), but it is a single mistimed frame with the drive never stopping,
; and behind the blank it is invisible.
; -----------------------------------------------------------------------------

vid_setmode:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    inc byte [spl_busy]         ; SPEC.md 15.3.8.3's lock, and the one entry on
                                ; that list which is not splash code: for part
                                ; of what follows [vid_seg] does not describe
                                ; the mode the card is in, so a loading-screen
                                ; frame arriving from IRQ0 would write its box
                                ; at an address that is not the framebuffer.
                                ; It is a COUNTER because this nests - spl_tick
                                ; reaches here through spl_chrome
    mov al, [vid_kind]          ; ONE load answers all three questions below:
    cmp al, VID_HERC            ; AL is idle until `mov ax, 0x0010`, and
    je .herc                    ; `cmp reg,imm8` is 2 bytes where
%ifdef GFX_VGA                  ; `cmp byte [mem],imm8` is 5
    cmp al, VID_EGA             ; A build with no VGA renderer never detects
    jne .colorbios              ; an EGA either (2.4: the gated probes fall
    mov ax, 0x0010             ; through to the equipment word), so the arm
    jmp short .bios            ; is dead there and the VIDEO= guard above
                              ; refuses the one way of reaching it.
                              ; EGA: mode 10h, 640x350x16 planar. NO
                              ; vid_cga_equip - that call is the XT ROM's
                              ; CGA-equipment quirk (see below), and an EGA
                              ; BIOS is not equipment-driven that way; it
                              ; sets mode 10h whatever 40:10 says.
.colorbios:
%endif
    call vid_cga_equip          ; EITHER COLOUR CARD, NOT JUST THE CGA (SPEC.md
                                ; 39.19.4). The XT ROM's mode set is
                                ; EQUIPMENT-driven: with 40:10 saying mono it
                                ; forces mode 7 and the 3B4h CRTC whatever mode
                                ; was asked for, so `int 10h AX=0012h` on a
                                ; HERCULES-PRIMARY machine programmed the
                                ; Hercules into 80x25 text over its own graphics
                                ; framebuffer and never touched the VGA at all.
                                ; This call was below the VID_CGA test, so only
                                ; the CGA arm got the treatment - and see there:
                                ; it is a no-op unless the flag says mono, which
                                ; is why every colour-primary machine is
                                ; unaffected by moving it up
%ifdef VID_EXT
    cmp al, VID_VESA            ; SPEC.md 120.4: the driver sets its VBE mode
    jne .notvx                  ; and loads the DAC's first sixteen; the
    call far [vx_ep]            ; caller owes the repaint as on every kind.
    db VX_SETMODE | VX_CONT     ; (VXCALL's two lines: vidext.inc is
    jmp .done                   ; included after this file.) The driver COMES
.notvx:                         ; BACK HERE - the pushes and the spl_busy
%endif                          ; count above are still ours to undo, at
                                ; .done. 40:10 COLOUR FIRST (SPEC.md 120.22),
                                ; as for mode 12h below: a VESA display 1 of
                                ; a Hercules primary is set with the flag
                                ; saying mono, and a VGA BIOS's mode set reads
                                ; it (39.19.4) - and vid_cga_equip's VX_LEAVE
                                ; runs first, as on every colour mode set.
                                ; KERNEL SIZE PASS 24, -4: this arm sat ABOVE
                                ; the Hercules and EGA compares with a
                                ; `call vid_cga_equip` of its own and a parity
                                ; `nop`. VID_VESA is neither VID_HERC nor
                                ; VID_EGA, so both compares fall through to
                                ; the shared call above for it exactly as for
                                ; a VGA, and AL survives that call (`push ax`
                                ; .. `pop ax`; the hook inside gives every
                                ; register back). Every other kind runs the
                                ; instructions it ran before; VESA adds the
                                ; two not-taken compares, once a mode set.
                                ; Twelve bytes, even, with no pad
%ifdef GFX_VGA
    cmp al, VID_MCGA            ; MCGA: mode 11h, 640x480 at ONE bit a pixel,
    mov ah, 0                   ; linear at A000 (SPEC.md 39.35). Its own clear
    jne .notmcga                ; is below, after the mode set - A000 is not
    mov al, 0x11                ; the text screen, so there is nothing on the
    jmp short .bios             ; tube to hide while it runs. `mov` sets no
.notmcga:                       ; flag, so the compare decides; AL survives it
    cmp al, VID_CGA             ; BEFORE the mov - `mov` sets no flags, and the
    mov ax, 0x0012              ; mov is what destroys AL. AL survives
    jne .bios                   ; vid_cga_equip above: that routine opens on
%endif                          ; `push ax` and closes on `pop ax`, which is
                                ; also why those two are not a saving of their
                                ; own. VGA: 640x480x16 planar

    ; --- ZERO B800 WHILE THE CARD IS STILL IN TEXT MODE ---------------------
    ; The Hercules path below blanks the tube for its whole mode change and
    ; this one cannot: int 10h owns the CGA's mode control register, so there
    ; is no window we can hold the card dark across. What there IS is the
    ; buffer, and it is the same buffer either way - B8000 is the text screen
    ; now and the bitmap in a moment.
    ;
    ; So the garbage is removed rather than hidden. Whatever the ROM's order
    ; is - and every BIOS has its own - the bytes it switches the card onto
    ; are already zero, so there is no frame in which the previous TEXT screen
    ; is displayed as a 640x200 bitmap. That frame is what "the graphics
    ; memory shows garbage just before the progress bar" is: mode 3's clear
    ; leaves 0x0720 per cell, which as pixels is a regular field of dots, and
    ; a hard-disk boot leaves the POST's own text, which is not regular at
    ; all. NO EMULATOR HERE CAN SHOW IT - they clear instantly - and on a
    ; 4.77MHz machine the ROM's own 16KB clear is tens of milliseconds.
    VSEG ax, 0xB800
    mov cx, 8192
    call vid_wipe

    mov ax, 0x0006              ; CGA: 640x200 monochrome
.bios:
    int 0x10

    ; --- BANK THE CGA'S OWN 3D8h VALUE (SPEC.md 39.18.1.1) ------------------
    ; 40:65h is the BIOS's shadow of the CRT mode register and a BIOS keeps ONE
    ; of them, so it describes whichever card the ROM last set a mode on. This
    ; is the one instant it is known to describe the CGA, and vid_blank_kind /
    ; vid_unblank_kind read the copy rather than the original - or an fsx
    ; bracket's `int 10h` on the OTHER display of a two-card machine hands them
    ; mode 7's 0x29 and the CGA comes back in 80x25 text with blink on.
    ;
    ; The ROM'S CHOICE is what is banked, not a constant: a BIOS that writes
    ; 0x1A where IBM's writes 0x1E differs in the composite colour-burst bit,
    ; and the machine this was reported off has a composite CGA in it.
%ifdef GFX_VGA                  ; ...and only for the CGA. Without a planar
    mov al, [vid_kind]          ; renderer in the build [vid_kind] can only
    cmp al, VID_CGA             ; be VID_HERC or VID_CGA and the mono arm
    je .cgabank                 ; branched away above, so .bios IS the CGA.
    cmp al, VID_MCGA            ; ...AND THE MCGA: it keeps the CGA's 3D8h and
    jne .nocga                  ; its video-enable bit in mode 11h, so the
.cgabank:                       ; blank is the CGA's arm (SPEC.md 39.35)
%endif                          ; and needs the same shadow
    xor ax, ax                  ; there and the test is dead weight.
%ifdef KERN_MEGA
    MEGA_SEG0 es                  ; segment 0 is the NULL selector
%else
    mov es, ax                  ; NO PUSH: this routine banks ES at entry and
%endif
    mov al, [es:0x0465]         ; nothing below reads it - the planar arms and
                                ; (0000:0465 = 0040:0065, segment 0 being a byte
                                ; cheaper to load - size pass 9)
    mov [vid_cgamode], al       ; vid_wipe each load their own
    cmp byte [vid_cgaink], 15   ; the BIOS just installed white
    je .inkdone
    call vid_ink_apply          ; an MCGA's mode 11h takes the ink from 3D9h
.inkdone:                       ; too (39.35.2), so the CGA's call serves it
%ifdef GFX_VGA
    cmp byte [vid_kind], VID_MCGA
    je .mcgawipe                ; its framebuffer is ours to clear
%endif
.nocga:
%ifdef GFX_VGA
    ; THE TWO PLANAR ARMS CLEAR A0000 THEMSELVES (SPEC.md 39.23) - the ROM's
    ; clear is not to be trusted on either; CGA and Hercules did their own
    ; above.  ONE compare answers both of the questions this arm asks, "is it
    ; planar?" and "is it the SHORT planar one?", because `dec al` maps
    ; VGA -> FF, HERC -> 0, CGA -> 1, EGA -> 2: planar is `al >= 2` unsigned
    ; and EGA is `al == 2`, and the same `cmp` sets the flags for both.  The
    ; row count is therefore decided ONCE, above the VGA_DIRTY arm, which is
    ; what makes it structurally impossible for the dirty arm and the clean
    ; arm to disagree about how many rows they cover - the one thing the
    ; comment on that arm says it must not do.
    mov al, [vid_kind]
    dec al
    cmp al, 2
    jb .nowipe                  ; (MCGA, 5 -> 4, never reaches here: it
                                ; branched to .mcgawipe off the bank above)
    mov cx, SCREEN_H * ROW_BYTES / 2
    jne .wipego                     ; ZF is still the cmp's - `mov cx, imm16`
    mov cx, EGA_H * ROW_BYTES / 2   ; sets no flags.  EGA: 350 rows, not 480.
.wipego:                            ; Mode 10h on a 128KB card is 32KB per
                                    ; plane and 480*80 would run 5,632 bytes
                                    ; off it (SPEC.md 39.23/39.24). Stays a
                                    ; constant like SCREEN_H - this runs from
                                    ; the splash.

%ifdef VGA_DIRTY
    ; --- make VGADIRTY=1: BE the BIOS that did not clear (SPEC.md 39.23) ----
    ; The window between the ROM's mode set and ours is the only place a
    ; machine can be given the field's framebuffer, and every emulator in this
    ; tree has a BIOS that clears properly - so the failure this arm exists
    ; for cannot otherwise be shown. DIRTYRAM's shape, one device along.
    ;
    ; 0xDB is not arbitrary: it is a stripe rather than a solid, so a clear
    ; that reached only SOME of the four planes leaves a different colour
    ; instead of the same black, and tests/vgadirty.py can tell the two apart.
    mov dx, VGA_SEQ
    mov ax, 0x0F02
    out dx, ax
    VSEG ax, VGA_SEG
    mov es, ax
    xor di, di
    mov ax, 0xDBDB
    push cx                         ; ...and THE SAME row count the clear below
    cld                             ; uses, because it is now the same CX: the
    rep stosw                       ; decision was taken once, above .wipego.
    pop cx                          ; This arm must dirty exactly what that one
%endif                              ; is asked to clean, and neither may run
                                    ; off a 128KB EGA's 32KB plane (SPEC.md
                                    ; 39.23/39.24)

    ; --- ...AND CLEAR A0000 OURSELVES (SPEC.md 39.23) -----------------------
    ; THE OTHER TWO ARMS OF THIS ROUTINE ALREADY DO. Hercules clears its 32KB
    ; behind its own blank; the CGA arm zeroes B800 before the mode set, with
    ; the reasoning three screens up. This arm trusted `int 10h AX=0012h` to
    ; do it - and two places in the kernel state as fact that "vid_setmode
    ; clears the framebuffer" (spl_reset, vid_switch), so the VGA was the one
    ; adapter on which that was a hope.
    ;
    ; It is not always true. A field report on 86Box showed the loading screen
    ; drawn over a full field of banded dashes - the mode 3 CHARACTER
    ; GENERATOR, which lives in plane 2 and becomes bitmap the moment the card
    ; is in 12h - with the BIOS's own title text speckled by it, because
    ; teletype into a graphics mode is transparent. A ROM that clears only
    ; plane 0, or clears B8000 instead, leaves exactly that.
    ;
    ; This is the CGA arm's bug on the other card and the same answer: remove
    ; the garbage rather than hope. NO EMULATOR HERE SHOWS IT either, which is
    ; why tests/vgadirty.py dirties the framebuffer on purpose.
    ;
    ; The five register writes are not decoration - the Map Mask is what
    ; decides how many planes one CPU byte reaches, and a BIOS that left it at
    ; plane 0 is one of the ways the garbage survives. They are inline rather
    ; than vga_gc_reset's because THIS RUNS FROM THE SPLASH, whose first tick
    ; is gated on SPL_RESIDENT sectors: vga12.inc is thousands of bytes past
    ; that window and is not resident yet. EGA shares every one of these
    ; writes - the GC and Sequencer are byte-identical on it - and differs
    ; only in the row count below.
    mov dx, VGA_SEQ
    mov ax, 0x0F02              ; SEQ2 Map Mask: all four planes
    out dx, ax
    mov dl, VGA_GC & 0xFF       ; 3CEh after 3C4h: DH is 3 already
    mov ax, 0x0001              ; GC1  Enable Set/Reset: none, so the CPU byte
    out dx, ax                  ;      is the data
    mov al, 0x03                ; GC3  Data Rotate/Function: replace, no rotate
    out dx, ax                  ;      (AH is still GC1's 0: `out` moves no AX,
    mov al, 0x05                ;      so AL alone - two bytes each, not three,
    out dx, ax                  ;      kernel size pass 16) GC5  Mode: write mode 0
    mov ax, 0xFF08              ; GC8  Bit Mask: every bit ours
    out dx, ax
    VSEG ax, VGA_SEG             ; ...and CX is the count .wipego settled
    call vid_wipe
    jmp short .nowipe
.mcgawipe:                      ; MODE 11h's 38,400 bytes, cleared OURSELVES
    mov cx, SCREEN_H * ROW_BYTES / 2 ; for 39.23's reason: no ROM's clear is
    VSEG ax, VGA_SEG             ; trusted. NO port write - an MCGA has no
    call vid_wipe               ; Sequencer and no Graphics Controller, and
                                ; mode 11h is one plane: every CPU byte is
                                ; eight pixels (SPEC.md 39.35)
                                ; ~110 ms on a 4.77MHz 8088, ONCE: vid_init
                                ; skips the mode set while [spl_live] is up,
                                ; and every later caller owes a full repaint
%endif                          ; ...end of the mode 12h arm and its clear
.nowipe:
    jmp short .done
.herc:
    mov dx, 0x3BF               ; configuration: graphics allowed. Bit 1 - the
    mov al, 1                   ; second 32KB page - is deliberately NOT set:
    out dx, al                  ; that page is at B8000, where a CGA in the
                                ; same machine lives, and this 5150 has both
                                ; cards in it. We only ever address page 0
                                ; (max offset 7E96h), so enabling the second
                                ; decode buys nothing and puts two cards on
                                ; the bus for the same addresses.
    mov dl, 0xB8                ; graphics + page 0, video DISABLED (bit 3
    mov al, 0x02                ; clear). From here to the last write of this
    out dx, al                  ; routine the tube is dark - see the header.
    mov si, vid_6845
    call vid_6845_prog
    mov ax, [vid_seg]           ; 32KB clear - nobody else will do it, and it
    mov cx, 0x4000              ; happens BEHIND the blank, so the powered-up
    call vid_wipe               ; contents of the card's DRAM are never shown
    mov dl, 0xB8                ; graphics, page 0, video ON - last, onto a
    mov al, 0x0A                ; framebuffer that is already black. DL
                                ; alone, here and above: every port this
                                ; arm touches is 3Bxh, vid_6845_prog leaves
                                ; DX at 3B4h and vid_wipe moves no DX
    out dx, al
.done:
    dec byte [spl_busy]         ; ...and the card describes itself again

; vid_setmode's eight-register epilogue: its OWN pop run. It was vid_pop8,
; shared with vid_text, until kernel size pass 17 moved vid_text past
; spw_resident_end and onto the ladder (kent_bp / kret_es) - and with nothing
; left to jump here the label went (tools/stkbalance.py walks a label nothing
; reaches as an ENTRY). vid_detect and vid_apply pop their own (SPEC.md
; 2.5.3.3, kernel size pass 14).
;
; IT KEEPS ITS OWN POP RUN, and SPEC.md 15.1.2's ladder may never have it.
; `jmp kret_es` here BOOTS NOTHING: vid_setmode runs from the splash, whose
; first tick is gated on SPL_RESIDENT sectors (splash.inc), and the ladder is
; at the far end of `.text`, past the window the boot sector has read. The
; jump lands in RAM the disk has not filled yet, and every adapter comes up
; dead with no message. tests/unit/t_resident.py is the mechanical guard.
    pop es
    pop bp
    pop di                      ; (vid_pop7, one label in, was vid_apply's
                                ; entry with a seven-push frame; vid_apply has
                                ; no resident copy since kernel size pass 14)
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; vid_wipe - zero CX words at AX:0000, the three framebuffer clears above
; in:       AX = segment, CX = words
; out:      that block is zero
; clobbers: AX, CX, DI, ES, flags - all four are pushed by vid_setmode
;
; It lives HERE rather than beside a general filler because it has to stay
; inside viddet.inc: vid_setmode runs from the splash, whose first tick is
; gated on SPL_RESIDENT sectors, and a helper further down the image is not
; resident yet.  `cld` is inside it, which is what keeps vid_setmode's own
; "we run on the boot sector's flags" requirement satisfied.
;
; NOT for the `VGADIRTY=1` arm: that one fills 0xDBDB, and zero is the whole
; of this routine's economy (`xor ax,ax` is free where a fill value is not).
; -----------------------------------------------------------------------------
vid_wipe:
    mov es, ax
    xor di, di
    xor ax, ax
    cld
    rep stosw
    ret

; -----------------------------------------------------------------------------
; vid_cga_equip - tell the BIOS this is a colour machine, if it thinks it is not
;
; in:       -
; out:      -
; clobbers: flags
;
; THE PC/XT BIOS's MODE SET IS EQUIPMENT-DRIVEN, NOT MODE-DRIVEN. It reads bits
; 5:4 of the equipment flag at 40:10 and, when they say 11b (a monochrome card
; at B000), forces mode 7 and the 3B4h CRTC whatever mode was asked for. So on
; a machine with BOTH cards and its motherboard switches set to mono - which is
; every machine a `VIDEO=cga` build exists for, since the reason to force CGA is
; that the probe found the Hercules first - `int 10h AX=0006h` programs the MDA
; into 80x25 TEXT and never touches the CGA at all.
;
; The symptom is exact and was field-reported: the mono monitor shows a cleared
; text page with a blinking cursor (that IS the mode 7 set), the colour monitor
; shows nothing at all (its card was never programmed, so it has no sync), and
; the machine is otherwise perfectly alive - it finishes the boot read and
; answers Ctrl-Alt-Del. os8088 then draws into a B8000 nobody initialised.
;
; Setting the flag to colour first is what DOS's MODE CO80 does and is the only
; way to reach the second card. Only when it says mono: a machine that already
; knows it has a CGA is left exactly as it was, which is every auto-detected
; machine by construction - vid_detect only answers VID_CGA when these two bits
; are NOT 11b, so on the probe path this routine reads them and returns.
;
; The flag is left colour afterwards on purpose. From here on the CGA is the
; machine's display, and CMD_REBOOT's vid_text (int 10h AX=0003h) has to land
; on the same card the user has been looking at.
;
; AND EVERY COLOUR BIOS MODE SET PASSES HERE (vid_setmode, vid_text's colour
; arm, fsx_setbios, vid_reboot), so it is where VESA.DRV is told the card is
; leaving its mode (VX_LEAVE, SPEC.md 120.28.2): a native OTI-077 or WD90C3x
; at 15/16bpp has its SC11487 DAC in HiColor, which the card's own mode set
; does not undo - the next text or 13h screen would be garbled. Only while
; the image is attached ([vx_ep] is 0 before it); vid_setmode's own VESA arm
; passes too, and its VX_SETMODE re-arms the DAC after. Twelve bytes, even
; -----------------------------------------------------------------------------
vid_cga_equip:
%ifdef VID_EXT
    test byte [vid_avail], VID_A_VESA
    jz .novx
    call far [vx_ep]            ; (VXCALL's two lines: vidext.inc is
    db VX_LEAVE | VX_CONT       ; included after this file)
.novx:
%endif
    push ax
    push ds
%ifdef KERN_MEGA
    MEGA_SEG0 ds                ; segment 0 is the NULL selector (and no
%else                           ; `xor`: AL is loaded below, AH read by
    xor ax, ax                  ; nobody - size pass vsp1, -2). The BIOS data
    mov ds, ax                  ; area, by segment 0 and the LINEAR offset
%endif                          ; (0040:0010 = 0000:0410, a byte
    mov al, [0x0410]            ; cheaper than mov ax, 40h - size pass 9):
    and al, 0x30                ; equipment flag, bits 5:4 = the display
    cmp al, 0x30                ; 11b = monochrome at B000
    jne .out
    and byte [0x0410], 0xEF     ; 11b -> 10b is "clear bit 4, leave bit 5", and
                                ; ONE and does it. Correct only because the
                                ; `cmp al, 0x30 / jne .out` above has already
                                ; proved the pair IS 11b - relax that guard and
                                ; this line stops being equivalent to the
                                ; clear-then-set it replaced. Every other bit
                                ; of 40:10 is untouched, as before.
.out:
    pop ds
    pop ax
    ret

; Apply a desktop mode-6 ink without re-entering the mode or touching VRAM.
; AH=12h/BL=10h leaves BL alone on an original XT BIOS. Probe the physical
; card here: VID_CGA can equally mean a forced VGA or a 64 KB EGA.
; The mode-change and panel frames bank registers. Boot keeps its count in CH.
vid_ink_apply:
    push cx
    mov ax, 0x1200              ; full AX keeps following hot addresses at their XT parity
    mov bl, 0x10
    int 0x10
    mov al, [vid_cgaink]
    cmp bl, 0x10
    jne .planar
    mov dx, 0x3D9
    out dx, al
    jmp short .done
.planar:
    test al, 8                  ; RGBI bit 3 -> 200-line palette bit 4
    jz .reg
    add al, 8
.reg:
    mov bh, al
    mov bl, 15                  ; mode-6 BIOS palettes alias nonzero entries
.alias:                         ; to the same ink. Preserve black and overscan.
    mov ax, 0x1000
    int 0x10
    dec bl
    jnz .alias
.done:
    pop cx
    ret

; -----------------------------------------------------------------------------
; vid_init - the whole boot-time video bring-up: probe, publish, set the mode
;
; in:       -
; out:      as the three below
; clobbers: flags
;
; Idempotent, and deliberately re-run by kmain after the splash already did
; it - but the MODE SET is now skipped while the splash is still on screen.
; It used to run unconditionally, and re-setting a mode that is already set
; is what wiped the loading screen: kmain then spent several more seconds
; mounting A:, reading SYSTEM.CFG and painting the desktop with the user
; looking at a blank screen and a progress bar that had been erased at 100%.
; The splash owns the mode from its first tick until spl_finish, which is the
; line immediately before the first wm_paint_all (SPEC.md 15.3/39.1).
;
; The probe and the publish still re-run, and must: everything between here
; and that paint reads [vid_w]/[vid_h]/[vid_stride] out of them.
; -----------------------------------------------------------------------------
section .boot2                    ; kmain_o's alone (SPEC.md 2.5.3.3), out through
vid_init:                       ; the spw_near door the splash already needs
    BLOBCALL vid_detect
    push bp                     ; BP names the routine to spw_near, and this
                                ; routine clobbers only flags
    BLOBCALL bvs_apply          ; (the blob's own copy: VID_APPLY, below - FAR)
%ifdef DOCK_OPT
    mov bp, dock_geom           ; (BP is banked above for spw_near already)
    call KERNEL_SEG:spw_near    ; ...and the strip where the user put it
                                ; (SPEC.md 30.5). HERE and never from
                                ; vid_apply, which the splash reaches before
                                ; dock.inc has come off the floppy
%endif
    cmp byte [spl_live], 0      ; the splash set THIS mode on its first tick
    jne .keep                   ; and is still drawing on it
    mov bp, vid_setmode
    call KERNEL_SEG:spw_near
.keep:
    pop bp
    retf
; BSPW - the blob's way into a `.text` routine that is aboard on the splash's
; first tick: spw_near, as vid_init and spl_chrome already use it. BP banked.
%macro BSPW 1
    push bp
    mov bp, %1
    call KERNEL_SEG:spw_near
    pop bp
%endmacro
VID_APPLY bvs, BSPW             ; bvs_apply, FAR: the splash and vid_init
                                ; (BLOBCALL) and, on kern_big, the boot's
                                ; vid_switch/vid_disp_init (`.boot3`'s since
                                ; BOOT3-PLAN wave 4, B2CALL). It had a 4-byte
                                ; far door, bvs_apply_f, for those two until
                                ; BOOT3-PLAN 16.17 made the body far itself
section .text

; -----------------------------------------------------------------------------
; gfx_rowbase - byte offset of the first byte of a scan line (SPEC.md 39.3)
;
; in:       AX = y
; out:      AX = offset into the framebuffer
; clobbers: AX, CX, DX, flags. PRESERVES BX - ico_core depends on it.
;
; On VGA bmask and bshift are 0 and this reduces to exactly y * 80, which is
; what every planar path computed inline before.
;
; MEASURED, entry to the caller's return address on MartyPC's cycle counter,
; AX = 100 so the TABLE path is taken, fifteen samples a kernel: the `xchg`
; below took it from 136 to 127 cycles on CGA, 132 to 130 on Hercules and 132
; to 128 on VGA - one byte, and the two sample sets are disjoint on every
; adapter. This routine is on the fixed cost of every drawing call in the
; machine, so a byte here is worth measuring.
;
; Every geometry word is read through CS, not DS - see gfx_nextrow.
; -----------------------------------------------------------------------------
gfx_rowbase:
    cmp ax, [cs:vid_rowmax]     ; ONE guard, not two: [vid_rowmax] is 0 until
    jae gfx_rowbase_calc        ; vid_apply has filled the table, so "there is
    push bx                     ; no table yet" and "this row is past its end"
    xchg ax, bx                 ; are the same compare (SPEC.md 39.3.1). The
    shl bx, 1                   ; xchg is `mov bx, ax` in one byte instead of
                                ; two - AX is overwritten two instructions
                                ; down, so receiving the old BX is harmless,
                                ; and 3 clocks over 1 byte beats 2 over 2 on
                                ; the fetch floor. THIS IS THE FIXED COST OF
                                ; EVERY DRAWING CALL IN THE MACHINE
    mov ax, [ss:bx + vid_rowtab]    ; LOW_SEG - see the table's own note
    pop bx
    ret

; gfx_rowbase_calc - the arithmetic. It fills the table above, it answers for a
; row past its end, and it is what draws before vid_apply has run at all.
gfx_rowbase_calc:
    push bx
    mov bx, ax
    and bx, [cs:vid_bmask]      ; BX = bank number
    mov cl, [cs:vid_bshift]
    shr ax, cl                  ; AX = row within the bank
    mul word [cs:vid_stride]    ; DX:AX; DX is always 0 (86*90 at worst)
    mov cl, 3                   ; ...and BX = bank * 0x2000. `ror` BY 3 IS
    ror bx, cl                  ; `shl` BY 13 for any value that fits in three
    add ax, bx                  ; bits, which the bank does - [vid_bmask] is
                                ; 0, 1 or 3, four banks being the maximum the
                                ; 0x2000 window assertion at the foot of this
                                ; file allows: 3 -> 0x6000, 2 -> 0x4000,
                                ; 1 -> 0x2000, 0 -> 0. This was a four-entry
                                ; TABLE because `shl bx, 13` is 8 clocks plus
                                ; 4 a bit on an 8088 - 60 - and gfx_rowbase is
                                ; on the fixed cost of every drawing call
                                ; (PERFORMANCE.md Part 2). What the table
                                ; refused was the SHIFT, and it never
                                ; considered the ROTATE: 8 + 4*3 = 20 clocks
                                ; over 4 bytes against the lookup's 25 over 7,
                                ; so this is smaller AND faster, under the
                                ; 8088's max(clocks, 4.34 x bytes) fetch floor
                                ; either way. The two CL uses are sequenced,
                                ; not nested
    pop bx
    ret

; -----------------------------------------------------------------------------
; gfx_nextrow - advance a framebuffer pointer to the next scan line
;
; in:       DI = offset of a byte on row y
; out:      DI = the same column on row y+1
; clobbers: DI and flags, NOTHING ELSE. Several callers are inner loops with
;           no spare register, and one is inside the IRQ4 cursor path.
;
; The bank number lives in DI's own high bits, so stepping a bank is a plain
; add and the overflow out of the last bank shows up as a single bit. On VGA
; wrapbit is 0, `test di,0` sets ZF, and the whole thing is `add di,stride`
; with no adapter test on the path at all.
;
; CS OVERRIDES, NOT DS. Two of the callers run with DS pointed somewhere
; else entirely: sw_xfer's save path sets DS to the framebuffer segment for
; its movsb, and its restore path sets DS to the caller's buffer (SAVE_SEG
; for a menu's save-under). Reading the step through DS there fetches
; framebuffer bytes as a scan-line stride. CS is KERNEL_SEG for everything
; in .text - every byte of kernel code, since SPEC.md 33 - so the
; override is always right and costs one byte per reference.
; -----------------------------------------------------------------------------
gfx_nextrow:
    add di, [cs:vid_rowadd]
    test di, [cs:vid_wrapbit]
    jz .r
    add di, [cs:vid_wrapfix]
.r:
    ret

; -----------------------------------------------------------------------------
; gfx_prevrow - the mirror: DI on row y becomes DI on row y-1
;
; in/out/clobbers: exactly gfx_nextrow's, DI and flags and nothing else.
;
; It exists for SPEC.md 5.6.7's resumable walk, which runs in the CALLER's
; direction rather than gfx_line's normalised downward one - a missile trail
; is drawn from the launcher outward and an ABM launches upward, so half of
; them step y the other way. Everything else in this kernel walks down.
;
; The test is on the bank field BEFORE the subtract, which is where this
; differs from its mirror: nextrow can see its own overflow in the result,
; and a borrow out of bank 0 is only visible in the operand. bankmask is
; (nbanks-1) << 13, so it is 0 on VGA and `test di,0` sets ZF - the wrapfix
; there is 0 too, so the whole thing is `sub di,stride` with no adapter test,
; exactly as nextrow is an unconditional add.
; -----------------------------------------------------------------------------
gfx_prevrow:
    test di, [cs:vid_bankmask]  ; already in bank 0? then this step borrows
    jnz .p
    sub di, [cs:vid_wrapfix]    ; ...so undo the wrap nextrow would have added
.p:
    sub di, [cs:vid_rowadd]
    ret

; The banked addressing above only works while a bank's rows cannot reach
; into the next bank's 0x2000 window. Hercules uses 87*90 = 7830 of 8192 and
; CGA 100*80 = 8000, so both hold - but not by much, and a change of stride
; or height would break it silently.
%if (348/4)*90 > 0x2000 || (VID_H_MIN/2)*80 > 0x2000
%error "viddet: intra-bank extent exceeds 0x2000 - gfx_nextrow needs a row counter"
%endif

; -----------------------------------------------------------------------------
; gfx_ink - reduce a 16-colour index to a 1bpp ink (SPEC.md 39.4)
; in:       AL = colour 0..15
; out:      AL = 0x00 black, 0xFF white, 0x01 the 50% dither class
; clobbers: flags. AH IS PRESERVED again since size pass 10 - it was
;           "AX" while the body was `cbw`/`xchg ax, bx`, and every one of the
;           six call sites was checked then and reads only AL after the call
;           (vga12.inc:1140, :1719, :1939, :2137, icons.inc:460, font.inc:884),
;           so narrowing it changes nothing any caller does. BX is still
;           preserved - vga12.inc:2137 depends on that and says so.
;
; PER GLYPH CELL on the 1bpp adapters (font_ink's caller is font_char_bb), so
; it is designed to the 8088's max(clocks, 4.34 x bytes) fetch floor. Size
; pass 3 took the accumulator `and` and `cbw`/`xchg ax, bx` for the index
; (MEASURED on MartyPC, AL = 12, twenty samples: 91 -> 87 cycles on CGA and
; Hercules both, the distributions disjoint). Size pass 10 takes `xlatb`,
; which is the whole lookup in one byte: 11 bytes -> 9, and by the book
; 73 -> 66 clocks of execution under a fetch floor of ~48 -> ~39 - the
; `[bx + disp16]` byte read was 17 clocks and four bytes on its own, xlatb is
; 11 and one, and the 3-byte `mov bx, imm16` it needs costs 4.
; -----------------------------------------------------------------------------
gfx_ink:
    push bx
    mov bx, gfx_inktab
    and al, 15                  ; accumulator form: 2 bytes, not 3
    xlatb                       ; AL = [DS:BX + AL], as `mov al, [bx +
    pop bx                      ; gfx_inktab]` read it - DS is the same
    ret                         ; segment either way

section .text                   ; ...and back, so the next include lands right

; =============================================================================
; WHAT THE SPLASH LEFT BEHIND (SPEC.md 2.9.4)
;
; The loading screen is stage 2's now, so every call it makes into the kernel
; is across a segment. This is that: ONE far door, `call bp` / `retf`, three
; bytes, with BP naming the near `.text` routine - the splash's are vid_setmode
; and gfx_rowbase (vid_apply is the blob's own copy, bvs_apply, now). It was
; three shims of four bytes, one per routine (and
; spw_vid_detect a fourth until SPEC.md 2.5.3.3 put vid_detect in the blob
; with its callers); the loader's side pays the BP load, in `.boot2`,
; which the machine gives back once it is up. `call`/`retf` touch no
; flag. It is
; HERE, at the end of viddet.inc, rather than in kernel.asm's cw_ block for one
; reason: SPL_RESIDENT. The bar cannot move until the routines the first tick
; calls are ABOARD, and the cw_ block is at the end of `.text` - the last
; sector of the image. Here it lands in `.text` sector 4 (0x91F on kern_big,
; 0x83F on kern_small, 0xA0C on kern_mega), and SPL_RESIDENT is DERIVED from
; where the window ends and from [vid_cgamode], whichever is later
; (kernel.asm's foot, the big review's boot-4, BOOT3-PLAN 16.14): 5 sectors
; on kern_big, kern_small and kern_emu, 6 on kern_mega.
; =============================================================================
spw_near:   call bp
            retf

; ...and the THREE BYTES of splash.inc that could not go with it. viddet's mode
; guard, fprog's boot test and vidsel's spl_reset all ask [spl_live] through
; DS, so it lives where DS reaches it. When splash.inc moved into the blob
; (SPEC.md 2.9.4) these stayed, and the window's end below now counts them.
spl_live    db 0
blk_on      db 0                ; blank.inc's: is the desktop off the glass
                                ; right now? TRUE FOR BOTH ANSWERS - a gated
                                ; signal and a running animation are the same
                                ; thing to blk_wake, which is what keeps
                                ; SPEC.md 64.2's whole input rule one test.
                                ; HERE, THE BYTE AFTER [spl_live], so that
                                ; fpg_arm's two refusals - the splash owns the
                                ; screen, the saver or the blanker does - are
                                ; ONE word compare (kernel size pass 12); the
                                ; %if below holds the pair together
%if blk_on - spl_live != 1
  %error "blk_on must be the byte after spl_live - fpg_arm reads them as a word"
%endif

; [spl_busy] IS THE LOADING SCREEN'S ONE LOCK (SPEC.md 15.3.8). It is raised
; around every path that draws while [spl_live] is up, and spl_isr - which
; fires from IRQ0 in the middle of a BIOS disk call - refuses the tick unless
; it is clear, then raises it itself for the duration of its own frame. So the
; same byte is the main line's "I am drawing" and the interrupt's re-entrancy
; lock, and there is one rule rather than two.
;
; It is HERE and not beside the rest of splash.inc's state for spl_live's
; reason and one more: vid_setmode raises it, and that is kernel `.text` which
; cannot reach a `.boot2` byte through DS. What it guards is not the pixels -
; the animation writes its own box and nothing else does - it is the VGA's
; GRAPHICS CONTROLLER. spl_bitmask arms the Bit Mask and restores it, and
; font_run programs the write mode and the Map Mask; an opaque `rep movsb`
; landing between one of those and its restore draws through somebody else's
; mask, which is a defect no emulator run would repeat twice the same way.
spl_busy    db 0

; [spl_quiet] IS THE THIRD, and it is here for spl_busy's second reason
; (SPEC.md 15.3.3.1, 15.3.8.2). It was a `.boot2` byte read `cs:`, which was
; right while spl_paint was its only reader - and then 15.3.8 gave the
; animation to IRQ0, where BOTH handlers are kernel `.text` and `cs:` names
; the KERNEL segment rather than the blob. So the flag stopped reaching the
; only two callers that could still spend the 28.7 ms it exists to refuse:
; spl_stepq raised it, mouse_init's identify window ran, and the interrupt
; drew the spinner straight through it. An 8250 holds ONE byte and a
; 1200-baud 7N1 frame is 7.5 ms, so that is three bytes of the burst 9.4
; exists to capture - a mouse that is on the wire and not detected, which is
; PERFORMANCE.md's input overrun and is invisible in an emulator.
spl_quiet   db 0

; THE WINDOW ENDS HERE, AFTER THE FOUR BYTES THE TICKS STORE AND READ, and not
; at spw_near's retf (the big review's boot-4, BR-153). It sat four bytes
; short for as long as the bytes above lived here: spl_tick and spl_isr write
; [spl_live] and [spl_busy] and read [spl_quiet] on every tick, and SPEC.md
; 2.9.4's rule is that a first-tick store belongs in the head or in the blob,
; never past it - so the label that measures the head covers them now, and
; SPL_RESIDENT (kernel.asm's foot) is derived from it - and from vidsel.inc's
; [vid_cgamode], the one first-tick store past it, whichever ends later
; (BOOT3-PLAN 16.14). What the ticks reach
; FURTHER up `.text` is not measured by any label: tests/unit/t_resident.py
; walks the ticks' code for every DS reference and refuses one past the
; window that tests/tickrefs.txt does not explain.
;
; AN `equ $` AND NOT A `label:`, ON PURPOSE. tools/os88rom.py leaves every
; `.text` DATA word out of the ROM/HMA image's hash, and it finds them off the
; source: a bare label followed by another bare label reads as a pure marker
; (mod_tab_end's shape) and takes the span to the next address. Written as
; `spw_resident_end:` here, with vid_text's label next, it did exactly that and
; dropped vid_text's first 60 bytes of CODE out of the hash. The symbol is the
; same address either way.
spw_resident_end equ $

; (vid_text is HERE, past spw_resident_end, since kernel size pass 17: it is
; not a splash routine - fsx_mode and vid_reboot are its only callers - and
; out here it may bank through kent_bp and leave through the ladder, which
; tests/unit/t_resident.py rightly refuses anywhere inside the window)
; -----------------------------------------------------------------------------
; vid_text - back to a text mode (CMD_REBOOT and fsx's FSXM_TEXT80)
; in:       -
; out:      -
; clobbers: flags
;
; IT NAMES THE CARD NOW, AND int 10h CANNOT (SPEC.md 39.20). Mode 7 is "mono
; text" and on a machine with one mono card that is the same statement as
; "program the MDA" - which is every machine this had until a VGA could sit
; beside a Hercules. A VGA's option ROM takes int 10h over at POST and its
; mode 7 is the VGA's OWN mono text: aperture at B0000, CRTC at 3B4, both
; directly on top of the real Hercules. Two cards driving one address space is
; exactly what vid_setmode leaves 3BFh bit 1 clear to avoid, arrived at from
; the other end.
;
; vid_equip is the fix for the same shape one machine class down and it does
; not reach this one, which is worth reading its header for: on Hercules+CGA
; the flag at 40:10 names the card because an XT ROM's mode set is
; equipment-driven. A VGA BIOS keeps its own state and is not talked out of
; itself by a flag - so the only way to program the mono card on such a
; machine is to program the mono card.
;
; .mono below is that, and it does not call int 10h at all. The blank and the graphics lock-out below stay in front of both
; paths: they are this card's registers either way, and the ROM's mode 7
; reprograms the 6845 with video live otherwise.
; -----------------------------------------------------------------------------
vid_text:
    call kent_bp                ; AX..BP, and ES below: vid_setmode's eight
    push es                     ; (kernel size pass 17, -4: this is not a
                                ; splash routine - fsx_mode and vid_reboot are
                                ; its callers - so the ladder is aboard)
    mov ax, 0x0003              ; the colour arm's mode 3, loaded for BOTH
                                ; arms: the mono one then needs only AL
                                ; (kernel size pass 17, -1), and
                                ; vid_cga_equip keeps AX
    cmp byte [vid_kind], VID_HERC
    jne .colour
    xor al, al                  ; blank before anything else moves, for the
    mov dx, 0x3B8               ; same reason vid_setmode does: the BIOS mode
    out dx, al                  ; 7 set below reprograms the 6845 with video
    mov dl, 0xBF                ; live otherwise. Then lock graphics back out
    out dx, al                  ; (AL is still 0) and let mode 7 re-enable.
    mov al, 0x07                ; the ROM's mode 7 (AH is still 0)...
%ifdef GFX_VGA
    test byte [vid_avail], VID_A_VGA | VID_A_MCGA ; ...unless int 10h would
    jz .go                      ; land on a VGA or an MCGA (SPEC.md 39.35.1)
                                ; (`mov` sets no flag, so the test may follow
                                ; it): then the card is programmed by hand,
                                ; HERE, in line (kernel size pass 17: the
                                ; `jnz .mono / jmp short .go` pair was one
                                ; jump too many)
; THE MONO ARM - put the REAL mono card into 80x25 text, when int 10h cannot (SPEC.md
; 39.20). It was vid_mono_text, a routine of its own in vidsel.inc with this
; one caller, until kernel size pass 16 wrote it in here: the eight pushes
; above already bank everything it spends, so its own six pushes, six pops,
; its CF answer and the caller's test of it went (-20 on kern_big). The one
; case is A VGA IN THE MACHINE: a lone MDA, a lone Hercules or Hercules+CGA has
; an int 10h owned by the motherboard ROM, whose mode 7 IS this card, and takes
; the ROM's path above having had nothing touched. It does NOT update
; 40:49/40:63 - those describe the card int 10h drives, which here is the VGA;
; vid_reboot (vidsel.inc) is where the other card is given something the BIOS
; can honestly print on. The blank and the graphics lock-out above stay in
; front of both paths: they are this card's registers either way.
    mov si, vid_6845t           ; MDA 80x25, cursor off (above)
    call vid_6845_prog
    VSEG ax, VID_HERC_SEG        ; and clear the page, which the ROM's mode set
    mov es, ax                  ; would have done: what is in there is a
    xor di, di                  ; 720x348 graphics desktop, and read as
    mov ax, 0x0720              ; characters it is noise. Space on attribute 7
    mov cx, 2000                ; (DF = 0, SPEC.md 1: no `cld`, kernel size
    rep stosw                   ; pass 17)
    mov dl, 0xB8                ; high-res text, video ON, blink on - IBM's own
                                ; (3B8h: vid_6845_prog leaves DX at 3B4h, and
                                ; rep stosw moves no DX)
    mov al, 0x29                ; mode 7 value, and the last write for the same
    out dx, al                  ; reason vid_setmode's is (39.6): onto a page
    jmp short .out              ; that is already blank - and NO int 10h at
                                ; all
%else
    jmp short .go
%endif
.colour:
    call vid_cga_equip          ; 39.19.4 ONE ROUTINE ALONG: the ROM's mode set
                                ; is EQUIPMENT-driven, so asking for mode 3
                                ; with 40:10 saying mono forces mode 7 and the
                                ; 3B4h CRTC - which retimes the HERCULES for
                                ; 80x25 text over its own graphics framebuffer
                                ; and never touches the colour card at all.
                                ; vid_setmode moved this call above its own
                                ; VID_CGA test for exactly that; this arm is
                                ; reached with a colour [vid_kind] on a MONO
                                ; primary by an fsx bracket on the second
                                ; display (SPEC.md 39.19.4.1), and the flag is
                                ; put back by vid_fsx_leave and not here,
                                ; because SPEC.md 96.33's teletype reads it for
                                ; the length of the bracket. A no-op unless the
                                ; flag says mono, so no colour-primary machine
                                ; can see this
.go:
    int 0x10
.out:
    jmp kret_es                 ; the ladder's ES rung: the same eight pops
                                ; vid_setmode makes for itself
