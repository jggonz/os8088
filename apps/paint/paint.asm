; =============================================================================
; os8088 - apps/paint/paint.asm
;
; PAINT, the seventh shipped package: a bitmap editor with eight tools, a
; 4bpp offscreen canvas, one-level undo/redo, an internal clipboard and
; BMP load/save through the Standard File dialog (SPEC.md 38). It runs on
; all three adapters (SPEC.md 39) and needs no kernel change of any kind -
; every pixel it puts on screen goes through the published gfx_* slots.
;
; THE CANVAS LIVES OUTSIDE THE PACKAGE REGION. A 448x280 image at 4bpp is
; 62,720 bytes against a 19.5KB region (SPEC.md 20.1), so the pixels cannot
; be here. They come from the claim heap (SPEC.md 50): one contiguous block
; asked for at startup and carved into four - canvas, undo image, clipboard,
; scratch - with the sizes tiered off OSAPI_MEM_AVAIL, so a small machine
; gives up features one at a time and finally gets a notice window instead of
; a canvas. See the block above PT_GIF_MAX_KB below for what this used to be
; and why none of it is a fixed address any more.
;
; PERFORMANCE. Two decisions carry the whole app:
;
;  * The canvas is 4bpp packed, high nibble = the left pixel, rows stored
;    BOTTOM-UP behind a 118-byte BMP header - i.e. the canvas IS a
;    BITMAPINFOHEADER DIB. Saving is therefore one OSAPI_FILE_WRITE of the
;    canvas claim with no staging pass and no copy - and since the write
;    walks its source by SEGMENT (SPEC.md 18.4.1), one call whatever the
;    picture's size.
;    Bottom-up costs nothing: pt_rowtab maps canvas y to a byte offset once
;    at startup and every access is a table lookup.
;  * Nothing ever repaints more of the screen than it changed. A brush
;    stroke emits only the pixels the dab uncovered (pt_seg walks the line
;    and draws the leading edge - one gfx_fill per step, never a redab), a
;    flood fill emits its own spans as it finds them, and a rectangle is one
;    gfx_fill. The run-coalescing blit (pt_blit) exists for the paths that
;    genuinely need the whole canvas - W_PAINT, undo, paste, load - and uses
;    `repe scasb` over the packed bytes, so a flat region costs ~7 cycles a
;    pixel and one gfx_hline a run.
;
; Window callbacks run with the gfx lock HELD (SPEC.md 11). The three
; tracking loops here - brush, rubber band, marquee - therefore follow
; ui_drag's discipline in reverse (SPEC.md 13): they draw, RELEASE the lock
; so gfx_unlock's flush pushes the work to VRAM (a package's gfx_* calls go
; drawn under a held lock, so without the
; release a stroke would be invisible until the button came up), yield, then
; re-take it. They exit with the lock held, as the contract requires.
;
; BP is used as a plain value register only, never dereferenced: SS != DS
; for packages (SPEC.md 20.5).
; =============================================================================

%include "os88api.inc"

; -----------------------------------------------------------------------------
; APP_SMALL - THE SMALL-APPS BUILD OF THIS PACKAGE (SPEC.md 42.22)
;
; `make smallapps` passes -DAPP_SMALL and the features below compile out; the
; ordinary build defines none of it and is byte-for-byte what it was. Note Pad
; (SPEC.md 27.16) is the pattern and the rules there apply unchanged - one
; package built twice, never a second ABI, and the small arm runs on kern_big
; too.
;
; WHAT IS DIFFERENT HERE, and it is worth saying plainly: Paint's HEAP side
; already degrades on its own. pt_geom takes four independently refusable
; claims - scratch, canvas, undo image, clipboard (SPEC.md 42.6) - so a small
; machine already loses undo, then the clipboard, then the canvas itself, and
; finally gets a notice window. None of that needed a build flag and none of
; it is touched here.
;
; What does NOT degrade is the RESIDENT cost: image + bss is one claim taken
; before a line of pt_geom runs, and at 25,894 + 5,458 = 31,352 bytes it is
; larger than the whole heap kern_small leaves on a 128KB machine (~36.5KB).
; So Paint there does not run badly - it does not LOAD. Everything below is
; aimed at that one number, and the tiering above is left alone.
;
; IT ALREADY CROSSES THE LINE, which was not the expectation when this was
; written. On an os8088_5150_gla_128k under kern_small the FULL package
; answers ld_status = 5 (LD_ENOMEM) and never opens a window; this one loads,
; gets its menu bar, and shows SPEC.md 42.6's `Not enough memory` notice -
; the tier that exists for exactly this machine and that the floor machine
; could not reach before. What is still out of reach is a CANVAS: funding one
; needs kern_small to come down further, so full-size pictures are not
; expected of this arm yet.
;
; **AT THE TOP** because these are PREPROCESSOR tests answered in file order
; and the blocks they guard start ~1,000 lines below (apps/notepad/notepad.asm
; carries the same note for the same trap).
;
;   PTF_GIF    the GIF codec, both directions (SPEC.md 42.14) - the largest
;              single feature here, and it takes pt_line_get with it because
;              the encoder is that routine's only caller. BMP is untouched:
;              it is the format the Standard File dialog defaults to and the
;              one another machine can read back
;   PTF_ABOUT  Paint's own About card (SPEC.md 12.2)
;   PTF_FSX    the full-screen surface (SPEC.md 42.7) and the View menu
;   PTF_UNDO   undo/redo (SPEC.md 42.8.6) - and the CLAIM it runs on, which is
;              a second copy of the canvas
;   PTF_CLIP   Cut, Copy and Paste, their clipboard claim, and the SELECTION
;              TOOL, which exists to feed them and has no other use
;
; PTF_UNDO and PTF_CLIP are pass 2 (SPEC.md 42.22.1) and they are a different
; argument from the three above. Those are features a small machine merely
; does without; these two are features it can never FUND. Paint's heap side
; already tiers - pt_alloc_undo and pt_alloc_clip each refuse on their own and
; each refusal costs exactly what it funds - so on the floor machine the undo
; image and the clipboard were never claimed in the first place. What was
; still being paid for was the CODE THAT ASKS: ~1,781 bytes of routines, their
; call sites, the undo mask's PT_CH_MAX bytes of .bss (a heap claim's now,
; SPEC.md 42.6.7), and four greyed menu items
; whose only job is to explain a refusal that no longer needs explaining.
;
; So this is not "drop a feature to save space". It is dropping the machinery
; for a feature the arm could not have had, and the greying goes with it: an
; item that is permanently `(NoRam)` is not SPEC.md 47's "grey a fact" - it is
; a fact that never changes, which is a menu item that should not be there.
;
; EDIT > CLEAR GOES TOO, and it is a DEPENDENCY rather than a decision:
; pt_sel_clear whites out the SELECTION, not the canvas, and answers CF = 1
; when nothing is selected. With the marquee gone it is an inert item - and
; Undo, Cut, Copy, Paste and Clear being all of the Edit menu, the MENU goes.
; File > New is what blanks a canvas on either build.
;
; KEPT ON PURPOSE: every drawing tool but the marquee, the palette, BMP load
; and save, flood fill, filled shapes, the text tool, and SPEC.md 42.16's
; "Save changes to X?" alert - that last one is data safety and is never a
; size decision, which is Note Pad's rule (27.16.2) and holds here.
; -----------------------------------------------------------------------------
%ifndef APP_SMALL
%define PTF_GIF
%define PTF_ABOUT
%define PTF_FSX
%define PTF_UNDO
%define PTF_CLIP
%endif

; ...and the Edit MENU, which is the two of them together: every item in it is
; one or the other, so it is the menu that goes rather than items being
; removed from it. Derived rather than declared, so a build that keeps just
; one of the pair still gets a menu with the surviving items in it.
%ifdef PTF_UNDO
%define PTF_EDIT
%elifdef PTF_CLIP
%define PTF_EDIT
%endif

; ...and pt_gate, the "is this feature funded on this machine?" test. Its
; callers are the three clipboard commands and GIF save, so with both of those
; gone it is dead code - AND a trap, because with nothing left to test it falls
; into pt_msg_show with SI holding whatever the caller had.
%ifdef PTF_CLIP
%define PTF_GATE
%elifdef PTF_GIF
%define PTF_GATE
%endif

; ...and PT_ONEBIT, which is not a feature at all: it is a FACT about the small
; arm that the code used to ask at run time. That arm is always one bit
; (SPEC.md 42.23.6: pt_geom and pt_fmtpick both say so and nothing else ever
; writes [pt_1bpp]), so [pt_1bpp] is 1 and [pt_planar] is 0 from pt_geom on,
; and every packed and planar arm behind those two bytes is code no small
; build can reach. With it defined those arms are not assembled and the tests
; that chose them are gone with them (SPEC.md 42.22.3). Derived, never set by
; hand: it follows APP_SMALL and nothing else.
%ifdef APP_SMALL
%define PT_ONEBIT
%endif

; The menu NUMBERS, counted the way the tool numbers below are and for the
; same reason: pt_oncmd is handed a (menu, item) pair as an INDEX, so a menu
; that compiles out shifts every menu after it. Written out, that is two lists
; to keep in step - the OS88_MENU declarations and pt_oncmd's compares - and
; the failure is silent: Draw's items arrive at the View arm.
%assign PT_MN 0
%macro PTMENU 1
%1 equ PT_MN
%assign PT_MN PT_MN + 1
%endmacro
    PTMENU PT_MENU_FILE
%ifdef PTF_EDIT
    PTMENU PT_MENU_EDIT
%endif
    PTMENU PT_MENU_DRAW
%ifdef PTF_FSX
    PTMENU PT_MENU_VIEW
%endif

    OS88_HEADER 'PAINT', pt_entry, 1, OS88_HIGH | OS88_HIGHMEM
                                    ; ...and its CLAIMS may be above 1MB too
                                    ; (KERN-MEGA-PLAN 14.13). Under kern_mega's
                                    ; protected mode EVERY claim is an LDT
                                    ; selector (KERN-MEGA-MEMORY-PLAN MC7): one
                                    ; of 64KB or less is addressed flat, and a
                                    ; bigger canvas through 32KB-spaced SEG_SUB
                                    ; windows - pt_layout's .win, pt_orowset,
                                    ; pt_srowset, pt_uwinof

; --- embedded 16x16 icon (SPEC.md 20.2, flags bit 0) ---------------------------
; A painter's palette: the thumb notch bottom-left, four dabs of paint. The
; mask is the silhouette dilated and span-filled, so the glyph sits on a
; solid white underlay the way the built-in icons do.
;
;   data                          mask
;   ....########....              .##############.
;   ..##........##..              ################
;   .#....##......#.              ################
;   #.....##.......#              ################
;   #..............#              ################
;   #...##....##...#              ################
;   #...##....##...#              ################
;   #..............#              ################
;   #.....##.......#              ################
;   .#....##......#.              ################
;   .#...........##.              ################
;   ..#........##...              ################
;   ..#.....###.....              .#############..
;   ..#...##........              .###########....
;   ..#####.........              .########.......
;   ................              .#######........
    OS88_ICON16
    dw 0x7FFE                       ; 16 mask rows (white underlay)
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0x7FFC
    dw 0x7FF0
    dw 0x7F80
    dw 0x7F00
    dw 0x0FF0                       ; 16 data rows (black pixels)
    dw 0x300C
    dw 0x4302
    dw 0x8301
    dw 0x8001
    dw 0x8C31
    dw 0x8C31
    dw 0x8001
    dw 0x8301
    dw 0x4302
    dw 0x4006
    dw 0x2018
    dw 0x20E0
    dw 0x2300
    dw 0x3E00
    dw 0x0000
    OS88_ICON16_END

; --- the memory we CLAIM from the kernel (SPEC.md 50) ---------------------------
; One contiguous block, asked for at startup and carved into four: canvas,
; undo image, clipboard, scratch. Nothing here is a fixed address any more -
; the kernel owns the map and hands us a segment, which is the whole of what
; docs/plans/completed/PAINT-NOTES.md asked for. What used to be here instead: two hard-coded
; bases (0x66000, or the back buffer's own segment when the kernel could
; never arm one),
; a mirror of the kernel's DB_MIN_KB policy constant to choose between them,
; and a magic-word claim record so two Paints could not silently share one
; canvas. All three are gone: OSAPI_MEM_CLAIM cannot hand the same paragraph
; to two instances, so two Paints now simply both run.
PT_GIF_MAX_KB equ 64            ; the GIF encoder's transient claim, KB: its
                                ; write cursor pt_gout is a 16-bit offset into
                                ; one segment, so more would be unreachable
PT_STAGE_MAX equ 192            ; the load's transient staging claim, KB. A
                                ; picture bigger than this is not one this
                                ; app can hold anyway - a full 640x480 4bpp
                                ; canvas is 154KB with its header - and the
                                ; cap keeps one Open from taking the whole
                                ; heap on a big machine (SPEC.md 42.6)
; --- the flood-fill span stack, and the THREE sizes it comes in (SPEC 42.6.2)
; PT_SC_KB is what a FULL stack needs and nothing more: PT_FSTK_MAX entries of
; eight bytes plus PT_SC_STACK's header is 8,208, and this was 12KB - 46% slack
; nobody was using. The assert below is what keeps the two in step.
;
; The smaller two are what a machine that cannot fund the full one gets, and
; the degradation is GRACEFUL by construction: pt_fpush answers an overflow by
; setting [pt_fovf] and stopping, so a short stack fills a complex region
; PARTIALLY rather than scribbling past itself. What it costs is the fill's
; REACH, not its correctness - and not its speed, which is the same per span.
PT_SC_KB    equ 9                   ; scratch (the flood-fill stack), taken off
                                    ; the TOP of the block
PT_SC_MID   equ 4                   ; ...and the two it degrades to
PT_SC_MIN   equ 2
; ...and what the SMALLEST canvas costs, in KB, which is what pt_growmax
; refuses to hold the stack back out of: PT_CW_MIN x PT_CH_MIN at 4bpp.
PT_MIN_KB   equ 1
PT_CLIPMINP equ 256                 ; the clipboard's floor, in paragraphs. It
                                    ; was 1024 - 16KB - and that was the GIF
                                    ; codec's requirement, not the
                                    ; clipboard's; the tables have their own
                                    ; claim now, so a machine that can spare
                                    ; only a little gets a small clipboard
                                    ; instead of none. NOTHING IS CLAIMED AT
                                    ; IT any more (SPEC.md 42.6.6): it is the
                                    ; free run Cut/Copy/Paste are offered on,
                                    ; and a Copy claims what it holds
PT_SHRINKP  equ 64                  ; SPEC.md 42.24: the small arm hands a
                                    ; canvas claim's SLACK back on a load, and
                                    ; this is the least slack worth the churn -
                                    ; 1 KB. Below it the regrow costs a free
                                    ; tail nothing can use and a hole the next
                                    ; grow has to step over
PT_MINP     equ 2000                ; ...and a canvas under 32,000 bytes
                                    ; (320x200) is not worth starting
PT_WANT_KB  equ 318                 ; the hard ceiling: two canvases at the
                                    ; 736x464 row-table limit, the clipboard
                                    ; floor and the scratch. pt_geom asks for
                                    ; far less than this in practice - see
                                    ; pt_want - and this only stops the
                                    ; arithmetic there running away
PT_SC_STACK equ 16                  ; flood-fill span stack starts here
PT_FSTK_MAX equ 1024                ; entries of 8 bytes (y, x1, x2, dy)
%if PT_SC_KB * 1024 < PT_FSTK_MAX * 8 + PT_SC_STACK
  %error "PT_SC_KB no longer holds PT_FSTK_MAX spans - one of the two moved"
%endif

; --- the GIF codec's work areas (SPEC.md 42) ---------------------------------
; The LZW tables have their own claim, taken for the length of one GIF and
; handed straight back (pt_alloc_lzw / pt_free_lzw). They used to BORROW the
; clipboard, which is why PT_CLIPMINP had a floor big enough to hold them -
; a legacy of the days before a package could ask the kernel for memory at
; all (SPEC.md 50.3). Borrowing cost more than it saved: it tied Save Gif to
; whether a clipboard happened to be funded, and it kept 16KB reserved in
; every clipboard on every machine for a codec that is idle almost always.
PT_GD_PREF  equ 0                   ; read: prefix[4096] words
PT_GD_SUFF  equ 8192                ; read: suffix[4096] bytes
PT_GD_STK   equ 12288               ; read: the output stack, 4096 bytes
PT_GD_END   equ 16384
PT_GDIM_MAX equ 4096                ; a GIF bigger than this in either axis is
                                    ; refused, not decoded row by row to nowhere
PT_LZW_KB   equ 16                  ; the claim both directions run in
%if PT_GD_END > PT_LZW_KB * 1024
%error "the GIF read tables no longer fit PT_LZW_KB"
%endif

; --- canvas geometry -----------------------------------------------------------
; The width is fixed on every adapter: the narrowest screen os8088 drives is
; 640 (SPEC.md 39), and 448 + the palette + the frame fits there. Only the
; HEIGHT varies, because the desktop between the menu bar and the dock does
; (436 / 300 / 152 rows on VGA / Hercules / CGA), and pt_entry derives it
; from the live geometry rather than from a constant.
PT_CW_DEF   equ 448                 ; the canvas a fresh Paint starts with...
PT_CH_DEF   equ 280                 ; ...clamped to the screen and to memory
; THE CANVAS CEILING IS THE SAME ON BOTH ARMS (SPEC.md 42.22.5). The small
; build used to drop it to the default canvas, 448x280, to save 1,256 bytes of
; bss - and since a fresh Paint OPENS at the default, every grow was clamped
; back to the size it already had: the grow box and the size boxes stayed,
; and every resize they asked for was refused with no message, because a
; clamp is not a refusal pt_sizeask knows how to report. Since SPEC.md 42.6.7
; the ceiling costs no bss by HEIGHT at all - the row table, the inked table
; and the undo mask are one heap claim sized to the rows there are - and the
; width costs pt_line alone. The heap is the bound on a canvas anyway: pt_fit
; still shrinks every request to what memory will fund.
PT_CW_MAX   equ 736                 ; row-table sizing: the widest screen
PT_CH_MAX   equ 464                 ; os8088 drives is 720, the tallest 480
PT_IBSH     equ 4                   ; SPEC.md 42.18: the inked table's band is
PT_IBH      equ 1 << PT_IBSH        ; 16 rows, so a row's band is y >> 4
PT_WMAX     equ 8                   ; kern_mega's 32KB windows over a canvas
%if ((PT_CH_MAX * ((PT_CW_MAX + 7) / 8) * 4 + 118) >> 15) >= PT_WMAX
%error "the biggest canvas needs more than PT_WMAX windows (pt_layout .win)"
%endif
PT_IDLESPIN equ 32                  ; SPEC.md 42.8.1: consecutive no-movement
                                    ; polls the stroke loop spends on a YIELD
                                    ; before it goes back to sleeping a whole
                                    ; tick. One turn is about one task switch
                                    ; (693 us on the target), so 32 covers a
                                    ; 1200-baud report gap (~25 ms) twice over
                                    ; and a hand that has really stopped is
                                    ; back on the tick inside 25 ms.
PT_BMPHDR   equ 118                 ; 14 + 40 + 16*4: the DIB in front of row 0
PT_BMPHDR1  equ 62                  ; ...and 14 + 40 + 2*4 when the canvas is
                                    ; ONE BIT a pixel (SPEC.md 42.23). Neither
                                    ; is a constant to the code any more - the
                                    ; live figure is [pt_hdrsz] - but both are
                                    ; multiples of 2 and PT_BMPHDR1 is the one
                                    ; that must stay so, because pt_bmp_hdr
                                    ; copies its template with `rep movsw`
; --- THE THREE INK CLASSES ARE THE KERNEL'S (SPEC.md 39.4, 42.23.1)
; The tables live at the foot of this file - pt_cls16, pt_bitEO and pt_bitOE -
; and every one of them is DERIVED from kernel/viddet.inc's `gfx_inktab`, the
; one place in the system that says what each of the sixteen looks like on a
; screen with two. tests/unit/t_inktab.py re-derives all four 16-byte halves
; and fails the build if any drifts.
;
; **THE FIRST VERSION WAS A GUESS AND THE GUESS WAS WRONG.** It was one word,
; `PT_LIT16` = colours 7..15 white, on the reasoning that the bright half
; lights up. gfx_inktab says otherwise: SIX of them - light grey, dark grey,
; light blue, light green, light cyan and light magenta - are the 50% DITHER
; class, and only light red, yellow and white are solid. So a canvas of one
; bit stored six colours as flat white that every 1bpp screen in the system
; draws as a checkerboard, which is the one thing 42.23 is not allowed to do:
; the canvas is what the screen shows.

; --- content layout (all content-relative; SPEC.md 11's content rect) ----------
PT_BW       equ 20                  ; tool / swatch button side, pixels
PT_PAL_X0   equ 1                   ; tool palette, left column
PT_PAL_X1   equ 22                  ; ...and right column
PT_PAL_Y0   equ 1                   ; first button row
PT_PAL_DY   equ 21                  ; button pitch
PT_PAL_W    equ PT_PAL_X1 + PT_BW   ; ...and the two of them end to end: the
                                    ; width of SPEC.md 42.26.1's composed
                                    ; band, 42, which gfx_blit1 takes off the
                                    ; byte grid since SPEC.md 5.4.2.5 - so the
                                    ; divider at PT_DIVX and the bed right of
                                    ; the buttons stay their own drawers'
PT_TOOLW    equ 43                  ; the tool column: its bed, the beds the
                                    ; dimension and size text are erased on,
                                    ; and Apply's width are all this
PT_CV_X     equ 48                  ; canvas left edge - A MULTIPLE OF 8, and
                                    ; that is SPEC.md 42.13's whole alignment
                                    ; story. 11.94 already snaps a window so
                                    ; its content origin is a multiple of 8
                                    ; (it is the default; WF_NOSNAP is the
                                    ; opt-out and this window does not take
                                    ; it), so an inset that is one too puts the
                                    ; canvas on the byte grid for good - which
                                    ; is what 5.4.3 refuses without. It was 44,
                                    ; and 44 put every canvas four pixels into
                                    ; a byte. The four pixels went to the
                                    ; divider, which moved with it: PT_DIVX
                                    ; is PT_CV_X - 1, so the black column
                                    ; still sits hard against the canvas and
                                    ; pt_fsbed's white bed reaches it. It was
                                    ; PT_TOOLW for one release and those four
                                    ; pixels belonged to nothing - under
                                    ; WF_OWNBG (SPEC.md 11.90.1) the kernel
                                    ; fills no content, so what showed there
                                    ; was a black stripe down the left of
                                    ; every picture
PT_DIVX     equ PT_CV_X - 1         ; the black vline between palette and canvas
PT_STRIP_H  equ 22                  ; bottom strip: colours, widths, toggles
PT_CHROME_H equ PT_STRIP_H + 1 + 19 ; canvas height -> frame height (the +1 is
                                    ; the separator row, the 19 is TITLE_H+1)
PT_CHROME_W equ PT_CV_X + 2         ; canvas width  -> frame width
PT_WIN_Y    equ MBAR_H + 4          ; frame top

; The smallest canvas there is, and it is the KERNEL's number rather than one
; of ours: wm_resize and ui_grow both clamp a frame at WMIN_W x WMIN_H
; (SPEC.md 11.1) and neither tells the app they did it, so a floor of our own
; below theirs is a canvas the window can never be - Paint drawing [pt_ch]
; rows inside a content box the kernel made taller, and a strip of stale
; white under the picture that nothing owns. Derived, so the two cannot drift.
;
; It REPLACED a floor of PT_SZ_END - "tall enough to still show the size
; boxes" - and SPEC.md 42.9 is why that went: it was a minimum window size
; imposed to keep a control reachable, and it made every picture shorter than
; 128 rows open at the wrong size on every adapter. The controls degrade on
; their own (pt_szon, pt_draw_dims, pt_draw_pal all draw what fits), and the
; grow box is the kernel's, on the frame, at every size the kernel allows.
PT_CW_MIN   equ WMIN_W - PT_CHROME_W    ; 50
PT_CH_MIN   equ WMIN_H - PT_CHROME_H    ; 22
PT_GROW     equ 15                  ; the grow box owns the content's last 13
                                    ; columns and rows (SPEC.md 11) - which is
                                    ; inside the strip, so the strip's
                                    ; right-hand controls stop short of it

; strip contents, content-relative x (the strip's own top is [pt_stripy])
PT_TH_X     equ 2                   ; four thickness buttons, pitch 21
PT_TH_DX    equ 21
PT_CUR_X    equ 90                  ; current-colour well
PT_SW_X     equ 116                 ; colour swatches: the design pitch, and
PT_SW_DX    equ 21                  ; the tightest one still worth aiming at.
PT_SW_MIN   equ 11                  ; The live pitch is [pt_swdx] (SPEC.md 42)
PT_BTN_W16  equ 16                  ; the two toggles are right-anchored, so
                                    ; their x is [pt_filx] / [pt_fntx]

; --- tools ---------------------------------------------------------------------
; COUNTED, not written out: the marquee goes with PTF_CLIP (SPEC.md 42.22.1)
; and the palette must close up behind it rather than leave a hole. Every
; number below - and pt_ic_tab's order, and PT_NTOOL - then follows from one
; list, so the two cannot disagree.
%assign PT_TN 0
%macro PTTOOL 1
%1 equ PT_TN
%assign PT_TN PT_TN + 1
%endmacro
    PTTOOL PT_T_PENCIL
    PTTOOL PT_T_ERASER
    PTTOOL PT_T_DROP
    PTTOOL PT_T_RECT
    PTTOOL PT_T_OVAL
%ifdef PTF_CLIP
    PTTOOL PT_T_SEL
%endif
    PTTOOL PT_T_FILL
    PTTOOL PT_T_TEXT
PT_NTOOL    equ PT_TN

; --- modes: anything but PT_M_LIVE draws a notice and eats every input ---------
PT_M_LIVE   equ 0
PT_M_NOMEM  equ 1                   ; the heap cannot fund a minimum canvas
PT_M_SMALL  equ 2                   ; the desktop cannot hold a usable canvas

PT_SPMAX    equ 96                  ; SPEC.md 42.8.9: rows one chord's span
                                    ; list holds - 384 bytes, and as many again
                                    ; for the walk record. A chord taller than
                                    ; this draws as it always did, which is the
                                    ; right answer: the list exists to beat a
                                    ; redraw, not to be the only path
PT_BNKMAX   equ 64                  ; SPEC.md 42.8.8: stroke samples banked
                                    ; before the canvas is made to catch up.
                                    ; 256 bytes. It does not need to be deep,
                                    ; because 42.8.8.1 pays the bank down in
                                    ; the idle turns as it is filled - and a
                                    ; hand that outruns that overflows into
                                    ; one-sample flushes, which IS the
                                    ; undeferred cost and is the right way to
                                    ; degrade
PT_NAMEMAX  equ 12                  ; 8 + '.' + 3, as SPEC.md 38.6 hands it over
PT_QMAX     equ 32                  ; SPEC.md 42.16's question: 16 + 12 + '?'
                                    ; + NUL = 30. A literal and not
                                    ; OS88UI_AMAX + 1, because the bss block
                                    ; is declared ABOVE the %include that
                                    ; defines that constant - and 30 is inside
                                    ; the 34 characters the alert draws before
                                    ; its window clips

; -----------------------------------------------------------------------------
; pt_entry - package entry point (SPEC.md 20.2)
; in:  DS=ES=KERNEL_SEG, IF=1, gfx lock NOT held
; out: BX = window ptr, CF clear (CF set = abort, propagated from wm_create)
;
; Order is load-bearing. The geometry probe decides the window size, so it
; runs before wm_create - a template sized here never meets wm_fit's clamp
; (SPEC.md 39.7), and [pt_ch] is still re-derived from the record afterwards
; because the record, not the template, is the truth. The RAM check runs
; before the duplicate check, because the duplicate check READS the claim
; record and there is no claim record on a machine that has no such memory.
; The claim itself waits until wm_create has given us the window pointer it
; has to publish.
;
; The loader shows the window after we return, so nothing here draws.
;
; A DOCUMENT WE WERE LAUNCHED TO OPEN IS READ HERE, BEFORE wm_create, AND
; SPEC.md 42.11 IS WHY. It used to be read from the first W_PAINT, and that
; is a paint the kernel has already drawn a frame for: the picture's size
; arrives too late to be the window's, pt_wfollow's [pt_wchg] had no caller
; to spend it on that path, and pt_track - which runs a few instructions
; later and exists to follow a GROW BOX - then dragged the canvas back out to
; the window it did not fit. A 466x110 logo opened as 466x258. Loaded here
; the size is simply the template's, and there is no resize at all.
;
; Nothing in the load draws: the decoders write the canvas claim
; (pt_line_put, "canvas only, no screen"), pt_caret_hide and pt_marq_hide are
; gated on flags a fresh bss holds at 0, and the outcome is a TOAST, which
; SPEC.md 59 stages when the lock is not held. The file API is legal here -
; the entry proc runs on the UI task and the loader's own image read, with no
; lock held either, is a few hundred instructions behind us.
; -----------------------------------------------------------------------------
pt_entry:
    mov byte [pt_fscale], 1         ; the bss arrives zeroed, and zero is not a
    mov byte [pt_ethick], 1         ; text scale; the eraser starts at 16px
                                    ; against the pencil's 1px, which is what
                                    ; "much thicker by default" means here
%ifdef PTF_GIF
    mov byte [pt_sfmt], 1           ; ...AND A NEW CANVAS IS A GIF (SPEC.md
                                    ; 42.16.1): the four menu verbs each name
%endif                              ; their own format, so this decides only
                                    ; the DEFAULT - the name Save As offers.
                                    ; With no encoder the bss zero is right:
                                    ; a new canvas is a BMP (SPEC.md 42.22)
                                    ; when there is none, and what 42.16's
                                    ; close question writes. The test picture
                                    ; is 1,285 bytes as a GIF against 62,838
                                    ; as a BMP, on a disk with 354 clusters
    call pt_geom                    ; screen limits, the memory claim, canvas
    call pt_arg                     ; were we launched to open a picture?
    cmp byte [pt_mode], PT_M_LIVE   ; a machine that cannot fund a canvas has
    jne .make                       ; nothing to decode into
    call pt_canvas_init             ; the canvas to decode INTO - the header
    call pt_font_init               ; and the white, before anything fills it
                                    ; NO pt_argload HERE. It ran here between
                                    ; SPEC.md 42.11 and 54.10, so a picture
                                    ; double-clicked on the desktop was decoded
                                    ; before this app had a window at all - a
                                    ; floppy read, a decode and several seconds
                                    ; of a frozen screen with nothing on it to
                                    ; say what was happening. pt_onwake spends
                                    ; it now, after the window is drawn
.make:
    ; NOTHING HERE IS KEPT FOR THE LOADER BUT BX (SPEC.md 20.2: it returns BX =
    ; the window and a CF it is TOLD, and SI was an input already spent by
    ; pt_arg above), so the calls below take AX and SI as they come rather
    ; than bracketing each one (apps size pass 2)
    mov si, pt_tpl
    call OSAPI_WM_CREATE            ; BX = window ptr, CF on table full
    jc .out                         ; no window: nothing to flag, nothing to
                                    ; claim - the region stays untouched
    mov [pt_win], bx
    ; OUR REGION MAY MOVE (SPEC.md 66.6.1). Here, where the window
    ; exists, and not beside any worker's declaration: a package with
    ; NO worker is the case that moves most easily, and putting it at
    ; the spawn left exactly those runs declaring nothing - measured,
    ; by the row that reads MC_RLOC back out of the kernel's own table.
    OS88_REGION_MOVABLE_NOKEEP pt_wait.nowait   ; (a lone `ret`)
%ifdef PTF_FSX
    OS88_ALTENTER_ARM               ; SPEC.md 11.2.1.1: nothing tracks a
                                    ; scancode until something asks, and both
                                    ; halves of the chord ride on that map
%endif
    call pt_sucache                 ; (no flags to keep across it or the next:
                                    ; the proc SAYS its CF at the bottom)
    cmp byte [pt_mode], PT_M_LIVE
    jne .menus
    mov ax, WFB_SIZABLE * 256 + 1   ; resizable: the canvas IS the content, so
    call OSAPI_WM_FLAG              ; dragging the grow box sizes the picture.
                                    ; It used to be conditional on there being
                                    ; an undo image to stage the old picture
                                    ; in; pt_resize copies block to block now
                                    ; and needs no staging area at all
    mov word [pt_wcls + WC_ONSIZE], pt_onsize    ; ...and the kernel asks us
                                    ; before it commits one (SPEC.md 11.1) -
                                    ; a slot of our own class, written here
                                    ; because only a LIVE Paint has a canvas
                                    ; to negotiate (SPEC.md 11.104)
%ifdef PTF_ABOUT
    mov word [pt_wcls + WC_ABOUT], pt_about      ; 'About Paint' under our
%endif                              ; name in the bar (SPEC.md 12.2)
                                    ; LIVE only - see pt_about
    call pt_menufix                 ; and the menus say what is unavailable                      ; a notice window gets the menu bar too,
                                    ; so its name shows and File/Edit are
                                    ; visibly inert rather than absent
.menus:
    mov si, pt_menus                ; BX is still the window (SPEC.md 20.3:
    call OSAPI_MENU_SET             ; menu_win_set preserves flags too)
    clc                             ; ...WHICH IS WHY THIS IS HERE (SPEC.md
                                    ; 42.6.4). Every path from wm_create's
                                    ; `jc .out` down is a SUCCESS, and the only
                                    ; CF the loader may see is that one - but
                                    ; menu_set preserving flags means whatever
                                    ; pt_menufix left rides out of this proc,
                                    ; and pt_menufix ends on a `cmp` against
                                    ; PT_LZW_KB. Say the answer instead of
                                    ; inheriting it
.out:
    ret

; -----------------------------------------------------------------------------
; pt_geom - the screen's limits, the memory claims, and the first canvas
; in:  nothing
; out: pt_tpl patched; [pt_cwmax]/[pt_chmax] = the biggest canvas this SCREEN
;      can show; [pt_smaxp] = what the canvas CLAIM holds, in paragraphs; the
;      four claim segments; [pt_cw]/[pt_ch] = the starting canvas;
;      [pt_mode] = PT_M_NOMEM or PT_M_SMALL when a bound cannot be met
;
; The screen bound comes from OSAPI_VIDEO (SPEC.md 39.2): the window sits at
; PT_WIN_Y and may reach the row the dock owns.
;
; **FOUR separate claims, sized for the canvas we are about to show** - not
; one block sized for the biggest canvas the screen could ever show. The
; difference is the whole memory story: a package may hold several claims
; (SPEC.md 50.2) and the kernel frees all of them at teardown, so there is no
; reason to reserve the maximum up front. What made the old version do it was
; that pt_resize staged the old picture in the undo image, which therefore had
; to be big enough for any canvas that could ever be adopted - and the bases
; had to be fixed for the staging to be safe. pt_resize re-claims now, so
; both constraints are gone and a fresh 448x280 Paint holds about 150KB on a
; 640KB machine instead of 260KB.
; -----------------------------------------------------------------------------
; pt_screen - EVERY FACT THIS PROGRAM TAKES FROM THE ADAPTER, in one place
; out: [pt_scrw]/[pt_scrh]/[pt_dockr]/[pt_mono]/[pt_ncol] and the canvas maxima
;      [pt_cwmax]/[pt_chmax]; AX = pt_cwmax, CX = pt_chmax on the way out, for
;      pt_geom which carries on from here. Clobbers AX, BX, CX, DX.
;
; **IT IS SPLIT OUT BECAUSE IT HAS TO BE RE-RUNNABLE and the rest of pt_geom
; must not be.** Below this point pt_geom claims memory, picks a starting
; canvas and sizes the window; running that a second time would throw away the
; picture. Everything above it is a question about the SCREEN, and the screen
; can change under us (SPEC.md 39.11.2) - so this is the part pt_onresize
; calls and nothing else is.
;
; **AND [pt_mono] IS CLEARED HERE, WHICH IT DID NOT USED TO BE.** bss arrives
; zeroed, so setting it only on the 1bpp arm is right exactly once - at launch.
; Re-run after an Activate Mode switch back to a VGA it would stay 1 and the
; palette would keep three colours on a sixteen-colour screen. apps/browser's
; br_keeph is the same correction one package over (SPEC.md 11.100.6): a
; routine that is called twice has to answer BOTH ways.
; -----------------------------------------------------------------------------
; **IT DOES NOT PRESERVE BX** (SPEC.md 42.13.4): OSAPI_WM_DISPLAY answers the
; screen's HEIGHT there, so the window a caller put in BX is gone by the `ret`.
; That is the contract this routine has always had and pt_sucache believed
; otherwise, which handed the kernel 480 as a window record - SPEC.md
; 11.96.11.4 is what came of it. Anything wanting the window after this reads
; [pt_win].
; -----------------------------------------------------------------------------
; pt_ncolset - how many swatches the strip may offer
; in:  [pt_mono], [pt_1bpp]; out: [pt_ncol]; preserves all registers
;
; SPEC.md 42.23.1. **THE MINIMUM OF WHAT THE CANVAS CAN HOLD AND WHAT THE
; SCREEN CAN SHOW**, and the rule is written once here because the two facts
; arrive from different places at different times - the adapter's from
; pt_screen, which re-runs on every display change, and the canvas's from
; pt_geom or from a LOAD, which can change the depth under a strip that is
; already drawn.
;
; Sixteen on a colour card, and **THREE** on a 1bpp one or on a one-bit
; canvas: §39.4's two solid classes and the 50% dither between them, which is
; every distinct thing a screen with two colours can show. A swatch the machine
; cannot distinguish is a colour the user cannot choose, so the other thirteen
; go - and the three that stay are pt_mono_pal, the same three whatever made
; the count 3. **Never offer a colour that cannot reach the picture.**
;
; The dither is one of the three because a canvas of one bit CAN store it: not
; as a grey it has no room for, but as the checkerboard §39.4 was going to
; reduce it to anyway (pt_pat). That is the one place a one-bit canvas is more
; truthful than a 4bpp one - what is saved is what was seen.
;
; IT CLAMPS THE CURRENT COLOUR TOO, and for the same sentence: a load can take
; the canvas down to one bit under a strip that already has red selected
; (SPEC.md 42.23.6), and offering three swatches while [pt_col] is a fourth is
; the same defect one level in - the well would show a colour no swatch
; matches. The clamp is a LOOKUP and not a comparison, because pt_cls answers
; an index into exactly the table the strip is drawing from.
; -----------------------------------------------------------------------------
pt_ncolset:
    push ax
    push bx
%ifndef PT_ONEBIT
    mov al, 16
    cmp byte [pt_mono], 0
    je .canvas
    mov al, 3
.canvas:
    cmp byte [pt_1bpp], 0
    je .set
%endif
    mov al, 3
    push ax
    mov al, [pt_col]                ; ...and the colour in hand comes with it
    call pt_cls
    xor bh, bh
    mov bl, al
    mov al, [pt_mono_pal+bx]        ; CBLACK, CLGRAY or CWHITE
    mov [pt_col], al
    pop ax
%ifndef PT_ONEBIT
.set:
%endif
    mov [pt_ncol], al
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
pt_screen:
    push bx                         ; BX is the window in and the screen's
    or bx, bx                       ; height below (SPEC.md 42.9.1); the
    jz .prim                        ; caller's comes back                        ; no window yet (pt_geom, at launch): the
                                    ; primary is where one is about to be born
    call OSAPI_WM_DISPLAY           ; **THE DISPLAY THIS WINDOW IS ON**, not
    jmp short .got                  ; the primary (SPEC.md 39.16.4). The two
.prim:                              ; agree on every one-display machine; they
    call OSAPI_VIDEO                ; part the moment somebody drags us onto
    mov si, MBAR_H                  ; the other card, and this handler fires on
.got:                               ; exactly that
                                    ; AX=w, BX=h, CX=dock row, SI=band top,
                                    ; DL=kind, DH=bpp
    mov [pt_scrw], ax
    mov [pt_scrh], bx               ; the whole screen, for the SPEC.md 53
    mov [pt_dockr], cx              ; bracket's own pointer (pt_ptr_xor)
    and dh, 1                       ; DH is 4 or 1 bits a pixel, so its low bit
    mov [pt_mono], dh               ; IS "this screen is one bit"
    call pt_ncolset                 ; ...and the swatch count from both facts,
                                    ; because this runs again on every adapter
                                    ; change and the DOCUMENT's depth did not
                                    ; change with it (SPEC.md 42.23.1)
    ; --- what the screen allows ---------------------------------------------
    sub cx, si                      ; the DESKTOP BAND, which is not CX - MBAR_H
                                    ; on a secondary: that card has no menu bar
                                    ; and no dock, so its band is its whole
                                    ; height (SPEC.md 39.16.4)
    sub cx, PT_WIN_Y - MBAR_H + PT_CHROME_H
    cmp cx, PT_CH_MAX               ; ...the tallest canvas a FRESH window
    jle .b_cap                      ; opens with, from PT_WIN_Y down to the
    mov cx, PT_CH_MAX               ; dock - the margin above the frame the
.b_cap:                             ; same 4px on either card
    mov [pt_chband], cx
    ; --- ...AND THE CEILING IS THE SCREEN'S BOTTOM, NOT THE DOCK (SPEC.md
    ; 42.9.1). Paint is WF_KEEPH, so the kernel lets the frame run from the
    ; band's top to the last row of the display - over the dock, as any other
    ; window may be dragged - and a size typed into the boxes commits through
    ; wm_resize on the same floor. Bounding the CANVAS by the dock instead
    ; clamped every grow box drag and every Apply 24 rows (Hercules, VGA) or
    ; 24 (CGA) short of where the kernel would have let the frame go.
    sub bx, si                      ; BX = the screen less the band's top...
    sub bx, PT_CHROME_H             ; ...less the frame around the canvas
    cmp bx, PT_CH_MAX
    jle .h_cap
    mov bx, PT_CH_MAX
.h_cap:
    mov cx, bx                      ; (CX = pt_chmax out, as pt_geom expects)
    mov [pt_chmax], cx
    sub ax, PT_CHROME_W             ; ...and the widest the screen leaves
    cmp ax, PT_CW_MAX
    jle .w_cap
    mov ax, PT_CW_MAX
.w_cap:
    mov [pt_cwmax], ax
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_onresize - OSAPI_WM_ONRESIZE (SPEC.md 11.98): the ADAPTER moved under us
; in:  SI = window, CX/DX = the new content size; the gfx lock is held and
;      DRAWING IS FORBIDDEN - the kernel's repaint follows
; out: nothing; preserves all registers
;
; **THE BOX IS NOT WHAT THIS IS FOR.** Every rect in this program already comes
; off the live content box (pt_org, pt_repaint), so a window that merely
; changed size needs nothing said to it. What goes stale is the seven facts
; pt_screen takes from the ADAPTER, and pt_geom took them once. Measured on
; os8088_xt_vga, a Paint launched on the VGA and switched to the CGA:
;
;   pt_mono=0 pt_ncol=16     - a sixteen-colour palette on a 1bpp screen, where
;                              SPEC.md 39.4's dither class is a checkerboard
;                              and a 1px stroke of it has nothing left
;   pt_scrw=640 pt_scrh=480  - the SPEC.md 53 bracket's surface, on a screen
;   pt_dockr=456               that is 200 rows tall with its dock at 176
;   pt_cwmax=594 pt_chmax=390 - the canvas the negotiator will allow, on a
;                              desktop band of 155
;
; It does NOT touch the picture, the claims or [pt_mode]. A canvas is a heap
; object and a screen is not; one that no longer fits simply stops being
; growable, which is what the maxima are for and what pt_onsize already
; enforces.
; -----------------------------------------------------------------------------
pt_onresize:
    push ax
    push bx
    push cx
    push dx
    push si
    mov bx, si                      ; the window, so pt_screen asks about the
    call pt_screen                  ; card we are ON (SPEC.md 39.16.4)
    call pt_sucache                 ; ...and the raise cache the new card can
                                    ; afford is a fact about that card too.
                                    ; Neither draws, which is this handler's
                                    ; one rule
%ifndef PT_ONEBIT                   ; (one bit is never planar)
    mov byte [pt_wantpl], 1         ; ...and ARM the format question (SPEC.md
                                    ; 42.13.1.3). Not answer it: the answer is
                                    ; a pass over the picture and this runs
                                    ; under the gfx lock. pt_blit asks 5.4.3.2's
                                    ; probe on the repaint the kernel is about
                                    ; to make, which is also the only place
                                    ; that knows the rect. Set unconditionally
                                    ; - the probe refuses a 1bpp adapter on its
                                    ; first guard, so there is nothing here for
                                    ; a test of [pt_mono] to save
%endif
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
pt_geom:
    mov byte [pt_fitsq], 1          ; THIS canvas is being born, so a cut that
                                    ; memory forces goes to the longer axis
    xor bx, bx                      ; (SPEC.md 42.6.5). Cleared at the exit,
    call pt_screen                  ; because every other pt_fit caller is a
                                    ; load or a resize
                                    ; ...which is the half that can be re-run

    ; --- HOW THE CANVAS IS STORED, decided here (SPEC.md 42.13)
    ; Four planes on a colour adapter, nibbles on a 1bpp one - and this is the
    ; PRIMARY, because that is where a window is born. It moves both ways
    ; afterwards: pt_topacked when gfx_blitp refuses, pt_toplanar when the
    ; window lands back on a colour display and 5.4.3.2's probe says the
    ; planes would be taken (SPEC.md 42.13.1.3). It was one-way for a release,
    ; and a HERCULES PRIMARY with a VGA beside it is what made that
    ; untenable: every Paint on such a machine opens packed, so the colour
    ; adapter was the one that ran slowly and nothing could ever fix it.
    ; ...and SPEC.md 42.23 puts a THIRD format under that sentence. The rule
    ; is not the planar one with an extra arm: [pt_planar] follows the ADAPTER
    ; and moves both ways under a drag, and [pt_1bpp] is a fact about the
    ; DOCUMENT - a canvas born on a 1bpp screen stays one bit when the window
    ; is dragged onto the VGA beside it, because the picture has not changed
    ; and a promotion would quadruple a claim nobody asked to spend.
    ; THE FIRST CANVAS IS pt_fmtpick'S RULE WITH THE ADAPTER AS THE DOCUMENT
    ; (apps size pass 2): a one-bit screen opens a one-bit canvas, a colour
    ; one a planar canvas - which is exactly a load of a picture whose
    ; one-bitness is [pt_mono], so the same five instructions decide both and
    ; the same pt_ncolset follows (black and white, and not SPEC.md 39.4's
    ; dither class between them: a canvas that cannot store a colour must not
    ; offer it). [pt_dcvt] is cleared on the way, which it already is.
%ifndef PT_ONEBIT                   ; SPEC.md 42.22: the small arm is ALWAYS one
    mov al, [pt_mono]               ; bit, on any adapter - so on that build
    call pt_fmtpick                 ; there is no colour arm at all rather than
%else                               ; an unreachable one, and since 42.22.3 not
    call pt_ncolset                 ; even the two bytes that would say so
%endif
    mov ax, [pt_cwmax]              ; (SPEC.md 11.98, pt_onresize below)
    mov cx, [pt_chband]             ; the band a fresh window opens in
    cmp cx, PT_CH_MIN
    jl .small
    cmp ax, PT_CW_MIN
    jge .mem
.small:
    mov byte [pt_mode], PT_M_SMALL
    mov word [pt_cwmax], PT_CW_MIN  ; the window will only carry a notice, but
    mov word [pt_chmax], PT_CH_MIN  ; the arithmetic below still has to run
    mov word [pt_chband], PT_CH_MIN
    ; --- what memory allows -------------------------------------------------
    ; Four claims (SPEC.md 50.3), each independently refusable, and each
    ; refusal costs exactly the feature it funds. That is the tier system the
    ; old single block emulated with arithmetic, expressed as what it is.
.mem:
    mov ax, PT_CW_DEF               ; the canvas we are about to show, which is
    cmp ax, [pt_cwmax]              ; what we size the claims for
    jle .dw_ok
    mov ax, [pt_cwmax]
.dw_ok:
    mov dx, PT_CH_DEF
    cmp dx, [pt_chband]
    jle .dh_ok
    mov dx, [pt_chband]
.dh_ok:
    call pt_growmax                 ; what one canvas could be, given the heap
    call pt_fit                     ; ...and shrink the request until it fits
    call pt_alloc                   ; scratch, canvas, undo image, clipboard
    jnc .first
.nomem:
    mov byte [pt_mode], PT_M_NOMEM
    mov word [pt_smaxp], PT_MINP    ; nothing is claimed or drawn, but the
                                    ; layout arithmetic still runs once
    ; --- the starting canvas: the default, held inside both bounds ----------
.first:
    mov ax, PT_CW_DEF
    cmp ax, [pt_cwmax]
    jle .cw_ok
    mov ax, [pt_cwmax]
.cw_ok:
    mov dx, PT_CH_DEF
    cmp dx, [pt_chband]
    jle .ch_ok
    mov dx, [pt_chband]
.ch_ok:
    call pt_fit                     ; shrink it until memory can hold it
    mov byte [pt_fitsq], 0
    call pt_layout                  ; stride, row tables, buffer offsets
    call pt_wsize                   ; ...and the window that shows it
    ret

; -----------------------------------------------------------------------------
; pt_wsize - size pt_tpl (and, after creation, the record) from the canvas
; in:  [pt_cw], [pt_ch], [pt_scrw]
; out: pt_tpl WT_W/WT_H/WT_X/WT_Y set; preserves all registers
; -----------------------------------------------------------------------------
pt_wsize:
    push ax
    mov ax, [pt_ch]
    add ax, PT_CHROME_H
    mov [pt_tpl + WT_H], ax
    mov word [pt_tpl + WT_Y], PT_WIN_Y
    mov ax, [pt_cw]
    add ax, PT_CHROME_W
    mov [pt_tpl + WT_W], ax
    mov ax, [pt_scrw]
    sub ax, [pt_tpl + WT_W]
    jns .x_ok
    xor ax, ax
.x_ok:
    shr ax, 1
    mov [pt_tpl + WT_X], ax
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_fit - shrink a candidate canvas until memory can hold it
; in:  AX = width, DX = height
; out: AX/DX clamped, both at least the minimums; CF=1 if something had to
;      give (which a load reports as a truncated picture)
;
; Height gives first: a picture that loses rows off the bottom stays more
; recognisable than one losing columns off the right AND rows off the bottom.
; Only with the height already at the floor does the width start to give.
;
; [pt_pinw]/[pt_pinh] take an axis out of the ladder. pt_sizeask sets one when
; its ink guard has just put that axis back to the size it already has: the
; guard's answer must not then be undone by the very routine whose cut it was
; overruling, so the OTHER axis gives the ground instead. Both pinned means
; nothing can give, and the CF=1 that comes back says exactly that.
; -----------------------------------------------------------------------------
pt_fit:
    push bx
    push cx
    mov byte [pt_fitcut], 0
.retry:
    call pt_paras                   ; BX = stride, CX = paragraphs needed
    cmp cx, [pt_smaxp]
    jbe .out                        ; the block we hold carries it...
    cmp cx, [pt_growp]
    jbe .out                        ; ...or a bigger one we could claim does
    mov byte [pt_fitcut], 1
    cmp byte [pt_fitsq], 0          ; --- A CANVAS BEING BORN CUTS THE LONGER
    je .tall                        ; AXIS (SPEC.md 42.6.5), so what memory
    cmp ax, dx                      ; leaves is a shape somebody can draw in
    jbe .tall                       ; rather than a full-width letterbox.
    cmp byte [pt_pinw], 0           ; Height-first is still the ladder for a
    jne .tall                       ; LOAD, where losing rows off the bottom
    cmp ax, PT_CW_MIN               ; beats losing rows AND columns - and it
    ja .narrow                      ; is what .tall below does either way when
                                    ; the wider axis cannot give
.tall:
    cmp byte [pt_pinh], 0
    jne .narrow                     ; an axis the ink guard put back is not
    cmp dx, PT_CH_MIN               ; this routine's to cut (pt_sizeask)
    jbe .narrow
    mov cx, dx
    shr cx, 1                       ; an eighth of the height at a time (the
    shr cx, 1                       ; 8086 shifts by one or by CL, nothing
    shr cx, 1                       ; else)
    or cx, cx
    jnz .cuth
    mov cx, 1
.cuth:
    sub dx, cx
    cmp dx, PT_CH_MIN
    jge .retry
    mov dx, PT_CH_MIN
    jmp short .retry
.narrow:
    cmp byte [pt_pinw], 0
    jne .out
    cmp ax, PT_CW_MIN
    jbe .out                        ; both floors reached: nothing left to give
    mov cx, ax
    shr cx, 1
    shr cx, 1
    shr cx, 1
    or cx, cx
    jnz .cutw
    mov cx, 1
.cutw:
    sub ax, cx
    cmp ax, PT_CW_MIN
    jge .retry
    mov ax, PT_CW_MIN
    jmp short .retry
.out:
    cmp byte [pt_fitcut], 0
    pop cx
    pop bx
    je .clean
    stc
    ret
.clean:
    clc
    ret

; -----------------------------------------------------------------------------
; pt_alloc - claim everything a canvas of AX x DX needs (SPEC.md 50.3)
; in:  AX = width, DX = height (already through pt_fit)
; out: CF=1 nothing usable could be claimed; else the four claim segments are
;      published and [pt_haveundo]/[pt_haveclip] say what was funded.
;      Preserves AX and DX.
;
; The canvas is the only claim that must succeed. The undo image and the
; clipboard are each worth exactly one feature, so each is asked for on its
; own and a refusal simply switches that feature off - which is the same three
; tiers the single-block version produced by arithmetic, without the
; arithmetic. The scratch is a fixed 12KB and comes first, because the flood
; fill and the file readers borrow it and neither can be given up.
; -----------------------------------------------------------------------------
;-----------------------------------------------------------------------------
; pt_alloc_scratch - the flood-fill span stack, at whatever size the heap has
; out: [pt_scseg]/[pt_fstkmax]/[pt_havefill]; CF is NOT an error - a machine
;      with no room for one still runs Paint (SPEC.md 42.6.2)
; clobbers: nothing
;
; **THE FILL TOOL'S CLAIM, NOT THE SESSION'S** (SPEC.md 42.6.2.1). Taking the
; tool in hand takes the stack, and putting it down - picking any other tool -
; hands it back (pt_free_scratch). It used to be claimed at startup and held
; for the life of the window: 9KB of every Paint's heap whether or not the
; fill tool was ever picked up. Per FILL was tried first and measured: the ask
; and the free are ~68,700 cycles, 14 ms on the 8088 added to every fill, and
; the tool is where the cost belongs because a fill is many clicks of one tool.
; Held across turns, so it is MOVABLE and pt_reloc tracks it, as it always was.
;
; THE TIER IS PICKED FROM OSAPI_MEM_AVAIL, NOT BY ASKING AND BEING REFUSED.
; A refused claim is destructive (SPEC.md 66.4: it sheds the caches before it
; gives up), and that used to happen once at startup; on a tool pick it would
; happen on every pick a tight heap could not fund at 9KB. MEM_AVAIL's AX is
; the deliverable - a claim of it is SERVED (SPEC.md 50.6.3) - so the largest
; tier under it is asked for and the smaller asks never have to fail first.
; -----------------------------------------------------------------------------
pt_alloc_scratch:
    push ax
    push bx
    push cx
    push dx
    cmp word [pt_scseg], 0          ; held already (a second click on the
    jne .have                       ; tool in hand): it is funded
    mov byte [pt_havefill], 0
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P            ; AX = the largest run a claim is served
    mov cx, PT_SC_KB * 64           ; from, BX = the total (not ours), in
    cmp ax, cx                      ; paragraphs
    jae .ask
    mov cx, PT_SC_MID * 64
    cmp ax, cx
    jae .ask
    mov cx, PT_SC_MIN * 64
    cmp ax, cx
    jb .out                         ; not even the 2KB tier: the tool greys
.ask:
    xchg ax, cx                     ; AX = the tier
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    jc .out
    mov [pt_scseg], dx              ; AX = the paragraphs actually granted,
                                    ; the only place the tier is now read from
    shl ax, 1                       ; -> spans: paragraphs * 16 / 8
    sub ax, PT_SC_STACK / 8         ; ...less the header's own two
    cmp ax, PT_FSTK_MAX
    jbe .cap
    mov ax, PT_FSTK_MAX             ; the full stack is the ceiling either way
.cap:
    mov [pt_fstkmax], ax
    call pt_movable                 ; DX is still the claim's segment
.have:
    mov byte [pt_havefill], 1
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_scprobe - could a fill be funded NOW? Claim the stack and hand it straight
;              back, leaving [pt_havefill] saying which (SPEC.md 42.6.2.1) -
;              startup's question, asked with no tool of its own in hand
; pt_free_scratch - hand the fill tool's stack back; nothing held is a no-op
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_scprobe:
    call pt_alloc_scratch
pt_free_scratch:
    push dx
    xor dx, dx
    xchg dx, [pt_scseg]
    or dx, dx
    jz .out
    call OSAPI_MEM_FREE
.out:
    pop dx
    ret

; -----------------------------------------------------------------------------
pt_alloc:
    push bx
    push cx
    push dx
    push ax
    call pt_paras                   ; CX = paragraphs one canvas needs
    mov [pt_needp], cx

    ; --- THE CANVAS FIRST, and that ORDER IS THE POINT (SPEC.md 42.6.1) -----
    ; It used to be the scratch, out of the same run pt_fit had just sized the
    ; canvas against - so the canvas was sized against a run 12KB larger than
    ; the one it would be asked for from, and one refusal was the end of it.
    ; The canvas is the claim Paint cannot run without; it goes first, and
    ; everything else takes what is left.
    mov ax, [pt_needp]
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    jc .fail
    mov [pt_base], dx
    call pt_movable                 ; the biggest claim on the machine, and
                                    ; the one worth moving (SPEC.md 66)
                                    ; AX = what the claim actually holds...
    mov [pt_smaxp], ax              ; ...which is >= [pt_needp]
    pop ax                          ; ...THEN THE TABLES, sized for exactly
    pop dx                          ; this canvas's rows (SPEC.md 42.6.7) -
    push dx                         ; after the canvas for 42.6.1's reason:
    push ax                         ; pt_fit sized it against the whole run
    call pt_tbset                   ; DX = the height
    jnc .tabs
    mov dx, [pt_base]               ; refused: a canvas with no row table is
    call OSAPI_MEM_FREE             ; not one anything can draw in, so it goes
    mov word [pt_base], 0           ; back and Paint takes 42.6's notice
    jmp short .fail
.tabs:

    call pt_scprobe                 ; ...and the rest take what is left, none
                                    ; of them able to refuse Paint itself. The
                                    ; fill's stack is only ASKED about here -
                                    ; the fill TOOL claims it (SPEC.md 42.6.2.1)
    call pt_alloc_undo
    call pt_alloc_clip
    pop ax
    pop dx
    pop cx
    pop bx
    clc
    ret
.fail:
    pop ax
    pop dx
    pop cx
    pop bx
    stc
    ret

; -----------------------------------------------------------------------------
; pt_tbpar - what the TABLE CLAIM costs for DX rows (SPEC.md 42.6.7)
; in:  DX = rows
; out: AX = paragraphs (not rounded to a granule), BX = the inked table's bands
; clobbers: AX, BX (the outputs) and the flags
;
; pt_tbset's arithmetic, and pt_growmax's: the canvas may not be sized out of
; the paragraphs this claim is about to need (SPEC.md 42.6.7.1).
; -----------------------------------------------------------------------------
pt_tbpar:
    push cx
    mov ax, dx
    mov cl, PT_IBSH
    shr ax, cl
    inc ax
    mov bx, ax                      ; the bands DX rows need
    add ax, dx
    add ax, ax
    add ax, ax                      ; 4 * (rows + bands)
%ifdef PTF_UNDO
    add ax, dx                      ; ...and the mask's byte a row, plus the
    inc ax                          ; spare pt_undo_new's word store reaches
%endif
    add ax, 15
    mov cl, 4
    shr ax, cl                      ; AX = paragraphs
    pop cx
    ret

; -----------------------------------------------------------------------------
; pt_tbset - size the TABLE CLAIM for a canvas of DX rows (SPEC.md 42.6.7)
; in:  DX = rows
; out: CF=0: [pt_tabseg] holds a row table, an inked table and (PTF_UNDO) an
;      undo mask for DX rows, and the inked table's first min(old, new) bands
;      are carried across with any new ones empty; CF=1: a GROW was refused
;      and nothing changed. Preserves all registers.
;
; The row table and the undo mask are rebuilt by whoever changes the height
; (pt_layout, pt_undo_new), so only the inked table has contents to keep -
; and it is the one that moves, because the row table is at offset 0 so that
; pt_rowset can be [y*4]. A GROW extends the claim first and then moves the
; inked table UP, from its last word down; a SHRINK moves it DOWN, from its
; first word up, and then hands back what is left over when that is at least
; a granule (MEM_GRAN, 32 paragraphs - the kernel claims in nothing smaller).
; MEMP_REGROW carries the bytes when it has to move the block, and a shrink
; is always served in place.
;
; What it buys: these were bss, sized for the 736x464 ceiling - 2,440 bytes of
; every Paint on kern_big and 1,976 on the small arm, whatever the picture.
; -----------------------------------------------------------------------------
pt_tbset:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov [pt_tbncap], dx
    call pt_tbpar                   ; AX = paragraphs, BX = bands
    mov [pt_tbnnb], bx              ; the bands DX rows need
    mov [pt_tbnpar], ax
    mov dx, [pt_tabseg]
    or dx, dx
    jnz .have
    mov bl, MEMP_CLAIM              ; THE FIRST ONE (pt_alloc)
    call OSAPI_MEM_P
    jc .out
    mov [pt_tabseg], dx
    mov [pt_tbparas], ax
    call pt_movable
    mov word [pt_tbnb], 0           ; nothing to carry: every band is new
    mov word [pt_tbcap], 0
    jmp short .place
.have:
    mov bx, [pt_tbncap]
    cmp bx, [pt_tbcap]
    jb .place                       ; shrinking: move first, give back after
    cmp ax, [pt_tbparas]
    jbe .place                      ; the claim already holds it
    mov bl, MEMP_REGROW             ; AX = paragraphs, DX = the claim
    call OSAPI_MEM_P
    jc .out
    mov [pt_tabseg], dx             ; where it is now (moved or not)
    mov [pt_tbparas], ax
.place:
    mov ax, [pt_tbnb]               ; AX = the bands carried: the fewer of
    cmp ax, [pt_tbnnb]              ; what was there and what is wanted
    jbe .k
    mov ax, [pt_tbnnb]
.k:
    mov si, [pt_tbcap]
    add si, si
    add si, si                      ; SI = where the inked table is...
    mov di, [pt_tbncap]
    add di, di
    add di, di                      ; DI = ...and where it goes
    mov bx, di                      ; BX = the new start, kept
    mov cx, ax
    add cx, cx                      ; CX = words to carry, two a band
    mov es, [pt_tabseg]
    push ds
    mov ds, [pt_tabseg]
    cmp di, si
    je .moved
    jb .fwd
    std                             ; UP: from the last word down, so no word
    add si, cx                      ; is overwritten before it is read
    add si, cx
    dec si
    dec si
    add di, cx
    add di, cx
    dec di
    dec di
    rep movsw
    cld
    jmp short .moved
.fwd:
    cld                             ; DOWN: from the first word up
    rep movsw
.moved:
    pop ds
    mov di, ax                      ; ...and the bands that are NEW are empty
    add di, di                      ; (x1 > x2): rows a canvas gains are
    add di, di                      ; ground, which an unmarked band says
    add di, bx
    mov cx, [pt_tbnnb]
    sub cx, ax
    jcxz .filled
.fill:
    mov ax, 1
    stosw
    dec ax
    stosw
    loop .fill
.filled:
    mov [pt_tbib], bx
    mov ax, [pt_tbncap]
    mov [pt_tbcap], ax
    mov ax, [pt_tbnnb]
    mov [pt_tbnb], ax
%ifdef PTF_UNDO
    add ax, ax
    add ax, ax
    add ax, bx
    mov [pt_tbum], ax               ; the mask follows the inked table
%endif
    mov ax, [pt_tbparas]            ; --- and a granule or more to spare goes
    sub ax, [pt_tbnpar]             ; back, which is what a SHRINK is for
    cmp ax, 32
    jb .ok
    mov ax, [pt_tbnpar]
    mov dx, [pt_tabseg]
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P
    jc .ok                          ; (a shrink is served in place; were it
    mov [pt_tabseg], dx             ; ever refused, the bigger claim still
    mov [pt_tbparas], ax            ; holds everything)
.ok:
    clc
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_reloc - THE HEAP COMPACTOR MOVED ONE OF OUR CLAIMS (SPEC.md 66.2)
; in:  BX = the base segment it WAS at, DX = the base it is at NOW.
;      DS = CS = ours, ES = KERNEL_SEG. The bytes have already moved.
; out: nothing; may clobber AX-DI and ES (SPEC.md 66.3, author rule 1)
;
; The kernel packs the data arena down when a claim would otherwise be
; refused, and tells each holder afterwards. What it CANNOT do is know what
; we derived from a base, which is why this is a callback and not a word the
; kernel pokes - and Paint is the case that makes the point, because the
; canvas's base is not held in one place at all:
;
;   [pt_base]     the block itself
;   the row table ONE SEGMENT PER ROW, built off it by pt_layout - a canvas
;                 can be bigger than a segment, so a row is a (segment,
;                 offset) pair and the whole table is derived. It lives in
;                 its own claim, [pt_tabseg] (SPEC.md 42.6.7)
;   [pt_undelta]  canvas -> undo image, a DELTA, so it is wrong when EITHER
;                 end moves
;
; NEVER CALLED UNDER kern_mega's PROTECTED MODE (KERN-MEGA-MEMORY-PLAN
; MC7.4): a claim that moves there is REBASED - its selector, and every
; SEG_SUB window pt_layout cut from it, keep their values - so nothing here
; would have anything to do.
;
; The row table is SHIFTED rather than rebuilt: every entry is the base plus
; a per-row constant, so adding the move's delta gives exactly what pt_geom
; would recompute, at a fraction of the cost and with no dependence on
; [pt_cw]/[pt_stride] being current. If the table happens to be stale (built
; for a canvas we have since replaced), shifting leaves it exactly as stale as
; it was - never worse - and pt_geom rebuilds it before anything reads it.
;
; [pt_obase]/[pt_osrc] are here because a RESIZE holds the outgoing canvas
; across further claims (pt_alloc_undo's, in the .inplace path), so the old
; block is live, movable, and named by two words nothing else would fix.
;
; It claims nothing, frees nothing, yields nothing and draws nothing, which
; is SPEC.md 66.3 rule 3.
; -----------------------------------------------------------------------------
pt_reloc:                           ; (a relocation proc may clobber AX-DI and
                                    ; ES, SPEC.md 66.3 author rule 1: it banks none)
    cmp bx, [pt_base]
    jne .notcv
    mov [pt_base], dx
    mov ax, dx
    sub ax, bx                      ; AX = the paragraph delta, and 16-bit
                                    ; wraparound makes a downward move work
                                    ; unchanged - which is every move, since
                                    ; the compactor only ever packs DOWN
    mov cx, [pt_ch]                 ; (never more than the table holds: a
    cmp cx, [pt_tbcap]              ; load trims the claim to the new height
    jbe .cnt                        ; a moment before pt_layout moves
    mov cx, [pt_tbcap]              ; [pt_ch] down to it)
.cnt:
    jcxz .notcv
    mov si, [pt_tabseg]
    or si, si
    jz .notcv
    mov es, si                      ; (ES is ours to clobber, 66.3 rule 1)
    mov si, 2                       ; the SEGMENT half of each row's entry
.shift:
    add [es:si], ax
    add si, 4
    loop .shift
.notcv:
    mov si, pt_rltab                ; every other word that NAMES a block, each
.word:                              ; re-aimed if it named the one that moved
    mov di, [si]                    ; (a table of them since apps size pass 2)
    inc si
    inc si
    cmp bx, [di]
    jne .next
    mov [di], dx
.next:
    cmp si, pt_rltab_end
    jb .word
%ifdef PTF_UNDO
    mov ax, [pt_unseg]              ; the delta LAST, and unconditionally:
    or ax, ax                       ; either end may have been what moved,
    jz .out                         ; and by here both words are current
    sub ax, [pt_base]
    mov [pt_undelta], ax
%endif
.out:
    ret

pt_rltab:
%ifdef PTF_UNDO
    dw pt_unseg                     ; the undo image
%endif
%ifdef PTF_CLIP
    dw pt_cbseg                     ; the clipboard
%endif
    dw pt_scseg                     ; the fill stack, while the fill tool is in
                                    ; hand: one word, re-read at every use
    dw pt_tabseg                    ; the row tables (SPEC.md 42.6.7)
    dw pt_obase                     ; a resize's outgoing canvas, held live
                                    ; across the claims below it
    dw pt_osrc                      ; ...and whichever block it is staging
pt_rltab_end:                       ; from, which is the old canvas on one path
                                    ; and the undo image on the other

; -----------------------------------------------------------------------------
; pt_movable - declare the claim in DX relocatable (SPEC.md 66.2)
; in:  DX = a base segment we hold
; out: nothing; every register and the flags preserved
;
; A REFUSAL IS NOT AN ERROR and is deliberately not reported: the kernel pins
; claims for reasons of its own and does not say which, so a claim that never
; moves is a normal outcome. All this costs when it fails is the fragmentation
; Paint had before.
;
; Four of Paint's five claims are declared and one is not: the GIF codec's
; tables live for one file and have [pt_gbase] derived off them in ways this
; proc does not account for, so they stay pinned and stay transient.
;
; THE SMALL ONE IS NOT THE OPTIONAL ONE. Three of the four are canvas-SIZED
; and are declared because of what they cost; the scratch block is 12KB and is
; declared because of WHERE it is - claimed once at startup, never freed, and
; sitting under the canvas, so pinned it is a barrier (SPEC.md 66.4) that no
; amount of free heap below it lets anything cross.
; -----------------------------------------------------------------------------
pt_movable:
    pushf
    push ax
    mov ax, pt_reloc
    call OSAPI_MEM_MOVABLE
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; pt_pin / pt_unpin - hold the canvas still across a kernel call that keeps a
; pointer INTO it (SPEC.md 66.5.7.1); preserves all registers and the flags
;
; The BMP save is one OSAPI_FILE_WRITE straight out of the canvas, and the
; kernel holds ES:BX across the whole call - a volume switch inside it can
; claim (SPEC.md 18.95), a claim can compact, and pt_reloc would put
; [pt_base] right while the kernel went on writing from the old segment.
; dsk_xfer's [mem_pinseg] covers each transfer, not the walk between them.
; Note Pad's np_dmov and ArtfulType's at_dmov are the same shape.
; -----------------------------------------------------------------------------
pt_pin:
    pushf
    push ax
    push dx
    xor ax, ax                      ; AX = 0: pin it again
    mov dx, [pt_base]
    call OSAPI_MEM_MOVABLE
    pop dx
    pop ax
    popf
    ret
pt_unpin:
    pushf
    push ax
    push dx
    mov ax, pt_reloc
    mov dx, [pt_base]
    call OSAPI_MEM_MOVABLE
    pop dx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; pt_alloc_undo - claim an undo image the size of the canvas claim
; out: [pt_unseg]/[pt_undelta]/[pt_haveundo]; preserves all registers
;
; [pt_undelta] is a paragraph DELTA and not an address, so pt_urowset stays
; one add per row even though the two blocks are now unrelated claims that
; may sit either way round in memory (16-bit wraparound makes a negative
; delta work unchanged).
%ifdef PTF_UNDO
; -----------------------------------------------------------------------------
pt_alloc_undo:
    push ax
    push cx
    push dx
    mov byte [pt_haveundo], 0
    mov word [pt_unseg], 0
    mov ax, [pt_smaxp]
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    jc .out
    mov [pt_unseg], dx
    call pt_movable
    sub dx, [pt_base]
    mov [pt_undelta], dx
    mov byte [pt_haveundo], 1
    call pt_uwins                   ; ...and its windows, under kern_mega
.out:
    call pt_menufix                 ; funded or not, the menu says which
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_uwins - the undo image's WINDOWS, when the canvas is laid out in them
; pt_uwinof - the undo image's selector for the canvas window in AX
; in:  pt_uwins: nothing; pt_uwinof: AX = a canvas row's segment
; out: pt_uwins: pt_uwin[] filled when [pt_pmw]; pt_uwinof: AX = the undo
;      image's window over the same offsets; both preserve every other
;      register
;
; [pt_undelta] is a paragraph DELTA, and on kern_mega's windowed layout
; (pt_layout's .win) there is no delta: a row's segment is a SEG_SUB selector
; of the canvas, and the undo row beside it is a selector of the undo claim
; that the kernel numbered on its own. The two claims have the SAME layout,
; so the undo image's window k is SEG_SUB(undo, k) and the row's k is the
; position of its segment in pt_cwin[] - a walk over at most PT_WMAX words,
; taken only on that layout (pt_ucopy, pt_uswap_row and pt_urowset test
; [pt_pmw]), so a real-mode kernel never runs it.
; -----------------------------------------------------------------------------
pt_uwins:
    cmp byte [pt_pmw], 0
    je .out
    cmp word [pt_unseg], 0
    je .out                         ; no undo image to lay out
    push ax
    push cx
    push dx
    push si
    xor si, si
    mov cx, [pt_nwin]
.k:
    mov ax, si
    shr ax, 1                       ; k
    mov dx, [pt_unseg]
    call pt_subwin
    mov [pt_uwin+si], dx
    inc si
    inc si
    loop .k
    pop si
    pop dx
    pop cx
    pop ax
.out:
    ret

pt_uwinof:
    push bx
    push cx
    xor bx, bx
    mov cx, [pt_nwin]
.k:
    cmp ax, [pt_cwin+bx]
    je .hit
    inc bx
    inc bx
    loop .k
    mov ax, [pt_uwin]               ; not one of ours, which cannot happen:
    jmp short .out                  ; the undo claim's window 0, never the
.hit:                               ; null selector (pt_subwin's reason)
    mov ax, [pt_uwin+bx]
.out:
    pop cx
    pop bx
    ret
%endif   ; PTF_UNDO

; -----------------------------------------------------------------------------
; pt_alloc_clip - could a clipboard be had? (SPEC.md 42.6.6)
; out: [pt_haveclip], and the menu saying which; preserves all registers
;
; IT CLAIMS NOTHING. A clipboard nobody has copied into holds nothing, and the
; 4KB floor this used to claim at startup was held for the life of the window
; for a Paste that had nothing to paste. The claim is pt_clip_need's, made by
; the Copy that fills it and sized to what that Copy holds - so what is asked
; here is only whether the heap could fund the floor, which is the question
; the GIF items already answer the same way (pt_menufix) for the same reason.
; Every caller reaches it with no clipboard held: at startup, from pt_gate
; when [pt_haveclip] is 0, and after a resize that gave the claim back.
%ifdef PTF_CLIP
; -----------------------------------------------------------------------------
pt_alloc_clip:
    push ax
    push bx                         ; MEM_AVAIL answers in AX and BX
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P            ; AX = the largest run a claim is served
    cmp ax, PT_CLIPMINP             ; from - and the floor is in paragraphs
    sbb al, al                      ; FF under the floor, 0 at or over it...
    inc ax                          ; ...so AL = 1 exactly when it is funded
    mov [pt_haveclip], al
    call pt_menufix                 ; funded or not, the menu says which
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_clip_need - make the clipboard claim at least AX paragraphs
; in:  AX = paragraphs a Copy is about to need
; out: CF=0 the claim is big enough (it may have been replaced), CF=1 it could
;      not be grown and the old one is still intact; preserves all registers
;      but BX (OSAPI_MEM_P's verb, when it claims)
;
; The clipboard starts with NO claim (SPEC.md 42.6.6) and is claimed here, by
; the first Copy, at the size it holds; a later bigger one grows it. Growing
; means claiming the bigger block BEFORE freeing the
; smaller one - the reverse would hand the memory back and then discover it
; had gone to someone else - so the peak is old + new, both of which are small.
; What is in the old clipboard is discarded either way, which is fine: this
; runs at the top of the Copy that is about to overwrite it.
; -----------------------------------------------------------------------------
pt_clip_need:
    push ax
    push cx
    push dx
    cmp ax, [pt_cbparas]
    jbe .ok
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P            ; the bigger one first...
    jc .no
    push dx
    call pt_free_clip               ; ...then give the smaller one back
    pop dx
    mov [pt_cbseg], dx
    call pt_movable
    mov [pt_cbparas], ax
    mov byte [pt_haveclip], 1
    call pt_menufix                 ; **AND SAY SO.** pt_free_clip above set
                                    ; the labels to "(NoRam)" on its way past,
                                    ; because for those few instructions that
                                    ; was true; without this they stayed that
                                    ; way, so the first Copy big enough to
                                    ; need a bigger clipboard left Cut, Copy
                                    ; and Paste reading "(NoRam)" while all
                                    ; three worked perfectly from the keyboard.
                                    ; The rule is the one pt_menufix's own
                                    ; comment states: call it wherever
                                    ; [pt_haveclip] or [pt_haveundo] MOVES,
                                    ; and this was the only writer that did not
.ok:
    pop dx
    pop cx
    pop ax
    clc
    ret
.no:
    pop dx
    pop cx
    pop ax
    stc
    ret
%else
pt_alloc_clip:
pt_free_clip:
    ret
%endif   ; PTF_CLIP

; -----------------------------------------------------------------------------
; pt_free_undo / pt_free_clip - hand a claim back (SPEC.md 50.3)
; out: nothing; preserves all registers
%ifdef PTF_UNDO
; -----------------------------------------------------------------------------
pt_free_undo:
    push dx
    mov dx, [pt_unseg]
    or dx, dx
    jz .out
    call OSAPI_MEM_FREE
    mov word [pt_unseg], 0
    mov byte [pt_haveundo], 0
    mov byte [pt_undo_ok], 0
    call pt_menufix             ; the menu says so now
.out:
    pop dx
    ret
%endif   ; PTF_UNDO

; -----------------------------------------------------------------------------
; pt_alloc_lzw / pt_free_lzw - the GIF codec's tables, for one file only
; out: CF=0 and [pt_lzwseg] is a claim; CF=1 nothing was funded
;
; Taken at the top of a GIF and released at the bottom, so a Paint that is not
; converting a GIF holds none of it. 16KB is the READ direction's need; the
; write direction is apps/os88lzw.inc's encoder, whose hash fits the same
; block (LZW_EHSIZE at pt_genc).
%ifdef PTF_CLIP
; -----------------------------------------------------------------------------
%ifdef PTF_GIF
pt_alloc_lzw:
    push ax
    push dx
    mov word [pt_lzwseg], 0
    mov ax, PT_LZW_KB * 64
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    jc .no
    mov [pt_lzwseg], dx
    pop dx
    pop ax
    clc
    ret
.no:
    pop dx
    pop ax
    stc
    ret

pt_free_lzw:
    push dx
    mov dx, [pt_lzwseg]
    or dx, dx
    jz .out
    call OSAPI_MEM_FREE
    mov word [pt_lzwseg], 0
.out:
    pop dx
    ret

%endif   ; PTF_GIF

pt_free_clip:
    push dx
    mov dx, [pt_cbseg]
    or dx, dx
    jz .out
    call OSAPI_MEM_FREE
    mov word [pt_cbseg], 0
    mov word [pt_cbparas], 0
    mov byte [pt_haveclip], 0
    ; **[pt_cbw] IS NOT CLEARED HERE**, and the comment is the point. This
    ; routine hands a BLOCK back; whether the CONTENTS are gone is the
    ; caller's fact. pt_clip_need calls it to swap a small claim for a bigger
    ; one in the middle of a Copy that is about to write new contents - and
    ; with the clear here that Copy stored a width of ZERO and then copied no
    ; columns at all, so the first selection too big for the 4KB floor
    ; silently copied nothing and every Paste after it pasted nothing. Every
    ; caller that really does lose the contents clears it beside the call.
    call pt_menufix             ; the menu says so now
.out:
    pop dx
    ret
%endif   ; PTF_CLIP

; -----------------------------------------------------------------------------
; pt_growmax - the biggest canvas a NEW claim could fund, in paragraphs
; out: [pt_growp] set; preserves all registers
;
; What bounds a GROW, as opposed to what the block we already hold can carry.
; A grow re-bases (pt_resize), and re-basing needs the new block and the old
; one live at the same time - so the bound is the largest free RUN, not the
; total free. Assumes the clipboard survives, which it does at every size
; this can return.
; -----------------------------------------------------------------------------
pt_growmax:
    push ax
    push bx                         ; (MEMP_AVAIL answers in BX too)
    push cx
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P            ; AX = largest free run, paragraphs
    push dx                         ; --- THE TABLE CLAIM COMES OUT OF THE RUN
    xchg ax, cx                     ; FIRST (SPEC.md 42.6.7.1): pt_alloc asks
    mov dx, [pt_chmax]              ; for it straight after the canvas and
    call pt_tbpar                   ; refuses Paint without it, and a canvas
    add ax, 31                      ; sized out of the whole run left it no
    and al, 0E0h                    ; hole on a tight heap. Its paragraphs at
    sub ax, [pt_tbparas]            ; the tallest canvas this screen allows,
    jbe .tbheld                     ; in whole granules, less what is already
    sub cx, ax                      ; held - a GROW's table regrows only by
    jnc .tbheld                     ; the difference. NOT a prediction like
    xor cx, cx                      ; the stack's below: no table, no Paint
.tbheld:
    xchg ax, cx                     ; AX = the run the canvas may have
    pop dx
    cmp word [pt_scseg], 0          ; --- HOLD BACK A FLOOR'S WORTH OF SPAN
    jne .capped                     ; STACK (SPEC.md 42.6.2) while there is
                                    ; not one held - which, since 42.6.2.1,
                                    ; is whenever the fill tool is not in
                                    ; hand. The canvas is
                                    ; claimed FIRST now (42.6.1) and would
                                    ; otherwise take the whole run every time,
                                    ; so a machine that could afford a canvas
                                    ; AND a 2KB stack would never get the
                                    ; second. This is a PREDICTION and it is
                                    ; allowed to be wrong: too little and the
                                    ; canvas is 2KB smaller than it had to be,
                                    ; too much and pt_alloc_scratch simply
                                    ; greys the tool. Neither refuses Paint
    cmp ax, (PT_SC_MIN + PT_MIN_KB) * 64 ; ...but not when holding it back
    jbe .capped                     ; would cost the canvas its own floor:
    sub ax, PT_SC_MIN * 64          ; there, the picture wins and the tool
.capped:                            ; greys
    cmp ax, PT_WANT_KB * 64
    jbe .cap2
    mov ax, PT_WANT_KB * 64
.cap2:
    mov [pt_growp], ax
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_paras - the stride and the paragraph cost of a canvas
; in:  AX = width, DX = height
; out: BX = row stride in bytes, CX = paragraphs including the DIB header;
;      AX and DX preserved
;
; The stride is the BMP one - ceil(w/2) rounded up to 4, or ceil(w/8) rounded up
; to 4 when the canvas holds ONE BIT a pixel - because the canvas IS the file
; (SPEC.md 42, 42.23). The byte total needs 32 bits: a 736x464 canvas is
; 171,000 bytes, so MUL's DX:AX is shifted down to paragraphs as a pair.
;
; IT ALSO SETS [pt_hdrsz], because the header is the other thing the depth
; moves - 118 bytes of DIB at 4bpp against 62 at 1bpp - and every caller that
; wants the stride wants that too. Setting it here rather than in pt_layout is
; what keeps pt_geom's SIZING pass honest: that pass calls pt_paras alone,
; against a heap figure, long before any layout is adopted.
; -----------------------------------------------------------------------------
pt_paras:
    push ax
    push dx
%ifndef PT_ONEBIT
    mov bx, PT_BMPHDR
    cmp byte [pt_1bpp], 0
    je .four
%endif
    add ax, 7
    shr ax, 1                       ; ceil(w/8)...
    shr ax, 1
    shr ax, 1
    mov bx, PT_BMPHDR1
%ifndef PT_ONEBIT
    jmp short .round
.four:
    inc ax
    shr ax, 1                       ; ceil(w/2)...
.round:
%endif
    mov [pt_hdrsz], bx
    add ax, 3
    and ax, 0xFFFC                  ; ...rounded up to 4
    mov bx, ax
    mov ax, dx
    mul bx                          ; DX:AX = stride * height
    add ax, [pt_hdrsz]
    adc dx, 0
    add ax, 15
    adc dx, 0
    mov cx, ax
    mov ax, dx
    mov dx, cx                      ; AX = high word, DX = low word
    mov cl, 12
    shl ax, cl
    mov cl, 4
    shr dx, cl
    or ax, dx
    mov cx, ax                      ; CX = paragraphs
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_layout - adopt a canvas size: stride and the row tables
; in:  AX = width, DX = height (already through pt_fit)
; out: [pt_cw], [pt_ch], [pt_stride], [pt_cvparas], the row table built;
;      preserves all registers
;
; THE ROW TABLE IS IN ITS OWN CLAIM (SPEC.md 42.6.7): entry y is the four
; bytes at [pt_tabseg]:y*4, the offset then the segment. pt_tbset sizes it,
; and every caller has asked for at least DX rows before calling this; the
; clamp below only keeps a broken promise from writing past the claim. With
; no claim at all (Paint's out-of-memory notice) the arithmetic still runs
; and no table is built.
;
; The row tables are the whole of the addressing story. A canvas can be bigger
; than one 64KB segment - a 636x326 picture is 104KB - so a row is named by a
; (segment, offset) pair instead of a 16-bit offset: rowseg[y] is the 128-byte
; granule it starts in, rowoff[y] the 0..127 bytes into that granule. A canvas
; that FITS one segment is laid out flat instead - rowseg[y] = [pt_base] and
; rowoff[y] the whole offset - because its claim may be an LDT selector on
; kern_mega, on which no segment arithmetic means anything. The undo image has
; the identical layout [pt_undelta] paragraphs away, so its row segment is
; rowseg[y] + [pt_undelta] and there is no second table: flat, that sum is
; exactly [pt_unseg] whatever either claim is; granular, both are real
; segments. **A canvas over 64KB under kern_mega's protected mode** has
; neither: every claim is a selector there (KERN-MEGA-MEMORY-PLAN MC7), so
; .win below cuts it into 32KB-spaced SEG_SUB windows, rowseg[y] the row's
; window and rowoff[y] its offset in it, and the undo row is the undo claim's
; window over the same offsets (pt_uwinof). A real-mode kernel never takes
; that arm: it is behind the selector test, and [pt_brmax4] - the one number
; the arm changes for everybody else - comes out exactly what pt_blit_1 used
; to compute for itself.
;
; **[pt_undelta] is pt_alloc_undo's to set, not this routine's.** It used to be
; stamped here as [pt_smaxp], from the era when one claim held the canvas and
; the undo image back to back; they are two independent claims now and may sit
; either way round, so writing the old constant here sent every undo row into
; whatever the heap put after the canvas.
; -----------------------------------------------------------------------------
pt_layout:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov [pt_cw], ax
    mov [pt_ch], dx
    call pt_paras                   ; BX = stride, CX = paragraphs
    mov [pt_stride], bx
    mov [pt_cvparas], cx
%ifdef PTF_UNDO                     ; (nothing else reads it)
    ; --- the undo BLOCK shift (SPEC.md 42.8.6): the smallest shf with
    ; ceil(stride >> shf) <= 8, so one mask byte a row covers the whole row.
    ; Never 0, which keeps every block length even and the copy a rep movsw.
    push ax
    push cx
    mov cl, 1
.ushf:
    mov ax, bx
    dec ax
    shr ax, cl
    cmp ax, 7
    jbe .ushfok
    inc cl
    jmp short .ushf
.ushfok:
    mov [pt_ushf], cl
    pop cx
    pop ax
%endif
    ; --- ...AND THE PLANE ROW, WHICH IS THE SAME ARITHMETIC (SPEC.md 42.13)
    ; ceil(w/2) rounded up to 4 IS 4*ceil(w/8) - the two formats want the
    ; identical stride at every width, so the row table below, the paragraph
    ; count, the undo image, the clipboard and pt_resize are the same bytes
    ; whichever way the canvas is stored, and none of them has to know.
    ;
    ; **AT ONE BIT A PIXEL IT IS THE WHOLE ROW** (SPEC.md 42.23.3), and saying
    ; so here is what makes every planar-shaped arm in the program serve the
    ; third format for the price of a plane COUNT. [pt_bpr] means "bytes in
    ; one plane's row"; a canvas with one plane has all of them in it. Nothing
    ; that assumes 4*[pt_bpr] is the stride is reachable when [pt_1bpp] is set
    ; - the two converters, gfx_blitp, and the planar arms of wipe, getpx,
    ; setpx, fpix, line_put and line_get are all behind [pt_planar].
%ifdef PT_ONEBIT
    mov [pt_bpr], bx                ; one plane: BX is still the stride
%else
    push bx
    shr bx, 1
    shr bx, 1
    cmp byte [pt_1bpp], 0
    je .bpr
    mov bx, [pt_stride]
.bpr:
    mov [pt_bpr], bx
    pop bx
%endif
    ; --- HOW MANY ROWS ONE BAND OF pt_blit_1 MAY CARRY, decided ONCE here
    ; because it is a fact about the layout: a band is addressed from its
    ; LAST row's (segment, offset) and every other row is a positive offset
    ; from there, so what binds is the largest offset that last row can have.
    ; Flat and granular, that is under 128 or the canvas fits 64KB anyway,
    ; and 65,408 bytes of rows fit after it; kern_mega's 32KB windows leave
    ; an offset under 32,768 and as much again after it. It was a `div` in
    ; pt_blit_1 per call (KERN-MEGA-MEMORY-PLAN MC7).
    mov ax, 65536 - 128
%ifndef APP_SMALL                   ; (the small arm's canvas always fits 64KB)
    cmp word [pt_cvparas], 0x1000
    jbe .bm
    test byte [pt_base], 4
    jz .bm
    mov ax, 0x8000
.bm:
%endif
    xor dx, dx
    div bx
    or ax, ax
    jnz .bmok
    inc ax                          ; a zero band would not terminate
.bmok:
    mov [pt_brmax4], ax
%ifdef PTF_UNDO
    mov byte [pt_pmw], 0            ; ...and not windowed until .win says so
%endif
    ; --- row 0 is the LAST row in the file, so the walk runs downward -------
    mov ax, [pt_ch]
    dec ax
    mul bx                          ; DX:AX = (ch-1) * stride
    add ax, [pt_hdrsz]
    adc dx, 0
    mov si, ax                      ; DI:SI = row 0's byte offset, 32 bits
    mov di, dx
    xor bx, bx                      ; BX = y*4, the table index
    mov cx, [pt_ch]
    cmp word [pt_tabseg], 0
    jne .tab
    jmp pt_ld_6                     ; no table claim: the notice window
.tab:
    cmp cx, [pt_tbcap]
    jbe .capok
    mov cx, [pt_tbcap]
.capok:
    push es
    mov es, [pt_tabseg]
    ; --- A CANVAS THAT FITS ONE SEGMENT IS ADDRESSED FLAT (KERN-MEGA-PLAN
    ; 14.13): every row is [pt_base] and its whole byte offset. That is the
    ; only form legal on a claim that came back an LDT SELECTOR - an
    ; OS88_HIGHMEM claim of 64KB or less on kern_mega, where `base + n` names
    ; nothing - and it is decided by the LAYOUT, not by the claim, so the undo
    ; image's `rowseg + [pt_undelta]` is exactly [pt_unseg] whichever kind
    ; either claim is. A bigger canvas has a claim over 64KB, which is
    ; conventional on every kernel, and keeps the granules. The same bytes
    ; either way, so the band blits and every row walk are unchanged
    cmp word [pt_cvparas], 0x1000
    ja .row
.flat:
    mov [es:bx], si
    mov ax, [pt_base]
    mov [es:bx+2], ax
    sub si, [pt_stride]
    add bx, 4
    loop .flat
.tdone:
    pop es
    jmp pt_ld_6
.row:
%ifndef APP_SMALL
    test byte [pt_base], 4          ; a SELECTOR: kern_mega in protected mode,
    jnz .win                        ; where `[pt_base] + n` names nothing
%endif
.rowl:
    mov ax, si
    and ax, 127
    mov [es:bx], ax                 ; 0..127 bytes into its 128-byte GRANULE...
    mov ax, si                      ; ...whose paragraph is DI:SI >> 4, four
    mov dx, di                      ; one-bit shifts through the pair: the
    shr dx, 1                       ; 8088 shifts by CL at four clocks a bit,
    rcr ax, 1                       ; so this is ~40 clocks a row cheaper than
    shr dx, 1                       ; `shl ax, 12` / `shr dx, 4` - which pays
    rcr ax, 1                       ; for the brmax `div` this routine took
    shr dx, 1                       ; over from pt_blit_1 (KERN-MEGA-MEMORY-
    rcr ax, 1                       ; PLAN MC7) many times over
    shr dx, 1
    rcr ax, 1
    and al, 0xF8                    ; (the segment a multiple of 8 paragraphs:
    add ax, [pt_base]               ; kern_mega's protected mode names memory in
    mov [es:bx+2], ax               ; 128-byte steps, docs/plans/KERN-MEGA-PLAN.md
                                    ; 3; real mode reaches the same byte either
                                    ; way) ...whose segment is [pt_base] + off>>4
    sub si, [pt_stride]             ; one row up in the file is one row down
    sbb di, 0                       ; in the picture
    add bx, 4
    loop .rowl
    jmp short .tdone

%ifndef APP_SMALL
    ; --- KERN_MEGA'S PROTECTED MODE (KERN-MEGA-MEMORY-PLAN MC7): a claim is
    ; an LDT SELECTOR, its limit is 64KB, and a granule of it is not a
    ; segment. So a canvas over 64KB is cut into WINDOWS 32KB apart, each a
    ; SEG_SUB selector reaching 64KB (or to the claim's end): window k starts
    ; k * 32KB into the claim and a row whose first byte is at O belongs to
    ; window O >> 15, at offset O & 7FFFh. Every row then fits its window
    ; with 32KB to spare, which is what pt_brmax4 above promised a band. The
    ; windows sit at FIXED offsets, not where the rows happen to fall, so a
    ; re-layout - a resize's two passes, a load - asks for the same ones and
    ; the kernel answers the same selectors: the LDT does not grow per
    ; resize. They MOVE with the claim (a rebase, no relocation proc) and go
    ; with it. pt_orowset and pt_srowset use the same windows.
.win:
    push si
    push di                         ; DI:SI = row 0's offset, the HIGHEST, so
    shl si, 1                       ; its window is the last one wanted
    rcl di, 1                       ; DI = row 0's window
    inc di
    mov [pt_nwin], di               ; ...and how many windows
    xor si, si
.wsel:
    mov ax, si
    mov dx, [pt_base]
    call pt_subwin
    push si
    add si, si
    mov [pt_cwin+si], dx            ; window k's selector
    pop si
    inc si
    cmp si, di
    jb .wsel
    pop di
    pop si
    mov es, [pt_tabseg]             ; (again: pt_subwin is a kernel call)
.wrow:
    mov ax, si
    and ax, 0x7FFF
    mov [es:bx], ax                 ; the offset in its window...
    mov ax, si
    mov dx, di
    shl ax, 1
    rcl dx, 1                       ; DX = its window
    add dx, dx
    xchg bx, dx
    mov ax, [pt_cwin+bx]
    xchg bx, dx
    mov [es:bx+2], ax               ; ...and that window's selector
    sub si, [pt_stride]
    sbb di, 0
    add bx, 4
    loop .wrow
%ifdef PTF_UNDO
    mov byte [pt_pmw], 1            ; the undo image is laid out the same way,
    call pt_uwins                   ; through windows of its own
%endif
    jmp .tdone
%endif   ; APP_SMALL - whose canvas is never over 64KB (PT_CW_MAX, PT_CH_MAX)

; -----------------------------------------------------------------------------
; pt_subwin - a 32KB-spaced WINDOW of a claim, under kern_mega (pt_layout)
; in:  DX = the claim (a selector), AX = the window, k
; out: DX = a data selector based k * 32KB into it reaching 64KB or to its
;      end - the claim itself for k = 0; preserves every other register
;
; OSAPI_SEG's SEG_SUB, which answers the same selector for the same window
; asked again. Only ever reached in protected mode: every caller is behind a
; selector test, and a real-mode kernel's answer would be DX + AX x 800h
; anyway. A REFUSAL (no LDT entry left - the LDT grows, so it is not
; expected) keeps DX, the claim itself, and says so once a session: NEVER
; the null selector, because an access through that does not fault -
; kern_mega's mega_null0 completes it as segment 0, the interrupt vector
; table. Every use of a window is at an offset under 32KB plus one row, so
; through the claim's own window 0 it lands in a wrong row OF OURS and in
; nobody else's memory - a damaged picture, which the toast says, where a
; null selector was a damaged machine. Not routed to a refusal: pt_resize's
; in-place passes ask while they move rows and have nothing to unwind to.
; -----------------------------------------------------------------------------
pt_subwin:
    or ax, ax
    jz .out
    push ax
    push bx
    push cx
    mov cl, 11
    shl ax, cl                      ; k * 800h paragraphs = k * 32KB
    xor cx, cx                      ; to the claim's end, 64KB at most
    mov bl, SEG_SUB
    call OSAPI_SEG
    jnc .ok
    cmp byte [pt_wno], 0            ; (DX kept: the claim - see above)
    jne .ok
    mov byte [pt_wno], 1            ; once a session
    push si
    mov si, pt_s_nowin
    call pt_msg_show
    pop si
.ok:
    pop cx
    pop bx
    pop ax
.out:
    ret

; -----------------------------------------------------------------------------
; pt_topacked - turn a four-plane canvas back into nibbles (SPEC.md 42.13.1)
; in:  nothing; out: [pt_planar] = 0, the canvas re-laid; preserves all
;      registers
;
; **IN PLACE, AND THAT IS SAFE FOR ONE REASON**: the two formats want the same
; stride at every width - ceil(w/2) rounded up to 4 IS 4*ceil(w/8) - so a row
; occupies the identical bytes either way and this reads a whole row out into
; pt_line before it writes any of it back. Nothing else in the canvas moves:
; not the row table, not the paragraph count, not the undo image.
;
; It is the answer to every gfx_blitp refusal and it runs at most ONCE, because
; it clears the flag that would ask again. What it costs is one pass over the
; picture - about a second on a 466x110 canvas on a 4.77MHz 8088 - at a moment
; the machine is already repainting everything, which is what an adapter
; changing under a window means. That is worth measuring against what it BUYS:
; the same canvas repaints in 164 ms through gfx_blitp and 1,161 ms through
; gfx_blit4, so the conversion pays for itself in one repaint and a bit.
;
; **EIGHT PUSHES, EIGHT POPS** (SPEC.md 42.13.1.1). This shipped saving SI and
; not restoring it, so the `ret` took the saved AX - which at the call site is
; the canvas's screen x - as its return address and the machine executed the
; package header. Every row it converted was right; it just never came back.
; Nothing in the shipped kernel can enter this routine, which is why
; tests/paintpack.py builds a NOPLANE one where every gfx_blitp refuses.
;
; **IT IS ONE LOOP, NOT TWO ROUTINES** (SPEC.md 42.13.1.2). It used to call
; pt_line_get and then pt_line_put, which is a planar row unpacked into one
; colour index a BYTE and then packed again - two passes and a 736-byte buffer
; between them to move eight bits. Fused, the four plane bytes of a column go
; straight into four packed bytes: 4,056 ms on a 466x110 canvas became 1,165,
; and the same shape pays on the SAVE side, where pt_line_get's planar loop is
; the GIF writer's row reader.
;
; THE UNDO IMAGE IS DROPPED rather than converted, and so is a four-plane
; CLIPBOARD (SPEC.md 42.13.3) - for the same reason and in the same breath:
; both are copies of rows in a format that no longer exists here. It is a copy of rows in the
; old format and there is no second pt_line to walk it with; a redo that came
; back in the wrong format would be a picture nobody drew.
; -----------------------------------------------------------------------------
; PT_UNPACKPAIR - one packed byte back into the four plane bytes
;
; PT_PACKPAIR with the ends swapped: the packed byte's top bit is the LEFT
; pixel's plane 3, so shifting it left and rolling the carry into DH, DL, AH
; and AL in turn puts each pixel's four bits back where they came from. Four
; of these fill all four plane bytes, and the first pixel ends at bit 7 of
; each - which is where a plane byte's first pixel lives.
%macro PT_UNPACKPAIR 1
    shl %1, 1
    rcl dh, 1                       ; plane 3 is the colour's high bit
    shl %1, 1
    rcl dl, 1
    shl %1, 1
    rcl ah, 1
    shl %1, 1
    rcl al, 1                       ; ...the LEFT pixel, all four planes
    shl %1, 1
    rcl dh, 1
    shl %1, 1
    rcl dl, 1
    shl %1, 1
    rcl ah, 1
    shl %1, 1
    rcl al, 1                       ; ...and the RIGHT one behind it
%endmacro

; PT_PACKPAIR - two pixels of a byte column into %1, high nibble first
;
; Eight shifts and eight rolls, and there is no cheaper way on this part: each
; pixel's colour is one bit out of each of four bytes, so gathering it IS four
; `shl`/`rcl` pairs. BL needs no zeroing - eight rolls replace all of it - and
; the pair comes out high nibble = LEFT pixel, which is exactly the packed
; byte. Two nibble tables and a 4KB lookup were measured against this and came
; out level (SPEC.md 42.13.1.2).
%macro PT_PACKPAIR 1
    shl dh, 1
    rcl %1, 1                       ; plane 3 is the colour's high bit
    shl dl, 1
    rcl %1, 1
    shl ah, 1
    rcl %1, 1
    shl al, 1
    rcl %1, 1                       ; ...and plane 0 its low one: the LEFT pixel
    shl dh, 1
    rcl %1, 1
    shl dl, 1
    rcl %1, 1
    shl ah, 1
    rcl %1, 1
    shl al, 1
    rcl %1, 1                       ; ...and the RIGHT one under it
%endmacro

%ifndef PT_ONEBIT                   ; SPEC.md 42.22.3: a one-bit canvas has no
                                    ; format to convert to or from, and only
                                    ; pt_blit_1's planar arm calls either
pt_topacked:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push bp
    cmp byte [pt_planar], 0
    je .out
    mov cx, [pt_ch]
    xor di, di
.row:
    push cx
    push di
    mov ax, di
    call pt_rowset                  ; ES:DI = the row's first byte
    ; --- STAGE THE WHOLE ROW, because the transpose cannot be done in place
    ; one column at a time: byte column j is READ at j, j+bpr, j+2bpr and
    ; j+3bpr and WRITTEN at 4j..4j+3, so column 1's write lands on column 4's
    ; plane-0 byte. Neither direction of the walk escapes it - backwards,
    ; column j's write covers plane 1's byte for every j below bpr/3 - so the
    ; row goes into pt_line first, which is [PT_CW_MAX] bytes against a
    ; stride that is at most half that.
    mov si, di                      ; the read side...
    push di                         ; ...and the write side, for afterwards
    mov bx, es
    mov cx, [pt_bpr]
    shl cx, 1                       ; 2*[pt_bpr] words IS the stride (above)
    mov ax, ds                      ; OUR segment, read before DS moves
    mov di, pt_line
    push ds
    mov es, ax
    mov ds, bx
    cld
    rep movsw                       ; the four plane rows, out of the canvas
    pop ds
    mov es, bx                      ; ...and ES back onto it
    pop di                          ; ES:DI = the row's first byte again
    mov bp, [pt_bpr]                ; the step from one staged plane to the next
    mov cx, bp                      ; ...and the byte columns to do
    xor si, si
.col:
    mov bx, si
    mov al, [pt_line+bx]            ; plane 0
    add bx, bp
    mov ah, [pt_line+bx]            ; plane 1
    add bx, bp
    mov dl, [pt_line+bx]            ; plane 2
    add bx, bp
    mov dh, [pt_line+bx]            ; plane 3
    inc si
    ; --- eight pixels, four packed bytes, no bounds test: the row's stride is
    ; 4*[pt_bpr] whichever format it holds, so the columns divide it exactly
    ; and the pixels past [pt_cw] in the last one were already nobody's.
    ; ...and BL then BH, so the pair of packed bytes goes out as a WORD.
    ; Little-endian puts BL at DI, which is the LEFT pair, so the halves land
    ; in the order they were built - one bus transaction instead of two.
    PT_PACKPAIR bl
    PT_PACKPAIR bh
    mov [es:di], bx
    PT_PACKPAIR bl
    PT_PACKPAIR bh
    mov [es:di+2], bx
    add di, 4
    dec cx                          ; ...and not `loop`: the unrolled column is
    jz .rowdone                     ; well past a short branch's reach, and so
    jmp .col                        ; is the row loop under it
.rowdone:
    pop di
    pop cx
    inc di
    dec cx
    jz .last
    jmp .row
.last:
    mov byte [pt_planar], 0
    mov word [pt_uy1], -1           ; a copy of rows in a format that is gone
    mov word [pt_uy2], -1           ; (the clipboard is KEPT: pt_paste
                                    ; converts one that does not match, SPEC.md
                                    ; 42.13.3.1)
.out:
    pop bp
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_toplanar - turn a packed canvas back into four planes (SPEC.md 42.13.1.3)
; in:  nothing; out: [pt_planar] = 1, the canvas re-laid; preserves all
;      registers
;
; pt_topacked's mirror, and everything true of that routine is true of this
; one: in place, because the two formats want the identical stride at every
; width; through pt_line, because the transpose cannot be done a byte column
; at a time in either direction (the reads and the writes of one column are
; four bytes apart one way and four times as far the other, so a column's
; write always lands on a column it has not read yet); and it drops the undo
; image and a PACKED clipboard, which are copies of rows in a format that is
; no longer here.
;
; **THE CALLER HAS ALREADY ASKED** whether the planes would be taken - SPEC.md
; 5.4.3.2's probe, from pt_blit - so this does not test the screen. Getting
; that wrong is not a wasted call but 2.4 seconds of picture handling: convert
; on a straddle, be refused, convert back.
; -----------------------------------------------------------------------------
pt_toplanar:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push bp
    cmp byte [pt_planar], 0
    jne .out                        ; already four planes
    mov cx, [pt_ch]
    xor di, di
.row:
    push cx
    push di
    mov ax, di
    call pt_rowset                  ; ES:DI = the row's first byte
    mov si, di                      ; the read side...
    push di                         ; ...and the write side, for afterwards
    mov bx, es
    mov cx, [pt_bpr]
    shl cx, 1                       ; 2*[pt_bpr] words IS the stride
    mov ax, ds                      ; OUR segment, read before DS moves
    mov di, pt_line
    push ds
    mov es, ax
    mov ds, bx
    cld
    rep movsw                       ; the packed row, out of the canvas
    pop ds
    mov es, bx                      ; ...and ES back onto it
    pop di                          ; ES:DI = plane 0's first byte column
    mov bx, [pt_bpr]                ; the step from one plane's row to the next
    mov bp, bx                      ; ...and the byte columns to do. BP is the
    xor si, si                      ; counter because CX holds the packed pair
.col:
    mov cx, [pt_line+si]            ; two packed bytes, four pixels
    PT_UNPACKPAIR cl
    PT_UNPACKPAIR ch
    mov cx, [pt_line+si+2]          ; ...and the other four
    PT_UNPACKPAIR cl
    PT_UNPACKPAIR ch
    add si, 4
    mov [es:di], al                 ; plane 0
    mov [es:bx+di], ah              ; plane 1
    add di, bx
    add di, bx
    mov [es:di], dl                 ; plane 2
    mov [es:bx+di], dh              ; plane 3
    sub di, bx
    sub di, bx
    inc di
    dec bp                          ; ...and not `loop`: the column is well
    jz .rowdone                     ; past a short branch's reach, and so is
    jmp .col                        ; the row loop under it
.rowdone:
    pop di
    pop cx
    inc di
    dec cx
    jz .last
    jmp .row
.last:
    mov byte [pt_planar], 1
    mov word [pt_uy1], -1           ; a copy of rows in a format that is gone
    mov word [pt_uy2], -1           ; (the clipboard is kept, as above)
.out:
    pop bp
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endif   ; PT_ONEBIT

; -----------------------------------------------------------------------------
; pt_rowset  - point ES:DI at the first byte of canvas row AX
; pt_urowset - the same row of the undo image
; in:  AX = row (inside the canvas)
; out: ES:DI = that row's first byte; AX preserved, clobbers BX and flags
;
; Every loop that walks a row calls one of these once per row and then indexes
; ES:[DI + x>>1], so the table costs eight instructions a row and nothing a
; pixel. The table is its own claim (SPEC.md 42.6.7), so ES points at it
; first and is then loaded from it - the one register this already returns.
; -----------------------------------------------------------------------------
pt_rowset:
    push bx
    mov bx, ax
    add bx, bx
    add bx, bx
    mov es, [pt_tabseg]
    mov di, [es:bx]
    mov es, [es:bx+2]
    pop bx
    ret

%ifdef PTF_UNDO
pt_urowset:
    push bx
    mov bx, ax
    add bx, bx
    add bx, bx
    mov es, [pt_tabseg]
    mov di, [es:bx]
    push ax
    mov ax, [es:bx+2]
    cmp byte [pt_pmw], 0
    jne .uwin
    add ax, [pt_undelta]
.useg:
    mov es, ax
    pop ax
    pop bx
    ret
.uwin:
    call pt_uwinof                  ; kern_mega's windows (pt_uwinof)
    jmp short .useg
%endif

; -----------------------------------------------------------------------------
; pt_canvas_init - stamp the DIB header, white the picture
; in:  a layout already adopted (pt_layout)
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_canvas_init:
    push ax
    call pt_bmp_hdr
    mov al, CWHITE
    call pt_wipe
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_wipe - fill the whole canvas with colour AL, without touching undo
; in:  AL = colour 0..15
; out: nothing; preserves all registers
;
; Row by row, because the canvas may span segments: one long rep stosw would
; wrap at 64KB and paint the start of the picture again.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; pt_cls - which of SPEC.md 39.4's three classes a colour index is in
; in:  AL = colour 0..15
; out: AL = 0 BLACK, 1 the 50% DITHER, 2 WHITE; preserves all other registers
;
; The reduction, and the ONLY place it is written: the two words above come
; from the kernel's own `gfx_inktab`, so "what does this colour look like with
; two" has one answer in this program rather than several that can disagree at
; the edges of the palette. It is therefore also the rule a colour picture is
; down-converted by (SPEC.md 42.23.6) and the rule the swatch strip is cut to.
;
; The class is an INDEX as well as an answer: pt_mono_pal is
; `db CBLACK, CLGRAY, CWHITE`, so `[pt_mono_pal + class]` is the colour a
; one-bit canvas can actually hold - which is what makes the clamp in
; pt_ncolset a table lookup rather than a third comparison.
;
; IT IS A TABLE AND NOT TWO SHIFTS, and that is worth the sixteen bytes: the
; first version read two 16-bit masks and did `shr bx, cl` on each, and an
; 8088 charges 8 + 4 PER BIT for a shift by CL - up to 68 clocks apiece. It
; was called per PIXEL from pt_line_put's decoder arm and cost most of the
; 199 cycles a pixel that arm measured (SPEC.md 42.25).
; -----------------------------------------------------------------------------
pt_cls:
    push bx
    mov bl, al
    and bl, 15
    xor bh, bh
    mov al, [pt_cls16+bx]
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_pat - the canvas BYTE a colour lays down on row DX (SPEC.md 42.23.1)
; in:  AL = colour 0..15, DX = the canvas row
; out: AL = 0x00 black, 0xFF white, 0xAA or 0x55 for the dither; preserves all
;      other registers
;
; **THE DITHER IS STORED, NOT THE GREY**, which is the whole of what a one-bit
; canvas can do that a `[pt_ncol]` of 2 could not. §39.4 reduces a middle grey
; to a checkerboard at DRAW time on every 1bpp screen in the system; a canvas
; of one bit can hold that checkerboard itself, so drawing with the grey
; swatch puts on the glass exactly what a 4bpp canvas put there - and, unlike
; the 4bpp one, what is saved to the file is what was seen.
;
; THE PHASE IS THE KERNEL'S AND IS NOT A CHOICE. `sw_pbit` answers
; `parity XOR 1` for the dither class, where parity is (x+y) & 1 - so a pixel
; is WHITE when x+y is EVEN. Bit 7 is the leftmost pixel and a byte column
; starts at an even x, so an even row is 1010_1010b = 0xAA and an odd row its
; complement. Getting this the other way up would draw the right pattern in
; the wrong phase, which is invisible in a screenshot of one canvas and
; obvious the moment a dithered area meets a dithered window frame.
; -----------------------------------------------------------------------------
pt_pat:
    call pt_cls
    or al, al
    jz .out                         ; 0 -> 0x00, black
    dec al
    jz .dither
    mov al, 0xFF                    ; 2 -> white
    ret
.dither:
    mov al, 0xAA                    ; even row: white at x+y even, bit 7 first
    test dl, 1
    jz .out
    mov al, 0x55
.out:
    ret

; -----------------------------------------------------------------------------
pt_wipe:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
%ifdef PT_ONEBIT
    mov [pt_blankc], al             ; .one asks pt_pat for each row's word
%else
    mov bl, al
    mov cl, 4
    shl al, cl
    or al, bl
    mov ah, al                      ; AX = the colour in all four nibbles
    mov dx, ax                      ; ...banked WHOLE, because .row stores it as
                                    ; the fill word. It once kept the bare
                                    ; colour in DH for .planar's benefit and
                                    ; that is precisely the high half .row
                                    ; writes: a CWHITE wipe laid 0x0FFF instead
                                    ; of 0xFFFF, so every fourth pixel of a
                                    ; blank canvas came out colour 0 - vertical
                                    ; lines a pixel wide, on both 1bpp adapters
                                    ; and in the saved .BMP with them
    mov [pt_blankc], bl             ; SPEC.md 42.15: the canvas is about to be
%endif
    cmp byte [pt_ikeep], 0          ; ONE COLOUR, and this is the only thing
    jne .kept                       ; in Paint that makes it so - so every band
    call pt_iclear                  ; goes empty (SPEC.md 42.18), unless a
.kept:                              ; RESIZE is wiping the ground it is about
                                    ; to copy the old picture back onto
    xor si, si                      ; SI = row
    cld
%ifndef PT_ONEBIT
    cmp byte [pt_1bpp], 0
    jne .one
    cmp byte [pt_planar], 0
    jne .planar
.row:
    mov ax, si
    call pt_rowset                  ; ES:DI = the row
    mov cx, [pt_stride]
    shr cx, 1                       ; whole words: the stride is a multiple of 4
    mov ax, dx
    rep stosw
    inc si
    cmp si, [pt_ch]
    jb .row
    jmp short .done
%endif

    ; --- ONE BIT (SPEC.md 42.23): the same `rep stosw` over [pt_stride], but
    ; THE WORD IS ASKED FOR PER ROW rather than banked once - a wipe in the
    ; dither class is 0xAAAA on even rows and 0x5555 on odd ones (42.23.1), so
    ; a blank canvas can be a checkerboard and [pt_blankc] still names one
    ; colour. Both bytes of the word carry the same pattern because a byte is
    ; eight pixels and eight is even.
.one:
    mov ax, si
    call pt_rowset                  ; ES:DI = the row; AX and SI both survive
    mov dx, si                      ; pt_pat wants the row in DX and the colour
    mov al, [pt_blankc]             ; in AL, and leaves ES, DI and SI alone
    call pt_pat
    mov ah, al                      ; AX = the pattern, both bytes
    mov cx, [pt_stride]
    shr cx, 1
    rep stosw
    inc si
    cmp si, [pt_ch]
    jb .one
%ifndef PT_ONEBIT
    jmp short .done

    ; --- FOUR PLANES, and they are CONTIGUOUS within a row, so the four runs
    ; follow each other with no pointer arithmetic between them
.planar:
    mov ax, si
    call pt_rowset
    mov bl, dl                      ; the DUPLICATED byte, and .pwpl may have it
                                    ; whole: it tests bit 0 four times over a
                                    ; shift, and bit k of `n | n << 4` is bit k
                                    ; of the nibble for every k it reaches
    mov bh, 4
.pwpl:
    xor al, al
    test bl, 1
    jz .pw0
    mov al, 0xFF
.pw0:
    mov cx, [pt_bpr]
    rep stosb
    shr bl, 1
    dec bh
    jnz .pwpl
    inc si
    cmp si, [pt_ch]
    jb .planar
%endif
.done:
    jmp pt_ld_7

; -----------------------------------------------------------------------------
; pt_bmp_hdr - write the 118-byte DIB header that precedes row 0
; in:  [pt_ch]
; out: nothing; preserves all registers
;
; BITMAPFILEHEADER + BITMAPINFOHEADER + a 16-entry RGBQUAD palette, which is
; the standard EGA/VGA set (pt_pal_rgb) so the file opens with the right
; colours on any host. biHeight is positive: the rows behind this header are
; bottom-up, which is what makes a save a single write of the segment.
; -----------------------------------------------------------------------------
pt_bmp_hdr:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    ; The 54 fixed bytes come from a template rather than two dozen immediate
    ; stores: the same bytes, a third of the code, and a header you can read as
    ; a header. Only four fields are not constant.
    mov ax, [pt_base]
    mov es, ax
    xor di, di
    mov si, pt_hdrtpl
%ifdef PT_ONEBIT
    mov cx, PT_BMPHDR1 / 2          ; the WHOLE header: the small arm's template
%else                               ; is the one-bit one, palette and all
    mov cx, 27
%endif
    cld
    rep movsw
    mov ax, [pt_ch]
    mul word [pt_stride]            ; DX:AX = pixel bytes - 32 bits, because a
    mov cx, ax                      ; big canvas is more than 64KB and bfSize
    mov si, dx                      ; has to carry all of it
    add ax, [pt_hdrsz]
    mov [es:2], ax                  ; bfSize, low word...
    mov ax, si
    adc ax, 0
    mov [es:4], ax                  ; ...and high
    mov ax, [pt_cw]
    mov [es:18], ax                 ; biWidth
    mov ax, [pt_ch]
    mov [es:22], ax                 ; biHeight (positive = bottom-up)
    mov [es:34], cx                 ; biSizeImage, both words
    mov [es:36], si
%ifndef PT_ONEBIT
    mov di, 54
    cmp byte [pt_1bpp], 0
    je .pal16
    ; --- ONE BIT A PIXEL (SPEC.md 42.23.2): three fields of the template are
    ; wrong for this depth and the palette is two entries rather than sixteen.
    ; The pair is written out as BGRA rather than reduced from pt_pal_rgb,
    ; because index 1 there is BLUE - the two colours this file uses are
    ; entries 0 and 15 of that table and nothing in between, so a loop over it
    ; would need the stride of a table it is not walking.
    ;
    ; **1 IS WHITE, and that is the whole reason the polarity is this way up**
    ; (SPEC.md 42.23.1): it is what a standard 1bpp BMP means AND what
    ; gfx_blit1 takes at `rep movsw`'s 12.5 clocks a byte instead of the
    ; complementing loop's 17 (SPEC.md 5.4.2.2). The intuitive polarity - a set
    ; bit is ink - would have cost 36% of every canvas blit for ever.
    mov word [es:10], PT_BMPHDR1    ; bfOffBits, and its high word is already 0
    mov word [es:28], 1             ; biBitCount
    mov word [es:46], 2             ; biClrUsed
    mov si, pt_pal1
    mov cx, 4
    rep movsw
    jmp short .paldone
.pal16:
    mov si, pt_pal_rgb              ; 16 x RGB -> 16 x BGRA
    mov cx, 16
.pal:
    mov al, [si+2]
    mov [es:di], al                 ; blue
    mov al, [si+1]
    mov [es:di+1], al               ; green
    mov al, [si]
    mov [es:di+2], al               ; red
    mov byte [es:di+3], 0
    add si, 3
    add di, 4
    loop .pal
.paldone:
%endif
    jmp pt_ld_7

; -----------------------------------------------------------------------------
; pt_font_init - remember where the kernel keeps its 8x8 glyphs
; in:  nothing
; out: [pt_fseg]:[pt_foff] -> glyph 32 (the space); preserves all registers
;
; The text tool writes glyph pixels into the CANVAS rather than onto the
; screen, so it needs the bitmaps themselves, not font_char. This used to be
; font_init's probe re-run inside the package - int 10h AX=1130h with the
; kernel's own F000:FA6E fallback behind it - forty lines to arrive at the
; table the kernel had already built. OSAPI_FONT_GLYPHS hands it over
; (SPEC.md 6/20.3), which also means the picture gets the same typeface the
; UI does on every adapter, rather than whatever the BIOS happens to hold.
;
; The glyphs stay where they are and are fetched eight bytes at a time
; (pt_gfetch) rather than copied into 760 bytes of our own bss, which is 3.8%
; of everything this package is allowed to be.
; -----------------------------------------------------------------------------
pt_font_init:
    push ax
    push cx
    push dx                         ; the slot answers the table's SEGMENT in
    push si                         ; DX now, and this proc preserves it
    call OSAPI_FONT_GLYPHS          ; DX:SI = the table, AL = the first code
    mov [pt_foff], si               ; it covers (32). The SEGMENT comes from
    mov [pt_fseg], dx               ; the call now - it is not KERNEL_SEG
    pop si
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_org - latch the content and canvas origins for this callback
; in:  BX = window ptr
; out: [pt_ox]/[pt_oy] = content origin, [pt_cx0]/[pt_cy0] = canvas origin,
;      [pt_stripy] = content y of the bottom strip; preserves all registers
;
; Every callback starts here: the window moves between calls, and the record
; is the truth about where it is (SPEC.md 11).
; -----------------------------------------------------------------------------
pt_org:
    push ax
    push bx
    push cx                         ; CX too: pt_click calls this while CX/DX
    push dx                         ; still hold the click point
    cmp byte [pt_fsx], 0            ; the ONE place full screen is a different
    jne .fsx                        ; answer (SPEC.md 42.7) - everything else
                                    ; in this app, the palette, the divider,
                                    ; the canvas, the strip and the whole click
                                    ; ladder, is derived from the four words
                                    ; below and follows for free
    call OSAPI_WM_CONTENT           ; AX = content left, DX = content top
    push ax
    push dx
    call OSAPI_WM_GEOM              ; CX/DX = the CONTENT box (SPEC.md 41).
    mov [pt_contw], cx              ; This used to be [es:bx+W_W] - 2 and
    mov [pt_conth], dx              ; [es:bx+W_H] - TITLE_H - 1, open-coded
    pop dx                          ; here, which is the same arithmetic with
    pop ax                          ; nothing to say about a window that has
    jmp short .org                  ; no title bar
.fsx:
    call OSAPI_FSX_SURF             ; the bracket owns ONE DISPLAY, and it says
    jnc .fsok                       ; which (SPEC.md 53.7.1): AX = x, BX = y,
    xor ax, ax                      ; CX = w, DX = h. The window record still
    xor bx, bx                      ; describes a window - one nothing can see,
    mov cx, [pt_scrw]               ; and one the kernel puts back for us when
    mov dx, [pt_scrh]               ; the bracket ends
.fsok:                              ;
                                    ; IT USED TO BE (0,0) PLUS THE SCREEN, and
                                    ; that is only the same answer while the
                                    ; desktop is one display: a same-mode
                                    ; bracket does not collapse a two-display
                                    ; one (39.18.3), so (0,0) is the PRIMARY
                                    ; and Paint fullscreened on the second
                                    ; monitor drew its whole face over the
                                    ; OTHER one. The refusal path above is the
                                    ; historical answer, which cannot be
                                    ; reached from inside a bracket
    mov [pt_contw], cx
    mov [pt_conth], dx
    mov dx, bx                      ; ...and .org below wants the origin in
                                    ; AX/DX, which is WM_CONTENT's pairing
.org:
    mov [pt_ox], ax
    mov [pt_oy], dx
    add ax, PT_CV_X
    mov [pt_cx0], ax
    mov [pt_cy0], dx
    call pt_stripset
    ; --- the strip's right-hand controls are anchored to the right edge, clear
    ; --- of the grow box, and the swatch row takes what is left -------------
    mov ax, [pt_contw]
    sub ax, PT_GROW + PT_BTN_W16
    mov [pt_fntx], ax
    sub ax, PT_BTN_W16 + 2
    mov [pt_filx], ax
    sub ax, PT_SW_X + 4             ; pixels available to the swatches
    js .nosw
    ; --- narrow the swatches before dropping any of them ---------------------
    ; A colour you cannot see is worse than a colour you have to aim at, so the
    ; pitch shrinks from PT_SW_DX down to PT_SW_MIN first and only then does the
    ; count start to give.
    mov bx, ax                      ; BX = pixels available
    xor dx, dx
    mov cx, dx
    mov cl, [pt_ncol]
    mov ax, bx
    div cx                          ; AX = pitch that would fit them all
    cmp ax, PT_SW_DX
    jbe .pitch
    mov ax, PT_SW_DX                ; never wider than the design pitch
.pitch:
    cmp ax, PT_SW_MIN
    jae .havep
    mov ax, PT_SW_MIN               ; ...and never tighter than a fingertip
.havep:
    mov [pt_swdx], ax
    dec ax
    mov [pt_swsz], ax               ; one pixel of gap between them
    mov ax, bx
    xor dx, dx
    div word [pt_swdx]              ; how many fit at that pitch
    cmp ax, cx
    jbe .nsw
    mov ax, cx
.nsw:
    mov [pt_nsw], ax
    jmp short .out
.nosw:
    mov word [pt_nsw], 0
    mov word [pt_swdx], PT_SW_DX
    mov word [pt_swsz], PT_BW
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_stripset - where the bottom strip sits, content-relative
; in:  [pt_ch] = the canvas, [pt_conth] = the content box
; out: [pt_stripy]; preserves all registers
;
; Flush with the BOTTOM of the content, not one row under the canvas. In a
; WINDOW those are the same row by construction - [pt_conth] is the canvas plus
; the separator plus PT_STRIP_H - so this changes nothing there and the two
; expressions agree to the pixel. On the fullscreen surface (SPEC.md 42.7) they
; are 67 rows apart on every adapter, that being exactly the chrome a window
; costs and exactly what the canvas may NOT grow into, and a strip left
; floating in the middle of the screen with white below it reads as a broken
; layout rather than a deliberate one.
;
; It is also what keeps pt_strip_click honest: that ladder tests only that the
; click is at or below [pt_stripy] and never that it is above the strip's last
; row, which is safe precisely because the strip ends where the content does.
; -----------------------------------------------------------------------------
pt_stripset:
    push ax
    push bx
    mov ax, [pt_conth]
    sub ax, PT_STRIP_H
    mov bx, [pt_ch]
    inc bx                          ; the separator row is the canvas's last
    cmp ax, bx                      ; row plus one, and the strip can never be
    jge .set                        ; above it however short the content is
    mov ax, bx
.set:
    mov [pt_stripy], ax
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_clip - clip the pending rectangle to the canvas
; in:  [pt_rx1],[pt_ry1],[pt_rx2],[pt_ry2] - SIGNED canvas coords, ordered
;      (x1<=x2, y1<=y2; callers normalise)
; out: CF=1 nothing left, else [pt_cx1]..[pt_cy2] = the clipped rectangle;
;      preserves all registers
;
; Signed throughout: a brush dab centred one pixel inside the left edge has a
; negative x1 by design, and so does every stroke the user drags off the
; canvas. Rejecting early is also what makes dragging far outside cheap - the
; step loop still runs, but no gfx call is made.
; -----------------------------------------------------------------------------
pt_clip:
    push ax
    mov ax, [pt_rx1]
    cmp ax, [pt_cw]
    jge .empty
    or ax, ax
    jns .x1ok
    xor ax, ax
.x1ok:
    mov [pt_cx1], ax
    mov ax, [pt_rx2]
    or ax, ax
    js .empty
    cmp ax, [pt_cw]
    jl .x2ok
    mov ax, [pt_cw]
    dec ax
.x2ok:
    mov [pt_cx2], ax
    mov ax, [pt_ry1]
    cmp ax, [pt_ch]
    jge .empty
    or ax, ax
    jns .y1ok
    xor ax, ax
.y1ok:
    mov [pt_cy1], ax
    mov ax, [pt_ry2]
    or ax, ax
    js .empty
    cmp ax, [pt_ch]
    jl .y2ok
    mov ax, [pt_ch]
    dec ax
.y2ok:
    mov [pt_cy2], ax
    mov ax, [pt_cx1]
    cmp ax, [pt_cx2]
    jg .empty
    mov ax, [pt_cy1]
    cmp ax, [pt_cy2]
    jg .empty
    pop ax
    clc
    ret
.empty:
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; pt_rect - THE drawing primitive: fill a canvas rectangle and mirror it to
;           the screen with one gfx_fill
; in:  [pt_rx1]..[pt_ry2] = signed, ordered canvas rect; [pt_ink] = colour
;      (the OPERATION's colour - [pt_col] is the user's chosen one, which the
;      eraser and a paste must not disturb); [pt_noscr] non-zero to write
;      pixels only; gfx lock held by the caller unless [pt_noscr] is set
; out: nothing; preserves all registers
;
; Brush dabs, stroke edges, eraser, shape outlines and fills, text pixels,
; selection clears and paste rows all come through here, which is why the
; nibble edge masks are computed once per call and the row loop is a
; `rep stosb` between two read-modify-writes. The screen half is a single
; gfx_fill: the kernel's own clipping and its adapter dispatch
; (SPEC.md 32/39.5) then apply, so the same call is correct on all three
; adapters.
; -----------------------------------------------------------------------------
pt_rect:
    push ax
    push bx
    push cx
    push dx
    push di
    push es
    call pt_clip
    jc .out
    mov ax, [pt_cx1]                ; SPEC.md 42.18: the CLIPPED rect into the
    mov bx, [pt_cy1]                ; table, which is why this sits here and
    mov cx, [pt_cx2]                ; not at the entry - a band wants the real
    mov dx, [pt_cy2]                ; x, and a rect clipped away marks nothing
    call pt_imark
    cmp byte [pt_defer], 0          ; SPEC.md 42.8.8: a stroke in flight writes
    je .live                        ; the SCREEN only and banks its points; the
    jmp .toscreen                   ; canvas and the undo image catch up at the
.live:                              ; release, where the canvas still holds the
                                    ; picture the undo image needs
%ifdef PTF_UNDO
    cmp byte [pt_uoff], 0           ; SPEC.md 42.8.8.2: the replay has already
    jne .marked                     ; marked this chord's whole box, ONCE
    call pt_ublocks                 ; SPEC.md 42.8.6: only the BLOCKS touched
    mov ax, [pt_cy1]
    mov dx, [pt_cy2]
    push bx
    mov bl, [pt_ubacc]
    call pt_umark_b
    pop bx
.marked:
%endif

%ifndef PT_ONEBIT
    ; --- edge masks and the middle run, once for every row -------------------
    mov al, [pt_ink]
    mov bl, al
    mov cl, 4
    shl bl, cl
    or bl, al                       ; the colour in both nibbles, and it goes
    mov [pt_fbyte], bl              ; to memory: BX becomes the row index below
    mov ax, [pt_cx1]
    mov cx, ax
    shr ax, 1
    mov [pt_lb], ax                 ; left byte index within the row
    mov dx, [pt_cx2]
    mov di, dx
    shr dx, 1
    sub dx, ax
    mov [pt_span], dx               ; right byte - left byte
    mov byte [pt_lmask], 0
    test cl, 1
    jz .lm
    mov byte [pt_lmask], 0xF0       ; x1 is a low nibble: keep the high one
.lm:
    mov byte [pt_rmask], 0
    test di, 1
    jnz .rm
    mov byte [pt_rmask], 0x0F       ; x2 is a high nibble: keep the low one
.rm:
    or dx, dx
    jnz .wide
    mov al, [pt_rmask]              ; one byte holds both edges
    or [pt_lmask], al
.wide:
    mov al, [pt_lmask]
    not al
    and al, bl
    mov [pt_lval], al
    mov al, [pt_rmask]
    not al
    and al, bl
    mov [pt_rval], al
%endif

    ; --- ...and the same three facts in BITS, for four planes (SPEC.md 42.13)
    ; **AND FOR ONE** (SPEC.md 42.23), which wants the identical arithmetic:
    ; eight pixels to a byte is eight pixels to a byte whether that byte is one
    ; plane of four or the whole picture, so the left column, the span and the
    ; two edge masks below are computed once and read by both arms.
%ifndef PT_ONEBIT
    cmp byte [pt_1bpp], 0
    jne .bits
    cmp byte [pt_planar], 0
    je .packed
.bits:
%endif
    ; BOTH BYTE COLUMNS FIRST, and the two masks after (SPEC.md 42.13.2):
    ; `mov ah, 0xFF` writes the high half of the register the left column is
    ; sitting in, so a `sub dx, ax` on the far side of it subtracts 0x0F02
    ; rather than 2. It shipped that way and the span came out 61,696 - a
    ; `rep stosb` of very nearly the whole segment, four times a row, for a
    ; one-pixel dab. The canvas is stored bottom row first, so the smear ran
    ; from the row being drawn to the TOP of the picture; and the screen half
    ; below is one gfx_fill of the rect that was ASKED for, so the stroke
    ; looked right until the next full repaint.
    mov ax, [pt_cx1]
    shr ax, 1
    shr ax, 1
    shr ax, 1
    mov [pt_plb], ax                ; left byte column
    mov dx, [pt_cx2]
    shr dx, 1
    shr dx, 1
    shr dx, 1
    sub dx, ax
    mov [pt_pspan], dx              ; right byte column - left
    mov cx, [pt_cx1]
    and cl, 7
    mov ah, 0xFF
    shr ah, cl                      ; the left byte's bits INSIDE the rect
    mov [pt_plins], ah
    mov cx, [pt_cx2]
    and cl, 7
    xor cl, 7
    mov ah, 0xFF
    shl ah, cl                      ; ...and the right byte's
    mov [pt_prins], ah
    or dx, dx
    jnz .pwide
    and ah, [pt_plins]              ; one byte holds both edges
    mov [pt_plins], ah
    mov [pt_prins], ah
.pwide:
    mov al, [pt_plins]
    not al
    mov [pt_plkeep], al
    mov al, [pt_prins]
    not al
    mov [pt_prkeep], al
%ifdef PT_ONEBIT
    cld
    mov bx, [pt_cy1]                ; BX = the row being filled
    ; --- ONE BIT, the only canvas the small arm has (SPEC.md 42.22.3): the
    ; plane loop below run once, with its loop control and its saves gone,
    ; and the row's pattern (42.23.1) asked for per row as it always was
.prow:
    mov ax, bx
    call pt_rowset
    add di, [pt_plb]
    mov dx, bx
    mov al, [pt_ink]
    call pt_pat                     ; AL = 00 / FF / AA / 55; keeps the rest
    mov [pt_pval], al
    mov al, [es:di]
    and al, [pt_plkeep]
    mov ah, [pt_pval]
    and ah, [pt_plins]
    or al, ah
    mov [es:di], al
    mov cx, [pt_pspan]
    jcxz .prdone
    dec cx
    inc di
    mov al, [pt_pval]
    jcxz .prright
    rep stosb
.prright:
    mov al, [es:di]
    and al, [pt_prkeep]
    mov ah, [pt_pval]
    and ah, [pt_prins]
    or al, ah
    mov [es:di], al
.prdone:
    inc bx
    cmp bx, [pt_cy2]
    jbe .prow
%else
.packed:
    cld
    mov bx, [pt_cy1]                ; BX = the row being filled
    cmp byte [pt_1bpp], 0
    jne .prow
    cmp byte [pt_planar], 0
    jne .prow
.row:
    mov ax, bx
    call pt_rowset                  ; ES:DI = the row's first byte
    add di, [pt_lb]
    mov al, [es:di]                 ; left (or only) byte
    and al, [pt_lmask]
    or al, [pt_lval]
    mov [es:di], al
    mov cx, [pt_span]
    jcxz .rowdone                   ; single byte: the masks were merged
    dec cx                          ; CX = full bytes between the edges
    inc di
    mov al, [pt_fbyte]
    jcxz .right
    rep stosb                       ; DI lands on the right edge byte
.right:
    mov al, [es:di]
    and al, [pt_rmask]
    or al, [pt_rval]
    mov [es:di], al
.rowdone:
    inc bx
    cmp bx, [pt_cy2]
    jbe .row
    jmp short .toscreen

    ; --- FOUR PLANES: the identical shape - a masked edge byte, a `rep stosb`
    ; and a masked edge byte - run four times a row, with the fill byte 00 or
    ; FF by the ink's bit for that plane. DI is banked per plane because the
    ; `rep stosb` leaves it wherever the span ended.
.prow:
    mov ax, bx
    call pt_rowset
    add di, [pt_plb]
    mov dl, [pt_ink]
    mov dh, 4
    cmp byte [pt_1bpp], 0
    je .prpl
    ; --- ONE PLANE, and the fill byte is THE ROW'S PATTERN rather than a bit
    ; of the colour index (SPEC.md 42.23.1). `test dl, 1` below would read bit
    ; 0 of the palette index, which is right for black and white by luck and
    ; wrong for every colour between them - and the dither class needs a whole
    ; byte that ALTERNATES with the row, which no single bit can carry. So the
    ; pattern is computed here, per row, and .prpl's own derivation is skipped.
    push ax
    push dx
    mov dx, bx                      ; BX is the row this pass is filling
    mov al, [pt_ink]
    call pt_pat                     ; AL = 00 / FF / AA / 55
    mov [pt_pval], al
    pop dx
    pop ax
    mov dh, 1
    jmp short .prv1
.prpl:
    xor al, al
    test dl, 1
    jz .prv
    mov al, 0xFF
.prv:
    mov [pt_pval], al
.prv1:
    push di
    mov al, [es:di]
    and al, [pt_plkeep]
    mov ah, [pt_pval]
    and ah, [pt_plins]
    or al, ah
    mov [es:di], al
    mov cx, [pt_pspan]
    jcxz .prdone
    dec cx
    inc di
    mov al, [pt_pval]
    jcxz .prright
    rep stosb
.prright:
    mov al, [es:di]
    and al, [pt_prkeep]
    mov ah, [pt_pval]
    and ah, [pt_prins]
    or al, ah
    mov [es:di], al
.prdone:
    pop di
    add di, [pt_bpr]
    shr dl, 1
    dec dh
    jnz .prpl
    inc bx
    cmp bx, [pt_cy2]
    jbe .prow
%endif
.toscreen:

    cmp byte [pt_noscr], 0
    jne .out
    mov al, [pt_ink]
    call OSAPI_SET_COLOR
    mov ax, [pt_cx1]
    add ax, [pt_cx0]
    mov bx, [pt_cy1]
    add bx, [pt_cy0]
    mov cx, [pt_cx2]
    add cx, [pt_cx0]
    mov dx, [pt_cy2]
    add dx, [pt_cy0]
    call OSAPI_GFX_FILL
.out:
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_umark - copy rows AX..DX into the undo image, once each
; in:  AX = first row, DX = last row (both already clipped to the canvas)
; out: nothing; preserves all registers
;
; This is what makes undo affordable. A full-canvas snapshot on every
; mouse-down would cost 62,720 bytes of copying before the first pixel
; appears - a visible hitch at the start of every stroke. Instead the
; generation starts with an empty row bitmap (pt_undo_new) and a row is
; copied the first time something touches it, so a small stroke pays for the
; handful of rows it crosses and only a whole-canvas operation pays in full.
;
; Row copies need DS = PT_CVSEG for `rep movsw`, which means the bitmap
; itself is unreachable while DS is switched - hence the switch is inside the
; per-row body, around the string move alone. BP carries the row offset
; because consecutive rows are exactly PT_STRIDE apart (downward: the rows
; are stored bottom-up), so no table lookup is needed once the first row is
; located.
%ifdef PTF_UNDO
; -----------------------------------------------------------------------------
pt_umark:
    push bx
    mov bl, 0xFF                    ; the WHOLE row, which is what this
    call pt_umark_b                 ; routine's four other callers want -
    pop bx                          ; paste, the box fill, New and a load all
    ret                             ; snapshot whole rows (SPEC.md 42.8.6)

; -----------------------------------------------------------------------------
; pt_umark_b - the same, for the BLOCKS in BL only (SPEC.md 42.8.6)
; in:  AX = first row, DX = last row, BL = block mask; gfx lock held
; out: nothing; preserves all registers
;
; A row is [pt_stride] bytes and the 8px nib covers four or five of them, so
; saving the whole row copied about 28 times what it protected - and a y-major
; chord meets a new row every step, so it paid that at every step. Block b is
; canvas bytes [b<<pt_ushf, min((b+1)<<pt_ushf, stride)).
;
; NOTHING HERE KNOWS THE DEPTH and that is not luck: [pt_ushf] is derived from
; the live stride by pt_layout, so a one-bit row (SPEC.md 42.23) is 56 bytes
; against 224 and the shift comes out 3 against 5 with the same "at most eight
; blocks a row" property. The one undo routine that DOES know is pt_ublocks,
; because it turns a PIXEL range into a byte range.
; -----------------------------------------------------------------------------
pt_umark_b:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    cmp byte [pt_haveundo], 0
    je .out                         ; no undo image on this machine (SPEC 41.8)
    cmp byte [pt_undo_off], 0
    jne .out                        ; we ARE the undo: do not re-snapshot
    mov [pt_ubneed], bl
    mov bx, ax                      ; BX = row counter
    cld
    mov es, [pt_tabseg]             ; the mask is in the table claim (SPEC.md
                                    ; 42.6.7); pt_ucopy keeps ES
.loop:
    mov si, [pt_tbum]
    add si, bx
    mov al, [es:si]
    not al
    and al, [pt_ubneed]             ; AL = the blocks this row still owes
    jz .next
    or [es:si], al
    mov [pt_ubmiss], al
    mov ax, bx
    call pt_ucopy
.next:
    inc bx
    cmp bx, dx
    jbe .loop
    mov byte [pt_undo_ok], 1
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_ucopy - the blocks in [pt_ubmiss] of canvas row AX, into the undo image
; in:  AX = row; out: nothing; preserves all registers
;
; The two images share a row OFFSET and differ only by [pt_undelta]
; paragraphs, which is what keeps this to one row table - or, on kern_mega's
; windowed layout, by which of their own windows the row is in (pt_uwinof).
; Either way the undo row's segment is worked out ONCE, here, and ES holds it
; for every block: the copy only ever moves DS. pt_rowset is inlined for the
; same reason - this runs once per row a stroke touches, and the call, its
; push and pop and the ES round trip were more than the per-row test
; (KERN-MEGA-MEMORY-PLAN MC7) costs.
; -----------------------------------------------------------------------------
pt_ucopy:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov bx, ax
    add bx, bx
    add bx, bx
    mov es, [pt_tabseg]             ; (set again below, before it is used)
    mov di, [es:bx]                 ; DI = the row's first byte...
    mov bp, [es:bx+2]               ; BP = the canvas segment, as a value
    mov ax, bp
    add ax, [pt_undelta]            ; ...and the undo image's, by the delta
    cmp byte [pt_pmw], 0
    je .useg
    mov ax, bp
    call pt_uwinof                  ; ...or by its window, under kern_mega
.useg:
    mov es, ax                      ; ES = the undo row, for every block
    mov [pt_urbase], di
    xor bx, bx                      ; BX = block index
.blk:
    mov al, [pt_bit8+bx]
    test [pt_ubmiss], al
    jz .next
    mov cl, [pt_ushf]
    mov ax, bx
    shl ax, cl
    mov dx, ax                      ; DX = the block's first byte
    cmp dx, [pt_stride]             ; ...AND A ROW HAS AT MOST EIGHT BLOCKS,
    jae .next                       ; not exactly eight (SPEC.md 42.8.6.1)
    mov ax, 1
    shl ax, cl                      ; AX = the block size
    add ax, dx
    cmp ax, [pt_stride]             ; ...clipped at the row's end, which is
    jbe .have                       ; the only block that is not a full one
    mov ax, [pt_stride]
.have:
    sub ax, dx
    shr ax, 1                       ; AX = words (a block is always even:
    jz .next                        ; pt_ushf is never 0 and the stride is a
    mov cx, ax                      ; multiple of 4)
    mov di, [pt_urbase]
    add di, dx
    mov si, di                      ; ES:DI = the undo row
    push ds
    mov ds, bp                      ; DS:SI = the canvas row
    rep movsw
    pop ds
.next:
    inc bx
    cmp bx, 8
    jb .blk
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_uswap_row - EXCHANGE the blocks in [pt_ubmiss] of row AX with the undo
;                image (SPEC.md 42.8.6). pt_ucopy's shape, swapping instead of
;                copying, so "Undo" and "Redo" stay the same instruction.
; in:  AX = row; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_uswap_row:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov bx, ax                      ; pt_rowset, inlined as in pt_ucopy
    add bx, bx
    add bx, bx
    mov es, [pt_tabseg]
    mov di, [es:bx]
    mov bp, [es:bx+2]               ; BP = the canvas segment, a value
    mov ax, bp
    add ax, [pt_undelta]            ; the undo row's segment, ONCE a row
    cmp byte [pt_pmw], 0
    je .useg
    mov ax, bp
    call pt_uwinof                  ; (kern_mega's windows: pt_uwinof)
.useg:
    mov [pt_urseg], ax
    mov [pt_urbase], di
    cld                             ; lodsw below; nothing above promises DF
    mov dl, [pt_ubmiss]             ; DL = the blocks this row saved, bit 0
    xor bx, bx                      ; the leftmost; BX = the block in hand
    ; --- SPEC.md 42.8.6.2: a RUN of saved blocks is one exchange, not one per
    ; block, and the inked mark moved up to pt_undo_swap - once a swap rather
    ; than once a row. Per row that is 3,878 cycles -> ~2,300 on a one-bit
    ; canvas whose eight blocks are seven bytes each: the setup was costing
    ; more than the words it moved
.scan:
    shr dl, 1
    jnc .next                       ; block BX was not saved
    mov si, bx                      ; the run starts here...
.grow:
    inc bx
    cmp bx, 8
    jae .run
    shr dl, 1
    jc .grow                        ; ...and takes every saved block after it
.run:
    mov cl, [pt_ushf]
    shl si, cl                      ; SI = the run's first byte
    cmp si, [pt_stride]             ; pt_ucopy's guard, and for its reason
    jae .next                       ; (SPEC.md 42.8.6.1)
    mov ax, bx
    shl ax, cl                      ; AX = one past its last...
    cmp ax, [pt_stride]
    jbe .have
    mov ax, [pt_stride]             ; ...capped at the row
.have:
    sub ax, si
    shr ax, 1
    jz .next
    mov cx, ax                      ; CX = words
    mov di, [pt_urbase]
    add di, si
    mov si, di
    mov es, bp                      ; ES stays the canvas and DS becomes the
    mov ax, [pt_urseg]              ; undo image, so the exchange is one loop
    push ds
    mov ds, ax
    shr cx, 1                       ; pairs, CF = a word over: done first
    jnc .pair
    lodsw                           ; DS = the undo image
    xchg ax, [es:di]                ; ES = the canvas
    mov [si-2], ax
    inc di
    inc di
.pair:
    jcxz .swapped
.two:
    lodsw
    xchg ax, [es:di]
    mov [si-2], ax
    lodsw
    xchg ax, [es:di+2]
    mov [si-2], ax
    add di, 4
    loop .two
.swapped:
    pop ds
.next:
    inc bx
    cmp bx, 8
    jb .scan
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endif   ; PTF_UNDO

; -----------------------------------------------------------------------------
; pt_ublocks - which undo blocks does the clipped rect [pt_cx1]..[pt_cx2] touch?
; in:  [pt_cx1],[pt_cx2]; out: [pt_ubacc] = the mask; preserves all registers
;
; BYTE ranges, not pixel ranges, and that is what lets one scheme serve all
; THREE canvas formats: packed 4bpp puts pixel x at byte x>>1 so a rect is ONE
; range, planar puts it at byte x>>3 of each of four planes so it is FOUR,
; [pt_bpr] apart, and one bit a pixel (SPEC.md 42.23) puts it at byte x>>3 of
; a single plane - which is the planar loop with the count set to 1. Only this
; routine knows the difference.
;
; IT IS ALSO THE ONLY UNDO ROUTINE THAT DOES. pt_ucopy, pt_uswap_row and
; pt_ubm1 all work in bytes off [pt_ushf], which pt_layout derives from the
; live stride, so the depth reaches them already accounted for. Missing this
; one arm left Ctrl+Z restoring most of a stroke and not all of it: the mask
; was built from x>>1, so a chord at x=160..350 marked blocks 80..175 of a row
; that is 56 bytes long and the blocks actually under it went uncopied.
%ifdef PTF_UNDO
; -----------------------------------------------------------------------------
pt_ublocks:
    push ax
    push cx
    push si
    mov byte [pt_ubacc], 0
    mov cx, 1
    cmp byte [pt_1bpp], 0
    jne .planes
    cmp byte [pt_planar], 0
    jne .planar
    mov ax, [pt_cx1]
    shr ax, 1
    mov [pt_ub1], ax
    mov ax, [pt_cx2]
    shr ax, 1
    mov [pt_ub2], ax
    call pt_ubm1
    jmp short .out
.planar:
    mov cx, 4
.planes:
    xor si, si                      ; SI = this plane's base byte
.pl:
    mov ax, [pt_cx1]
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add ax, si
    mov [pt_ub1], ax
    mov ax, [pt_cx2]
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add ax, si
    mov [pt_ub2], ax
    call pt_ubm1
    add si, [pt_bpr]
    loop .pl
.out:
    pop si
    pop cx
    pop ax
    ret

; pt_ubm1 - OR the blocks spanning bytes [pt_ub1]..[pt_ub2] into [pt_ubacc]
pt_ubm1:
    push ax
    push bx
    push cx
    mov cl, [pt_ushf]
    mov ax, [pt_ub1]
    shr ax, cl
    mov bx, ax                      ; BX = the first block
    mov ax, [pt_ub2]
    shr ax, cl
    mov cx, ax                      ; CX = the last
.set:
    mov al, [pt_bit8+bx]
    or [pt_ubacc], al
    inc bx
    cmp bx, cx
    jbe .set
    pop cx
    pop bx
    pop ax
    ret


; -----------------------------------------------------------------------------
; pt_undo_new - open a fresh undo generation (called at the start of every
;               operation that changes pixels)
; in:  nothing
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_undo_new:
    push cx
    push di
    push es
    mov cx, [pt_tabseg]             ; the mask is in the table claim (SPEC.md
    jcxz .none                      ; 42.6.7) - and with none, there is none
    mov es, cx
    mov di, [pt_tbum]               ; SPEC.md 42.8.6: a BYTE a row now, and
    mov cx, [pt_ch]                 ; only the rows that exist - the bitmap
    inc cx                          ; grew eightfold and this runs once per
    shr cx, 1                       ; operation. pt_tbset gives the mask
.z:                                 ; [pt_tbcap] + 1 bytes, so the odd row's
    mov word [es:di], 0             ; partner byte is still ours
    inc di
    inc di
    loop .z
.none:
    mov byte [pt_undo_ok], 0
    pop es
    pop di
    pop cx
    ret

; -----------------------------------------------------------------------------
; pt_undo_swap - Undo, and Redo, and Undo again: EXCHANGE the marked rows
; in:  nothing (the undo mask, [pt_undo_ok]); gfx lock held
; out: nothing; preserves all registers
;
; Because the two images are swapped rather than copied, one buffer and one
; bitmap give unlimited alternation between the two states - "Undo" and
; "Redo" are the same instruction. The affected span is blitted once at the
; end rather than row by row: a rectangle blit of the union costs one
; coalescing pass over rows that may not have changed, which is far cheaper
; than a gfx call per row would be.
; -----------------------------------------------------------------------------
pt_undo_swap:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    cmp byte [pt_undo_ok], 0
    je .out
    mov dx, [pt_ch]
    dec dx                          ; DX = last row
    xor bx, bx                      ; BX = row counter
    mov word [pt_uy1], -1
    mov word [pt_uy2], -1
    mov es, [pt_tabseg]             ; the mask (SPEC.md 42.6.7); pt_uswap_row
.loop:                              ; keeps ES
    mov si, [pt_tbum]
    add si, bx
    mov al, [es:si]
    or al, al
    jz .next
    mov [pt_ubmiss], al             ; SPEC.md 42.8.6: the blocks this row saved
    cmp word [pt_uy1], -1
    jne .have1
    mov [pt_uy1], bx
.have1:
    mov [pt_uy2], bx
    mov ax, bx
    call pt_uswap_row
.next:
    inc bx
    cmp bx, dx
    jbe .loop
    cmp word [pt_uy1], -1
    je .out
    xor ax, ax                      ; SPEC.md 42.18: undo and redo put ink BACK
    mov bx, [pt_uy1]                ; and these rows are the whole of what they
    mov cx, [pt_cw]                 ; promise, so their bands take the full
    dec cx                          ; width - marked ONCE for the span, where
    mov dx, [pt_uy2]                ; pt_uswap_row marked every row (42.8.6.2)
    call pt_imark
    mov word [pt_rx1], 0
    mov ax, [pt_cw]
    dec ax
    mov [pt_rx2], ax
    mov ax, [pt_uy1]
    mov [pt_ry1], ax
    mov ax, [pt_uy2]
    mov [pt_ry2], ax
    call pt_blit
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endif   ; PTF_UNDO


; -----------------------------------------------------------------------------
; pt_dmg_get - what does this paint owe? (SPEC.md 11.90.2)
; in:  pt_org has run; gfx lock held
; out: [pt_dall] and, when it is 0, [pt_dx1]..[pt_dy2] CONTENT-relative
; preserves every register
;
; A SELECTION DISQUALIFIES US, and it is the one thing here that is not
; arithmetic: the marquee is an XOR and every paint re-shows it unconditionally,
; so a partial blit would leave the part outside the rect lit and the re-show
; would then invert it OFF. Whole content while one is live.
;
; The fullscreen bracket asks nothing either - there is no window damage there,
; the surface being the machine's (SPEC.md 42.7).
; -----------------------------------------------------------------------------
pt_dmg_get:
    push ax
    push bx
    push cx
    push dx
    mov byte [pt_dall], 1
    cmp byte [pt_fsx], 0
    jne .out
%ifdef PTF_CLIP
    cmp byte [pt_selon], 0
    jne .out                        ; a live marquee wants the whole content:
%endif                              ; putting it back is an XOR (SPEC.md 11.90.2)
    cmp byte [pt_cvnew], 0          ; SPEC.md 11.90.3.2: a load replaced the
    jne .out                        ; picture, so the rect the kernel would
                                    ; answer is about what IT overpainted and
                                    ; not about what we did. Leaving [pt_dall]
                                    ; at 1 costs nothing extra: this IS the
                                    ; resize's own paint, not a second one
    mov bx, [pt_win]
    call OSAPI_WM_DAMAGE
    jc .out                         ; the whole content, which is every path
                                    ; with no damage rect behind it
    sub ax, [pt_ox]                 ; absolute -> content-relative, pt_cprep's
    sub cx, [pt_ox]                 ; conversion the other way round
    sub bx, [pt_oy]
    sub dx, [pt_oy]
    mov [pt_dx1], ax
    mov [pt_dy1], bx
    mov [pt_dx2], cx
    mov [pt_dy2], dx
    mov byte [pt_dall], 0
.out:
    mov byte [pt_cvnew], 0          ; spent, by whichever route: every one of
                                    ; them leads to a paint that draws the
                                    ; canvas at full extent
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_dmg_hit - must this content-relative rect be drawn at all?
; in:  AX = x1, BX = y1, CX = x2, DX = y2 (content-relative, inclusive)
; out: CF = 1 draw it; every register preserved
;
; PER ELEMENT, not per pixel - tm_row_draw's answer (SPEC.md 11.3). Each of this
; app's parts is small and self-contained, so the unit is the whole part; the
; canvas is the one thing worth narrowing, and pt_blit already takes a rect.
; -----------------------------------------------------------------------------
pt_dmg_anch:
    cmp byte [pt_dgrew], 0          ; SPEC.md 42.19.3: furniture pinned to the
    jne pt_dmg_hit.yes              ; content's top-left corner does not move
    jmp short pt_dmg_hit.rect       ; when the canvas is merely re-sized around
                                    ; it - only when the ORIGIN moves or it
                                    ; gets taller. Everything else about the
                                    ; test is the same
pt_dmg_hit:
    cmp byte [pt_dmoved], 0         ; SPEC.md 11.90.3: the layout moved under
    jne .yes                        ; us, so every anchored part owes itself
.rect:
    cmp byte [pt_dall], 0
    jne .yes
    cmp ax, [pt_dx2]
    jg .no
    cmp cx, [pt_dx1]
    jl .no
    cmp bx, [pt_dy2]
    jg .no
    cmp dx, [pt_dy1]
    jl .no
.yes:
    stc
    ret
.no:
    clc
    ret

; -----------------------------------------------------------------------------
; pt_blit_dmg - the canvas, or only the part this paint owes (SPEC.md 11.90.2)
; in:  [pt_dall]/[pt_dx1]..[pt_dy2]; gfx lock held
; out: nothing; preserves every register
;
; No clamping here: pt_clip reads its four words as SIGNED, floors at 0, caps at
; the canvas and refuses an empty rect, so the raw content-minus-PT_CV_X
; arithmetic is already what it wants.
; -----------------------------------------------------------------------------
pt_blit_dmg:
    cmp byte [pt_dall], 0
    jne pt_blit_all                 ; tail call: all of it
    push ax
    mov ax, [pt_dx1]                ; content x -> canvas x; the canvas's rows
    sub ax, PT_CV_X                 ; ARE the content's, only x is offset
    mov [pt_rx1], ax
    mov ax, [pt_dx2]
    sub ax, PT_CV_X
    mov [pt_rx2], ax
    mov ax, [pt_dy1]
    mov [pt_ry1], ax
    mov ax, [pt_dy2]
    mov [pt_ry2], ax
    call pt_blit
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_blit - put a canvas rectangle on screen
; in:  [pt_rx1]..[pt_ry2] = canvas rect; gfx lock held
; out: nothing; preserves all registers
;
; The path for everything that cannot know what it changed: W_PAINT, undo,
; paste, a file load, and erasing the text caret. It is one OSAPI_GFX_BLIT4
; per BAND of rows - usually one call for the whole rectangle - and the
; kernel does the run coalescing, the clipping, the adapter dispatch and the
; renderer.
;
; This used to be the app's own coalescer (pt_runend, `repe scasb` over the
; packed bytes) emitting one OSAPI_GFX_HLINE per run. That was the right
; shape when a gfx call was near; since packages own a segment (SPEC.md 20.1)
; every one of them is a FAR call, and a detailed picture makes thousands per
; repaint. gfx_blit4 runs the identical scan from inside the kernel.
;
; WHAT THIS COSTS, AND IT IS NOT WHAT YOU WOULD GUESS (PERFORMANCE.md Part 9,
; measured on a real 5150). gfx_blit4 still emits one gfx_hline per RUN, and a
; gfx_hline costs about 0.5 ms on a 4.77MHz 8088 WHATEVER ITS LENGTH - a
; drawing call on the mono renderer is ~756 us of fixed setup with almost
; nothing per pixel. So a blit costs `runs x 0.5 ms` and the pixel count
; barely enters it: the same 64x64 block is 28 ms at one run per row and
; 561 ms at sixteen.
;
; So the picture's FLATNESS decides the repaint, not its size. Flat art at a
; couple of runs a row is a few hundred milliseconds for the whole canvas;
; dithered or photographic art at twenty runs a row is SECONDS. Moving the
; scan into the kernel did not change that - it removed a far call per run,
; and the run itself is still the unit of cost. Blitting only the band that
; changed is worth far more here than anything done to the scan.
;
; ...AND THAT PARAGRAPH IS NOW TRUE ONLY OF FLAT ART, which is the one thing
; it did not predict. The kernel decodes a DETAILED row into the framebuffer
; per pixel instead of per run - SPEC.md 5.4.1.1 on a 1bpp adapter, 5.4.1.3
; on VGA - and picks per row, off the first run's length. So a dithered
; canvas is priced per PIXEL and a flat one still per run: os8088.gif is
; 7,146 ms of one blit on VGA before that and 1,148 after (PERFORMANCE.md
; Sets 44 and 107). Nothing here changed for it, which was the point of
; putting the scan in the kernel; and the last sentence above is still the
; best thing this app can do, because a band nobody draws costs nothing at
; all.
;
; Two things about the geometry:
;
;  - the source pointer must start on an EVEN pixel, because gfx_blit4 takes
;    the first byte's high nibble as pixel 0. An odd left edge is therefore
;    widened by one column to the left. That column is inside the canvas and
;    inside the window (the frame always fits the picture, pt_wfollow), so it
;    is redrawn with what it already held.
;  - row y+1 sits one stride BELOW row y in memory - the canvas is stored as
;    the BMP it will be written as, bottom row first - so the stride handed
;    over is negative, and the band is addressed from its LAST row's
;    segment so no row's offset can go below zero. [pt_brmax4] is how many
;    rows can share one segment that way - pt_layout's to say, being a fact
;    about the layout; a 448x280 canvas is one band.
; -----------------------------------------------------------------------------
pt_blit:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    call pt_clip
    jc .out
    ; --- SPEC.md 42.18: THE INKED TABLE, WALKED. Every band the clipped rect
    ; covers answers with an x range or with nothing, and a run of bands whose
    ; answer is IDENTICAL is one operation - so a blank canvas is still exactly
    ; one gfx_fill (42.15's case, which is 0.069 s against 0.880 for the same
    ; canvas decoded) and a stroke across the middle is a fill, a decode and a
    ; fill. VERTICALLY ONLY: merging two bands horizontally means decoding the
    ; union of their x ranges, and at 7.1 us a pixel against a call's fixed
    ; part that is a loss past about fifty columns. The merge worth having is
    ; the free one.
    mov ax, [pt_cy1]
    mov cl, PT_IBSH
    shr ax, cl
    mov [pt_ibb], ax                ; the band cursor, in BANDS not bytes
    mov ax, [pt_cx1]                ; ...and the rect, because pt_blit_1 spends
    mov [pt_bkx1], ax               ; the clip words and the walk still owns
    mov ax, [pt_cy1]                ; them
    mov [pt_bky1], ax
    mov ax, [pt_cx2]
    mov [pt_bkx2], ax
    mov ax, [pt_cy2]
    mov [pt_bky2], ax
.run:
    mov ax, [pt_ibb]
    cmp ax, [pt_tbnb]
    jae .out
    call pt_iband
    cmp ax, dx
    jg .out                         ; this band starts past the rect: done
    mov [pt_ibr1], ax
    mov [pt_ibr2], dx
    mov ax, [pt_ibrx1]              ; the RUN's answer, kept apart from
    mov [pt_ibrun1], ax             ; pt_iband's, which the look-ahead below
    mov ax, [pt_ibrx2]              ; overwrites
    mov [pt_ibrun2], ax
.grow:
    mov ax, [pt_ibb]
    inc ax
    cmp ax, [pt_tbnb]
    jae .emit
    call pt_iband
    cmp ax, dx
    jg .emit
    mov ax, [pt_ibrx1]
    cmp ax, [pt_ibrun1]
    jne .emit
    mov ax, [pt_ibrx2]
    cmp ax, [pt_ibrun2]
    jne .emit
    inc word [pt_ibb]               ; the same answer: swallow its rows
    mov [pt_ibr2], dx
    jmp short .grow
.emit:
    inc word [pt_ibb]               ; past the run, whatever closed it
    mov ax, [pt_bkx1]
    mov bx, [pt_ibr1]
    mov cx, [pt_bkx2]
    mov dx, [pt_ibr2]
    mov si, [pt_ibrun1]
    cmp si, [pt_ibrun2]
    jle .some
    call pt_fillband                ; nothing inked in any of these rows
    jmp short .run
.some:
    dec si                          ; ...the ground to the LEFT of it
    mov cx, si
    call pt_fillband
    mov ax, [pt_ibrun2]             ; ...and to the right
    inc ax
    mov cx, [pt_bkx2]
    call pt_fillband
    mov ax, [pt_ibrun1]             ; ...then the part that has to be decoded
    mov [pt_cx1], ax
    mov ax, [pt_ibrun2]
    mov [pt_cx2], ax
    mov ax, [pt_ibr1]
    mov [pt_cy1], ax
    mov ax, [pt_ibr2]
    mov [pt_cy2], ax
    call pt_blit_1
    mov ax, [pt_bkx1]               ; the walk's rect back: pt_blit_1 and
    mov [pt_cx1], ax                ; pt_iband both read these
    mov ax, [pt_bky1]
    mov [pt_cy1], ax
    mov ax, [pt_bkx2]
    mov [pt_cx2], ax
    mov ax, [pt_bky2]
    mov [pt_cy2], ax
    jmp .run
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_iband - band [pt_ibb]'s rows, clipped to [pt_cy1]..[pt_cy2], and what it
;            owes within [pt_cx1]..[pt_cx2] (SPEC.md 42.18)
; in:  AX = the band index
; out: AX = first row, DX = last row (AX > DX = the band is past the rect),
;      [pt_ibrx1]/[pt_ibrx2] = the x range to decode, x1 > x2 = none
;      preserves every other register
; -----------------------------------------------------------------------------
pt_iband:
    push bx
    push cx
    push es
    mov es, [pt_tabseg]             ; the inked table's claim (SPEC.md 42.6.7)
    mov bx, ax
    add bx, bx
    add bx, bx
    add bx, [pt_tbib]               ; BX = the band's (x1, x2) pair
    mov cl, PT_IBSH
    shl ax, cl                      ; AX = the band's first row
    mov dx, ax
    add dx, PT_IBH - 1              ; ...and its last
    cmp ax, [pt_cy1]
    jge .r1
    mov ax, [pt_cy1]
.r1:
    cmp dx, [pt_cy2]
    jle .r2
    mov dx, [pt_cy2]
.r2:
    mov cx, [es:bx]                 ; the band's own range, met with the rect's
    cmp cx, [pt_cx1]
    jge .x1
    mov cx, [pt_cx1]
.x1:
    mov [pt_ibrx1], cx
    mov cx, [es:bx+2]
    cmp cx, [pt_cx2]
    jle .x2
    mov cx, [pt_cx2]
.x2:
    mov [pt_ibrx2], cx
    pop es
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_blit_1 - decode [pt_cx1]..[pt_cy2] (SPEC.md 42.13); the walk above owns
;             the band arithmetic. Clobbers the clip words.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; pt_ex1 - expand one 1bpp canvas run into pt_line as packed 4bpp
; in:  ES:DI = the run's first source byte, CX = width in PIXELS
; out: pt_line holds ceil(CX/8)*4 bytes of packed 4bpp; clobbers AX, BX, CX,
;      SI and DI
;
; SPEC.md 42.23.4. The screen half of a 1bpp canvas on a kernel that has no
; gfx_blit1 - which is EVERY kern_small (SPEC.md 5.4.2) - and on kern_big too
; until the band question below is answered. Two lookups a source byte, and
; the destination is pt_line rather than a buffer of its own: that array is
; one byte per pixel and PT_CW_MAX long, so it is twice the room a packed run
; of the same width needs, and NOTHING that walks it is live during a
; repaint (pt_line_put, pt_bmp_row and the two format converters are a load,
; a save and a resize).
;
; The tail source byte is expanded whole even when the run does not fill it.
; That is deliberate: those pixels are inside the canvas row's own padding,
; the blit is told the real width in pixels and stops there, and rounding the
; loop instead would cost a compare on every byte to save four stores once.
; -----------------------------------------------------------------------------
pt_ex1:
    add cx, 7
    shr cx, 1
    shr cx, 1
    shr cx, 1                       ; CX = source bytes
    mov si, pt_line
    cld
.byte:
    mov bl, [es:di]
    inc di
    push cx
    mov bh, bl
    mov cl, 4
    shr bh, cl                      ; the LEFT four pixels first
    xor bl, bl
    xchg bl, bh
    shl bx, 1
    mov ax, [pt_nyb4+bx]
    mov [si], ax
    mov bl, [es:di-1]
    and bl, 15                      ; ...then the right four
    xor bh, bh
    shl bx, 1
    mov ax, [pt_nyb4+bx]
    mov [si+2], ax
    add si, 4
    pop cx
    loop .byte
    ret

; -----------------------------------------------------------------------------
pt_blit_1:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
%ifndef PT_ONEBIT                   ; (the small arm has no other canvas:
                                    ; SPEC.md 42.22.3)
    cmp byte [pt_1bpp], 0
    jne .one                        ; SPEC.md 42.23.4: neither the planar
                                    ; question nor the band machinery below
                                    ; applies to a canvas of one bit
.painted:
    ; --- CAN THE CANVAS GO BACK TO FOUR PLANES? (SPEC.md 42.13.1.3) Only when
    ; the adapter has changed under us since the last time it was asked, and
    ; only if SPEC.md 5.4.3.2's probe says the planes would be taken HERE - a
    ; straddle reads as a colour display (SPEC.md 39.16.4.2) and converting on
    ; its word costs 1.2 s to convert and 1.2 s to undo. A refused probe leaves
    ; the question ARMED, so the retry rides the next repaint for a far call
    ; and the conversion happens at the first one that would accept it.
    cmp byte [pt_wantpl], 0
    je .again
    cmp byte [pt_planar], 0
    jne .asked                      ; already four planes: nothing to ask
    ; --- ASK, AND INLINE, WHICH IS NOT A STYLE CHOICE: this runs at the very
    ; bottom of the deepest call chain Paint has - a repaint inside the window
    ; manager inside a drag - and SCH_STACK is 384 bytes. As a routine of its
    ; own it saved eight registers and cost a `ret` and the frame under them,
    ; and that was enough to take the task through SPEC.md 8.3's canary: the
    ; machine `cli`/`hlt`s in sch_stkdie, so the mouse freezes with the gfx
    ; lock still held and it reads as a hang rather than as a stack. Here it
    ; needs no saves at all - .again recomputes every register below from
    ; memory, which is what it was already doing for the band loop.
    ;
    ; The rect is the one the PLANAR path would use: x masked to the byte
    ; grid, not merely to an even column, because that is the block whose
    ; answer is wanted and it is wider at the left than the packed one.
    mov ax, [pt_cx1]
    and ax, 0xFFF8
    mov cx, [pt_cx2]
    sub cx, ax
    inc cx                          ; ...and its width
    add ax, [pt_cx0]                ; both in screen coordinates now
    mov bx, [pt_cy1]
    mov dx, [pt_cy2]
    sub dx, bx
    inc dx
    add bx, [pt_cy0]
    mov di, [pt_bpr]
    or di, 0x8000                   ; ASK (SPEC.md 5.4.3.2)
    call OSAPI_GFX_BLITP
    jc .again                       ; ...not here, so stay packed and keep the
    call pt_toplanar                ; question armed for the next repaint
.asked:
    mov byte [pt_wantpl], 0
.again:
    mov ax, [pt_cx1]
    and ax, 0xFFFE                  ; even left edge (see above)
    cmp byte [pt_planar], 0
    je .lok
    and ax, 0xFFF8                  ; ...and a BYTE one when the canvas is four
.lok:                               ; planes (SPEC.md 42.13): 5.4.3 moves no bit
    mov [pt_bx0], ax
    mov bx, [pt_cx2]
    sub bx, ax
    inc bx
    mov [pt_bwid], bx               ; width in pixels
                                    ; [pt_brmax4] is how many rows one band
                                    ; carries, and it is pt_layout's: the
                                    ; layout decides how big the band's LAST
                                    ; row's offset can be - under 128 in
                                    ; 128-byte granules, the whole offset on a
                                    ; flat canvas that fits 64KB anyway, under
                                    ; 32KB in kern_mega's windows - and so how
                                    ; many strides fit after it. It was a
                                    ; `div` here on every call
    mov ax, [pt_cy1]
    mov [pt_bsi], ax                ; the band's first row
.band:
    mov ax, [pt_cy2]
    sub ax, [pt_bsi]
    inc ax                          ; AX = rows left
    cmp ax, [pt_brmax4]
    jbe .nok
    mov ax, [pt_brmax4]
.nok:
    mov [pt_bn], ax                 ; AX = rows in this band
    add ax, [pt_bsi]
    dec ax                          ; ...whose LAST row is the lowest address
    call pt_rowset                  ; in it: ES:DI, and every other row of the
    mov ax, [pt_bn]                 ; band is a positive offset from there
    dec ax
    mul word [pt_stride]            ; AX = (n-1) strides (bounded by pt_brmax,
    add ax, di                      ; so DX is 0 and this cannot wrap)
    mov bx, [pt_bx0]
    cmp byte [pt_planar], 0
    je .pk
    shr bx, 1
    shr bx, 1
.pk:
    shr bx, 1
    add ax, bx                      ; + the left edge, two pixels to a byte -
    mov si, ax                      ; or eight to one when it is four planes
    mov bp, [pt_stride]
    neg bp                          ; down the picture is up the file
    mov cx, [pt_bwid]
    mov dx, [pt_bn]
    mov ax, [pt_bx0]
    add ax, [pt_cx0]
    mov bx, [pt_bsi]
    add bx, [pt_cy0]
    cmp byte [pt_planar], 0
    je .packed
    push di
    mov di, [pt_bpr]                ; the step from one plane's row to the next
    call OSAPI_GFX_BLITP
    pop di
    jnc .drawn
    ; --- IT SAID NO, AND THAT IS A NORMAL PATH (SPEC.md 5.4.3, 42.13.1).
    ; A 1bpp adapter under us, a canvas origin off the byte grid, a straddled
    ; seam: every refusal means "you cannot hold your picture that way here",
    ; and the answer is to stop holding it that way. pt_topacked turns the
    ; canvas back into nibbles once and the retry below draws it the way every
    ; build before this one did. Nothing checks WHICH refusal it was, because
    ; the response is the same for all of them and the flag is what makes it
    ; happen only once.
    call pt_topacked
    jmp .again
.packed:
    call OSAPI_GFX_BLIT4
.drawn:
    mov ax, [pt_bsi]
    add ax, [pt_bn]
    mov [pt_bsi], ax
    cmp ax, [pt_cy2]
    jbe .band
    jmp .out                        ; NEAR: 42.23.4's two arms sit between
%endif

    ; --- ONE BIT A PIXEL, ONE ROW A CALL (SPEC.md 42.23.4): THE FALLBACK
    ;
    ; The row is expanded into pt_line and drawn by gfx_blit4, one call a
    ; row, and it is the path OSAPI_GFX_BLIT1's CF = 1 owes a second path to:
    ; kern_small's, every time (SPEC.md 5.4.2), and until SPEC.md 5.4.2.5
    ; kern_big's too for a width off the byte grid. What it costs is
    ; MEASURED (MartyPC Hercules, 192 rows of a 448-wide canvas): 1,309 ms
    ; against the band move's 55, half of it pt_ex1 (48.6%) and a third
    ; sw_blit_row's decode (35.8%, PERFORMANCE.md Set 116) - and kern_small
    ; pays it by decision, a body for that build having been measured and
    ; refused. It keeps the kernel's own per-row adaptivity: gfx_blit4 picks
    ; runs for a flat row and per-pixel for a detailed one (SPEC.md 5.4.1.1),
    ; which no hand-rolled run walk here could do.
    ;
    ; NO BANDING, because there is nothing to band: pt_rowset resolves each
    ; row's segment out of the table, so a canvas spanning segments needs no
    ; arithmetic at all here. x goes to the BYTE grid the way the planar path
    ; does - a widened left column is inside the canvas and inside the window.
    ; --- THE FAST PATH (SPEC.md 42.23.4): OSAPI_GFX_BLIT1 takes EXACTLY the
    ; band this canvas already holds - same bit order, same polarity - and on
    ; a 1bpp adapter it is a `rep movsw` into the framebuffer at 12.5 clocks a
    ; byte. Two conditions and both are ordinary:
    ;
    ;   * x AND width must be multiples of 8. PT_CV_X is 48 and SPEC.md 11.94
    ;     snaps a window's content origin to 8, so the x is free; the width is
    ;     rounded UP, and if that would reach past the picture the whole thing
    ;     falls to the row loop rather than painting canvas padding on screen.
    ;   * CF = 1 is a normal answer - kern_small carries the slot and not the
    ;     body (SPEC.md 5.4.2) - and the row loop below is that second path.
    ;
    ; **THE NEGATIVE STRIDE IS FINE, AND THIS ROUTINE ONCE SAID IT WAS NOT.**
    ; The canvas is stored bottom-up because it IS the BMP, so the stride
    ; handed over is negative. gfx_blit1_x skips rows with `mul bp` in two
    ; places, which reads like an unsigned multiply refusing a negative - but
    ; both sites `push dx` first and use only AX, and THE LOW 16 BITS OF A
    ; MULTIPLY ARE THE SAME SIGNED OR UNSIGNED. Every other use of the stride
    ; there is a 16-bit add or subtract. So it was always accepted, and the
    ; whole of SPEC.md 42.23.4's "what blocks the fast path" was a misreading
    ; of code that worked.
    ;
    ; **AND THE WIDTH IS EXACT, SINCE SPEC.md 5.4.2.5.** This used to round
    ; the right edge UP to the byte grid and give the whole rect to the row
    ; loop when that reached past the picture - which is EVERY full repaint of
    ; a picture whose width is off the grid, OS8088.GIF's 466 among them: 809
    ; ms of one paint through pt_ex1 and gfx_blit4 where the band move is
    ; ~30. gfx_blit1 merges the last partial byte under a mask now, so the
    ; padding bits past the picture are never drawn and no width is refused.
.one:
    mov ax, [pt_cx1]
    and ax, 0xFFF8
    mov [pt_bx0], ax
    mov bx, [pt_cx2]
    sub bx, ax
    inc bx
    mov [pt_bwid], bx               ; width in pixels, exactly
    mov ax, 65520                   ; rows that fit one segment...
    xor dx, dx
    div word [pt_stride]
    or ax, ax
    jnz .o1rm
    inc ax
.o1rm:
    cmp ax, 255                     ; ...and gfx_blit1's own row ceiling
    jbe .o1cap
    mov ax, 255
.o1cap:
    mov [pt_brmax], ax
    mov ax, [pt_cy1]
    mov [pt_bsi], ax
.o1band:
    mov ax, [pt_cy2]
    sub ax, [pt_bsi]
    inc ax
    cmp ax, [pt_brmax]
    jbe .o1n
    mov ax, [pt_brmax]
.o1n:
    mov [pt_bn], ax                 ; rows in this band
    add ax, [pt_bsi]
    dec ax                          ; its LAST row is the lowest address, so
    call pt_rowset                  ; every other row is a POSITIVE offset from
    mov ax, [pt_bn]                 ; there and nothing can go below zero
    dec ax
    mul word [pt_stride]            ; (n-1) strides back up to the first row
    add ax, di
    mov bx, [pt_bx0]
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add ax, bx                      ; + the left edge, eight pixels to a byte
    mov si, ax
    mov bp, [pt_stride]
    neg bp                          ; down the picture is up the file
    mov ax, CWHITE                  ; SPEC.md 42.23.1: a SET bit is white. The
    mov ah, CBLACK                  ; pen is ignored on a 1bpp adapter and is
    call OSAPI_GFX_BLIT1_PEN        ; what carries the mapping on a colour one
    mov cx, [pt_bwid]
    mov dx, [pt_bn]
    mov ax, [pt_bx0]
    add ax, [pt_cx0]
    mov bx, [pt_bsi]
    add bx, [pt_cy0]
    call OSAPI_GFX_BLIT1
    jc .oslow                       ; refused: the row loop. kern_small answers
                                    ; so for every band (SPEC.md 5.4.2), and on
                                    ; kern_big tests/paint1blit reaches it by
                                    ; poking stc/ret over the thunk
    mov ax, [pt_bsi]
    add ax, [pt_bn]
    mov [pt_bsi], ax
    cmp ax, [pt_cy2]
    jbe .o1band
    jmp .out

.oslow:
    mov ax, [pt_cx1]
    and ax, 0xFFF8
    mov [pt_bx0], ax
    mov bx, [pt_cx2]
    sub bx, ax
    inc bx
    mov [pt_bwid], bx               ; width in pixels, whatever it is: the
    shr ax, 1                       ; expander rounds and the blit does not
    shr ax, 1
    shr ax, 1
    mov [pt_bn], ax                 ; the run's byte offset into a row
    mov ax, [pt_cy1]
    mov [pt_bsi], ax
.orow:
    mov ax, [pt_bsi]
    call pt_rowset                  ; ES:DI = the row's first byte
    add di, [pt_bn]
    mov cx, [pt_bwid]
    call pt_ex1                     ; pt_line = the run, packed 4bpp
    mov ax, ds
    mov es, ax                      ; the band is OURS now, not the canvas's
    mov si, pt_line
    mov bp, [pt_bwid]
    inc bp
    shr bp, 1                       ; a one-row band: the stride is never
    mov cx, [pt_bwid]               ; stepped, but it must be sane
    mov dx, 1
    mov ax, [pt_bx0]
    add ax, [pt_cx0]
    mov bx, [pt_bsi]
    add bx, [pt_cy0]
    call OSAPI_GFX_BLIT4
    mov ax, [pt_bsi]
    inc ax
    mov [pt_bsi], ax
    cmp ax, [pt_cy2]
    jbe .orow
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_iresize - the inked table a resize leaves behind (SPEC.md 42.18)
; in:  the table as it was, [pt_ikeep] having stopped pt_wipe emptying it; the
;      new canvas already laid out and copied into
; out: every band clipped to the new size; preserves all registers
;
; The copy-back wrote the OVERLAP and pt_wipe made everything else the ground,
; so the old table still describes the picture - it only has to be cut down to
; a canvas that may be smaller. A drag-resize LARGER needs nothing at all here:
; the picture is in the corner it always was and the two new bands are ground,
; which is what an unmarked band already says.
; -----------------------------------------------------------------------------
pt_iresize:
    push ax
    push bx
    push cx
    push dx
    push si
    push es
    mov es, [pt_tabseg]             ; (SPEC.md 42.6.7)
    mov ax, [pt_ch]                 ; DX = the last band the canvas still has.
    dec ax                          ; The picture keeps its top-left corner,
    mov cl, PT_IBSH                 ; so band b stays band b and every row or
    shr ax, cl                      ; column the resize ADDED is ground -
    mov dx, ax                      ; which an unmarked band already says
    mov cx, [pt_cw]
    dec cx                          ; CX = the last column there is now
    mov si, [pt_tbib]               ; SI = band BX's (x1, x2) pair
    xor bx, bx
.band:
    cmp bx, dx
    ja .gone                        ; below the picture: not canvas any more
    mov ax, [es:si+2]
    cmp ax, cx
    jle .keep
    mov [es:si+2], cx               ; ...or narrower than it was
.keep:
    mov ax, [es:si]                 ; a range clipped past its own start is
    cmp ax, [es:si+2]               ; empty again
    jle .next
.gone:
    mov word [es:si], 1
    mov word [es:si+2], 0
.next:
    add si, 4
    inc bx
    cmp bx, [pt_tbnb]
    jb .band
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_fillband - one band of the uniform ground (SPEC.md 42.15)
; in:  AX,BX,CX,DX = a rect in CANVAS coordinates; empty ones are skipped
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
; =============================================================================
; SPEC.md 42.18 - THE INKED TABLE
;
; One inclusive x range per 16-row band, x1 > x2 meaning nothing is inked in
; that band, and everything outside every range is [pt_blankc]. It replaces
; 42.15's single bounds rect and its all-or-nothing flag, which any one pixel
; set:
; from the first stroke that mechanism was off and a full repaint cost 0.880 s
; on a canvas that was 98% ground, against 0.069 for the same canvas blank.
; =============================================================================

; -----------------------------------------------------------------------------
; pt_iclear - nothing is inked anywhere (internal)
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_iclear:
    push bx
    push cx
    push es
    mov cx, [pt_tabseg]             ; (SPEC.md 42.6.7: no claim, no table)
    jcxz .out
    mov es, cx
    mov bx, [pt_tbib]
    mov cx, [pt_tbnb]
.band:
    mov word [es:bx], 1             ; x1 > x2 - and 1/0 rather than something
    mov word [es:bx+2], 0           ; larger, so a clip cannot make it inked
    add bx, 4
    loop .band
.out:
    pop es
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_imark - fold a canvas rect into the table (SPEC.md 42.18)
; in:  AX = x1, BX = y1, CX = x2, DX = y2, canvas coords and already clipped
; out: nothing; preserves all registers
;
; PER RECT, never per row, which is 42.8.9.1's rule respected rather than
; broken: a brush dab covers one band or two, so this is a compare and a store
; per band per axis and not the 344 cycles a row that fold cost.
;
; CL is the shift count, so x2 is banked in DI first - the one register this
; cannot borrow, because every caller hands it a live rect.
; -----------------------------------------------------------------------------
pt_imark:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov byte [pt_dirty], 1          ; SPEC.md 42.16 rides here now
    cmp ax, cx
    jg .out                         ; empty: a caller whose clip came back void
    cmp bx, dx
    jg .out
    mov di, cx                      ; DI = x2, across the shifts below
    mov cl, PT_IBSH
    shr bx, cl                      ; BX = the first band
    shr dx, cl                      ; DX = the last
    mov cx, [pt_tbnb]               ; (SPEC.md 42.6.7: the bands the table
    jcxz .out                       ; claim holds, none without one)
    dec cx
    cmp dx, cx
    jbe .cap
    mov dx, cx
.cap:
    sub dx, bx                      ; DX = bands to fold, less one
    jb .out
    push es
    mov es, [pt_tabseg]
    add bx, bx
    add bx, bx
    add bx, [pt_tbib]
    mov si, bx                      ; SI = the first band's (x1, x2) pair
    mov cx, dx
    inc cx
.band:
    cmp ax, [es:si]
    jge .lo
    mov [es:si], ax
.lo:
    cmp di, [es:si+2]
    jle .hi
    mov [es:si+2], di
.hi:
    add si, 4
    loop .band
    pop es
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

pt_fillband:
    push ax
    push bx
    push cx
    push dx
    cmp ax, cx
    jg .out
    cmp bx, dx
    jg .out
    add ax, [pt_cx0]
    add cx, [pt_cx0]
    add bx, [pt_cy0]
    add dx, [pt_cy0]
    push ax
    mov al, [pt_blankc]
    call OSAPI_SET_COLOR
    pop ax
    call OSAPI_GFX_FILL
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_blit_all - blit the whole canvas
; in:  nothing; gfx lock held
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_blit_all:
    push ax
    mov word [pt_rx1], 0
    mov word [pt_ry1], 0
    mov ax, [pt_cw]
    dec ax
    mov [pt_rx2], ax
    mov ax, [pt_ch]
    dec ax
    mov [pt_ry2], ax
    call pt_blit
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_getpx - the colour of one canvas pixel
; in:  CX = x, DX = y (both inside the canvas)
; out: AL = colour 0..15; clobbers AX and flags only
; -----------------------------------------------------------------------------
pt_getpx:
    push bx
    push cx
    push di
    push es
    mov ax, dx
    call pt_rowset                  ; ES:DI = the row
.fmt:                               ; ...and pt_upix enters HERE with ES:DI =
                                    ; the undo image's row, which has the
                                    ; canvas's own layout (all three of them)
%ifndef PT_ONEBIT
    cmp byte [pt_1bpp], 0
    jne .one
    cmp byte [pt_planar], 0
    jne .planar
    mov ax, cx
    shr ax, 1
    add di, ax
    mov al, [es:di]
    test cl, 1
    jnz .lo
    mov cl, 4
    shr al, cl
.lo:
    and al, 0x0F
    pop es
    pop di
    pop cx
    pop bx
    ret
%endif

    ; --- ONE BIT (SPEC.md 42.23): eight pixels a byte, bit 7 leftmost, and the
    ; answer is one of the two colours the canvas actually holds rather than a
    ; 0/1 - every caller of this routine is asking for a PALETTE INDEX (the
    ; eyedropper, the flood's seed, a Copy), and a canvas that answered 1 for
    ; white would put colour 1, blue, in the ink well.
.one:
    mov ax, cx
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add di, ax
    mov al, [es:di]
    and cl, 7
    xor cl, 7                       ; bit 7 is the LEFTMOST pixel, so the bit
    shr al, cl                      ; index counts the other way (a count of 0
    test al, 1                      ; is a no-op that leaves the flags alone,
    mov al, CBLACK                  ; which is why the test is separate)
    jz .obit
    mov al, CWHITE
.obit:
    pop es
    pop di
    pop cx
    pop bx
    ret
%ifndef PT_ONEBIT

    ; --- FOUR PLANES (SPEC.md 42.13): one bit each, high plane first so the
    ; shift-and-or comes out as the colour without a second pass
.planar:
    mov ax, cx
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add di, ax                      ; DI = the byte column, plane 0
    mov ah, 0x80
    push cx
    and cl, 7
    shr ah, cl                      ; AH = this pixel's bit
    mov bx, [pt_bpr]
    add di, bx
    add di, bx
    add di, bx                      ; ...and DI plane 3's byte
    mov cx, 4
    xor al, al
.pgpl:
    shl al, 1
    test [es:di], ah
    jz .pgz
    or al, 1
.pgz:
    sub di, bx
    loop .pgpl
    pop cx
    pop es
    pop di
    pop cx
    pop bx
    ret
%endif


; =============================================================================
; Chrome - the tool palette, the bottom strip, and the notice window
;
; All of it is drawn in CONTENT coordinates through the three helpers below,
; which add [pt_ox]/[pt_oy] on the way out. None of it is on a hot path: the
; palette is redrawn when the tool changes and the strip when a colour, a
; width or a toggle does.
; =============================================================================

; -----------------------------------------------------------------------------
; pt_cfill / pt_cframe - solid rect / 1px outline, content coords, [pt_pen]
; in:  AX = x1, BX = y1, CX = x2, DX = y2 (content-relative); [pt_pen] = colour
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_cfill:
    push ax
    push bx
    push cx
    push dx
    call pt_cprep
    call OSAPI_GFX_FILL
    pop dx
    pop cx
    pop bx
    pop ax
    ret

pt_cframe:
    push ax
    push bx
    push cx
    push dx
    call pt_cprep
    call OSAPI_GFX_FRAME
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_cwell - a filled, framed box: the chrome's one repeated shape
; in:  AX = x, BX = y, CX = width-1, DX = height-1 (content coords);
;      [pt_pen] = the fill colour
; out: [pt_pen] = CBLACK (the frame's colour, which every caller wanted next);
;      preserves all registers
;
; Every button, well and swatch in the palette and the strip is this: fill in
; some colour, frame in black. Six sites, twelve bytes each.
; -----------------------------------------------------------------------------
; pt_swell - pt_cwell for a well in the bottom strip, whose top is the strip's
; top + 1 and whose height is PT_BW: in AX = x, CX = width - 1, [pt_pen];
; out BX = that top, DX = PT_BW - 1, everything else kept. Falls into pt_cwell
pt_swell:
    ; A one-bit document stores its grey brush as a 50% checkerboard.
    ; Show that very brush in the palette and current-colour wells.
    cmp byte [pt_pen], CLGRAY
    jne .well
    cmp byte [pt_mono], 0
    je .well
%ifndef PT_ONEBIT
    cmp byte [pt_1bpp], 0
    je .well
%endif
    mov byte [pt_pen], CLBLUE       ; §39.4's 50% shape ink
.well:
    mov bx, [pt_stripy]
    inc bx
    mov dx, PT_BW - 1
pt_cwell:
    push cx
    push dx
    add cx, ax
    add dx, bx
    call pt_cfill
    mov byte [pt_pen], CBLACK
    call pt_cframe
    pop dx
    pop cx
    ret

; pt_cprep - content coords -> screen coords, and load the pen
; in:  AX/BX/CX/DX = content rect
; out: AX/BX/CX/DX = screen rect, [gfx_color] = [pt_pen]
pt_cprep:
    add ax, [pt_ox]
    add bx, [pt_oy]
    add cx, [pt_ox]
    add dx, [pt_oy]
    push ax
    mov al, [pt_pen]
    call OSAPI_SET_COLOR
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_ctext - draw a NUL string in content coordinates, as ONE OPAQUE RUN
; in:  SI = string, CX = x, DX = y (content-relative); [pt_pen] = the ink
; out: nothing; preserves all registers
;
; The ground is CWHITE and that is a fact about all eight call sites rather
; than an assumption (SPEC.md 6.6.5): the dimensions line, the size strip, the
; scale digit's well, the WF_OWNBG notice and the About card are each a
; `[pt_pen] = CWHITE` fill this package makes a few instructions earlier. The
; INK is [pt_pen] - the pen a package cannot read back, written down here for
; its own reasons long before this mattered.
;
; The size boxes are the one place a cell comes near a frame: PT_SZ_BH is 11,
; the frame is at y and y+10 and the digits are y+2..y+9, so an opaque run
; clears the border by one row (SPEC.md 52.12's hazard, checked).
; -----------------------------------------------------------------------------
pt_ctext:
    push ax
    push cx
    push dx
    add cx, [pt_ox]
    add dx, [pt_oy]
    mov al, [pt_pen]
    mov ah, CWHITE
    call OSAPI_FONT_RUN
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_icon16 - draw a 16x16 1bpp glyph in [pt_pen]; clear bits draw nothing
; in:  SI = 16 rows (bit 15 = leftmost), CX = content x, DX = content y
; out: nothing; preserves all registers
;
; Set bits are emitted as horizontal runs, so a typical glyph row costs one
; or two gfx_hline calls instead of sixteen gfx_pixel calls. The kernel's own
; ico_draw is not in the API table (SPEC.md 20.3), which is why this exists.
; -----------------------------------------------------------------------------
pt_icon16:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov [pt_ic_x], cx
    mov [pt_ic_y], dx
    mov bp, 16                      ; rows left (a value, never dereferenced)
.row:
    mov ax, [si]
    add si, 2
    or ax, ax
    jz .next
    mov word [pt_ic_rs], -1         ; no run open
    xor di, di                      ; DI = column
    mov cx, 16
.bit:
    shl ax, 1                       ; CF = this pixel, leftmost first
    jc .one
    cmp word [pt_ic_rs], -1
    je .adv
    call pt_ic_flush                ; run ended at DI-1
    jmp short .adv
.one:
    cmp word [pt_ic_rs], -1
    jne .adv
    mov [pt_ic_rs], di              ; run opens here
.adv:
    inc di
    loop .bit
    cmp word [pt_ic_rs], -1
    je .next
    call pt_ic_flush                ; the row ended with a run open
.next:
    inc word [pt_ic_y]
    dec bp
    jnz .row
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; pt_ic_flush - emit the open run [pt_ic_rs .. DI-1] on row [pt_ic_y]
; in:  DI = the column that ended the run; out: [pt_ic_rs] = -1
; Preserves every register: it is called from the middle of pt_icon16's bit
; loop, where AX holds the row still being shifted and CX the bits left.
pt_ic_flush:
    push ax
    push bx
    push cx
    push dx
    mov ax, [pt_ic_rs]
    add ax, [pt_ic_x]
    mov bx, di
    dec bx
    add bx, [pt_ic_x]
    mov dx, [pt_ic_y]
    push ax
    mov al, [pt_pen]
    call OSAPI_SET_COLOR
    pop ax
    add ax, [pt_ox]
    add bx, [pt_ox]
    add dx, [pt_oy]
    call OSAPI_GFX_HLINE
    mov word [pt_ic_rs], -1
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_glyph16 - a 16x16 glyph in [pt_pen], as ONE OSAPI_ICON_DRAW (SPEC.md 42.26)
; in:  SI = 16 rows (bit 15 = leftmost), CX = content x, DX = content y
; out: nothing; preserves all registers
;
; pt_icon16 above emits a gfx_hline per RUN of set bits - ~30 calls for a
; tool glyph, each a ~756 us drawing call on a 1bpp adapter - and the eight
; of them were 201 ms of every full repaint, measured (PERFORMANCE.md Set
; 116): the single largest item in the initial paint, more than the canvas.
; The kernel's masked sprite pass (SPEC.md 25.6) draws the same 16x16 at any
; x in one call. The record it wants is two bytes and the rows twice over -
; the MASK is the glyph itself, because a transparent glyph is exactly what
; pt_icon16 drew - so it is staged in pt_line, which nothing walks during a
; repaint (SPEC.md 42.23.4), and costs no image bytes.
;
; Two things the pass does not do for us and this routine does:
;  - IT DRAWS A CUT SHAPE AS NOTHING (SPEC.md 25.6, "clips the shape WHOLE"),
;    so a glyph under a clip fragment's edge asks OSAPI_WM_CLIP_TEST first
;    and takes pt_icon16's per-run path when the answer is no - which is
;    exactly what os88ui_glyph does, and costs the call only where the pass
;    would have drawn nothing;
;  - a 1bpp op has nowhere to put a grey, so the disabled fill tool's CDGRAY
;    (SPEC.md 42.6.2) is DITHERED HERE, in gfx_ink's own (x + y) parity
;    (SPEC.md 39.4): the rows are ANDed with 5555h or AAAAh off the parity of
;    each row's first pixel and drawn in black. On a colour adapter the pen
;    is the grey itself and the rows are untouched.
; -----------------------------------------------------------------------------
pt_glyph16:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov ax, cx
    add ax, [pt_ox]
    mov bx, dx
    add bx, [pt_oy]
    mov [pt_ic_x], ax               ; the screen corner, banked for the draw
    mov [pt_ic_y], bx
    mov cx, ax
    add cx, 15
    mov dx, bx
    add dx, 15
    call OSAPI_WM_CLIP_TEST         ; the pass draws a CUT shape as nothing
    jc .runs                        ; (SPEC.md 25.6): a cut one goes per run
    mov di, pt_line                 ; the record, staged where nothing is live
    mov word [di], 1 | (16 << 8)    ; during a repaint: one word a row, 16 rows
    inc di
    inc di
    mov cx, 16
    cld
.cp:
    lodsw                           ; the mask IS the glyph - a transparent
    mov [di], ax                    ; glyph, exactly what pt_icon16 draws - so
    mov [di+32], ax                 ; the data rows are the same 16 words
    inc di
    inc di
    loop .cp
    mov al, [pt_pen]
    cmp al, CDGRAY
    jne .pen
    cmp byte [pt_mono], 0
    je .pen
    mov ax, [pt_ic_x]               ; SPEC.md 25.6: a 1bpp pass has nowhere to
    add ax, [pt_ic_y]               ; put a grey, so the CALLER dithers - in
    mov di, pt_line + 2             ; gfx_ink's own (x + y) parity (39.4)
    mov cx, 16
.dr:
    mov dx, 0x5555                  ; x + y even: the ODD pixels are dark
    test al, 1
    jz .dp
    mov dx, 0xAAAA                  ; ...and odd: the even ones
.dp:
    and [di], dx
    and [di+32], dx
    inc di
    inc di
    inc ax                          ; the next row, one parity over
    loop .dr
    mov al, CBLACK
.pen:
    mov ah, al                      ; the same colour under the mask and over
    call OSAPI_ICON_PEN             ; it: what lands is the pen, once
    mov cx, [pt_ic_x]
    mov dx, [pt_ic_y]
    mov si, pt_line
    call OSAPI_ICON_DRAW
    jmp pt_ld_6
.runs:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    jmp pt_icon16                   ; tail call: the per-run painter

%ifndef APP_SMALL                   ; SPEC.md 42.26.1: the small arm pairs with
                                    ; kern_small, which answers CF = 1 to every
                                    ; band (SPEC.md 5.4.2) - so this could only
                                    ; ever fall through to the path below, and
                                    ; on the build whose whole point is bytes
                                    ; (SPEC.md 42.22) that is 363 of them
; -----------------------------------------------------------------------------
; pt_pal_row - a ROW of the palette - two buttons, wells, frames and glyphs -
;              composed as one 42x20 band and put down with ONE
;              OSAPI_GFX_BLIT1 (SPEC.md 42.26.1)
; in:  DI = the row's first tool (an EVEN index), DX = its content y;
;      [pt_mono] set; gfx lock held
; out: CF = 0 drawn; CF = 1 the kernel refused and NOTHING was drawn, so the
;      caller draws the row button by button. Preserves every register.
;
; SPEC.md 42.26 put each glyph on one OSAPI_ICON_DRAW and left the eight
; buttons at 111 ms of every full repaint - eight sprite passes and sixteen
; fills, each an arriving of its own. This composes the row's pixels in RAM
; at 15.3 us a byte and arrives ONCE.
;
; THE ROW IS THE UNIT BECAUSE THE BUTTON CANNOT BE. gfx_blit1 wants an x on
; the byte grid and the buttons are at columns 1 and 22; the content origin
; itself is 8-aligned (SPEC.md 11.94), so the band starts at content column 0
; and runs to 41, the right button's last - a width of 42, which is only a
; legal argument since SPEC.md 5.4.2.5 and is what keeps the divider at
; column 47 and the bed beyond the buttons out of it.
;
; What it costs is columns 0 and 21 - bed pt_fsbed has already whitened -
; being laid white a second time. That is 40 pixels a row against the 76 of
; each well's border that fill-then-frame wrote twice, so the double-writing
; PERFORMANCE.md rule 2 is about goes DOWN by an order of magnitude.
;
; The band is built in pt_line, which is PT_CW_MAX bytes and holds 120 here,
; and which nothing walks during a repaint (SPEC.md 42.23.4).
; -----------------------------------------------------------------------------
pt_pal_row:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov [pt_by], dx                 ; the row's content y - pt_draw_pal's own
    push di                         ; scratch, and free on this path
    push ds
    pop es                          ; the band is ours
    mov di, pt_line
    mov cx, 3 * PT_BW               ; 20 rows of 6 bytes, as words: the white
    mov ax, 0xFFFF                  ; bed, which every mask below cuts INTO
    cld
    rep stosw
    pop di
    mov si, pt_pmA
    call .button
    inc di
    cmp di, PT_NTOOL
    jae .emit                       ; an odd tool count: this row has one
    mov si, pt_pmB
    call .button
.emit:
    mov ax, [pt_ox]                 ; content column 0, on the byte grid
    mov bx, [pt_by]
    add bx, [pt_oy]
    mov cx, PT_PAL_W
    mov dx, PT_BW
    mov si, pt_line
    mov bp, 6                       ; the band's stride
    call OSAPI_GFX_BLIT1            ; CF is the answer, and no pop writes one
    jmp pt_ld_8

; .button - one button's well, frame and glyph into the band
; in:  DI = the tool, SI = its table; out: preserves DI, clobbers AX BX CX DX SI
;
; The square goes dark whole and the interior comes back white, which is two
; masks rather than three and draws the SELECTED button by simply not doing
; the second - a black well with a white glyph on it, the one state indication
; that survives SPEC.md 39.4's reduction (SPEC.md 42.6).
.button:
    push di
    mov bx, pt_line                 ; the 20x20 square, dark
    mov cx, PT_BW
.sq:
    mov ax, [si]
    and [bx], ax
    mov ax, [si+2]
    and [bx+2], ax
    mov ax, [si+4]
    and [bx+4], ax
    add bx, 6
    loop .sq
    add si, 6
    xor dh, dh                      ; DH: bit 0 = in hand, bit 2 = stippled
    mov al, [pt_tool]
    xor ah, ah
    cmp ax, di
    jne .well
    or dh, 1                        ; in hand: the well STAYS dark
    jmp short .glyph
.well:
    mov bx, pt_line + 6             ; ...otherwise its interior is white again
    mov cx, PT_BW - 2
.in:
    mov ax, [si]
    or [bx], ax
    mov ax, [si+2]
    or [bx+2], ax
    mov ax, [si+4]
    or [bx+4], ax
    add bx, 6
    loop .in
.glyph:
    add si, 6                       ; SI -> the glyph's byte, shift and column
    mov dl, 0xFF                    ; no stipple
    test dh, 1
    jz .nogrey
    cmp di, PT_T_FILL
    jne .nogrey
    cmp byte [pt_havefill], 0
    jne .nogrey
    or dh, 4                        ; SPEC.md 42.6.2: the fill tool this machine
    and dh, 0xFE                    ; cannot fund is greyed - and 42.26's own
                                    ; answer draws that glyph DARK even on the
                                    ; dark well a selected tool has, because
                                    ; pt_glyph16 hands CDGRAY to the pass as
                                    ; CBLACK. Reproduced rather than improved:
                                    ; this row is a speed change, and
                                    ; tests/paintpal.py holds the two paths to
                                    ; the same pixels
    mov al, [si+2]                  ; A one-bit band lays SPEC.md 39.4's
    add al, [pt_by]                 ; dither itself, and in the phase the
    add al, [pt_oy]                 ; kernel would have used: the pixels KEPT
    add al, 2                       ; are those where (x + y) is odd, and
    mov dl, 0x55                    ; [pt_ox] is a multiple of 8 (SPEC.md
    test al, 1                      ; 11.94) so a content column's parity IS
    jz .nogrey                      ; its screen column's
    mov dl, 0xAA
.nogrey:
    mov ch, [si+1]                  ; CH = the glyph's bit offset, all the way
    mov bl, [si]                    ; down the loop
    xor bh, bh
    add bx, pt_line + 2 * 6         ; BX -> band row 2, the glyph's first byte
    mov si, di
    add si, si
    mov si, [pt_ic_tab+si]          ; SI -> its sixteen rows
.grow:
    lodsw                           ; AX = the row, bit 15 leftmost
    and al, dl                      ; the dither, or nothing
    and ah, dl
    test dh, 4
    jz .nofl
    xor dl, 0xFF                    ; ...whose phase turns over a row down
.nofl:
    mov di, ax                      ; bank the row: the two shifts spend AX
    mov cl, ch
    shr ax, cl                      ; AH, AL = the first two bytes' pixels
    test dh, 1
    jnz .gwhite
    not ah                          ; a dark glyph on a white well: the bits
    not al                          ; go OUT
    and [bx], ah
    and [bx+1], al
    mov ax, di
    mov cl, 8
    sub cl, ch
    shl ax, cl                      ; AL = what spills into the third byte
    not al
    and [bx+2], al
    jmp short .gnext
.gwhite:
    or [bx], ah                     ; ...and a white one on a dark well: IN
    or [bx+1], al
    mov ax, di
    mov cl, 8
    sub cl, ch
    shl ax, cl
    or [bx+2], al
.gnext:
    add bx, 6
    cmp bx, pt_line + 18 * 6
    jb .grow
    pop di
    ret

; The two buttons, in the band's own bits: the square to AND out, the interior
; to OR back, then the glyph's first byte, its bit offset in that byte, and
; its content column - which is the button's plus two, and is what the dither's
; phase is taken from.
pt_pmA:     db 0x80, 0x00, 0x07, 0xFF, 0xFF, 0xFF   ; columns 1..20
            db 0x3F, 0xFF, 0xF0, 0x00, 0x00, 0x00   ; ...its interior, 2..19
            db 0, 3, PT_PAL_X0 + 2
pt_pmB:     db 0xFF, 0xFF, 0xFC, 0x00, 0x00, 0x3F   ; columns 22..41
            db 0x00, 0x00, 0x01, 0xFF, 0xFF, 0x80   ; ...its interior, 23..40
            db 3, 0, PT_PAL_X1 + 2
%endif                              ; APP_SMALL

; -----------------------------------------------------------------------------
; pt_draw_pal - the eight tool buttons, two columns of four
; in:  nothing; gfx lock held
; out: nothing; preserves all registers
;
; The selected tool is drawn inverted - black well, white glyph - which is the
; one state indication that survives SPEC.md 39.4's colour reduction intact.
; -----------------------------------------------------------------------------
pt_draw_pal:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    xor di, di                      ; DI = tool index
.tool:
    call pt_btn_xy                  ; CX = x, DX = y for button DI
    mov ax, dx
    add ax, PT_BW - 1
    cmp ax, [pt_ch]
    jge .done                       ; a short window shows fewer tools rather
                                    ; than drawing over its own strip
%ifndef APP_SMALL
    ; --- SPEC.md 42.26.1: on a one-bit screen the whole ROW is one composed
    ; band, and the per-button path below is the second path its refusal owes
    test di, 1
    jnz .one                        ; the odd half of a row the band declined
    cmp byte [pt_mono], 0
    je .one                         ; a colour card has planar hardware for the
    call pt_pal_row                 ; fills and a real grey for the glyph
    jc .one
    inc di
    inc di
    cmp di, PT_NTOOL
    jb .tool
    jmp short .done
%endif
.one:
    xor ax, ax                      ; the well: black when this tool is in
    mov al, [pt_tool]               ; hand, and its colour decided ONCE (apps
    cmp ax, di                      ; size pass 2) - the glyph is the other one
    mov al, CWHITE
    jne .well
    mov al, CBLACK
.well:
    mov [pt_pen], al
    push ax
    mov ax, cx
    mov bx, dx
    mov cx, PT_BW - 1
    mov dx, cx
    call pt_cwell                   ; (keeps every register)
    mov cx, ax
    mov dx, bx
    pop ax
    xor al, CWHITE ^ CBLACK         ; ...and the glyph inverts with it
    cmp al, CWHITE
    jne .glyph
    cmp di, PT_T_FILL               ; ...and grey when it cannot be funded
    jne .glyph                      ; (SPEC.md 42.6.2). CDGRAY dithers on a
    cmp byte [pt_havefill], 0       ; 1bpp adapter, which is SPEC.md 47's
    jne .glyph                      ; disabled look for free
    mov al, CDGRAY
.glyph:
    mov [pt_pen], al
    mov bx, di
    add bx, bx
    mov si, [pt_ic_tab+bx]
    add cx, 2
    add dx, 2
    call pt_glyph16                 ; ONE call a glyph (SPEC.md 42.26), where
    inc di                          ; pt_icon16 was ~30: 201 ms -> 111 for
    cmp di, PT_NTOOL                ; the eight, wells included, measured
    jb .tool
.done:
    call pt_draw_dims               ; the canvas size, under the last button
    jmp pt_ld_6

; -----------------------------------------------------------------------------
; pt_draw_dims - the canvas size, stacked in the palette column
; in:  [pt_cw], [pt_ch]; gfx lock held
; out: nothing; preserves all registers
;
; Here rather than in the title bar, and the reason is worth keeping: the
; kernel draws the title BEFORE it calls W_PAINT (SPEC.md 11), so a size
; discovered during the paint - which is exactly when a grow-box resize is
; discovered - would be one repaint stale there, and the only cure would be a
; second full repaint. This is content, painted by the same pass that adopted
; the new size, and it costs two font_str calls.
; -----------------------------------------------------------------------------
PT_DIM_Y    equ PT_PAL_Y0 + 4 * PT_PAL_DY + 2
; --- the size boxes, under the tools: two typable fields and Apply -------------
; They need 41 rows below the last tool button, which a 110-row CGA canvas does
; not have, so pt_szon decides per repaint whether they appear at all and the
; two-line readout is what shows when they do not (SPEC.md 42).
PT_SZ_Y     equ PT_DIM_Y            ; the width box's top row
PT_SZ_DY    equ 13                  ; ...and the height box's, one pitch down
PT_SZ_BH    equ 11                  ; box height (an 8px cell plus its border)
PT_SZ_BX    equ 10                  ; box left: the label sits to its left
PT_SZ_BW    equ 32                  ; three digits and a caret, framed
PT_SZ_AY    equ PT_SZ_Y + 2 * PT_SZ_DY + 2
PT_SZ_AH    equ 13                  ; the Apply button
PT_SZ_END   equ PT_SZ_AY + PT_SZ_AH ; rows the whole group needs   ; below the last button row

pt_draw_dims:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call pt_szon
    jc .plain
    call pt_szdraw                  ; room for the real thing
    jmp .out
.plain:
    mov ax, PT_DIM_Y + 17
    cmp ax, [pt_ch]
    jge .out                        ; a short window has no room for it
    mov byte [pt_pen], CWHITE       ; erase first: 488 over 1024 would read as
    xor ax, ax                      ; 4884 otherwise
    mov bx, PT_DIM_Y
    mov cx, PT_TOOLW - 1
    mov dx, PT_DIM_Y + 17
    call pt_cfill
    mov byte [pt_pen], CBLACK
    mov di, pt_dimbuf
    mov ax, [pt_cw]
    call pt_num
    mov byte [di], 0
    mov si, pt_dimbuf
    mov cx, 2
    mov dx, PT_DIM_Y
    call pt_ctext
    mov di, pt_dimbuf
    mov byte [di], 'x'
    inc di
    mov ax, [pt_ch]
    call pt_num
    mov byte [di], 0
    mov si, pt_dimbuf
    mov cx, 2
    mov dx, PT_DIM_Y + 9
    call pt_ctext
.out:
    jmp pt_ld_6

; -----------------------------------------------------------------------------
; pt_szon - are the size boxes on screen?
; out: CF=0 drawn and clickable, CF=1 not; preserves all registers
;
; One answer for the painter and the hit test both, which is what keeps a
; control that is not drawn from being clickable.
; -----------------------------------------------------------------------------
pt_szon:
    ; NOT gated on [pt_haveundo] any more. It was, on the reasoning that a
    ; machine with no undo image had a fixed canvas - true when the only way
    ; to restage an in-place resize was that buffer. It is not true now: a
    ; resize that MOVES to a new block stages in the old one, pt_resize asks
    ; for an undo image itself when it needs one, and a refusal it cannot
    ; avoid is a toast rather than a wipe. Hiding the boxes made a large
    ; canvas on a small machine unresizable and unexplained - the controls
    ; simply were not there.
    push ax
    mov ax, PT_SZ_END
    cmp ax, [pt_ch]
    pop ax
    jg .no
    clc
    ret
.no:
    stc
    ret

; -----------------------------------------------------------------------------
; pt_szdraw - the two size boxes and the Apply button
; out: nothing; preserves all registers
;
; A box that is being typed into shows its edit buffer and a caret; every other
; box shows the live canvas size, so an abandoned edit is discarded the moment
; the focus moves and there is no second copy of the truth to keep in step.
; -----------------------------------------------------------------------------
pt_szdraw:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov byte [pt_pen], CWHITE       ; a clean bed: 488 over 1024 would read as
    xor ax, ax                      ; 4884 otherwise
    mov bx, PT_SZ_Y
    mov cx, PT_TOOLW - 1
    mov dx, PT_SZ_END - 1
    call pt_cfill
    mov byte [pt_szi], 1
.box:
    ; --- the value: typed, or the canvas's own --------------------------------
    mov si, pt_wtxt
    mov ax, [pt_cw]
    cmp byte [pt_szi], 1
    je .val
    mov si, pt_htxt
    mov ax, [pt_ch]
.val:
    mov [pt_szp], si
    mov cl, [pt_fbox]
    cmp cl, [pt_szi]
    je .drawn
    mov di, si
    call pt_num
    mov byte [di], 0
.drawn:
    mov ax, PT_SZ_Y
    cmp byte [pt_szi], 1
    je .at
    add ax, PT_SZ_DY
.at:
    mov [pt_szy], ax
    ; --- the label ------------------------------------------------------------
    mov byte [pt_pen], CBLACK
    mov si, pt_s_wlab
    cmp byte [pt_szi], 1
    je .lab
    mov si, pt_s_hlab
.lab:
    mov cx, 1
    mov dx, [pt_szy]
    add dx, 2
    call pt_ctext
    ; --- the field ------------------------------------------------------------
    mov ax, PT_SZ_BX
    mov bx, [pt_szy]
    mov cx, PT_SZ_BX + PT_SZ_BW - 1
    mov dx, bx
    add dx, PT_SZ_BH - 1
    call pt_cframe
    mov si, [pt_szp]
    mov cx, PT_SZ_BX + 2
    mov dx, [pt_szy]
    add dx, 2
    call pt_ctext
    ; --- and the caret, on the box that has the keyboard ----------------------
    mov cl, [pt_fbox]
    cmp cl, [pt_szi]
    jne .next
    mov si, [pt_szp]
    call OSAPI_FONT_WIDTH           ; AX = the digits' pixel width
    add ax, PT_SZ_BX + 2
    mov bx, [pt_szy]
    inc bx
    mov cx, ax
    mov dx, bx
    add dx, PT_SZ_BH - 3
    call pt_cfill
.next:
    inc byte [pt_szi]
    cmp byte [pt_szi], 3
    jb .box
    call pt_szdraw_apply            ; ...and Apply, which is a proc of its own
    jmp pt_ld_6                     ; so an edge can redraw ONE button rather
                                    ; than the whole group - the group is a
                                    ; white fill and three boxes, and doing
                                    ; that per press and per slide is
                                    ; PERFORMANCE.md's double-draw flash

; -----------------------------------------------------------------------------
; pt_szdraw_apply - the Apply button alone (SPEC.md 13.8)
; in:  [pt_ox]/[pt_oy]; the gfx lock is held
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------

; --- the one control's staging (SPEC.md 20.5.1.3) --------------------------
; One button at a time: this package's rects are not one contiguous group,
; so the record is pointed at whichever rect the caller staged.
; The rect and the label never change, so the record names them at assembly
; time and only the flags word is written per draw (apps size pass 2).
pt_btlbl: dw pt_s_apply
pt_btflg: dw 0
    OS88UI_BTNREC pt_btrec, pt_brect, pt_btlbl, pt_btflg, 1

pt_szdraw_apply:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    ; --- Apply, the full width of the column ----------------------------------
    ; The one standard labelled button in Paint, and so the one thing here
    ; that is the shared control (apps/os88ui.inc). Everything else in this
    ; module's chrome is pt_cwell - a filled well with a 16x16 icon and no
    ; label - which is deliberately not a System-1 button.
    ;
    ; ONE PIXEL: the label's y was the literal +3 in a PT_SZ_AH = 13 box and
    ; the shared control centres at (13-8)/2 = 2, so it sits one row higher.
    ; Horizontally it already WAS centred and did not look it - 'Apply' is
    ; 40px in a 42px button, so the x of 1 is (42-40)/2 exactly.
    ;
    ; No OS88UI_FILL: pt_szdraw white-fills the whole group before the first
    ; box, so this always lands on clean ground.
    call pt_apwant                  ; the rect, in SCREEN coordinates - which
                                    ; is what pt_cframe/pt_ctext were adding
                                    ; per primitive
    mov di, OS88UI_FILL         ; OS88UI_FILL, and it is not optional since the
                                ; down state (SPEC.md 13.8.4): a RELEASE
                                ; redraws this button over a PRESSED one,
                                ; whose interior is black, and without the fill
                                ; the upright redraw keeps that interior and
                                ; letters a black caption onto it. The comment
                                ; above is what was true before there was a
                                ; second way to reach this routine
    cmp byte [pt_adown], 0
    je .nodn
    or di, OS88UI_DOWN
.nodn:
    mov [pt_btflg], di          ; THE ONE CONTROL (SPEC.md 20.5.1.3): the
    mov bx, pt_btrec            ; record names pt_brect and the label, so DI's
    mov al, 1                   ; flags are all it takes and the picture is
    call os88ui_btn             ; identical
    mov byte [pt_pen], CBLACK       ; os88ui_btn leaves the KERNEL's pen live;
                                    ; [pt_pen] is this module's own and the
                                    ; two are not the same variable
    jmp pt_ld_6

; -----------------------------------------------------------------------------
; pt_brect - the Apply button's rect, screen coordinates. ONE, because
; pt_szdraw draws one button and nothing hit-tests it against a stored rect:
; pt_onclick has its own band (SPEC.md 42).
; -----------------------------------------------------------------------------
pt_brect:   dw 0, 0, 0, 0

; -----------------------------------------------------------------------------
; pt_szval - a NUL digit string at SI as a number
; out: AX = the value, 0 if the string is empty; preserves all other registers
; -----------------------------------------------------------------------------
pt_szval:
    push bx
    push cx
    push dx
    push si
    xor ax, ax
    mov cx, 10
.d:
    mov bl, [si]
    or bl, bl
    jz .out
    cmp bl, '0'
    jb .out
    cmp bl, '9'
    ja .out
    mul cx                          ; three digits at most, so DX stays 0
    sub bl, '0'
    xor bh, bh
    add ax, bx
    inc si
    jmp short .d
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_szapply - the Apply button, and Enter in either box
; in:  gfx lock held; out: nothing; preserves all registers
;
; The same pt_setsize a grow-box drag goes through, so the crop guard, the
; clamps and the toast are all shared - typing 900 into a box on a machine that
; cannot fund it is exactly a drag that asked for too much.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; pt_aphit - is this SCREEN point on Apply? (SPEC.md 13.8)
; out: CF = 0 yes; all registers preserved
; -----------------------------------------------------------------------------
pt_aphit:
    push bx
    call pt_apwant              ; pt_brect = its rect, whether or not the size
    mov bx, pt_brect            ; group was the last thing drawn
    call os88ui_bhit
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_apwant - stage Apply's rect into pt_brect (internal)
; -----------------------------------------------------------------------------
pt_apwant:
    push ax
    xor ax, ax
    add ax, [pt_ox]
    mov [pt_brect+0], ax
    add ax, PT_TOOLW - 2
    mov [pt_brect+4], ax
    mov ax, PT_SZ_AY
    add ax, [pt_oy]
    mov [pt_brect+2], ax
    add ax, PT_SZ_AH - 1
    mov [pt_brect+6], ax
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_onup - W_ONMOUSEUP (SPEC.md 13.7): Apply fires HERE
; in:  CX = x, DX = y (SCREEN), SI = the window; gfx lock held
; out: nothing (all registers preserved)
;
; Reached BOTH ways: the kernel's release edge when windowed, and
; pt_fsx_main's own falling edge inside the bracket (SPEC.md 42.7's input
; model) - because a control that behaves differently in two modes is worse
; than one that acts too early in both.
; -----------------------------------------------------------------------------
pt_onup:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call os88ui_fire            ; AX = what the press armed, and it is CLEARED
    or ax, ax
    jz .out
    call pt_aphit               ; still on it?
    jc .up                      ; no: thought better of, and nothing fires
    mov byte [pt_adown], 0      ; NOT a redraw first: pt_szapply repaints the
    call pt_szapply             ; group, this button upright with it
    jmp short .out
.up:
    cmp byte [pt_adown], 0
    je .out
    mov byte [pt_adown], 0
    call pt_szdraw_apply
.out:
    jmp pt_ld_6

; -----------------------------------------------------------------------------
; pt_ondrag - W_ONDRAG (SPEC.md 13.8.1): the pointer moved, press still down
; -----------------------------------------------------------------------------
pt_ondrag:                      ; (W_ONCLICK's rules: it may clobber all but
                                ; SI, and nothing here writes SI)
    call os88ui_armed           ; PEEK: the arm is the release's to spend
    or ax, ax
    jz .out
    call pt_aphit
    mov al, 1
    jnc .set
    xor al, al                  ; off it: nothing is down
.set:
    cmp al, [pt_adown]
    je .out                     ; unchanged: no pixels
    mov [pt_adown], al
    call pt_szdraw_apply
.out:
    ret

pt_szapply:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov byte [pt_fbox], 0
    mov si, pt_wtxt
    call pt_szval
    or ax, ax
    jnz .havew
    mov ax, [pt_cw]                 ; an empty box means "leave this one"
.havew:
    mov bx, ax
    mov si, pt_htxt
    call pt_szval
    or ax, ax
    jnz .haveh
    mov ax, [pt_ch]
.haveh:
    mov dx, ax
    mov ax, bx
    call pt_setsize
    pushf                           ; CF = an axis was held back. That is NOT
    cmp byte [pt_szchg], 0          ; the same as "nothing happened": a grow
    je .nomove                      ; that shortens too takes the half it can,
    cmp byte [pt_fs], 0             ; and skipping the frame here left the
    jne .fsdraw                     ; window at one size and the canvas at
    mov bx, [pt_win]                ; another (SPEC.md 11.1) - unless we are
    mov cx, [pt_cw]                 ; FULL SCREEN, where the record is not what
    add cx, PT_CHROME_W             ; anything lays out from (pt_org answers the
    mov dx, [pt_ch]                 ; screen, SPEC.md 42.7) and still holds the
    add dx, PT_CHROME_H             ; windowed size to come back TO. pt_fsx_main
    call OSAPI_WM_RESIZE            ; settles it on the way out; here, just draw
    jmp short .said
.fsdraw:
    call pt_repaint
    jmp short .said
.nomove:
    call pt_draw_dims               ; the boxes go back to the live size
.said:
    popf
    jnc .out
    call pt_szsi                    ; ...and the toast goes on top of whichever
    call pt_msg_show                ; of the two just drew
.out:
    jmp pt_ld_6

; -----------------------------------------------------------------------------
; pt_szkey - a keystroke into the focused size box
; in:  AL = ascii; gfx lock held; out: nothing; preserves all registers
;
; Digits, backspace, Enter to apply and Escape to give up. The first digit after
; a box is clicked REPLACES what is there ([pt_fresh]), which is what makes
; retyping a size two keystrokes instead of four.
; -----------------------------------------------------------------------------
pt_szkey:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    cmp al, 13
    je .apply
    cmp al, 27
    je .cancel
    cmp al, 8
    je .bs
    cmp al, '0'
    jb .out
    cmp al, '9'
    ja .out
    call pt_szbuf                   ; SI = this box's buffer
    cmp byte [pt_fresh], 0
    je .append
    mov byte [si], 0
    mov byte [pt_fresh], 0
.append:
    xor bx, bx
.len:
    cmp byte [si+bx], 0
    je .put
    inc bx
    cmp bx, 3
    jb .len
    jmp short .out                  ; three digits covers the whole range
.put:
    mov [si+bx], al
    inc bx
    mov byte [si+bx], 0
    call pt_draw_dims
    jmp short .out
.bs:
    call pt_szbuf
    mov byte [pt_fresh], 0
    xor bx, bx
.blen:
    cmp byte [si+bx], 0
    je .bcut
    inc bx
    jmp short .blen
.bcut:
    or bx, bx
    jz .out
    dec bx
    mov byte [si+bx], 0
    call pt_draw_dims
    jmp short .out
.cancel:
    mov byte [pt_fbox], 0
    call pt_draw_dims
    jmp short .out
.apply:
    call pt_szapply
.out:
    jmp pt_ld_6

; pt_szbuf - SI = the focused box's edit buffer; clobbers SI and flags
pt_szbuf:
    mov si, pt_wtxt
    cmp byte [pt_fbox], 1
    je .out
    mov si, pt_htxt
.out:
    ret

; -----------------------------------------------------------------------------
; pt_btn_xy - top-left content coords of tool button DI
; in:  DI = 0..7
; out: CX = x, DX = y; clobbers AX, flags
; -----------------------------------------------------------------------------
pt_btn_xy:
    mov cx, PT_PAL_X0
    test di, 1
    jz .col
    mov cx, PT_PAL_X1
.col:
    mov ax, di
    shr ax, 1                       ; row = index/2
    mov dx, ax
    add dx, dx                      ; *2
    add dx, dx                      ; *4
    add dx, ax                      ; *5
    add dx, dx                      ; *10... PT_PAL_DY is 21, so do it long-hand
    add dx, dx                      ; *20
    add dx, ax                      ; *21
    add dx, PT_PAL_Y0
    ret

; -----------------------------------------------------------------------------
; pt_swcol - the colour a palette swatch stands for
; in:  AX = swatch index (0..[pt_ncol]-1)
; out: AL = colour index; clobbers AH, flags
;
; On VGA the swatch IS the colour. On a 1bpp adapter only three of the sixteen
; survive as distinct classes (SPEC.md 39.4), so the palette shows exactly
; those three and nothing that would be a lie.
; -----------------------------------------------------------------------------
pt_swcol:
%ifndef PT_ONEBIT
    cmp byte [pt_1bpp], 0           ; the CANVAS as well as the card (SPEC.md
    jne .three                      ; 42.23.1): a one-bit canvas on a COLOUR
    cmp byte [pt_mono], 0           ; adapter is the small arm's ordinary case,
    je .direct                      ; and [pt_mono] is 0 there. The three are
.three:                             ; the same three either way, so there is
%endif
    push bx                         ; one table and not two
    mov bx, ax
    mov al, [pt_mono_pal+bx]
    pop bx
%ifndef PT_ONEBIT
.direct:
%endif
    ret

; -----------------------------------------------------------------------------
; pt_ld_N - the shared epilogue (SPEC.md 42.22.2): pop the last N of AX BX CX
; DX SI DI ES - and BP between DI and ES for pt_ld_8, the one register order
; that saves it - in push order, and return. A COLD routine ends in
; `jmp pt_ld_N` instead of its own pops: 2 or 3 bytes where 7 to 9 were, for
; 15 clocks a call. ONLY THE LONG ENDINGS: a four- or five-pop ending is
; dearer on disk than it saves in RAM, because LZ4 matches the repeated pops
; and cannot match a jump offset (measured: -34 image, +43 file for those 15). The stroke, the fill, undo, the blits, the decoders and
; the pointer keep their own pops, because those are the calls that are made
; per sample, per span or per row. OS88_POPLADDER's ladder (SPEC.md 20.5)
; WRITTEN OUT, as Note Pad's np_ld_N is and for its reason: tools/stkbalance.py
; could not then resolve a macro's labels (it can since shared round 2), and only the rungs something jumps to are
; named because an unreferenced label reads to it as an entry at depth 0.
; -----------------------------------------------------------------------------
pt_ld_8:
    pop es
    pop bp
    jmp short pt_ld_6
pt_ld_7:
    pop es
pt_ld_6:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_draw_strip - the bottom strip: widths, current colour, palette, toggles
; in:  nothing; gfx lock held
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_draw_strip:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    ; --- separator, then a clean white bed --------------------------------
    mov byte [pt_pen], CBLACK
    xor ax, ax
    mov bx, [pt_ch]
    mov cx, [pt_contw]
    dec cx
    mov dx, bx
    call pt_cfill                   ; (pt_cfill keeps AX, BX and CX for the bed)
    mov byte [pt_pen], CWHITE
    inc bx                          ; the bed starts just under the canvas, not
    mov dx, [pt_stripy]             ; at the strip: on the fullscreen surface
    add dx, PT_STRIP_H - 1          ; pt_stripset moves the strip to the bottom
    call pt_cfill                   ; of the content and the gap it leaves is
                                    ; ours to erase. In a window the two rows
                                    ; are the same and the fill is unchanged

    ; --- four line widths for the tool in hand ----------------------------
    ; SI walks the button x and every well's y comes back out of pt_swell, so
    ; the loop carries no arithmetic of its own (apps size pass 2)
    xor di, di
    mov si, PT_TH_X
.width:
    call pt_thsel                   ; AL = the selected width index
    xor ah, ah
    cmp ax, di
    mov al, CWHITE                  ; the selected button is the dark one...
    jne .wbg
    mov al, CBLACK
.wbg:
    mov [pt_pen], al
    push ax
    mov ax, si
    mov cx, PT_BW - 1
    call pt_swell                   ; BX = the well's top
    pop ax
    xor al, CWHITE ^ CBLACK         ; ...and its glyph the light one
    mov [pt_pen], al
    ; the glyph: a centred square whose side is the width itself, capped so
    ; the 32px eraser still fits in a 20px button
    push bx
    mov bx, di
    call pt_thval                   ; AX = the width in pixels
    pop bx
    cmp ax, 14
    jbe .wcap
    mov ax, 14
.wcap:
    mov cx, ax                      ; CX = side
    mov ax, PT_BW
    sub ax, cx
    shr ax, 1                       ; AX = inset
    add bx, ax
    add ax, si
    mov dx, bx
    add dx, cx
    dec dx
    add cx, ax
    dec cx
    call pt_cfill
    add si, PT_TH_DX
    inc di
    cmp di, 4
    jb .width

    ; --- the current colour, in its own well ------------------------------
    mov al, [pt_col]
    mov [pt_pen], al
    mov ax, PT_CUR_X
    mov cx, PT_BW - 1
    call pt_swell

    ; --- the palette ------------------------------------------------------
    xor di, di
    mov si, PT_SW_X
.sw:
    mov ax, di
    call pt_swcol
    mov [pt_pen], al
    push ax
    mov ax, si
    mov cx, [pt_swsz]
    dec cx
    call pt_swell
    pop ax
    cmp al, [pt_col]                ; the swatch in use gets a second frame
    jne .swnext
    mov ax, si
    dec ax
    dec bx                          ; the strip's own top
    mov cx, ax
    add cx, [pt_swsz]
    inc cx
    mov dx, bx
    add dx, PT_BW + 1
    call pt_cframe
.swnext:
    add si, [pt_swdx]
    inc di
    cmp di, [pt_nsw]
    jb .sw

    ; --- filled-shapes toggle, and the font scale -------------------------
    mov byte [pt_pen], CWHITE
    mov ax, [pt_filx]
    mov cx, PT_BTN_W16 - 1
    call pt_swell                   ; (pt_cwell leaves the pen black)
    add ax, 4
    add bx, 5                       ; the strip's top + 6
    mov cx, ax
    add cx, 7
    mov dx, bx
    add dx, 7
    cmp byte [pt_filled], 0
    je .hollow
    call pt_cfill
    jmp short .fnt
.hollow:
    call pt_cframe
.fnt:
    mov byte [pt_pen], CWHITE
    mov ax, [pt_fntx]
    mov cx, PT_BTN_W16 - 1
    call pt_swell
    mov dx, bx
    add dx, 6                       ; the strip's top + 7
    mov cx, ax
    add cx, 4
    mov al, [pt_fscale]
    add al, '0'
    mov [pt_fdigit], al
    mov si, pt_fdigit
    call pt_ctext
    ; --- and the grow box, which lives in this strip -------------------------
    ; The white bed above erases it, and the kernel draws it BEFORE W_PAINT
    ; (SPEC.md 11.1), so every path that repaints the strip owes it a redraw -
    ; not just the paint proc. Putting it here covers the tool, colour, width
    ; and toggle clicks in one place; leaving it to pt_paint alone made the box
    ; vanish until the next full repaint.
    call pt_growbox
    jmp pt_ld_6

; -----------------------------------------------------------------------------
; pt_growbox - put the grow box back, if this screen has one
; in:  gfx lock held; out: nothing; preserves all registers
;
; The gate is why this is a routine rather than two call sites: inside the
; SPEC.md 53 bracket there is no grow box, because the window manager is not
; drawing this screen at all (SPEC.md 42.7). wm_grow_paint would draw one at
; the RECORD's corner - a window nobody can see, somewhere in the middle of
; the canvas - and it is not an error there, so nothing would say so. It was
; a stray icon on the CGA canvas until this gate covered both callers.
; -----------------------------------------------------------------------------
pt_growbox:
    cmp byte [pt_fsx], 0
    jne .out
    push bx
    mov bx, [pt_win]
    call OSAPI_WM_GROW
    pop bx
.out:
    ret

; -----------------------------------------------------------------------------
; pt_thsel / pt_thval - the width selector, per tool
; pt_thsel: out AL = the selected index 0..3 for the tool in hand
; pt_thval: in BX = index 0..3; out AX = that index's width in pixels
;
; The eraser has its own set and its own selection, which is how "much thicker
; by default" is expressed: it starts at 16px against the pencil's 1px.
; -----------------------------------------------------------------------------
pt_thsel:
    mov al, [pt_thick]
    cmp byte [pt_tool], PT_T_ERASER
    jne .out
    mov al, [pt_ethick]
.out:
    ret

pt_thval:
    push bx
    cmp byte [pt_tool], PT_T_ERASER
    jne .pen
    add bx, 4
.pen:
    xor ax, ax
    mov al, [pt_thtab+bx]
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_penw - the line width a shape outline is drawn with
; out: CX = pixels (at least 1); preserves all other registers
;
; Deliberately the PENCIL's selection, not pt_brush's: the eraser's width set
; has nothing to do with a rectangle's border, and the strip shows the pencil
; set whenever a shape tool is in hand.
; -----------------------------------------------------------------------------
pt_penw:
    push ax
    push bx
    xor bx, bx
    mov bl, [pt_thick]
    xor ax, ax
    mov al, [pt_thtab+bx]
    mov cx, ax
    or cx, cx
    jnz .out
    mov cx, 1
.out:
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_brush - the width the tool in hand paints with
; out: AX = pixels; preserves all other registers
; -----------------------------------------------------------------------------
pt_brush:
    push bx
    call pt_thsel
    xor bx, bx
    mov bl, al
    call pt_thval
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_paint - W_PAINT: chrome, then the picture
; in:  SI = window ptr (content already white-filled, gfx lock held)
; out: nothing; SI and DF = 0 kept, the rest may be clobbered (W_PAINT)
; -----------------------------------------------------------------------------
; pt_anch - what has moved since the last paint drew it? (SPEC.md 42.19.3)
; in:  pt_org and pt_track have run, so [pt_ox]/[pt_oy]/[pt_cw]/[pt_ch] are
;      what this paint will lay out with
; out: [pt_dmoved] and [pt_dgrew]; [pt_lox]/[pt_loy]/[pt_lcw]/[pt_lch] latched;
;      preserves all registers
;
; **IT ASKS THE LAYOUT, NOT [pt_szchg].** That flag is pt_setsize's answer for
; the call that set it, and the size boxes resize OUTSIDE a paint: by the time
; OSAPI_WM_RESIZE's repaint arrives, pt_track has called pt_setsize again,
; which zeroes it on entry and finds nothing left to do. The question here is
; what is on the GLASS, so the comparison is against what the last paint
; actually drew with, and it is right however the resize was asked for.
;
; The two answers part company because the face has two kinds of furniture.
; [pt_dmoved] is 11.90.3's: everything anchored to the CANVAS, which the
; colour strip is - it sits at y = [pt_ch], so any change of shape moves it.
; [pt_dgrew] is the tool column's and the divider's: they are pinned to the
; content's top-left CORNER, which a resize does not move, so they owe
; themselves only when the origin moves or the column gets TALLER - more bed,
; and possibly a button that now fits. Shorter is owed nothing: what is drawn
; is still drawn and still where it was.
;
; pt_draw_pal is 237.6 ms on a 4.77MHz 8088, measured on os8088_xt_vga - more
; than the whole picture move it was being redrawn beside.
pt_anch:
    push ax
    xor ax, ax
    mov [pt_dmoved], al             ; ...both bytes, and AL is 0
    mov [pt_dgrew], al
    mov ax, [pt_ox]
    cmp ax, [pt_lox]
    jne .origin
    mov ax, [pt_oy]
    cmp ax, [pt_loy]
    jne .origin
    ; --- the origin held, so the two kinds of furniture part company -------
    mov ax, [pt_cw]
    cmp ax, [pt_lcw]
    jne .shape
    mov ax, [pt_ch]
    cmp ax, [pt_lch]
    je .latch                       ; nothing moved at all
.shape:
    mov byte [pt_dmoved], 1         ; the canvas changed shape, so what is
    mov ax, [pt_ch]                 ; anchored to IT has moved
    cmp ax, [pt_lch]
    jbe .latch                      ; ...but the corner has not, and shorter
    mov byte [pt_dgrew], 1          ; owes the column nothing
    jmp short .latch
.origin:
    mov byte [pt_dmoved], 1         ; everything went with it
    mov byte [pt_dgrew], 1
.latch:
    mov ax, [pt_ox]                 ; what THIS paint draws with becomes what
    mov [pt_lox], ax                ; the next one is compared against
    mov ax, [pt_oy]
    mov [pt_loy], ax
    mov ax, [pt_cw]
    mov [pt_lcw], ax
    mov ax, [pt_ch]
    mov [pt_lch], ax
    pop ax
    ret

; -----------------------------------------------------------------------------
pt_paint:
    push si                         ; W_PAINT owes back SI and DF = 0 and
                                    ; nothing else (SPEC.md 11's W_PAINT), so
                                    ; nothing else is banked
    call pt_flush                   ; SPEC.md 42.8.8: a stroke in flight has
    mov bx, si                      ; ink the canvas has not got yet, and this
    call pt_org                     ; is about to draw FROM the canvas
    cmp byte [pt_mode], PT_M_LIVE
    jne .notice
    call pt_track                   ; did ui_grow resize the window under us?
    call pt_dmg_get                 ; ...and what do we owe? (SPEC.md 11.90.2)
    call pt_anch                    ; SPEC.md 11.90.3: on a SHRINK the kernel
                                    ; owes us nothing - every surviving pixel is
                                    ; still ours - but our furniture is
                                    ; ANCHORED and may have moved, and only we
                                    ; know that. 42.19.3: and it asks the
                                    ; LAYOUT rather than [pt_szchg], because
                                    ; the size boxes resize OUTSIDE a paint and
                                    ; pt_track has cleared that flag by the
                                    ; time the repaint arrives. The canvas
                                    ; itself is anchored top-left and did not
                                    ; move, so it takes the empty rect and
                                    ; draws nothing
    call pt_bands                   ; ...AFTER that, never before: wm_damage's
                                    ; answer above was computed from the
                                    ; extents the cache was laid out for, and
                                    ; a canvas resized by the size boxes moves
                                    ; the strip without moving the WINDOW - so
                                    ; a new extent set here would inset the
                                    ; rect we have already been given
    call pt_fsbed                   ; the beds nothing below covers - the tool
                                    ; column's and any band right of the canvas.
                                    ; WINDOWED THIS USED TO BE THE KERNEL'S
                                    ; white fill; under WF_OWNBG (SPEC.md
                                    ; 11.90.1) it is ours, and this routine was
                                    ; already exactly it for the 53 bracket.
                                    ; It gates its own two fills
    xor ax, ax                      ; the tool column: the palette's buttons sit
    xor bx, bx                      ; on the bed pt_fsbed just laid
    mov cx, PT_TOOLW - 1
    mov dx, [pt_ch]
    dec dx
    call pt_dmg_anch                ; SPEC.md 42.19.3: 237.6 ms, and a resize
    jnc .nopal                      ; that leaves the origin where it is has
    call pt_draw_pal                ; not moved one pixel of it
.nopal:
    xor ax, ax                      ; the colour strip, below the canvas: its
    mov bx, [pt_ch]                 ; own separator row is its top
    mov cx, [pt_contw]
    dec cx
    mov dx, [pt_conth]
    dec dx
    call pt_dmg_hit
    jnc .nostrip
    call pt_draw_strip
.nostrip:
    mov ax, PT_DIVX                 ; the palette/canvas divider, one column
    xor bx, bx
    mov cx, ax
    mov dx, [pt_ch]
    dec dx
    call pt_dmg_anch                ; anchored at x, and only its LENGTH is the
    jnc .nosep                      ; canvas's (SPEC.md 42.19.3)
    mov byte [pt_pen], CBLACK
    call pt_cfill
.nosep:
    call pt_blit_dmg                ; ...and the canvas, narrowed to the rect -
                                    ; the one part worth narrowing rather than
                                    ; gating, and 96% of this paint (Set 32)
%ifdef PTF_CLIP
    mov byte [pt_selshown], 0
%endif
    call pt_marq                    ; the marquee, if a selection is live - and
                                    ; pt_dmg_get asked for the whole content if
                                    ; there is one, because this re-show is an
                                    ; XOR (SPEC.md 11.90.2)
%ifdef PTF_ABOUT
    cmp byte [pt_abon], 0           ; ...and the About card over the lot
    je .noab
    call pt_abdraw
.noab:
%endif
    xor al, al                      ; a refused resize, deferred to here
    xchg al, [pt_apend]             ; (taken, and the flag cleared, at once)
    or al, al
    je .out
    cmp al, 2                       ; 2 = pt_onsize held an axis back, so the
    je .justsay                     ; frame the kernel drew is already right
    mov bx, [pt_win]
    call OSAPI_WM_FRONT             ; the corrected frame, over a clean desktop
.justsay:
    cmp byte [pt_apsay], 0
    je .out                         ; the frame was corrected but the canvas
    call pt_szsi                    ; moved: no notice is owed (pt_track)
    call pt_msg_show
    jmp short .out
.notice:
    mov byte [pt_pen], CWHITE       ; UNDER WF_OWNBG the kernel fills nothing,
    xor ax, ax                      ; and two lines of black text is not every
    xor bx, bx                      ; pixel of anything (SPEC.md 11.90.1)
    mov cx, [pt_contw]
    dec cx
    mov dx, [pt_conth]
    dec dx
    call pt_cfill
    xor bx, bx
    mov bl, [pt_mode]
    add bx, bx
    mov si, [pt_notice+bx-2]        ; mode 1 is the first entry
    mov byte [pt_pen], CBLACK
    mov cx, 8
    mov dx, 8
    call pt_ctext
    mov si, pt_s_note2
    mov cx, 8
    mov dx, 24
    call pt_ctext
.out:
    pop si
    ret

; =============================================================================
; Screen-only drawing in canvas coordinates
;
; The caret, the toast and the rubber band are NOT part of the picture, so
; they never go near pt_rect. They are put straight on the glass and taken
; back off by blitting the canvas underneath.
; =============================================================================

; pt_sfill - as pt_cfill, but in CANVAS coordinates
; in:  AX = x1, BX = y1, CX = x2, DX = y2 (canvas); [pt_pen] = colour
; out: nothing; preserves all registers
;
; THERE WAS A pt_sframe HERE, the framed half of the pair, and it was dead:
; nothing in this file called it and nothing ever had. Removed rather than
; kept for symmetry - the rubber band draws its own outline through pt_sfill
; four times, which is what a frame in canvas coordinates would have to do
; anyway once it clipped. 19 bytes.
pt_sfill:
    push ax
    push bx
    push cx
    push dx
    call pt_sprep
    call OSAPI_GFX_FILL
    pop dx
    pop cx
    pop bx
    pop ax
    ret

pt_sprep:
    add ax, [pt_cx0]
    add bx, [pt_cy0]
    add cx, [pt_cx0]
    add dx, [pt_cy0]
    push ax
    mov al, [pt_pen]
    call OSAPI_SET_COLOR
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_msg_show - say one line, through the system toast (SPEC.md 59)
; in:  SI = NUL string
; out: nothing; preserves all registers
;
; It used to be a framed white box at the canvas's top-left corner - which
; sat ON the picture, cost a canvas blit to hide, and could not survive a
; repaint. The kernel's is an inverse-video strip in the MENU BAR, so it
; costs this app no pixels at all, needs no hiding, and takes itself down
; after about three seconds. pt_msg_hide went with the box: an interaction
; no longer has to retire anything, because nothing here is covering the
; user's work.
; -----------------------------------------------------------------------------
pt_msg_show:
    push cx
    push es
    push ds
    pop es                          ; the kernel COPIES it (SPEC.md 59.3)
    xor cx, cx
    call OSAPI_TOAST
    pop es
    pop cx
    ret

; =============================================================================
; Input - the click ladder, and the three tracking loops
; =============================================================================

; -----------------------------------------------------------------------------
; pt_wait / pt_wait_tick - hand the machine back mid-drag
; in:  gfx lock HELD
; out: gfx lock HELD; preserves all registers
;
; The lock is what makes this necessary in both directions. Holding it across
; a whole stroke would keep every other task's painting out (fine) but would
; also hold the lock for the whole stroke, so every other drawer would be
; starved while
; being drawn. Releasing it on every mouse sample instead is what puts the
; ink on the glass, and the yield is what keeps the clock ticking.
;
; pt_wait_tick is the idle form: when the pointer has not moved there is
; nothing to draw, and polling at tick rate costs nothing.
;
; Inside the SPEC.md 53 bracket both become OSAPI_FSX_WAIT, and that is not a
; substitution of convenience: the gfx lock in there is the CALLER's, taken
; before OSAPI_FSX_RUN and released after it returns (SPEC.md 53.6), and
; unlocking it mid-bracket would hand the mouse ISR a screen the app owns.
; The flush comes back with it - gfx_unlock is where the SPEC.md 32 flush
; lives, so fsx_wait is the only pacing a
; tracking loop gets, which is exactly what SPEC.md 53.5 built it for. What
; is given up is the yield: a bracket has nothing to yield TO, every other
; task being frozen, so the pace is one pass per tick either way.
; -----------------------------------------------------------------------------
pt_wait:
    cmp byte [pt_fsx], 0
    je .win
    cmp byte [pt_mono], 0           ; in the bracket on a 1bpp adapter there is
    jne .nowait                     ; nothing to wait FOR: no frame clock is
    jmp pt_fswait                   ; possible (SPEC.md 32), so nothing is owed
.nowait:                            ; a present, and the lock is the caller's
    ret                             ; and is not being released either way.
                                    ; fsx_wait's tick would put a 55 ms floor
                                    ; under every mouse sample of a stroke -
                                    ; slower than the WINDOW, which yields
.win:
    push ax                         ; SPEC.md 42.8.8: the deferral is scoped to
    mov al, [pt_defer]              ; the brush's own drawing. An event
    push ax                         ; dispatched during this yield can reach
    mov byte [pt_defer], 0          ; pt_rect by another road, and that call
    call OSAPI_GFX_UNLOCK           ; must write the canvas as it always did
    call OSAPI_TASK_YIELD
    call OSAPI_GFX_LOCK
    pop ax
    mov [pt_defer], al
    pop ax
    ret

; pt_fswait - the bracket's form of both waits: the frame clock AND the flush
pt_fswait:
    push ax
    xor al, al                      ; 0 = return at the next [ticks] change
    call OSAPI_FSX_WAIT
    pop ax
    ret

pt_wait_tick:
    cmp byte [pt_fsx], 0
    jne pt_fswait
    push ax
    push bx
    call OSAPI_GFX_UNLOCK
    call OSAPI_GET_TICKS
    mov bx, ax
.spin:
    call OSAPI_TASK_YIELD
    call OSAPI_GET_TICKS
    cmp ax, bx
    je .spin
    call OSAPI_GFX_LOCK
    pop bx
    pop ax
    ret

; =============================================================================
; Full screen - the SPEC.md 53 bracket, and NOT the SPEC.md 11.2 surface
;
; ONE call: OSAPI_FSX_RUN. There is no OSAPI_FULLSCREEN anywhere in this file,
; and that is the decision SPEC.md 42.7 records rather than an omission.
;
; The obvious design is 11.2 THEN the bracket - Missile Command's (SPEC.md
; 48.13) - and it is genuinely tidier: wm_fullscreen writes the screen's
; geometry into the window RECORD, so pt_org's OSAPI_WM_GEOM and
; OSAPI_WM_CONTENT answer the whole screen by themselves and the palette, the
; divider, the canvas, the strip and the entire click ladder follow with no
; fullscreen branch anywhere. It was built that way first. What kills it is
; coming HOME: SPEC.md 53.6 step 4 owes the desktop one wm_paint_all, the
; window is still WF_FULL when it runs, so that repaint draws the FULL-SCREEN
; Paint - which the OSAPI_FULLSCREEN AL=0 after it throws away and repaints
; again as a window. Counted at gfx_blit4/gfx_fill/font_char over one round
; trip, leaving cost 3 full-canvas draws and 1,496 fills against 1 and 770.
;
; So the geometry lives HERE instead, in one branch in one routine: pt_org
; answers origin (0,0) and content [pt_scrw] x [pt_scrh] while [pt_fsx] is
; set, and asks the kernel otherwise. Two things follow from the kernel not
; knowing - pt_repaint skips OSAPI_WM_GROW (wm_grow_paint would put a grow box
; at the record's own corner, a window nobody can see) and the first paint
; clears its own bed (pt_fsbed: there is no wm_draw_win white fill in front of
; it).
;
; It is a SAME-MODE bracket (SPEC.md 53.7): no OSAPI_FSX_MODE call, so every
; drawing slot stays legal and one body serves VGA, Hercules and CGA. That is
; also why nothing here consults OSAPI_FSX_CAPS and why the menu item never
; greys - the caps mask answers a question about MODES and this sets none, so
; there is no fact to grey on (SPEC.md 47 rule 3). What the bracket buys is
; exclusivity, and for a paint program that is the largest item there is:
; pt_wait runs once per mouse sample of every stroke and windowed it is an
; unlock/yield/lock round trip, which PERFORMANCE.md Set 4 priced at 21.8% of
; a Missile Command session with no pixel of the game in it. A drag here
; issues more of those than a game frame does, and on top of it every one
; repaints the system arrow twice.
;
; What the bracket costs is two things a window gets for free, and they are the
; only new code below: the pointer (the held lock keeps the mouse ISR off the
; screen for the whole session, SPEC.md 53.6) and the input model (no events
; are dispatched, so the loop polls int 16h and OSAPI_MOUSE and calls this
; app's own W_ONKEY and W_ONCLICK with the arguments the kernel would have).
; =============================================================================

%ifdef PTF_FSX                      ; (the bracket's pointer is the bracket's:
                                    ; the small arm has neither - apps size
                                    ; pass 2 found these assembled there and
                                    ; named by nothing)
PT_PTR_R    equ 2                   ; half-side: the pointer is a 5x5 square

; -----------------------------------------------------------------------------
; The bracket's pointer - a SQUARE, and the reason is the call count
;
; It was a crosshair, two XOR bars with the centre pixel left as a hole by the
; double XOR - Missile Command's (SPEC.md 48.18), and the shape a bitmap editor
; wants. On the field machine it flickered, and priced against PERFORMANCE.md
; Part 2 it is easy to see why: a move is four gfx calls and 32 scan lines,
; 4 x 756us of ARRIVING plus 32 x 177us = 8.7 ms, against a 20 ms Hercules
; frame. Nearly half of every refresh caught a partly-updated pointer.
;
; **The fixed cost per call is the lever, not the size.** A shorter crosshair
; only touches the 177us term: R=3 is still four calls and still 5.9 ms. One
; rect is two calls and, at 5x5, ten scan lines - 3.3 ms, 2.6x better - and
; that is the whole of why the shape changed. The centre hole goes with it,
; which was the property worth losing.
;
; The square keeps SPEC.md 42.7.1's rule: a move writes every pixel at most
; once, and the pixels the two squares SHARE are not touched at all, two XORs
; being the identity. pt_ptr_sub is that subtraction - the part of one rect the
; other does not cover, as up to four strips, of which two are ever non-empty
; for equal squares. A move that clears the old square entirely (any move of
; more than PT_PTR_R*2 in either axis, which most are) degenerates to one rect
; each way by itself, and that is the two-call case.
; -----------------------------------------------------------------------------

; pt_ptr_rect - the clipped pointer square about (AX, DX), into the four words
; at DS:DI - left, top, right, bottom
; out: nothing; preserves all registers
;
; IT CLIPS TO THE SURFACE AND NOT TO THE SCREEN. Bracket-only code (pt_ptr_on
; and its two siblings are the only callers, and [pt_ptron] gates all three),
; so [pt_ox]/[pt_oy] plus [pt_contw]/[pt_conth] IS the surface - which on a
; two-display desktop is one display at its own virtual origin (SPEC.md 53.7.1)
; and not 0..[pt_scrw]-1. Clamping to the screen there gave a pointer that
; could not reach the left edge of its own display and ran past the right.
pt_ptr_rect:
    push ax
    push bx
    push dx
    mov bx, ax
    sub bx, PT_PTR_R
    cmp bx, [pt_ox]
    jge .l
    mov bx, [pt_ox]
.l:
    mov [di], bx
    mov bx, ax
    add bx, PT_PTR_R
    mov ax, [pt_ox]
    add ax, [pt_contw]
    dec ax
    cmp bx, ax
    jle .r
    mov bx, ax
.r:
    mov [di+4], bx
    mov bx, dx
    sub bx, PT_PTR_R
    cmp bx, [pt_oy]
    jge .t
    mov bx, [pt_oy]
.t:
    mov [di+2], bx
    mov bx, dx
    add bx, PT_PTR_R
    mov ax, [pt_oy]
    add ax, [pt_conth]
    dec ax
    cmp bx, ax
    jle .b
    mov bx, ax
.b:
    mov [di+6], bx
    pop dx
    pop bx
    pop ax
    ret

; pt_ptr_strip - XOR (AX,BX)-(CX,DX) if it is a non-empty rect
; out: nothing; preserves all registers
pt_ptr_strip:
    cmp ax, cx
    jg .out
    cmp bx, dx
    jg .out
    push si
    push di
    call OSAPI_GFX_XOR_FILL
    pop di
    pop si
.out:
    ret

; pt_ptr_sub - XOR the part of the rect at DS:SI that the rect at DS:DI does
; NOT cover; both are (left, top, right, bottom) words
; out: nothing; preserves all registers
;
; Four strips - left of the overlap, right of it, and the top and bottom of
; what is left between them - and the empty ones cost a compare. Two squares
; of the same size can only overlap in a corner or an edge, so at most two of
; the four are ever drawn; no overlap at all is the whole rect in one.
pt_ptr_sub:
    push ax
    push bx
    push cx
    push dx
    mov ax, [si]                    ; the overlap, or the whole-rect exit
    cmp ax, [di]
    jge .ovl
    mov ax, [di]
.ovl:
    mov cx, [si+4]
    cmp cx, [di+4]
    jle .ovr
    mov cx, [di+4]
.ovr:
    cmp ax, cx
    jg .whole
    mov bx, [si+2]
    cmp bx, [di+2]
    jge .ovt
    mov bx, [di+2]
.ovt:
    mov dx, [si+6]
    cmp dx, [di+6]
    jle .ovb
    mov dx, [di+6]
.ovb:
    cmp bx, dx
    jg .whole
    mov [pt_ovl], ax
    mov [pt_ovr], cx
    mov [pt_ovt], bx
    mov [pt_ovb], dx
    mov ax, [si]                    ; left of the overlap, full height
    mov cx, [pt_ovl]
    dec cx
    mov bx, [si+2]
    mov dx, [si+6]
    call pt_ptr_strip
    mov ax, [pt_ovr]                ; right of it, full height
    inc ax
    mov cx, [si+4]
    mov bx, [si+2]
    mov dx, [si+6]
    call pt_ptr_strip
    mov ax, [pt_ovl]                ; above it, between the two
    mov cx, [pt_ovr]
    mov bx, [si+2]
    mov dx, [pt_ovt]
    dec dx
    call pt_ptr_strip
    mov ax, [pt_ovl]                ; and below it
    mov cx, [pt_ovr]
    mov bx, [pt_ovb]
    inc bx
    mov dx, [si+6]
    call pt_ptr_strip
    jmp short .out
.whole:
    mov ax, [si]
    mov bx, [si+2]
    mov cx, [si+4]
    mov dx, [si+6]
    call pt_ptr_strip
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; pt_ptr_xor - draw or erase the whole square at [pt_ptrx],[pt_ptry]
; in:  gfx lock held; out: nothing; preserves all registers
;
; XOR is its own inverse, so drawing and erasing are the same call. That is
; what makes [pt_ptrx]/[pt_ptry] load-bearing: they are BANKED and replayed
; rather than re-read from the mouse, because an erase at a position the draw
; never used leaves the square on the picture for the rest of the session.
pt_ptr_xor:
    push ax
    push bx
    push cx
    push dx
    push di
    mov ax, [pt_ptrx]
    mov dx, [pt_ptry]
    mov di, pt_pnew
    call pt_ptr_rect
    mov ax, [pt_pnew]
    mov bx, [pt_pnew+2]
    mov cx, [pt_pnew+4]
    mov dx, [pt_pnew+6]
    call pt_ptr_strip
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; pt_ptr_on / pt_ptr_off - show or hide it, idempotent
; in:  gfx lock held; out: nothing; preserves all registers except FLAGS
pt_ptr_on:
    cmp byte [pt_ptron], 0
    jne .out
    mov byte [pt_ptron], 1
    call pt_ptr_xor
.out:
    ret

pt_ptr_off:
    cmp byte [pt_ptron], 0
    je .out
    mov byte [pt_ptron], 0
    call pt_ptr_xor
.out:
    ret

; -----------------------------------------------------------------------------
; pt_ptr_move - follow the mouse, writing every pixel at most once
; in:  CX/DX = the new screen position; gfx lock held
; out: nothing; preserves all registers except FLAGS
;
; SPEC.md 42.7.1, which is SPEC.md 7.1.2's rule in an app's own overlay. This
; was erase-then-draw, so every pixel the two positions SHARE was written
; twice - dark, and then lit again - and the glass catches the value in
; between. On a real Hercules that is the pointer flickering as the mouse
; moves, the same defect and the same symptom the kernel cursor had before
; cur_move (docs/FIELD-NOTES.md 6).
;
; **The NEW square's own pixels go first**, which costs nothing and is the
; other half. Any move bigger than the square leaves the two disjoint, so the
; difference is "all of the new, then all of the old" - and in that order the
; pointer is never ABSENT, only briefly doubled. An absence reads as a blink;
; a double reads as movement.
;
; A pointer that is HIDDEN still tracks: the position is banked without
; drawing, so the show that follows a dispatch puts it where the mouse
; actually is rather than where it was when it went away.
; -----------------------------------------------------------------------------
pt_ptr_move:
    cmp cx, [pt_ptrx]
    jne .move
    cmp dx, [pt_ptry]
    je .out                         ; a still pointer costs one compare
.move:
    cmp byte [pt_ptron], 0
    je .bank
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov [pt_pnx], cx
    mov [pt_pny], dx
    mov ax, [pt_ptrx]
    mov dx, [pt_ptry]
    mov di, pt_pold
    call pt_ptr_rect
    mov ax, [pt_pnx]
    mov dx, [pt_pny]
    mov di, pt_pnew
    call pt_ptr_rect
    mov si, pt_pnew                 ; the new square's own pixels...
    mov di, pt_pold
    call pt_ptr_sub
    mov si, pt_pold                 ; ...and only then the old square's
    mov di, pt_pnew
    call pt_ptr_sub
    mov ax, [pt_pnx]
    mov [pt_ptrx], ax
    mov ax, [pt_pny]
    mov [pt_ptry], ax
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
.bank:
    mov [pt_ptrx], cx
    mov [pt_ptry], dx
.out:
    ret
%endif   ; PTF_FSX, the bracket's pointer

; -----------------------------------------------------------------------------
; pt_cmd_fs - take the screen: the fullscreen surface, then the bracket
; in:  gfx lock held (menu command or W_ONKEY context, UI task)
; out: nothing; preserves all registers. Does not return until the user
;      leaves full screen - OSAPI_FSX_RUN is a bracket, not a latch
; -----------------------------------------------------------------------------
%ifdef PTF_FSX
pt_cmd_fs:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp byte [pt_mode], PT_M_LIVE   ; a notice window has nothing to show big
    jne .out
    cmp byte [pt_fs], 0             ; already ours - unreachable while the
    jne .out                        ; bracket is up, and cheap to answer
    mov byte [pt_fs], 1             ; set BEFORE the bracket: the W_PAINT that
                                    ; fsx_restore runs on the way home is
                                    ; inside OSAPI_FSX_RUN, and it must already
                                    ; know the frame is not ours to rewrite
    mov ax, pt_fsx_main
    mov bx, [pt_win]
    xor cx, cx                      ; no KEEPWORKER: Paint claims no worker
    call OSAPI_FSX_RUN              ; task, so there is nothing to keep alive
    pushf
    mov byte [pt_fs], 0             ; pt_fsx_main clears it too; this is for
    popf                            ; the path where the bracket never ran
    jnc .out
    mov si, pt_s_nofsx              ; refused, and nothing has changed: no
    call pt_msg_show                ; screen was taken and nothing was drawn
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_fsx_main - the exclusive main (SPEC.md 53.1)
; in:  SI = our window, ES = KERNEL_SEG, DS = CS = ours, gfx lock held for the
;      whole session, every other task frozen
; out: near ret = leave the bracket; the kernel restores the desktop
;
; The editor's own callbacks, driven by a polled loop instead of the event
; ladder, and that is the whole of it: a press becomes pt_click with the
; mouse's own ABSOLUTE screen coordinates, which is exactly the pair W_ONCLICK
; is handed, and a key becomes pt_onkey with int 16h's own AX, which is exactly
; what W_ONKEY is handed. Nothing else in the app is told the difference.
;
; The pointer comes OFF around every dispatch and back on after it. Both a
; click and a key may draw anywhere on the screen - a stroke, a repaint, a
; toast - and an XOR overlay that has been drawn over can never be erased, only
; smeared. Turning it off for the whole of a tracking loop is not a compromise
; either: the ink or the rubber band IS the feedback while the button is down,
; and it is where the pointer is.
; -----------------------------------------------------------------------------
pt_fsx_main:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov byte [pt_fsx], 1
    mov byte [pt_ptron], 0          ; nothing of ours is on this screen yet
    mov bx, [pt_win]                ; ONE draw, and it is the app's ordinary
    call pt_org                     ; one at a new size: pt_org now answers
    call pt_track                   ; the whole screen, pt_track grows the
    call pt_repaint                 ; canvas into it (memory only - pt_resize
                                    ; never draws), and pt_repaint is the same
                                    ; body W_PAINT runs - it forces [pt_dall]
                                    ; and lays the bed itself, so a pt_fsbed
                                    ; here would only fill it a second time.
                                    ; Coming home costs the one wm_paint_all
                                    ; fsx_restore owes the desktop anyway, so a
                                    ; round trip is two full-screen redraws and
                                    ; neither is spare
    call OSAPI_MOUSE                ; AL = buttons, CX/DX = screen position
    mov [pt_pbtn], al               ; the click or key that got us here must
    mov [pt_ptrx], cx               ; not read as a fresh press on the first
    mov [pt_ptry], dx               ; pass
    OS88_ALTENTER_SEED              ; ...and the Alt+Enter that got us here is
                                    ; the same thought: still held, and a
                                    ; level read cannot tell it from the press
                                    ; that would take us out again
    call pt_ptr_on
.loop:
    call os88alt_edge               ; ALT+ENTER LEAVES TOO (SPEC.md 11.2.1.1),
    jc .done                        ; and it cannot come through the int 16h
                                    ; below: no XT BIOS enqueues the
                                    ; combination at all (9.7.1) and a bracket
                                    ; dispatches no events (53.1), so the
                                    ; key-state map is the only thing that
                                    ; carries it. Free in a loop already
    mov ah, 1                       ; the bracket's input model: poll int 16h
    int 0x16                        ; (this IS the UI task, SPEC.md 53.1)
    jz .nokey
    xor ah, ah
    int 0x16
    call pt_fsx_key
    jc .done
    jmp .loop                       ; drain the buffer before looking at the
.nokey:                             ; mouse - typing must not lag a still hand
    call OSAPI_MOUSE
    mov ah, [pt_pbtn]
    mov [pt_pbtn], al
    push bx
    mov bl, ah
    not bl
    and bl, al                      ; BL = buttons PRESSED since the last look
    mov bh, al
    not bh
    and bh, ah                      ; BH = ...and RELEASED (SPEC.md 13.7): the
    mov ah, bl                      ; bracket owes the release edge as much as
    test bh, 1                      ; the kernel does, or Apply would fire on
    pop bx                          ; the press in here and on the release out
    jz .nrel                        ; there - one control, two behaviours
    call pt_onup
.nrel:
    test ah, 1
    jnz .press
    call pt_ptr_move
    jmp short .pace
.press:
    call pt_ptr_off
    mov [pt_ptrx], cx               ; bank the press point: pt_click's tracking
    mov [pt_ptry], dx               ; loops move the mouse before we look again
    mov si, [pt_win]
    call pt_click                   ; W_ONCLICK's own arguments, verbatim
    call OSAPI_MOUSE                ; a tracking loop ran the button down to its
    mov [pt_pbtn], al               ; release, so the state it left behind is
    call pt_ptr_move                ; the truth - and the pointer is wherever
    call pt_ptr_on                  ; the drag ended
.pace:
    call pt_fswait                  ; one pass a tick, and the present with it
    jmp .loop
.done:
    call pt_ptr_off                 ; the crosshair dies on THIS screen. The
    mov byte [pt_fsx], 0            ; desktop the kernel is about to repaint
                                    ; never had one, and an XOR erase against
                                    ; it would put one there for good
    ; --- settle the WINDOW before anything paints it ------------------------
    ; fsx_restore's wm_paint_all is the next thing to run and it draws us from
    ; the record, so the record has to be right BEFORE it, not after. It used
    ; to be after: pt_track shrank the canvas during that repaint and, when the
    ; shrink was refused because it would crop artwork, drew a canvas bigger
    ; than the window at the window's own origin - over the frame and out onto
    ; the desktop - and only then did pt_cmd_fs square the frame with
    ; OSAPI_WM_RESIZE and repaint it properly. Two repaints, the first of them
    ; visibly wrong. Here there is no paint in flight, so pt_wfix may write the
    ; frame (which is the whole reason SPEC.md 42 keeps it), and the one
    ; repaint that follows is the correct one.
    mov byte [pt_fs], 0             ; ...which also means pt_track is allowed
    mov bx, [pt_win]                ; to call pt_wfix again
    call pt_org                     ; the window's content box, not the screen
    call pt_track
    cmp byte [pt_apend], 1          ; pt_track asks for the repaint it cannot
    jne .home                       ; know is already coming; 2 is "say it,
    mov byte [pt_apend], 2          ; redraw nothing"
.home:
    jmp pt_ld_7

; -----------------------------------------------------------------------------
; pt_fsx_key - the bracket's keyboard
; in:  AX = int 16h's (ascii, scan); gfx lock held
; out: CF=1 leave the bracket; preserves all registers
;
; Everything W_ONKEY does, plus the two keys that only mean something in here.
;
; F is the tree's fullscreen key (SPEC.md 11.2.1): the key that got you here is
; the key that leaves, the same binding Missile Command and Tracker carry. It
; is a BARE letter, so it is offered only while nothing else wants the
; keystroke - the text tool takes printable characters and a size box takes
; its own - which is exactly the gate pt_type already applies, read here
; instead of there. Ctrl+F is the unconditional door and stays the one the
; menu item names, because it is the one that is true in every state.
;
; Escape is offered LAST and only when there is nothing else for it to do: it
; already ends a text run, drops a selection and abandons a size-box edit, and
; answering a half-typed caption by throwing the user out of full screen would
; be the wrong answer to the same keypress.
; -----------------------------------------------------------------------------
pt_fsx_key:
    push ax
    push si
    cmp al, 0x06                    ; Ctrl+F, whatever else is going on
    je .leave
    cmp al, 'f'                     ; ...and the bare letter whenever nothing
    je .bare                        ; else is taking it
    cmp al, 'F'
    je .bare
    cmp al, 27
    jne .pass
    cmp byte [pt_txton], 0          ; Escape with something to cancel is a
    jne .pass                       ; cancel, and only then a way out
    cmp byte [pt_selon], 0
    jne .pass
    cmp byte [pt_fbox], 0
    jne .pass
    jmp short .leave
.bare:
    cmp byte [pt_txton], 0          ; a caption is being typed: this is an 'f'
    jne .pass
    cmp byte [pt_fbox], 0           ; a size box has the keyboard (pt_onkey
    jne .pass                       ; routes to pt_szkey before the canvas)
.leave:
    pop si
    pop ax
    stc
    ret
.pass:
    call pt_ptr_off                 ; a key may draw anywhere: the click path's
    mov si, [pt_win]                ; rule, for the same reason
    call pt_onkey                   ; W_ONKEY's own arguments, verbatim
    call pt_ptr_on
    pop si
    pop ax
    clc
    ret

; -----------------------------------------------------------------------------
; pt_click - W_ONCLICK: route the press to the palette, the strip or a tool
; in:  CX = x, DX = y (absolute screen), SI = window ptr; gfx lock held
; out: nothing; SI kept, AX-DI and ES may be clobbered (a window callback)
; -----------------------------------------------------------------------------
%endif   ; PTF_FSX - the [pt_fs]/[pt_fsx] state bytes stay in both builds and
         ; simply read 0 here, so the dozen places that ask "are we full
         ; screen?" need no gate of their own and keep their one compare
pt_click:
    push si                         ; W_ONCLICK gives SI back and may clobber
                                    ; the rest (SPEC.md 13.14); pt_fsx_main,
                                    ; the other caller, re-reads everything
    cmp byte [pt_mode], PT_M_LIVE
    jne .out
    mov bx, si
    call pt_org
    call pt_abdismiss               ; a click anywhere takes the credits down,
    jc .out                         ; and is spent doing it
    mov al, [pt_fbox]               ; a click may move the keyboard focus, and
    mov [pt_fbold], al              ; the group has to be redrawn if it does
    sub cx, [pt_ox]                 ; -> content-relative
    sub dx, [pt_oy]
    mov ax, [pt_ch]                 ; the strip spans the WHOLE content width,
    cmp dx, ax                      ; including the columns under the tool
    jge .strip                      ; palette - so y decides first, or the two
    cmp cx, PT_CV_X                 ; leftmost width buttons are unreachable
    jl .palette
    jmp short .canvas
.palette:
    call pt_pal_click
    jmp short .out
.strip:
    mov byte [pt_fbox], 0
    call pt_strip_click
    jmp short .out
.canvas:
    sub cx, PT_CV_X                 ; -> canvas coords
    mov [pt_ax], cx
    mov [pt_ay], dx
    mov byte [pt_fbox], 0
    call pt_canvas_click
.out:
    mov al, [pt_fbox]
    cmp al, [pt_fbold]
    je .done
    call pt_draw_dims
.done:
    pop si
    ret

; -----------------------------------------------------------------------------
; pt_pal_click - a press in the tool column
; in:  CX = content x, DX = content y; gfx lock held
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_pal_click:
    push ax
    push bx
    push cx
    push dx
    push di
    mov [pt_hitx], cx               ; pt_btn_xy answers in CX/DX, so the click
    mov [pt_hity], dx               ; point has to move out of the way first
    xor di, di
.tool:
    call pt_btn_xy                  ; CX = button x, DX = button y
    mov ax, [pt_hitx]
    sub ax, cx
    js .next
    cmp ax, PT_BW
    jge .next
    mov ax, dx
    add ax, PT_BW - 1
    cmp ax, [pt_ch]
    jge .out                        ; not drawn, so not clickable
    mov ax, [pt_hity]
    sub ax, dx
    js .next
    cmp ax, PT_BW
    jge .next
    ; hit: switch tool - unless it is one this machine cannot fund
    cmp di, PT_T_FILL               ; SPEC.md 42.6.2.1: the fill tool TAKES ITS
    je .fill                        ; STACK, and every other tool puts it down
    call pt_free_scratch
    jmp short .live
.fill:                              ; SPEC.md 42.6.2: no span stack, no flood
                                    ; fill. It is greyed in pt_draw_pal, and
                                    ; the toast says WHY, which the grey cannot
    call pt_alloc_scratch           ; ...but ASK AGAIN FIRST. Whether a stack
    cmp byte [pt_havefill], 0       ; could be funded is a fact about the heap
    jne .live                       ; at the moment somebody asked, and the
                                    ; moment Paint asked was startup - with a
                                    ; canvas being claimed beside it. THIS is
                                    ; the moment the user wants one, and by now
                                    ; another program may have quit. Without
                                    ; this, one crowded instant disables the
                                    ; tool for the rest of the session, which
                                    ; is the bug pt_gate carries the same fix
                                    ; for on the clipboard. pt_draw_pal below
                                    ; lifts the grey
    call pt_draw_pal                ; ...and puts it ON, now that picking the
    mov si, pt_s_nofill             ; tool is what asks (42.6.2.1): an ungreyed
    call pt_msg_show                ; tool the heap has since run out under
    jmp .out
.live:
    call pt_text_end
    call pt_sel_drop
    mov byte [pt_fbox], 0           ; and the size boxes lose the keyboard
    mov ax, di
    mov [pt_tool], al
    call pt_draw_pal
    call pt_draw_strip              ; the width set belongs to the tool
    jmp short .out
.next:
    inc di
    cmp di, PT_NTOOL
    jb .tool
    ; --- below the tools: the size boxes and Apply ---------------------------
    call pt_szon
    jc .drop
    mov ax, [pt_hitx]
    sub ax, PT_SZ_BX
    js .apply
    cmp ax, PT_SZ_BW
    jge .apply
    mov ax, [pt_hity]
    sub ax, PT_SZ_Y
    js .apply
    cmp ax, PT_SZ_BH
    jl .fw
    sub ax, PT_SZ_DY
    js .apply
    cmp ax, PT_SZ_BH
    jge .apply
    mov byte [pt_fbox], 2
    jmp short .focus
.fw:
    mov byte [pt_fbox], 1
.focus:
    mov byte [pt_fresh], 1          ; the first digit replaces the value
    jmp short .out
.apply:
    mov ax, [pt_hity]
    sub ax, PT_SZ_AY
    js .drop
    cmp ax, PT_SZ_AH
    jge .drop
    mov ax, [pt_hitx]
    cmp ax, PT_TOOLW - 1
    jge .drop
    ; SPEC.md 13.6/13.8: Apply resizes the canvas and can refuse for want of
    ; memory - no safe prefix action at all - so the press only ARMS and DRAWS
    ; and pt_onup acts. It arms in the BRACKET as well as windowed, because a
    ; control that behaves differently in two modes is worse than one that
    ; acts too early in both (SPEC.md 42.7).
    mov ax, 1
    call os88ui_arm
    mov byte [pt_adown], 1
    call pt_szdraw_apply
    jmp short .out
.drop:
    mov byte [pt_fbox], 0           ; anywhere else in the column
.out:
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_strip_click - a press in the bottom strip
; in:  CX = content x, DX = content y; gfx lock held
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_strip_click:
    push ax
    push bx
    push cx
    push dx
    push di
    mov ax, dx
    sub ax, [pt_stripy]
    js .out                         ; the separator row itself
    ; --- widths -----------------------------------------------------------
    mov ax, cx
    sub ax, PT_TH_X
    js .out
    cmp ax, PT_TH_DX * 4
    jge .colours
    mov bx, PT_TH_DX
    xor dx, dx
    div bx                          ; AX = button, DX = offset inside it
    cmp dx, PT_BW
    jge .out
    cmp byte [pt_tool], PT_T_ERASER
    jne .pen
    mov [pt_ethick], al
    jmp short .wdone
.pen:
    mov [pt_thick], al
.wdone:
    call pt_draw_strip
    jmp short .out
.colours:
    mov ax, cx
    sub ax, PT_SW_X
    js .out
    xor dx, dx
    div word [pt_swdx]
    cmp ax, [pt_nsw]
    jge .toggles
    cmp dx, PT_BW
    jge .out
    cmp dx, [pt_swsz]               ; in the gap between two swatches
    jge .out
    call pt_swcol                   ; AX = swatch index -> AL = colour
    mov [pt_col], al
    call pt_draw_strip
    jmp short .out
.toggles:
    mov ax, cx
    sub ax, [pt_filx]
    js .out
    cmp ax, PT_BTN_W16
    jge .fontbtn
    xor byte [pt_filled], 1
    call pt_draw_strip
    jmp short .out
.fontbtn:
    mov ax, cx
    sub ax, [pt_fntx]
    js .out
    cmp ax, PT_BTN_W16
    jge .out
    mov al, [pt_gsh]
    inc al                          ; 1x -> 2x -> 4x -> 1x
    cmp al, 3
    jb .fset
    xor al, al
.fset:
    call pt_setscale                ; BOTH words: the digit the strip shows
    call pt_draw_strip              ; and the shift the glyphs are drawn with
.out:
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_canvas_click - a press on the picture: run the tool in hand
; in:  [pt_ax],[pt_ay] = canvas coords of the press; gfx lock held
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_canvas_click:
    push ax
    push bx
    mov bl, [pt_tool]
    cmp bl, PT_T_TEXT
    je .text
    call pt_text_end                ; any other tool ends a text run...
    call pt_sel_drop                ; ...and drawing deselects
    xor bh, bh                      ; then ONE indirect call by the tool index
    add bx, bx                      ; (apps size pass 2: it was a compare per
    call [pt_cctab+bx]              ; tool, and every tool's own epilogue)
    jmp short .out
.text:
    call pt_sel_drop
    call pt_text_place
.out:
    pop bx
    pop ax
    ret
.pencil:
    mov al, [pt_col]
    mov [pt_ink], al
    jmp pt_stroke
.eraser:
    mov byte [pt_ink], CWHITE
    jmp pt_stroke
.shape:
    call pt_rubber
    jmp pt_shape_commit
%ifdef PTF_CLIP
.sel:
    call pt_rubber
    jmp pt_sel_take
%endif

; The tool in hand's press, by PTTOOL's own order; the text tool, which is
; LAST, keeps the branch above because it must not end its own text run
pt_cctab:
    dw pt_canvas_click.pencil       ; PT_T_PENCIL
    dw pt_canvas_click.eraser       ; PT_T_ERASER
    dw pt_pick                      ; PT_T_DROP
    dw pt_canvas_click.shape        ; PT_T_RECT
    dw pt_canvas_click.shape        ; PT_T_OVAL
%ifdef PTF_CLIP
    dw pt_canvas_click.sel          ; PT_T_SEL
%endif
    dw pt_flood                     ; PT_T_FILL
%if PT_T_FILL + 1 != PT_T_TEXT
%error "pt_cctab assumes the text tool is the last one after the fill"
%endif
    times (pt_cctab + 2 * PT_T_TEXT) - $ db 0   ; ...and that every tool before
    times $ - (pt_cctab + 2 * PT_T_TEXT) db 0   ; it has exactly one entry

; -----------------------------------------------------------------------------
; pt_pick - the dropper: adopt the colour under the press
; in:  [pt_ax],[pt_ay]; gfx lock held
; out: nothing; preserves all registers
;
; It reads the CANVAS, not the screen - which is the only reason it can be
; exact on a 1bpp adapter, where what is on the glass is a dither pattern and
; what the picture holds is a colour index (SPEC.md 39.4).
; -----------------------------------------------------------------------------
pt_pick:
    push ax
    push cx
    push dx
    mov cx, [pt_ax]
    mov dx, [pt_ay]
    call pt_getpx                   ; AL = colour
    mov [pt_col], al
    call pt_draw_strip
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_stroke - freehand drawing: dab, then follow the pointer until release
; in:  [pt_ax],[pt_ay] = the press point, [pt_ink] = colour; gfx lock held
; out: nothing; preserves all registers
;
; The first dab is placed at the press point rather than at the current mouse
; position: the event was queued (SPEC.md 10), so by the time this runs the
; pointer may already have moved, and a click that draws where the pointer
; ended up instead of where it was pressed feels broken.
; -----------------------------------------------------------------------------
pt_stroke:
    push ax
    push cx
    push dx
    call pt_undo_new
    call pt_brush                   ; AX = brush width
    mov cx, ax
    shr ax, 1
    mov [pt_blo], ax                ; the dab spans x-lo .. x+hi
    dec cx
    sub cx, ax
    mov [pt_bhi], cx
    mov ax, [pt_ax]
    mov [pt_wx], ax
    mov ax, [pt_ay]
    mov [pt_wy], ax
    xor ax, ax                      ; SPEC.md 42.8.8: the canvas catches up at
    mov [pt_bnkn], ax               ; the release - or sooner, in the idle
    mov [pt_bnkh], ax               ; turns (42.8.8.1); bank the press point.
    mov [pt_bnkd], al               ; Through AX at three bytes a store, and
    inc ax                          ; ONCE PER STROKE rather than per dab, so
    mov [pt_defer], al              ; it is not on 42.8's measured path
    call pt_bank
    call pt_dab
    mov byte [pt_idlen], 0
.loop:
    call OSAPI_MOUSE                ; CX = x, DX = y, AL = buttons
    test al, 1
    jz .last                        ; SPEC.md 42.8.4: the position that came
                                    ; back WITH the release is still owed
    sub cx, [pt_cx0]
    sub dx, [pt_cy0]
    cmp cx, [pt_wx]
    jne .move
    cmp dx, [pt_wy]
    je .idle
.move:
    mov [pt_tox], cx
    mov [pt_toy], dx
    mov byte [pt_idlen], 0          ; the hand is moving (SPEC.md 42.8.1)
    call pt_segdo                   ; walks [pt_wx],[pt_wy] to the new point
    call pt_bank                    ; ...and the sample it walked to
    call pt_wait
    jmp short .loop
.idle:
    ; SPEC.md 42.8.1. "Not moved" does NOT mean the hand stopped - at 1200 baud
    ; a report is ~25 ms apart and this loop turns over in about one task
    ; switch, so the common answer here is "the next packet has not arrived
    ; yet". Sleeping to the next TICK for that aliases a 40 Hz mouse down to
    ; 18.2 Hz and is the whole of the stroke's faceting: measured at 19
    ; samples a second whatever the hand did.
    ;
    ; So poll on: pt_wait is a yield, and nothing was drawn on this turn, so
    ; the promised hide is still unspent and gfx_unlock takes its cheap arm -
    ; no cursor blit, just the switch. Only once PT_IDLESPIN turns have gone
    ; by with the pointer genuinely parked does the tick sleep come back, so
    ; a held button with a still hand costs what it always did.
    call pt_idlepay                 ; SPEC.md 42.8.8.1: the canvas is behind
    jc .spin                        ; and this turn is otherwise spun away -
                                    ; pay one sample of that debt down instead,
                                    ; in the gap between two mouse reports
    inc byte [pt_idlen]
    cmp byte [pt_idlen], PT_IDLESPIN
    jb .spin
    mov byte [pt_idlen], PT_IDLESPIN    ; saturate: no wrap back to fast
    call pt_wait_tick
    jmp short .loop
.spin:
    call pt_wait
    jmp short .loop

    ; --- the release (SPEC.md 42.8.4) ------------------------------------
    ; A turn of this loop is as long as the chord took to draw - 2.05 ms a
    ; step for the 8 px nib (42.8.3) - so what the hand did since the last
    ; sample is a chord's worth of travel, not a rounding error. mou_apply
    ; applies a report's deltas before it updates [mouse_btn], so the CX/DX
    ; that came back with the button already carry that packet's own move.
.last:
    sub cx, [pt_cx0]
    sub dx, [pt_cy0]
    cmp cx, [pt_wx]
    jne .lastdo
    cmp dx, [pt_wy]
    je .out                         ; released where it already is
.lastdo:
    mov [pt_tox], cx
    mov [pt_toy], dx
    call pt_segdo
    call pt_bank
.out:
    call pt_flush                   ; SPEC.md 42.8.8: whatever the idle turns
    xor ax, ax                      ; did not already pay down. AX is popped
    mov [pt_defer], al              ; three lines below, so clobbering it here
    mov [pt_bnkn], ax               ; costs the caller nothing
    mov [pt_bnkh], ax
    mov [pt_bnkd], al
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_bank - remember [pt_wx],[pt_wy] as a stroke sample (SPEC.md 42.8.8)
; in:  nothing; out: nothing; preserves all registers
;
; Points, not rects: a chord is two points and consecutive chords share one, so
; this is 4 bytes a sample rather than 8 a primitive call - and the replay
; re-runs the identical walk, which is what makes the pixel set provably the
; same rather than argued to be.
; -----------------------------------------------------------------------------
pt_bank:
    push ax
    push si
    push cx
    cmp word [pt_bnkn], PT_BNKMAX
    jb .room
.full:
    mov cx, 1                       ; FULL: spend exactly ONE sample and drop
    call pt_flush_n                 ; it. That is the UNDEFERRED cost for this
    call pt_bnk_compact             ; one report and the right way to degrade -
    cmp word [pt_bnkn], PT_BNKMAX   ; a hand that outruns the idle turns should
    jae .full                       ; slide back to the old behaviour, not
                                    ; stall for a whole bankful (42.8.8.1)
                                    ;
                                    ; **AND IT IS A LOOP**, because ONE turn
                                    ; does not always free a slot: with
                                    ; [pt_bnkd] still 0 the whole of CX pays
                                    ; the PRESS DAB, pt_flush_n returns with
                                    ; [pt_bnkh] at 0, and pt_bnk_compact drops
                                    ; nothing when the head has not moved. The
                                    ; store below is unconditional, so that
                                    ; wrote four bytes PAST pt_bnk - over
                                    ; [pt_ikeep], [pt_dirty] and [pt_blankc] -
                                    ; and the release replay then read them
                                    ; back as a chord endpoint. Two turns at
                                    ; most: the first pays the dab, the second
                                    ; a real sample, which is what compaction
                                    ; needs to have something to drop
.room:
    pop cx
    mov si, [pt_bnkn]
    add si, si
    add si, si
    mov ax, [pt_wx]
    mov [pt_bnk+si], ax
    mov ax, [pt_wy]
    mov [pt_bnk+si+2], ax
    inc word [pt_bnkn]
    pop si
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_flush - replay the banked samples into the CANVAS and the undo image
; in:  [pt_bnk], [pt_bnkn]; out: [pt_bnkn] = 1, re-seeded with the last sample
; out: nothing else; preserves all registers
;
; THE ORDERING IS THE WHOLE IDEA. Undo needs the pixels that were there before
; the ink, and drawing destroys them - so "record points and save at the end"
; is impossible if the canvas has been written all along. Deferring the canvas
; is what makes the deferral legal: the canvas still holds the original
; picture here, so pt_umark inside the replay saves the right thing.
;
; [pt_defer] is banked rather than cleared, because the head of pt_paint
; flushes mid-stroke and must leave the stroke deferring afterwards.
; -----------------------------------------------------------------------------
pt_flush:
    push cx
    mov cx, PT_BNKMAX               ; everything owed
    call pt_flush_n
    call pt_bnk_compact
    pop cx
    ret

; -----------------------------------------------------------------------------
; pt_flush_n - replay AT MOST CX banked samples (SPEC.md 42.8.8.1)
; in:  CX = budget, at least 1; out: [pt_bnkh] advanced; preserves all registers
;
; Incremental, because the whole point of 42.8.8.1 is to spend the bank a
; sample at a time in the gaps between mouse reports rather than all of it at
; the release. [pt_bnkh] is how far into the bank the CANVAS has got; the
; screen is always all the way.
; -----------------------------------------------------------------------------
pt_flush_n:
    push ax
    push cx
    push si
    cmp word [pt_bnkn], 0
    je .out
    mov al, [pt_defer]
    push ax
    mov byte [pt_defer], 0          ; the replay WRITES the canvas...
    mov byte [pt_noscr], 1          ; ...and not the screen, which already has
    mov ax, [pt_wx]                 ; it. The brush's live position is the
    push ax                         ; walk's to move and ours to put back
    mov ax, [pt_wy]
    push ax
    cmp byte [pt_bnkd], 0
    jne .seeded
    mov ax, [pt_bnk]                ; the press point, as the live path dabbed
    mov [pt_wx], ax
    mov ax, [pt_bnk+2]
    mov [pt_wy], ax
    mov ax, [pt_wx]                 ; the press dab's own box, the same way
    mov [pt_tox], ax
    mov ax, [pt_wy]
    mov [pt_toy], ax
    call pt_umark_chord
    mov byte [pt_uoff], 1           ; [pt_uoff] is in BOTH builds: it says a
    call pt_dab                     ; REPLAY is running, which pt_span reads
    mov byte [pt_uoff], 0           ; (SPEC.md 42.8.9.2) whether or not there
    mov byte [pt_bnkd], 1           ; is an undo image for it to skip marking
    dec cx
    jz .done                        ; the dab was this call's whole budget
.seeded:
    mov si, [pt_bnkh]               ; the walk resumes where the canvas got to
    add si, si
    add si, si
    mov ax, [pt_bnk+si]
    mov [pt_wx], ax
    mov ax, [pt_bnk+si+2]
    mov [pt_wy], ax
.step:
    mov ax, [pt_bnkn]
    dec ax
    cmp ax, [pt_bnkh]
    jbe .done                       ; the canvas has caught the screen up
    mov si, [pt_bnkh]
    inc si
    add si, si
    add si, si
    mov ax, [pt_bnk+si]
    mov [pt_tox], ax
    mov ax, [pt_bnk+si+2]
    mov [pt_toy], ax
    call pt_umark_chord             ; SPEC.md 42.8.8.2: this chord's whole box,
    mov byte [pt_uoff], 1           ; ONCE, so the eight pt_rect calls inside
    call pt_segdo                   ; the walk mark nothing at all
    mov byte [pt_uoff], 0
    inc word [pt_bnkh]
    loop .step
.done:
    pop ax
    mov [pt_wy], ax
    pop ax
    mov [pt_wx], ax
    mov byte [pt_noscr], 0
    pop ax
    mov [pt_defer], al
.out:
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_umark_chord - save the undo blocks for a WHOLE chord, once (SPEC.md 42.8.8.2)
; in:  [pt_wx],[pt_wy] .. [pt_tox],[pt_toy]; out: nothing; preserves everything
;
; The replay's walk makes eight pt_rect calls for a diagonal chord and each one
; used to re-test every row of its dab: 306 cycles a row, seven rows already
; saved, eight times over. Marking the chord's bounding box ONCE costs one pass
; over its rows instead - and it is the first place the BLOCK granularity of
; 42.8.6 can pay, because the mask is now computed once per CHORD rather than
; once per pt_rect call, which is the amortisation that was always missing.
;
; The box over-approximates the swept region on the rows near its corners, and
; that is SAFE: saving a byte the stroke never writes costs a copy and restores
; itself unchanged.
%ifdef PTF_UNDO
; -----------------------------------------------------------------------------
pt_umark_chord:
    push ax
    push bx
    push dx
    mov ax, [pt_wy]                 ; rows: min-blo .. max+bhi, clipped
    mov dx, [pt_toy]
    cmp ax, dx
    jle .yok
    xchg ax, dx
.yok:
    sub ax, [pt_blo]
    call pt_clampy
    push ax
    mov ax, dx
    add ax, [pt_bhi]
    call pt_clampy
    mov dx, ax
    pop ax
    push ax
    push dx
    mov ax, [pt_wx]                 ; ...and the columns, into pt_clip's own
    mov dx, [pt_tox]                ; words, which pt_ublocks reads
    cmp ax, dx
    jle .xok
    xchg ax, dx
.xok:
    sub ax, [pt_blo]
    call pt_clampx
    mov [pt_cx1], ax
    mov ax, dx
    add ax, [pt_bhi]
    call pt_clampx
    mov [pt_cx2], ax
    call pt_ublocks
    pop dx
    pop ax
    mov bl, [pt_ubacc]
    call pt_umark_b
    pop dx
    pop bx
    pop ax
    ret
%endif   ; PTF_UNDO

; -----------------------------------------------------------------------------
; pt_bnk_compact - drop the samples the canvas already has
; in:  nothing; out: [pt_bnkh] = 0; preserves all registers
;
; The bank is linear rather than a ring because the replay wants two ADJACENT
; samples and a ring's wrap would have to be handled inside the walk. Shifting
; is at most 256 bytes and happens once the head has moved, which is cheap
; against the 14 ms a sample the replay itself costs.
; -----------------------------------------------------------------------------
pt_bnk_compact:
    push ax
    push cx
    push si
    push di
    push es
    mov si, [pt_bnkh]
    or si, si
    jz .out
    mov cx, [pt_bnkn]
    sub cx, si                      ; entries to keep, at least one (the seed)
    add si, si
    add si, si
    add si, pt_bnk
    mov di, pt_bnk
    add cx, cx                      ; ...as words
    mov ax, ds
    mov es, ax                      ; ES is the KERNEL's on entry to a package
    cld                             ; callback (SPEC.md 20), so it is set here
    rep movsw
    mov ax, [pt_bnkn]
    sub ax, [pt_bnkh]
    mov [pt_bnkn], ax
    mov word [pt_bnkh], 0
.out:
    pop es
    pop di
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_idlepay - spend ONE banked sample, if any is owed (SPEC.md 42.8.8.1)
; out: CF set if a sample was spent; preserves all registers
; -----------------------------------------------------------------------------
pt_idlepay:
    push ax
    push cx
    cmp word [pt_bnkn], 0
    je .none
    cmp byte [pt_bnkd], 0
    je .pay                         ; the press dab is owed
    mov ax, [pt_bnkn]
    dec ax
    cmp ax, [pt_bnkh]
    jbe .none
.pay:
    mov cx, 1
    call pt_flush_n
    pop cx
    pop ax
    stc
    ret
.none:
    pop cx
    pop ax
    clc
    ret

; -----------------------------------------------------------------------------
; pt_dab - the whole brush square at [pt_wx],[pt_wy]
; in:  [pt_wx],[pt_wy],[pt_blo],[pt_bhi], [pt_col]; gfx lock held
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_dab:
    push ax
    mov ax, [pt_wx]
    sub ax, [pt_blo]
    mov [pt_rx1], ax
    mov ax, [pt_wx]
    add ax, [pt_bhi]
    mov [pt_rx2], ax
    mov ax, [pt_wy]
    sub ax, [pt_blo]
    mov [pt_ry1], ax
    mov ax, [pt_wy]
    add ax, [pt_bhi]
    mov [pt_ry2], ax
    call pt_rect
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_segdo - draw one stroke segment, by whichever route this brush allows
; in:  [pt_wx],[pt_wy] = the start, [pt_tox],[pt_toy] = the end; lock held
; out: [pt_wx],[pt_wy] = the end; preserves all registers
;
; A ONE-PIXEL brush swept along a line IS a line, so its screen half can be a
; single OSAPI_GFX_LINE (SPEC.md 5.6) instead of a gfx_fill per pixel. That is
; the whole of SPEC.md 42.8, and on the field machine it is the difference
; between a pencil that follows the mouse and one that cannot: pt_seg draws the
; brush's leading edge per step, which at width 1 is one 1x1 fill - 756us of
; ARRIVING plus 177us - and a second whenever the minor axis moves. A 300-pixel
; chord is ~400 calls and 373 ms, which gives the pencil a MAXIMUM DRAWABLE
; SPEED of about 1,000 px/s. A hand drawing a circle passes that on the fast
; part of the arc, and past it the lag runs away: the longer the chord, the
; longer it takes to draw, the further the hand has gone. The visible result is
; a circle that comes out as a few long straight chords with whole arcs missing
; (docs/FIELD-NOTES.md 11). One gfx_line is ~160us a pixel and one call, so the
; same chord is 48 ms and the ceiling moves to ~6,000 px/s.
;
; A WIDER brush keeps pt_seg, and that is not laziness: a swept square is not a
; line, and pt_seg's leading-edge sweep already writes each new pixel exactly
; once, which is why the 32px eraser is usable at all.
; -----------------------------------------------------------------------------
pt_segdo:
    cmp byte [pt_mono], 0           ; 1bpp ONLY, and that is a fact about the
    je pt_seg                       ; KERNEL, not a preference: gfx_line_raw
                                    ; sends a mono adapter to gfx_line_mono and
                                    ; VGA to gfx_line_runs, and the two do not
                                    ; agree pixel for pixel. The walk below
                                    ; mirrors the mono one exactly (verified,
                                    ; SPEC.md 42.8); against the VGA one the
                                    ; same test says 663 bytes. The machine
                                    ; that needs this is the 4.77MHz one and it
                                    ; is mono, so the gate costs nothing real -
                                    ; but it is a gate, not a coincidence
    cmp word [pt_blo], 0            ; width 1 - blo and bhi are both 0 only
    jne pt_seg                      ; for a one-pixel dab
    cmp word [pt_bhi], 0
    jne pt_seg
    push ax
    mov ax, [pt_wx]                 ; the walk is about to move these
    mov [pt_lsx0], ax
    mov ax, [pt_wy]
    mov [pt_lsy0], ax
    mov ax, [pt_wx]                 ; can the SCREEN half be one call? gfx_line
    call pt_lcanx                   ; clips to the SCREEN, not to the canvas,
    jc .perpix                      ; so a stroke dragged off the picture would
    mov ax, [pt_tox]                ; be drawn straight through the tool
    call pt_lcanx                   ; palette. Testing the two ENDS is enough:
    jc .perpix                      ; the canvas is a box and a box is convex
    mov ax, [pt_wy]
    call pt_lcany
    jc .perpix
    mov ax, [pt_toy]
    call pt_lcany
    jc .perpix
    mov al, [pt_noscr]              ; BANKED AND PUT BACK, not stored to 0
    push ax                         ; (SPEC.md 42.8). This routine had one
    mov byte [pt_noscr], 1          ; caller and could assume the screen was
    call pt_lineseg                 ; owed; pt_flush_n is a second, and it comes
    pop ax                          ; in with the flag ALREADY set because the
    mov [pt_noscr], al              ; live pass drew this ink. Clearing it here
    or al, al                       ; drew it again - a double-draw on the
    jnz .fpdone                     ; DEFAULT pencil on the 1bpp machine this
    call pt_lnblit                  ; whole path exists for - and left the flag
.fpdone:                            ; at 0 for the .perpix chords after it
    pop ax                          ; the walk writes the canvas and the undo
    ret                             ; image; the screen is the one call above
.perpix:
    call pt_lineseg                 ; same rasterization, screen per pixel -
    pop ax                          ; slow, but it is the same shape, and only
    ret                             ; a stroke leaving the canvas takes it

; pt_lcanx / pt_lcany - CF=1 if AX is off the canvas on that axis
; out: CF; preserves all registers
pt_lcanx:
    or ax, ax
    js .bad
    cmp ax, [pt_cw]
    jge .bad
    clc
    ret
.bad:
    stc
    ret

pt_lcany:
    or ax, ax
    js .bad
    cmp ax, [pt_ch]
    jge .bad
    clc
    ret
.bad:
    stc
    ret


; -----------------------------------------------------------------------------
; pt_lnblit - the segment's screen half, as a BAND OUT OF THE CANVAS
; in:  [pt_lsx0],[pt_lsy0] = the start, [pt_wx],[pt_wy] = the end; lock held
; out: nothing; preserves all registers
;
; THE SECOND RASTERISATION IS THE ONE THAT GOES (SPEC.md 42.23.8). pt_lineseg
; has already walked this segment into the canvas and the undo image, so the
; canvas holds the answer; putting it on the glass is then a COPY of the rect
; that changed, and not a second Bresenham through the kernel. On the 1bpp
; canvas - which is exactly the gate pt_segdo already applies - pt_blit's own
; fast path is one OSAPI_GFX_BLIT1 (42.23.4), priced by AREA rather than by
; runs, and a stroke segment between two mouse reports is a few pixels square.
;
; It is also what takes Paint off the OSAPI_GFX_LINE caller list, which is
; docs/plans/completed/GFX-EMBEDDABLE-PLAN.md 8.1.5's first blocker on the line family
; leaving the kernel at all.
; -----------------------------------------------------------------------------
pt_lnblit:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
%ifndef PT_ONEBIT
    cmp byte [pt_1bpp], 0           ; THE DOCUMENT, not the adapter (SPEC.md
    je .slow                        ; 42.23): the band below reads the canvas
%endif
                                    ; as ONE BIT a pixel, and [pt_mono] - the
                                    ; gate that brought us here - is the
                                    ; DISPLAY's. A colour file opened on a mono
                                    ; screen (pt_fmtpick) is a PACKED canvas
                                    ; under [pt_mono] = 1, and this band would
                                    ; blit its nibbles as bits: four times too
                                    ; wide and canvas-derived noise. pt_blit's
                                    ; own fast path gates on this byte
    mov ax, [pt_lsx0]
    mov bx, [pt_wx]
    cmp ax, bx
    jle .xok
    xchg ax, bx
.xok:
    and ax, 0xFFF8                  ; the left edge onto the byte grid, which
    mov [pt_lbx], ax                ; 42.23.4 wants and PT_CV_X = 48 makes free
    sub bx, ax
    inc bx
    mov [pt_lbw], bx                ; ...and the width in pixels, exactly: since
                                    ; SPEC.md 5.4.2.5 the last partial byte is
                                    ; merged under a mask, so nothing rounds up
    mov ax, [pt_lsy0]
    mov bx, [pt_wy]
    cmp ax, bx
    jle .yok
    xchg ax, bx
.yok:
    mov [pt_lby], ax
    sub bx, ax
    inc bx
    cmp bx, 255                     ; gfx_blit1's row ceiling. A segment between
    ja .slow                        ; two mouse reports is a handful of rows, so
    mov [pt_lbn], bx                ; this is the impossible case and not a cost
    add ax, bx
    dec ax                          ; the band's LAST row is its lowest address
    call pt_rowset                  ; - the canvas is stored bottom-up, being
    mov ax, [pt_lbn]                ; the BMP it will be written as - so every
    dec ax                          ; other row is a POSITIVE offset from there
    mul word [pt_stride]
    add ax, di
    mov bx, [pt_lbx]
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add ax, bx
    mov si, ax
    mov bp, [pt_stride]
    neg bp                          ; down the picture is up the file
    mov ax, CWHITE                  ; 42.23.1: a SET bit is white
    mov ah, CBLACK
    call OSAPI_GFX_BLIT1_PEN
    mov cx, [pt_lbw]
    mov dx, [pt_lbn]
    mov ax, [pt_lbx]
    add ax, [pt_cx0]
    mov bx, [pt_lby]
    add bx, [pt_cy0]
    call OSAPI_GFX_BLIT1
    jnc .out                        ; CF = 1 is a NORMAL answer: a kern_small
.slow:                              ; kernel before SPEC.md 5.4.2.5.1 carries
    mov ax, [pt_lsx0]               ; the slot and not the body, and pt_blit
    mov bx, [pt_wx]                 ; already has every other route
    cmp ax, bx
    jle .sx
    xchg ax, bx
.sx:
    mov [pt_rx1], ax
    mov [pt_rx2], bx
    mov ax, [pt_lsy0]
    mov bx, [pt_wy]
    cmp ax, bx
    jle .sy
    xchg ax, bx
.sy:
    mov [pt_ry1], ax
    mov [pt_ry2], bx
    call pt_blit
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_lineseg - walk a one-pixel segment into the canvas, THE KERNEL'S WAY
; in:  [pt_wx],[pt_wy] = the start, [pt_tox],[pt_toy] = the end
; out: [pt_wx],[pt_wy] = the end; preserves all registers
;
; **This is gfx_line's own rasterization, and it has to be.** The canvas is
; what a repaint draws from, so a canvas walked one way and a screen drawn
; another disagree - and they are not close: the two forms put almost every
; pixel of a chord in a different place, so the stroke on the glass would snap
; to a different shape at the next repaint. Measured before this existed: 3,015
; differing bytes over twelve strokes, against 0 with the fast path off.
;
; So the arithmetic below is vga12.inc's, verbatim: normalise so y1 <= y2
; (swapping BOTH ends), dy >= 0, sx the sign of dx, err = dx - dy, and one e2
; per iteration read by both axis tests - which is what makes it ONE Bresenham
; rather than two independent ones, and is exactly where the DDA form this
; replaces differed. The walk therefore runs DOWNWARD whichever way the drag
; went, which costs nothing: what is being painted is a SET of pixels, and the
; brush's own position is restored from [pt_tox],[pt_toy] at the end.
;
; The start pixel is plotted, where pt_seg's sweep skips it (the previous
; segment ended there). Re-plotting it in the same ink is free and it is what
; keeps the walk identical to gfx_line's, which draws both endpoints.
; -----------------------------------------------------------------------------
pt_lineseg:
    push ax
    push bx
    push cx
    push dx
    mov ax, [pt_wx]
    mov bx, [pt_wy]
    mov cx, [pt_tox]
    mov dx, [pt_toy]
    cmp bx, dx                      ; SIGNED: y1 <= y2, or swap both ends
    jle .ord
    xchg ax, cx
    xchg bx, dx
.ord:
    mov [pt_lx], ax
    mov [pt_ly], bx
    mov [pt_lx2], cx
    mov [pt_ly2], dx
    sub dx, bx                      ; dy, and it cannot be negative now
    mov [pt_ldy], dx
    mov word [pt_lsgx], 1
    sub cx, ax                      ; dx = |x2 - x1|, sx = its sign
    jns .dxok
    neg cx
    mov word [pt_lsgx], -1
.dxok:
    mov [pt_ldx], cx
    sub cx, dx                      ; err = dx - dy
    mov [pt_lerr], cx
.pixel:
    call pt_lpix
    mov ax, [pt_lx]
    cmp ax, [pt_lx2]
    jne .step
    mov ax, [pt_ly]
    cmp ax, [pt_ly2]
    je .done
.step:
    mov cx, [pt_lerr]               ; e2 = 2 * err; BOTH tests read the same
    add cx, cx                      ; e2, which is what makes it one Bresenham
    mov ax, [pt_ldy]
    neg ax
    cmp cx, ax                      ; e2 > -dy: step x
    jle .noxs
    mov ax, [pt_lerr]
    sub ax, [pt_ldy]
    mov [pt_lerr], ax
    mov ax, [pt_lx]
    add ax, [pt_lsgx]
    mov [pt_lx], ax
.noxs:
    cmp cx, [pt_ldx]                ; e2 < dx: step y
    jge .pixel
    mov ax, [pt_lerr]
    add ax, [pt_ldx]
    mov [pt_lerr], ax
    inc word [pt_ly]
    jmp .pixel
.done:
    mov ax, [pt_tox]                ; the walk may have run against the drag;
    mov [pt_wx], ax                 ; the BRUSH ends where the drag ended
    mov ax, [pt_toy]
    mov [pt_wy], ax
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; pt_lpix - one canvas pixel at [pt_lx],[pt_ly], through the rect path so the
; clip to the canvas and the undo marking are the ones every other tool uses
; out: nothing; preserves all registers
pt_lpix:
    push ax
    mov ax, [pt_lx]
    mov [pt_rx1], ax
    mov [pt_rx2], ax
    mov ax, [pt_ly]
    mov [pt_ry1], ax
    mov [pt_ry2], ax
    call pt_rect
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_seg - drag the brush from [pt_wx],[pt_wy] to [pt_tox],[pt_toy]
; in:  as above, plus [pt_blo]/[pt_bhi] and [pt_col]; gfx lock held
; out: [pt_wx],[pt_wy] = the destination; preserves all registers
;
; THE fast path of the whole program. A square brush swept one pixel along
; either axis uncovers exactly one new edge of itself - the leading column
; when x moves, the leading row when y moves - so a step costs one or two
; gfx_fill calls of brush-width size and writes every new pixel exactly once.
; Re-dabbing the full square at each step would write width*width pixels
; instead, which at the eraser's 32px is a thousand-fold waste and visibly
; slower than the mouse.
; -----------------------------------------------------------------------------
; =============================================================================
; SPEC.md 42.8.9 - THE CHORD AS A SPAN LIST
;
; A 45-degree chord is the one the banking gate (42.8.5) refuses and the one
; the field can still outdraw: eight steps of an 8px nib is eight 8x8 dabs, and
; on a 4.77MHz 8088 a dab is 5,305 cycles of which 4,433 are the kernel setting
; a rect up and walking its rows (SPEC.md 5.10.1). Those eight dabs are 64
; row-writes for a union that is FIFTEEN ROWS, and SPEC.md 5.10's gfx_spans
; draws those fifteen rows in one call.
;
; **THE LIST IS GENERATED, NOT FOLDED, AND 42.8.9.1 IS WHY.** Building it by
; folding each rect the walk emits costs a write per rect ROW - which is what
; the drawing cost - so the two cancel exactly and the chord does not move.
; This walks the Bresenham once recording where the brush WAS, then derives one
; interval per output row from that: O(steps + rows) instead of O(steps x nib).
;
; It is a second description of the sweep, which is the class of defect 42.8.3
; exists to warn about, so it is pinned down twice over. It uses pt_seg's OWN
; recurrence, step for step, so the positions cannot drift. And what it draws
; is the union of the NIB over those positions, where pt_seg draws leading
; edges - a superset, by exactly the nib at the position the chord STARTS from,
; which is a position the stroke has already inked (the press dab, or the
; previous chord's last step). tests/paintundo.py is the standing check: the
; canvas is still written by the untouched walk, so a screen drawn from here
; that disagreed with it would fail the redo hash.
; =============================================================================

; pt_sparm - arm the span buffer for the chord about to be walked
; in:  [pt_wx],[pt_wy] -> [pt_tox],[pt_toy], [pt_ddx]/[pt_ddy]/[pt_sx]/[pt_sy]
; out: [pt_spon] = 1 if this chord is going out as spans; preserves everything
pt_sparm:
    push ax
    push bx
    push cx
    push dx
    mov byte [pt_spon], 0
    cmp byte [pt_defer], 0          ; the deferred stroke's SCREEN half...
%ifdef PT_ONEBIT
    je .out                         ; (the canvas half refuses one bit below,
%else                               ; so on the small arm it is the only half:
    je .canvas                      ; SPEC.md 42.22.3)
%endif
    cmp byte [pt_noscr], 0
    jne .out
%ifndef PT_ONEBIT
    mov byte [pt_spdst], 0          ; ...and the buffer goes out in SCREEN
%endif
    mov ax, [pt_cx0]                ; coordinates, so the flush is a call and
    mov [pt_spxo], ax               ; not a translating pass
%ifndef PT_ONEBIT
    jmp short .dst
.canvas:
    cmp byte [pt_noscr], 0          ; ...or the REPLAY's canvas half, which is
    je .out                         ; the bigger of the two (SPEC.md 42.8.9.2).
    cmp byte [pt_uoff], 0           ; A live undeferred draw is neither
    je .out                         ; nobody marked this chord's undo blocks
    cmp byte [pt_planar], 0
    jne .out                        ; PACKED ONLY: four masked runs a row is a
    cmp byte [pt_1bpp], 0           ; second row writer again, for rows a VGA
    jne .out                        ; canvas has few enough of - and a canvas of
                                    ; ONE bit is the same answer for the same
                                    ; reason (SPEC.md 42.23). Its row writer is
                                    ; genuinely cheaper than this one, so it is
                                    ; worth having later; what it is not is
                                    ; worth having UNPROVEN, on the one path
                                    ; where a wrong mask is a wrong stroke
    mov byte [pt_spdst], 1
    mov word [pt_spxo], 0
.dst:
%endif
    mov ax, [pt_ddx]                ; ...and ONLY where the walk would emit
    mov dx, [pt_ddy]                ; DABS. SPEC.md 42.8.5's gate already
    cmp ax, dx                      ; collapses an x- or y-major chord into ONE
    jbe .minor                      ; tall rect, and one rect is one row base
    xchg ax, dx                     ; and N row-writes where N spans are N of
.minor:                             ; each: banking those LOSES, measured (2.51
    inc ax                          ; -> 4.71 ms straight down). This is that
    cmp ax, dx                      ; gate written the other way round
    jb .out
    mov ax, [pt_ddy]                ; the walk record is one row per y the
    inc ax                          ; brush visits, so it has its own bound
    cmp ax, PT_SPMAX
    ja .out
    mov ax, [pt_wy]                 ; AX = the lower y, DX = the higher
    mov dx, [pt_toy]
    cmp ax, dx
    jle .have
    xchg ax, dx
.have:
    mov [pt_wkmin], ax              ; walk row 0's canvas y
    sub ax, [pt_blo]                ; ...and the OUTPUT rows the nib reaches,
    add dx, [pt_bhi]                ; clipped to the canvas as pt_clip would
    or ax, ax                       ; have clipped every rect anyway
    jns .lo
    xor ax, ax
.lo:
    cmp dx, [pt_ch]
    jl .hi
    mov dx, [pt_ch]
    dec dx
.hi:
    cmp ax, dx
    jg .out
    mov cx, dx
    sub cx, ax
    inc cx
    cmp cx, PT_SPMAX
    ja .out                         ; too tall: the walk draws as it always did
    mov [pt_spn], cx
    mov [pt_sprow], ax              ; the first output row, in CANVAS y
    add ax, [pt_cy0]
    mov [pt_spy], ax                ; ...and on the screen, which is what
    mov word [pt_wkstep], 4         ; gfx_spans is given
    cmp word [pt_sy], 0
    jge .down
    mov word [pt_wkstep], -4        ; walking up: the record still runs down
.down:
    mov byte [pt_spon], 1
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; pt_spgen - walk the chord, then derive its span list
; in:  armed by pt_sparm; [pt_wx],[pt_wy] = the start
; out: [pt_spbuf] filled; [pt_wx],[pt_wy] left at the target; preserves all
;
; PASS 1 - WHERE THE BRUSH WAS. One record per y the brush visits, holding the
; FIRST and the LAST x on that row. First/last rather than min/max is what
; makes the extend a single store at a fixed offset: x moves one way for the
; whole chord, so which of the pair is the smaller is a fact about [pt_sx] and
; is read once, in pass 2.
pt_spgen:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov cx, [pt_ddx]                ; CX = steps = max(|dx|,|dy|)
    cmp cx, [pt_ddy]
    jae .steps
    mov cx, [pt_ddy]
.steps:
    mov bx, cx                      ; BX = the Bresenham denominator (42.8.3)
    mov dx, cx
    shr dx, 1                       ; DX = err, seeded as pt_seg seeds it
    mov si, [pt_wy]
    sub si, [pt_wkmin]
    shl si, 1
    shl si, 1
    add si, pt_wkbuf                ; SI = the record for the starting row
    mov di, [pt_wx]
    mov [si], di
    mov [si+2], di
    mov ax, [pt_ddx]
    cmp ax, [pt_ddy]
    jb .ymaj
.xmaj:
    add di, [pt_sx]
    add dx, [pt_ddy]
    cmp dx, bx
    jb .xnoy
    sub dx, bx
    add si, [pt_wkstep]
    mov [si], di                    ; a new row: it opens and closes here
    mov [si+2], di
    loop .xmaj
    jmp short .p2
.xnoy:
    mov [si+2], di                  ; the same row, one x further along
    loop .xmaj
    jmp short .p2
.ymaj:
    add si, [pt_wkstep]             ; y major: every step opens a row
    add dx, [pt_ddx]
    cmp dx, bx
    jb .ynox
    sub dx, bx
    add di, [pt_sx]
.ynox:
    mov [si], di
    mov [si+2], di
    loop .ymaj

    ; PASS 2 - ONE INTERVAL PER OUTPUT ROW. Row r is reached by the walk rows
    ; whose brush position is within the nib of it: j in [r-bhi, r+blo], capped
    ; to the record. Both x's are monotone in the walk, so the extremes of that
    ; window are its two ENDS and no minimum is taken over anything.
    ;
    ; SPEC.md 42.8.9.3 - AND THE TWO ENDS WALK. Both windows advance by exactly
    ; one record a row, so recomputing clamp(r +- nib - wkmin, 0, ddy) from
    ; scratch every row is 42.8.9.1's mistake in the other pass: it costs what
    ; the row costs. What is left per row is `add 4` and a ceiling, plus a hold
    ; count for the rows at the picture's top where the window is still pinned
    ; to record 0. BX and SI ARE those two offsets, and the canvas row itself
    ; is no longer needed at all.
.p2:
    mov ax, [pt_sx]                 ; which word of a record is the SMALLER x,
    xor ax, [pt_sy]                 ; and which end of the window holds it
    mov word [pt_spoff], 0          ; [pt_spoff] = the smaller x's offset
    cmp word [pt_sx], 0
    jge .off
    mov word [pt_spoff], 2
.off:
    mov word [pt_spasc], 1          ; x rises with the record's index when the
    or ax, ax                       ; two steps share a sign
    jns .asc
    mov word [pt_spasc], 0
.asc:
    mov ax, [pt_sprow]              ; the two windows at the FIRST output row
    sub ax, [pt_wkmin]
    mov dx, ax
    sub ax, [pt_bhi]                ; AX = jlo's raw index, DX = jhi's
    add dx, [pt_blo]
    cmp word [pt_spasc], 0
    jne .seq
    xchg ax, dx                     ; x falls with the index: the ends swap
.seq:
    push ax                         ; AX now names the SMALLER x's sequence
    mov ax, dx
    call pt_wkseq                   ; ...and DX the larger's
    add ax, 2
    sub ax, [pt_spoff]
    mov si, ax
    mov [pt_sphb], dx
    pop ax
    call pt_wkseq
    add ax, [pt_spoff]
    mov bx, ax
    mov [pt_spha], dx
    mov ax, [pt_ddy]                ; ...and the ceiling each of them sticks at
    shl ax, 1
    shl ax, 1
    mov dx, ax
    add dx, [pt_spoff]
    mov [pt_spoam], dx
    add ax, 2
    sub ax, [pt_spoff]
    mov [pt_spobm], ax
    mov cx, [pt_spn]
    mov di, pt_spbuf
.row:
    mov dx, [bx + pt_wkbuf]         ; BX -> the smaller x, SI -> the larger
    sub dx, [pt_blo]                ; ...and the nib reaches past both
    mov ax, [si + pt_wkbuf]
    add ax, [pt_bhi]
    cmp word [pt_spha], 0           ; one record a row, until the ceiling
    jz .adva
    dec word [pt_spha]              ; ...but the top rows of the picture are
    jmp short .ha                   ; still pinned to record 0
.adva:
    add bx, 4
    cmp bx, [pt_spoam]
    jbe .ha
    mov bx, [pt_spoam]
.ha:
    cmp word [pt_sphb], 0
    jz .advb
    dec word [pt_sphb]
    jmp short .hb
.advb:
    add si, 4
    cmp si, [pt_spobm]
    jbe .hb
    mov si, [pt_spobm]
.hb:
    or dx, dx                       ; clip to the canvas, as pt_clip would
    jns .x1
    xor dx, dx
.x1:
    cmp ax, [pt_cw]
    jl .x2
    mov ax, [pt_cw]
    dec ax
.x2:
    cmp dx, ax
    jg .none
    add dx, [pt_spxo]               ; SCREEN or CANVAS x (SPEC.md 42.8.9.2) -
    add ax, [pt_spxo]               ; a word, so the choice is not a branch
    mov [di], dx
    mov [di+2], ax
    jmp short .next
.none:
    mov word [di], 0x7FFF           ; empty: x1 > x2, which is the interval
    mov word [di+2], -1             ; gfx_spans reads as "leave this row"
.next:
    add di, 4
    loop .row
    mov ax, [pt_tox]                ; the walk's job, done without walking it
    mov [pt_wx], ax
    mov ax, [pt_toy]
    mov [pt_wy], ax
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; pt_wkseq - AX = a walk row index for the FIRST output row; out: AX = that
;            index clamped to the record and scaled to a byte offset, DX = how
;            many rows the window stays pinned there before it starts walking.
;            Preserves everything else.
;
; The hold is why the walking window in .row needs no lower clamp: an index
; that starts at -3 is 0 for four output rows and then rises, so holding the
; offset for three ADVANCES says the same thing without a test per row.
pt_wkseq:
    xor dx, dx
    or ax, ax
    jns .lo
    mov dx, ax
    neg dx
    xor ax, ax
.lo:
    cmp ax, [pt_ddy]
    jbe .hi
    mov ax, [pt_ddy]
.hi:
    shl ax, 1
    shl ax, 1
    ret

; pt_spflush - the banked chord, in one call
; out: [pt_spon] = 0; preserves all registers
;
; The refusal is not an error path to be surprised by: a kern_small kernel has
; no gfx_spans at all, and a machine with two displays or an armed clip region
; refuses every call (SPEC.md 5.10.3). One GFX_FILL a row draws the identical
; pixels out of the identical buffer, which is why the shape is banked in
; screen coordinates rather than in the kernel's.
pt_spflush:
    cmp byte [pt_spon], 0
    je .ret
    mov byte [pt_spon], 0
%ifndef PT_ONEBIT                   ; (never the canvas on the small arm)
    cmp byte [pt_spdst], 0
    je .screen
    call pt_cvspans                 ; SPEC.md 42.8.9.2: the same list, into the
    ret                             ; canvas, with no kernel call in it at all
.screen:
%endif
    push ax
    push bx
    push cx
    push dx
    push si
    push es
    mov al, [pt_ink]
    call OSAPI_SET_COLOR            ; once for the chord, not once a rect
    mov ax, [pt_spy]
    mov cx, [pt_spn]
    mov si, pt_spbuf
    push ds
    pop es                          ; ES:SI, and ES must be OUR segment
    call OSAPI_GFX_SPANS
    jnc .out
    mov bx, [pt_spy]                ; refused: a fill a row, same pixels
    mov si, pt_spbuf
.row:
    mov ax, [si]
    mov cx, [si+2]
    cmp ax, cx
    jg .next
    mov dx, bx
    push bx
    push si
    call OSAPI_GFX_FILL             ; AX = x1, BX = y1, CX = x2, DX = y2
    pop si
    pop bx
.next:
    add si, 4
    inc bx
    dec word [pt_spn]
    jnz .row
.out:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret

; -----------------------------------------------------------------------------
; pt_cvspans - the banked chord's span list, written into the CANVAS
; in:  [pt_spbuf] holding CANVAS x intervals, [pt_sprow] = the first row,
;      [pt_spn] = how many, [pt_ink]; the chord's undo blocks marked already
; out: nothing; preserves all registers
;
; SPEC.md 42.8.9.2 - THE SAME LIST, ONE IMAGE ALONG. The replay's walk makes
; eight pt_rect calls for a 45-degree chord and each of them writes eight
; canvas rows: 64 row-writes for a union that is FIFTEEN. That is 59% of the
; replay, where the undo marking 42.8.9 left alone is 3%.
;
; A SECOND row writer rather than pt_rect called per span, and SPEC.md 5.10.4
; is why: a rect's per-row setup is most of what a small rect costs, so a
; per-span pt_rect pays that setup fifteen times instead of eight and the
; primitive loses. This is pt_rect's row loop with the edge masks computed
; INSIDE it. pt_fbyte..pt_rval are pt_rect's own scratch and no pt_rect call is
; in flight while this runs - the walk made none, which is the whole point.
; -----------------------------------------------------------------------------
%ifndef PT_ONEBIT                   ; pt_sparm never arms it on one bit
pt_cvspans:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    ; SPEC.md 42.18: the chord's own extent, walked off the span list rather
    ; than taken as the full width - a diagonal is exactly the shape whose
    ; per-band x range is narrow, and it is the shape this document is about.
    ; ~15 compares once a chord, against the 12 ms the replay costs.
    mov si, pt_spbuf
    mov cx, [pt_spn]
    mov ax, 0x7FFF                  ; AX = the smallest x1, DX = the largest x2
    mov dx, -1
.ext:
    cmp word [si], 0x7FFF
    je .enext                       ; the empty interval pt_spgen writes
    cmp [si], ax
    jge .e1
    mov ax, [si]
.e1:
    cmp [si+2], dx
    jle .e2
    mov dx, [si+2]
.e2:
.enext:
    add si, 4
    loop .ext
    cmp ax, dx
    jg .marked                      ; every row empty: nothing to mark
    push ax
    push dx
    mov bx, [pt_sprow]
    mov cx, dx
    mov dx, bx
    add dx, [pt_spn]
    dec dx
    call pt_imark
    pop dx
    pop ax
.marked:
    cld
    mov al, [pt_ink]
    mov bl, al
    mov cl, 4
    shl bl, cl
    or bl, al
    mov [pt_fbyte], bl              ; the colour in both nibbles, once a chord
    mov bp, [pt_sprow]
    mov ax, bp
    add ax, [pt_spn]
    dec ax
    mov [pt_cvend], ax
    mov si, pt_spbuf
.row:
    mov ax, [si]                    ; x1
    mov dx, [si+2]                  ; x2
    add si, 4
    cmp ax, dx
    jg .next                        ; the empty interval pt_spgen writes for a
    xor cx, cx                      ; row the nib never reached
    test al, 1                      ; CL = the left mask, CH = the right
    jz .lm
    mov cl, 0xF0                    ; x1 is a low nibble: keep the high one
.lm:
    test dl, 1
    jnz .rm
    mov ch, 0x0F                    ; x2 is a high nibble: keep the low one
.rm:
    shr ax, 1                       ; AX = the left byte index within the row
    shr dx, 1
    sub dx, ax                      ; DX = right byte - left byte
    jnz .wide
    or cl, ch                       ; one byte holds both edges
.wide:
    mov [pt_rmask], ch
    mov bl, [pt_fbyte]
    mov bh, ch
    not bh
    and bh, bl
    mov [pt_rval], bh
    mov bh, cl
    not bh
    and bh, bl                      ; BH = ~lmask & fbyte, wanted immediately
    mov bl, cl                      ; BL = the left mask, both across pt_rowset
    mov cx, ax                      ; ...and CX the left byte index, because AX
    mov ax, bp                      ; is what pt_rowset is asked with
    call pt_rowset                  ; ES:DI = the row's first byte
    add di, cx
    mov al, [es:di]                 ; left (or only) byte
    and al, bl
    or al, bh
    mov [es:di], al
    or dx, dx
    jz .next                        ; single byte: the masks were merged
    mov cx, dx
    dec cx                          ; CX = full bytes between the edges
    inc di
    mov al, [pt_fbyte]
    jcxz .right
    rep stosb                       ; DI lands on the right edge byte
.right:
    mov al, [es:di]
    and al, [pt_rmask]
    or al, [pt_rval]
    mov [es:di], al
.next:
    inc bp
    cmp bp, [pt_cvend]
    jbe .row
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endif

pt_seg:
    push ax
    push bx
    push cx
    push dx
    mov word [pt_sx], 1
    mov ax, [pt_tox]
    sub ax, [pt_wx]
    jns .dxpos
    neg ax
    mov word [pt_sx], -1
.dxpos:
    mov [pt_ddx], ax
    mov word [pt_sy], 1
    mov ax, [pt_toy]
    sub ax, [pt_wy]
    jns .dypos
    neg ax
    mov word [pt_sy], -1
.dypos:
    mov [pt_ddy], ax
    mov cx, [pt_ddx]                ; CX = steps = max(|dx|,|dy|)
    cmp cx, ax
    jae .have
    mov cx, ax
.have:
    or cx, cx
    jz .out
    call pt_sparm                   ; SPEC.md 42.8.9: this chord's shape as a
    cmp byte [pt_spon], 0           ; span list, derived once, instead of a
    je .walk                        ; rect a step - DELETE THESE FOUR LINES
    call pt_spgen                   ; and the walk draws as it always did
    jmp .out
.walk:
    mov ax, cx
    shr ax, 1
    mov [pt_err], ax
    mov bx, [pt_ddx]
    cmp bx, [pt_ddy]
    mov bx, cx                      ; BX = steps, THE BRESENHAM DENOMINATOR,
                                    ; and it may not be CX: `loop` below
                                    ; decrements CX every iteration, so a
                                    ; denominator kept there SHRINKS as the
                                    ; chord is walked and the minor axis steps
                                    ; ever more often (SPEC.md 42.8.3). No
                                    ; flags are touched between the cmp and
                                    ; the jump, and pt_bar_x/pt_bar_y preserve
                                    ; BX through pt_rect's own push set
    jb .ymajor
    ; --- BANK THE RUN? (SPEC.md 42.8.5) ----------------------------------
    ; Calls go from ddy+ddx to at most 2*d(minor)+1, so the gate is
    ; d(minor)+1 < d(major). Below it the per-step path is not beaten and runs
    ; unchanged, which is also what keeps it live for the 45-degree chord.
    ; AX is dead here: both .xstep and .ystep open by loading it.
    ; **This test must sit on EACH side of the major-axis branch**, not in
    ; front of one of them - put it all here and `jb .ymajor` above jumps
    ; straight over it, so only x-major chords ever bank and half the feature
    ; is silently missing (which is exactly how it shipped first: a straight
    ; DOWN stroke still measured 8 pt_bar_y calls a chord).
    mov word [pt_runn], 0
    mov ax, [pt_ddy]
    inc ax
    cmp ax, [pt_ddx]
    jb .xbank
; --- x is the major axis --------------------------------------------------
.xstep:
    mov ax, [pt_wx]
    add ax, [pt_sx]
    mov [pt_wx], ax
    mov ax, [pt_err]
    add ax, [pt_ddy]
    cmp ax, bx
    jb .xnoy
    sub ax, bx
    mov [pt_err], ax
    mov ax, [pt_wy]
    add ax, [pt_sy]
    mov [pt_wy], ax
    call pt_dab                     ; y moved too, so the two leading edges
                                    ; are an L and the brush's own square
                                    ; contains it - one rect, not two
                                    ; (SPEC.md 42.8.7)
    loop .xstep
    jmp short .out
.xnoy:
    mov [pt_err], ax
    call pt_bar_x
    loop .xstep
    jmp short .out
; --- y is the major axis --------------------------------------------------
.ymajor:
    mov word [pt_runn], 0           ; ...and the same gate on this side
    mov ax, [pt_ddx]
    inc ax
    cmp ax, [pt_ddy]
    jb .ybank
.ystep:
    mov ax, [pt_wy]
    add ax, [pt_sy]
    mov [pt_wy], ax
    mov ax, [pt_err]
    add ax, [pt_ddx]
    cmp ax, bx
    jb .ynox
    sub ax, bx
    mov [pt_err], ax
    mov ax, [pt_wx]
    add ax, [pt_sx]
    mov [pt_wx], ax
    call pt_dab                     ; ...and the same on this side
    loop .ystep
    jmp short .out
.ynox:
    mov [pt_err], ax
    call pt_bar_y
    loop .ystep
.out:
    call pt_spflush                 ; ...and it goes out here, in one call
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; The BANKED walks (SPEC.md 42.8.5) - one rect per RUN of leading edges rather
; than one per step. Same pixels, same order of ink, fewer pt_rect calls.
;
; BX is still the Bresenham denominator (42.8.3) and CX the loop counter;
; pt_run_flush preserves both, as pt_rect preserves everything it is handed.
; -----------------------------------------------------------------------------
.ybank:
    mov ax, [pt_err]
    add ax, [pt_ddx]
    cmp ax, bx
    jb .ybnox
    sub ax, bx
    mov [pt_err], ax
    call pt_run_flush_y             ; the run so far, AT THE OLD X - drawing it
                                    ; at the new one would ink a trailing
                                    ; column the brush never covered
    mov ax, [pt_wy]
    add ax, [pt_sy]
    mov [pt_wy], ax
    mov ax, [pt_wx]
    add ax, [pt_sx]
    mov [pt_wx], ax
    call pt_bar_x                   ; the leading column is still its own shape
    mov word [pt_runn], 1           ; ...and THIS step's row opens the next run
    loop .ybank                     ; at the new x, which is exactly where
    jmp short .ybdone               ; pt_bar_y would have drawn it
.ybnox:
    mov [pt_err], ax
    mov ax, [pt_wy]
    add ax, [pt_sy]
    mov [pt_wy], ax
    inc word [pt_runn]
    loop .ybank
.ybdone:
    call pt_run_flush_y
    jmp .out

.xbank:
    mov ax, [pt_err]
    add ax, [pt_ddy]
    cmp ax, bx
    jb .xbnoy
    sub ax, bx
    mov [pt_err], ax
    call pt_run_flush_x
    mov ax, [pt_wx]
    add ax, [pt_sx]
    mov [pt_wx], ax
    mov ax, [pt_wy]
    add ax, [pt_sy]
    mov [pt_wy], ax
    call pt_bar_y
    mov word [pt_runn], 1
    loop .xbank
    jmp short .xbdone
.xbnoy:
    mov [pt_err], ax
    mov ax, [pt_wx]
    add ax, [pt_sx]
    mov [pt_wx], ax
    inc word [pt_runn]
    loop .xbank
.xbdone:
    call pt_run_flush_x
    jmp .out

; pt_run_flush_y - the banked stack of leading ROWS, as one rect
; pt_run_flush_x - ...and the banked stack of leading COLUMNS
; in:  [pt_runn] rows/cols ending at the CURRENT [pt_wx],[pt_wy]
; out: [pt_runn] = 0; preserves all registers
pt_run_flush_y:
    push ax
    push cx
    mov cx, [pt_runn]
    jcxz .out
    mov word [pt_runn], 0
    dec cx                          ; CX = rows beyond the last one
    cmp word [pt_sy], 0
    jl .up
    mov ax, [pt_wy]
    add ax, [pt_bhi]
    mov [pt_ry2], ax
    sub ax, cx
    mov [pt_ry1], ax
    jmp short .cols
.up:
    mov ax, [pt_wy]
    sub ax, [pt_blo]
    mov [pt_ry1], ax
    add ax, cx
    mov [pt_ry2], ax
.cols:
    mov ax, [pt_wx]
    sub ax, [pt_blo]
    mov [pt_rx1], ax
    mov ax, [pt_wx]
    add ax, [pt_bhi]
    mov [pt_rx2], ax
    call pt_rect
.out:
    pop cx
    pop ax
    ret

pt_run_flush_x:
    push ax
    push cx
    mov cx, [pt_runn]
    jcxz .out
    mov word [pt_runn], 0
    dec cx
    cmp word [pt_sx], 0
    jl .left
    mov ax, [pt_wx]
    add ax, [pt_bhi]
    mov [pt_rx2], ax
    sub ax, cx
    mov [pt_rx1], ax
    jmp short .rows
.left:
    mov ax, [pt_wx]
    sub ax, [pt_blo]
    mov [pt_rx1], ax
    add ax, cx
    mov [pt_rx2], ax
.rows:
    mov ax, [pt_wy]
    sub ax, [pt_blo]
    mov [pt_ry1], ax
    mov ax, [pt_wy]
    add ax, [pt_bhi]
    mov [pt_ry2], ax
    call pt_rect
.out:
    pop cx
    pop ax
    ret

; pt_bar_x - the brush's leading COLUMN after a step in x
; pt_bar_y - the brush's leading ROW after a step in y
; in:  [pt_wx],[pt_wy],[pt_sx]/[pt_sy],[pt_blo],[pt_bhi]; gfx lock held
; out: nothing; preserves all registers (CX carries pt_seg's step count)
pt_bar_x:
    push ax
    mov ax, [pt_wx]
    cmp word [pt_sx], 0
    jl .left
    add ax, [pt_bhi]
    jmp short .have
.left:
    sub ax, [pt_blo]
.have:
    mov [pt_rx1], ax
    mov [pt_rx2], ax
    mov ax, [pt_wy]
    sub ax, [pt_blo]
    mov [pt_ry1], ax
    mov ax, [pt_wy]
    add ax, [pt_bhi]
    mov [pt_ry2], ax
    call pt_rect
    pop ax
    ret

pt_bar_y:
    push ax
    mov ax, [pt_wy]
    cmp word [pt_sy], 0
    jl .up
    add ax, [pt_bhi]
    jmp short .have
.up:
    sub ax, [pt_blo]
.have:
    mov [pt_ry1], ax
    mov [pt_ry2], ax
    mov ax, [pt_wx]
    sub ax, [pt_blo]
    mov [pt_rx1], ax
    mov ax, [pt_wx]
    add ax, [pt_bhi]
    mov [pt_rx2], ax
    call pt_rect
    pop ax
    ret

; =============================================================================
; The rubber band - shared by the rectangle, the ellipse and the marquee
; =============================================================================

; -----------------------------------------------------------------------------
; pt_clampx / pt_clampy - hold a coordinate inside the canvas
; in:  AX; out: AX clamped; preserves everything else
; -----------------------------------------------------------------------------
pt_clampx:
    or ax, ax
    jns .hi
    xor ax, ax
    ret
.hi:
    cmp ax, [pt_cw]
    jl .out
    mov ax, [pt_cw]
    dec ax
.out:
    ret

pt_clampy:
    or ax, ax
    jns .hi
    xor ax, ax
    ret
.hi:
    cmp ax, [pt_ch]
    jl .out
    mov ax, [pt_ch]
    dec ax
.out:
    ret

; -----------------------------------------------------------------------------
; pt_rubber - drag out a rectangle, XOR outline following the pointer
; in:  [pt_ax],[pt_ay] = the press point; gfx lock held
; out: [pt_shx1],[pt_shy1],[pt_shx2],[pt_shy2] = the normalised result, always
;      inside the canvas; preserves all registers
;
; The outline is drawn UNDER the lock and left up while the lock is released
; (pt_wait_tick), which is the opposite of ui_drag's ordering and deliberate:
; ui_drag's XOR goes straight to VRAM and is visible immediately, while a
; package's OSAPI_GFX_XOR_RECT is a persistent draw when double
; buffering is armed (SPEC.md 32) and only reaches the glass at gfx_unlock's
; flush. The window that ui_drag protects - "nothing may touch the covered
; pixels between draw and erase" - is safe here for a different reason: this
; window is frontmost while it tracks, and every background painter in the
; tree checks wm_obscured before drawing (SPEC.md 7).
; -----------------------------------------------------------------------------
pt_rubber:
    push ax
    push cx
    push dx
    mov ax, [pt_ax]
    call pt_clampx
    mov [pt_anchx], ax
    mov [pt_curx], ax
    mov ax, [pt_ay]
    call pt_clampy
    mov [pt_anchy], ax
    mov [pt_cury], ax
    call pt_rb_norm
    call pt_rb_xor
.loop:
    call pt_wait_tick               ; the outline is up and the lock is down
    call pt_rb_xor                  ; erase before anything else moves
    call OSAPI_MOUSE
    push ax                         ; SPEC.md 42.8.4: TAKE THE POSITION, then
    sub cx, [pt_cx0]                ; decide about the button. This loop opens
    sub dx, [pt_cy0]                ; with pt_wait_tick, so it samples at 18.2
    mov ax, cx                      ; Hz whatever the hand does - leaving on
    call pt_clampx                  ; the button without spending the position
    mov [pt_curx], ax               ; that came back with it ended a rectangle
    mov ax, dx                      ; up to a whole tick short of where it was
    call pt_clampy                  ; released: 33 px at 600 px/s
    mov [pt_cury], ax
    call pt_rb_norm
    pop ax
    test al, 1
    jz .out                         ; released: the outline is already erased,
                                    ; so skipping the redraw leaves the caller
                                    ; the RELEASE rect and no stray XOR
    call pt_rb_xor
    jmp short .loop
.out:
    pop dx
    pop cx
    pop ax
    ret

; pt_rb_norm - order the anchor and the current point into [pt_shx1..pt_shy2]
; out: nothing; preserves all registers
pt_rb_norm:
    push ax
    push bx
    mov ax, [pt_anchx]
    mov bx, [pt_curx]
    cmp ax, bx
    jle .xok
    xchg ax, bx
.xok:
    mov [pt_shx1], ax
    mov [pt_shx2], bx
    mov ax, [pt_anchy]
    mov bx, [pt_cury]
    cmp ax, bx
    jle .yok
    xchg ax, bx
.yok:
    mov [pt_shy1], ax
    mov [pt_shy2], bx
    pop bx
    pop ax
    ret

; pt_rb_xor - XOR the 1px outline of [pt_shx1..pt_shy2] on screen
; out: nothing; preserves all registers
pt_rb_xor:
    push ax
    push bx
    push cx
    push dx
    mov ax, [pt_shx1]
    add ax, [pt_cx0]
    mov bx, [pt_shy1]
    add bx, [pt_cy0]
    mov cx, [pt_shx2]
    add cx, [pt_cx0]
    mov dx, [pt_shy2]
    add dx, [pt_cy0]
    call OSAPI_GFX_XOR_RECT
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_shape_commit - draw the shape the rubber band settled on
; in:  [pt_shx1..pt_shy2], [pt_tool], [pt_filled], [pt_col]; gfx lock held
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_shape_commit:
    push ax
    call pt_undo_new
    mov al, [pt_col]
    mov [pt_ink], al
    cmp byte [pt_tool], PT_T_OVAL
    je .oval
    cmp byte [pt_filled], 0
    je .frame
    mov ax, [pt_shx1]
    mov [pt_rx1], ax
    mov ax, [pt_shy1]
    mov [pt_ry1], ax
    mov ax, [pt_shx2]
    mov [pt_rx2], ax
    mov ax, [pt_shy2]
    mov [pt_ry2], ax
    call pt_rect
    jmp .out
.frame:
    call pt_penw                    ; CX = the line width the strip shows
    mov ax, [pt_shx1]               ; four bars CX thick, drawn INSIDE the
    mov [pt_rx1], ax                ; box, so the corners meet and the shape
    mov ax, [pt_shx2]               ; never grows past the rubber band
    mov [pt_rx2], ax
    mov ax, [pt_shy1]
    mov [pt_ry1], ax
    add ax, cx
    dec ax
    cmp ax, [pt_shy2]               ; a bar thicker than the box is the box
    jle .t_ok
    mov ax, [pt_shy2]
.t_ok:
    mov [pt_ry2], ax
    call pt_rect
    mov ax, [pt_shy2]
    mov [pt_ry2], ax
    sub ax, cx
    inc ax
    cmp ax, [pt_shy1]
    jge .b_ok
    mov ax, [pt_shy1]
.b_ok:
    mov [pt_ry1], ax
    call pt_rect
    mov ax, [pt_shy1]
    mov [pt_ry1], ax
    mov ax, [pt_shy2]
    mov [pt_ry2], ax
    mov ax, [pt_shx1]
    mov [pt_rx1], ax
    add ax, cx
    dec ax
    cmp ax, [pt_shx2]
    jle .l2_ok
    mov ax, [pt_shx2]
.l2_ok:
    mov [pt_rx2], ax
    call pt_rect
    mov ax, [pt_shx2]
    mov [pt_rx2], ax
    sub ax, cx
    inc ax
    cmp ax, [pt_shx1]
    jge .r2_ok
    mov ax, [pt_shx1]
.r2_ok:
    mov [pt_rx1], ax
    call pt_rect
    jmp short .out
.oval:
    call pt_oval
.out:
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_oval - an ellipse inscribed in [pt_shx1..pt_shy2], filled or outlined
; in:  as pt_shape_commit; gfx lock held
; out: nothing; preserves all registers
;
; Row by row from the half-width w = a*sqrt(b^2-dy^2)/b rather than by a
; midpoint iteration, because the midpoint form's decision variable needs
; 32-bit arithmetic at these radii (4*a^2*(1-y) reaches 28 million) while
; this needs none: b^2-dy^2 is at most 19,600, and a*s at most 31,360.
;
; The two-centre trick keeps the shape exactly inside its box whether the box
; is odd or even: rows come off yc1 going up and yc2 going down, columns off
; xc1 going left and xc2 going right, and the pair differ by one pixel when
; the box has an even side.
; -----------------------------------------------------------------------------
pt_oval:
    push ax
    push bx
    push cx
    push dx
    mov ax, [pt_shx2]
    sub ax, [pt_shx1]
    shr ax, 1
    mov [pt_oa], ax                 ; a = semi-axis in x
    mov bx, [pt_shx1]
    add bx, ax
    mov [pt_oxc1], bx
    mov bx, [pt_shx2]
    sub bx, ax
    mov [pt_oxc2], bx
    mov ax, [pt_shy2]
    sub ax, [pt_shy1]
    shr ax, 1
    mov [pt_ob], ax                 ; b = semi-axis in y
    mov bx, [pt_shy1]
    add bx, ax
    mov [pt_oyc1], bx
    mov bx, [pt_shy2]
    sub bx, ax
    mov [pt_oyc2], bx
    mov ax, [pt_ob]
    mul ax
    mov [pt_ob2], ax                ; b^2 (b <= 140, so no overflow)
    mov ax, [pt_ob]
    mov [pt_ody], ax                ; dy counts down from b to 0
    mov word [pt_owp], -1           ; no previous row yet
.row:
    ; --- w for this row ---------------------------------------------------
    cmp word [pt_ob], 0
    jne .curve
    mov ax, [pt_oa]                 ; a box one row tall is just its width
    jmp short .havew
.curve:
    mov ax, [pt_ody]
    mul ax
    mov bx, [pt_ob2]
    sub bx, ax
    mov ax, bx
    call pt_isqrt                   ; AX = sqrt(b^2 - dy^2)
    mul word [pt_oa]                ; AX = a*sqrt(...) (< 32K)
    mov bx, [pt_ob]
    mov cx, bx
    shr cx, 1
    add ax, cx                      ; round rather than truncate
    xor dx, dx
    div bx
.havew:
    mov [pt_ow], ax
    ; --- the two rows this dy names ---------------------------------------
    mov ax, [pt_oyc1]
    sub ax, [pt_ody]
    mov [pt_or1], ax
    mov ax, [pt_oyc2]
    add ax, [pt_ody]
    mov [pt_or2], ax
    cmp byte [pt_filled], 0
    jne .fill
    call pt_penw                    ; CX = line width (1 for a hairline)
    mov ax, [pt_ob]
    sub ax, cx
    cmp [pt_ody], ax
    jg .fill                        ; inside the cap: the whole span, so the
                                    ; top and bottom of the curve are as thick
                                    ; as its sides
    ; --- outline: the two shoulders between this row and the last one, each
    ; --- widened inwards to the line width --------------------------------
    mov ax, [pt_oxc1]
    sub ax, [pt_ow]
    mov [pt_rx1], ax
    mov ax, [pt_oxc1]
    sub ax, [pt_owp]
    add ax, cx
    dec ax
    cmp ax, [pt_oxc1]
    jle .l_ok
    mov ax, [pt_oxc1]               ; never past the middle
.l_ok:
    mov [pt_rx2], ax
    call pt_orow
    mov ax, [pt_oxc2]
    add ax, [pt_owp]
    sub ax, cx
    inc ax
    cmp ax, [pt_oxc2]
    jge .r_ok
    mov ax, [pt_oxc2]
.r_ok:
    mov [pt_rx1], ax
    mov ax, [pt_oxc2]
    add ax, [pt_ow]
    mov [pt_rx2], ax
    call pt_orow
    jmp short .next
.fill:
    mov ax, [pt_oxc1]
    sub ax, [pt_ow]
    mov [pt_rx1], ax
    mov ax, [pt_oxc2]
    add ax, [pt_ow]
    mov [pt_rx2], ax
    call pt_orow
.next:
    mov ax, [pt_ow]
    mov [pt_owp], ax
    dec word [pt_ody]
    jns .row
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; pt_orow - emit [pt_rx1..pt_rx2] on rows [pt_or1] and [pt_or2]
; in:  as above; gfx lock held; out: nothing; preserves all registers
pt_orow:
    push ax
    mov ax, [pt_or1]
    mov [pt_ry1], ax
    mov [pt_ry2], ax
    call pt_rect
    mov ax, [pt_or2]
    cmp ax, [pt_or1]
    je .out                         ; a one-row box: do not draw it twice
    mov [pt_ry1], ax
    mov [pt_ry2], ax
    call pt_rect
.out:
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_isqrt - floor(sqrt(AX))
; in:  AX; out: AX; clobbers BX, CX, DX
; -----------------------------------------------------------------------------
pt_isqrt:
    xor bx, bx                      ; the result so far
    mov cx, 0x4000                  ; the bit under test
.loop:
    mov dx, bx
    add dx, cx
    cmp ax, dx
    jb .down
    sub ax, dx
    shr bx, 1
    add bx, cx
    jmp short .next
.down:
    shr bx, 1
.next:
    shr cx, 1
    shr cx, 1                       ; two single-bit shifts: the 8086 has no
    jnz .loop                       ; shift-by-immediate beyond one
    mov ax, bx
    ret

; =============================================================================
; The selection
;
; ALL OF IT IS PTF_CLIP's (SPEC.md 42.22.1), Edit > Clear included. The
; marquee exists to feed Cut and Copy and has no other use, and pt_sel_clear
; whites out the SELECTION rather than the canvas - pt_sel_rect answers CF=1
; when nothing is selected and the routine then does nothing at all. So Clear
; is not a feature the small arm keeps or drops on its own merits: without a
; selection to clear it is an inert menu item, and File > New is what blanks
; a canvas on either build.
; =============================================================================
%ifdef PTF_CLIP

; pt_sel_take - adopt the rubber band's rectangle as the selection
pt_sel_take:
    push ax
    mov ax, [pt_shx1]
    mov [pt_selx1], ax
    mov ax, [pt_shy1]
    mov [pt_sely1], ax
    mov ax, [pt_shx2]
    mov [pt_selx2], ax
    mov ax, [pt_shy2]
    mov [pt_sely2], ax
    mov byte [pt_selon], 1
    mov byte [pt_selshown], 0
    call pt_marq
    pop ax
    ret

; pt_sel_drop - erase the marquee and forget the selection
pt_sel_drop:
    call pt_marq_hide
    mov byte [pt_selon], 0
    ret

; pt_marq / pt_marq_hide - show / hide the marquee (XOR, screen only)
; out: nothing; preserves all registers
pt_marq:
    cmp byte [pt_selon], 0
    je .out
    cmp byte [pt_selshown], 0
    jne .out
    mov byte [pt_selshown], 1
    call pt_marq_xor
.out:
    ret

pt_marq_hide:
    cmp byte [pt_selon], 0
    je .out
    cmp byte [pt_selshown], 0
    je .out
    mov byte [pt_selshown], 0
    call pt_marq_xor
.out:
    ret

pt_marq_xor:
    push ax
    push bx
    push cx
    push dx
    mov ax, [pt_selx1]
    add ax, [pt_cx0]
    mov bx, [pt_sely1]
    add bx, [pt_cy0]
    mov cx, [pt_selx2]
    add cx, [pt_cx0]
    mov dx, [pt_sely2]
    add dx, [pt_cy0]
    call OSAPI_GFX_XOR_RECT
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; pt_sel_rect - copy the selection into the pending-rectangle words
; out: CF=1 when there is no selection; preserves all registers
pt_sel_rect:
    push ax
    cmp byte [pt_selon], 0
    je .none
    mov ax, [pt_selx1]
    mov [pt_rx1], ax
    mov ax, [pt_sely1]
    mov [pt_ry1], ax
    mov ax, [pt_selx2]
    mov [pt_rx2], ax
    mov ax, [pt_sely2]
    mov [pt_ry2], ax
    pop ax
    clc
    ret
.none:
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; pt_sel_clear - white out the selection (Delete, and Edit > Clear)
; in:  gfx lock held; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_sel_clear:
    push ax
    call pt_sel_rect
    jc .out
    call pt_marq_hide
    call pt_undo_new
    mov byte [pt_ink], CWHITE
    call pt_rect
    call pt_marq
.out:
    pop ax
    ret

%else
; -----------------------------------------------------------------------------
; The selection family's stubs (SPEC.md 42.22.1)
;
; Note Pad's undo does this (27.16.1) and the reason is the same: these are
; called from a dozen places in shared code - every tool that deselects, every
; repaint that restores the marquee - and gating each site costs more source
; than it saves bytes. One `ret`, and the call sites are three bytes each.
; -----------------------------------------------------------------------------
pt_sel_drop:
pt_marq:
pt_marq_hide:
    ret
%endif   ; PTF_CLIP - the whole selection family

%ifdef PTF_CLIP
; -----------------------------------------------------------------------------
; pt_copy - the selection into the clipboard, IN THE CANVAS'S OWN FORMAT
; in:  gfx lock held; out: nothing; preserves all registers
;
; **THE CLIPBOARD HOLDS WHAT THE CANVAS HOLDS** (SPEC.md 42.13.3), which is
; the same decision SPEC.md 42.13 made about the canvas one level down. It was
; packed 4bpp whatever the canvas was, so a Copy off a four-plane canvas
; transposed the whole selection out and a Paste transposed it back in - a
; row-table lookup and a four-plane gather PER PIXEL. Measured on the field
; machine's clock: **1,044 cycles a pixel to copy and 1,619 to paste**, which
; is 4.4 s and 6.8 s for a 200x100 block on a 4.77MHz 8088. Undo is a
; `rep movsw` of whole rows and is instant, and it is the same operation.
;
; Layout: width, height, then [pt_cbstr] bytes per row, top-down. A row is
; [pt_cbnp] PLANE ROWS of [pt_cbpr] bytes, each a bitstream at 1 << [pt_cbsh]
; bits a pixel with the selection's left edge shifted to bit 7 of its first
; byte - so the clipboard is always phase 0 and a paste shifts once:
;
;  - packed canvas: one plane of four bits a pixel - ceil(w/2) bytes, each
;    starting on a HIGH nibble whatever the selection's own parity is.
;  - one bit: one plane of one - ceil(w/8) bytes.
;  - four planes: four planes of one, plane 0 first.
;
; THE THREE ARE ONE BITSTREAM, which is SPEC.md 42.13.3.1: the shift that
; moves a planar row's bits moves a packed row's nibbles when the column is
; counted in bits, so one grab and one merge serve all three. Packed and one
; bit were left a pixel at a time when the planar path was built, and those
; are the canvases a Hercules or a CGA gets: 714 cycles a pixel to copy a
; one-bit block and 2,005 to paste it, 3.0 s and 8.4 s for 200x100.
;
; 4bpp keeps the worst case (the whole canvas) at 62,724 bytes, inside the one
; segment the clipboard owns; four planes want ceil(w/8)*4 a row, which is the
; same number rounded up to 4 and so never more than three bytes a row more.
;
; [pt_cbpl] says which, and it is a fact about the CLIPBOARD rather than about
; the canvas: an Open can put a picture of another depth under it, and
; pt_topacked/pt_toplanar can change the canvas's format, so pt_paste asks
; whether the two still agree and converts a pixel at a time when not.
; -----------------------------------------------------------------------------
pt_copy:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cmp byte [pt_selon], 0
    je .out
    mov ax, [pt_selx2]
    sub ax, [pt_selx1]
    inc ax
    mov [pt_cbw], ax
    mov ax, [pt_sely2]
    sub ax, [pt_sely1]
    inc ax
    mov [pt_cbh], ax
    ; --- the row size, by format. EVERY format is [pt_cbnp] plane rows of
    ; 1 << [pt_cbsh] bits a pixel - packed is one plane of four, one bit is
    ; one plane of one, planar is four of one - so one bit-shifting grab and
    ; one merge serve all three (SPEC.md 42.13.3.1). This is what the claim
    ; is sized from.
    call pt_cvfmt                   ; AL = 0 packed, 1 one bit, 4 planes
    mov [pt_cbpl], al               ; what the rows below are about to be
    mov ah, 1
    mov cl, 2                       ; packed: one plane, four bits a pixel
    or al, al
    jz .geo
    mov ah, al                      ; one bit or planar: AL planes of one
    xor cl, cl
.geo:
    mov [pt_cbnp], ah
    mov [pt_cbsh], cl
    mov ax, [pt_cbw]
    shl ax, cl                      ; bits in one plane row...
    add ax, 7
    shr ax, 1
    shr ax, 1
    shr ax, 1                       ; ...and bytes
    mov [pt_cbpr], ax
    mov cl, [pt_cbnp]
    xor ch, ch
    mul cx                          ; ...and [pt_cbnp] of them a row
    mov [pt_cbstr], ax
    mov ax, [pt_cbstr]              ; will it fit the clipboard? The buffer is
    mov dx, [pt_cbh]                ; whatever was left over after the canvas
    mul dx                          ; DX:AX = bytes, and its undo image
    add ax, 4 + 15
    adc dx, 0
    mov cx, ax
    mov ax, dx
    mov dx, cx
    mov cl, 12
    shl ax, cl
    mov cl, 4
    shr dx, cl
    or ax, dx                       ; AX = paragraphs
    call pt_clip_need               ; grow the claim if this needs more
    jnc .room
    mov word [pt_cbw], 0            ; it would not grow: no clipboard rather
    mov word [pt_msgp], pt_s_bigsel ; than a corrupted one
    jmp .out
.room:
    mov ax, [pt_cbseg]
    mov es, ax
    mov ax, [pt_cbw]
    mov [es:0], ax
    mov ax, [pt_cbh]
    mov [es:2], ax
    mov di, 4
    mov dx, [pt_sely1]              ; DX = source row
    ; A row is [pt_cbnp] byte RUNS, so a row is that many byte moves.
    ; pt_cb_grab stages them into pt_line - Paint's own segment, so its
    ; variables stay reachable while it works - and the flush below is the
    ; only place the clipboard's segment is touched at all.
.prow:
    mov ax, dx
    call pt_cb_grab                 ; pt_line = the row, four planes, bit 0
    push dx
    mov cx, [pt_cbstr]
    mov si, pt_line
    cld
    rep movsb                       ; DS = ours, ES = the clipboard
    pop dx
    inc dx
    cmp dx, [pt_sely2]
    jbe .prow
.out:
    jmp pt_ld_7

; -----------------------------------------------------------------------------
; pt_cvfmt - the canvas's format, in [pt_cbpl]'s terms
; out: AL = 0 packed, 1 one bit, 4 four planes; preserves everything else
; -----------------------------------------------------------------------------
pt_cvfmt:
    mov al, [pt_1bpp]               ; 1 on a one-bit canvas, which is never
    cmp byte [pt_planar], 0         ; planar
    je .out
    mov al, 4
.out:
    ret

; -----------------------------------------------------------------------------
; pt_cb_grab - canvas row AX, columns [pt_selx1]..+[pt_cbw], into pt_line
; in:  AX = canvas row; [pt_selx1], [pt_cbw], [pt_cbpr], [pt_bpr]
; out: pt_line holds [pt_cbpr] bytes for plane 0, then the next of
;      [pt_cbnp], with the selection's left edge at bit 7 of the first byte;
;      preserves all registers except AX
;
; The whole of what SPEC.md 42.13.3 buys: [pt_cbnp] plane rows, each a byte
; loop with one shift, instead of a row-table lookup and a four-bit gather per
; pixel. About seven cycles a pixel against a thousand. Packed is one plane
; whose column is counted at four bits a pixel (42.13.3.1), so its shift is
; 0 or 4.
;
; THE `[es:si+1]` READ CAN CROSS INTO THE NEXT PLANE'S ROW, on the last byte
; of a selection that reaches the canvas's right edge, and the bits it brings
; are then thrown away: the pixels they would land on are at x >= 8*[pt_bpr],
; which is past [pt_cw] and so outside the picture by construction. It is a
; read of a byte inside our own claim either way.
; -----------------------------------------------------------------------------
pt_cb_grab:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push bp                         ; the byte counter (see below)
    call pt_rowset                  ; ES:DI = the row
    mov si, [pt_selx1]
    mov cl, [pt_cbsh]
    shl si, cl                      ; the left edge as a BIT of the row
    mov cx, si
    and cl, 7
    mov bh, cl                      ; BH = the left shift...
    mov bl, 8
    sub bl, cl                      ; ...and BL its complement
    shr si, 1
    shr si, 1
    shr si, 1
    add si, di                      ; ES:SI = the first source byte, plane 0
    mov di, pt_line
    mov dh, [pt_cbnp]
.plane:
    push si
    mov bp, [pt_cbpr]               ; BP, so that CL is the shifts' - a `push
    or bh, bh                       ; cx` and a `pop cx` a BYTE is twenty-seven
    jnz .shift                      ; cycles out of a body of a hundred
.flat:                              ; the left edge is already on the grid
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    dec bp
    jnz .flat
    jmp short .pnext
.shift:
    mov al, [es:si]
    mov ah, [es:si+1]               ; the next byte's top bits come down (above)
    mov cl, bh
    shl al, cl
    mov cl, bl
    shr ah, cl
    or al, ah
    mov [di], al
    inc si
    inc di
    dec bp
    jnz .shift
.pnext:
    pop si
    add si, [pt_bpr]
    dec dh
    jnz .plane
    pop bp
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; --- pt_cb_merge's three inner pieces ----------------------------------------
; They are macros rather than a routine because a `call`/`ret` per BYTE is
; thirty cycles against a body of ninety, and rather than one loop with a test
; in it because the two tests it needed - "is this the first byte" and "is the
; block shifted at all" - are both answered once for the whole operation.
; Peeled out, a middle byte is a shift and a STORE: no mask, and no read of
; the destination to merge with (SPEC.md 42.13.3).
;
; PT_CBGET 1/0 - the next source byte, shifted into the destination's phase
;                or not; AL = it, DL = the byte to its left, SI advanced
; PT_CBPUT     - AL merged into ES:DI under the mask in AH, DI advanced
%macro PT_CBGET 1
%if %1
    mov ah, [si]
    mov al, dl                      ; the last byte's low bits go high...
    mov dl, ah                      ; ...and this one is the next round's
    mov cl, bl
    shl al, cl
    mov cl, bh
    shr ah, cl                      ; ...under this one's high bits going low
    or al, ah
%else
    mov al, [si]
%endif
    inc si
%endmacro

%macro PT_CBPUT 0
    and al, ah
    not ah
    and ah, [es:di]
    or al, ah
    mov [es:di], al
    inc di
%endmacro

; PT_CBPLANE 1/0 - one plane's row: a masked edge byte, whole bytes, a masked
;                  edge byte, which is pt_rect's shape and pt_rect's reason
%macro PT_CBPLANE 1
    push si
    mov di, [pt_pdb]
    mov bp, [pt_pnb]                ; BP, so that CL is the shifts'
    xor dl, dl                      ; nothing to the left of the first byte
    PT_CBGET %1
    mov ah, [pt_pml]
    dec bp
    jnz %%first
    and ah, [pt_pmr]                ; one byte carries both edges
%%first:
    PT_CBPUT
    or bp, bp
    jz %%done
%%mid:
    dec bp
    jz %%last
    PT_CBGET %1
    mov [es:di], al                 ; wholly inside: no mask, no read
    inc di
    jmp short %%mid
%%last:
    PT_CBGET %1
    mov ah, [pt_pmr]
    PT_CBPUT
%%done:
    pop si
    add si, [pt_cbpr]
    mov ax, [pt_bpr]
    add [pt_pdb], ax
%endmacro

; -----------------------------------------------------------------------------
; pt_cb_merge - pt_line's [pt_cbnp] plane rows into canvas row AX at [pt_pdx]
; in:  AX = canvas row (already inside the canvas), pt_line = [pt_cbpr] bytes
;      a plane with the block's left edge at bit 7 of the first byte
; out: nothing; preserves all registers
;
; pt_rect's shape and pt_rect's problem: a masked edge byte, whole bytes, a
; masked edge byte - four times a row - except that here the bytes also have
; to be SHIFTED into the destination's bit phase, because the clipboard is
; always phase 0 and the paste lands wherever the selection's corner is.
;
; The block is clipped to the canvas on the right; the left needs no clip
; because pt_paste's origin is a selection corner or (0,0) and neither is
; negative. Reading one byte past a plane's staged row cannot fault - pt_line
; is 736 bytes and four plane rows are at most 368 - and the bits it brings
; are masked off, because they belong to pixels past the block's own width.
; -----------------------------------------------------------------------------
pt_cb_merge:
    push ax                         ; SPEC.md 42.18: a paste, one row of it, at
    push bx                         ; the block's own x - clipped to the canvas
    push cx                         ; by pt_imark's caller contract
    push dx
    mov bx, ax
    mov dx, ax
    mov ax, [pt_pdx]
    or ax, ax
    jns .mkx
    xor ax, ax
.mkx:
    mov cx, [pt_pdx]
    add cx, [pt_cbw]
    dec cx
    cmp cx, [pt_cw]
    jl .mkc
    mov cx, [pt_cw]
    dec cx
.mkc:
    call pt_imark
    pop dx
    pop cx
    pop bx
    pop ax
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push bp                         ; the byte counter, so that CL is free for
                                    ; the shifts (see PT_CBGET)
    call pt_rowset                  ; ES:DI = the canvas row
    mov ax, [pt_pdx]
    cmp ax, [pt_cw]
    jge .out                       ; wholly off the right edge
    mov cx, [pt_cbw]
    add cx, ax
    cmp cx, [pt_cw]
    jle .nok
    mov cx, [pt_cw]
.nok:
    sub cx, ax
    jle .out
    mov [pt_pn], cx                 ; CX = columns this row will take
    mov cl, [pt_cbsh]               ; ...and from here on, BITS: packed is a
    shl ax, cl                      ; bitstream at four a pixel (SPEC.md
    shl word [pt_pn], cl            ; 42.13.3.1)

    ; --- the byte column, the shift, and the two edge masks -----------------
    mov bx, ax
    and bl, 7
    mov bh, bl                      ; BH = the destination's bit phase
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add di, ax
    mov [pt_pdb], di                ; the first destination byte, plane 0
    mov al, 0xFF
    mov cl, bh
    shr al, cl
    mov [pt_pml], al                ; the first byte's bits that are ours
    mov ax, [pt_pn]
    xor ch, ch
    mov cl, bh
    add ax, cx                      ; phase + width = bits from the byte grid
    mov dx, ax
    add ax, 7
    shr ax, 1
    shr ax, 1
    shr ax, 1
    mov [pt_pnb], ax                ; ...so this many destination bytes
    dec dx
    and dl, 7
    mov cl, 7
    sub cl, dl
    mov al, 0xFF
    shl al, cl
    mov [pt_pmr], al                ; and the last byte's
    mov bl, 8
    sub bl, bh                      ; BL = the complement shift
    mov si, pt_line
    mov dh, [pt_cbnp]               ; DH = planes left
    or bh, bh
    jz .flatpl
.shpl:
    PT_CBPLANE 1
    dec dh
    jnz .shpl
    jmp short .out
.flatpl:
    PT_CBPLANE 0
    dec dh
    jnz .flatpl
.out:
    pop bp
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_paste - the clipboard back onto the canvas at the selection's corner
; in:  gfx lock held; out: nothing; preserves all registers
;
; Pixels go in with no screen call at all and ONE blit covers the lot: a gfx
; call per pasted pixel would cost hundreds of times the unpacking.
;
; TWO PATHS. A clipboard in the canvas's own format - which is every paste
; but one taken from a picture of another depth - is shifted into place a
; BYTE at a time with an edge mask at each end: pt_rect's shape, because it
; is pt_rect's problem, and the same code for all three formats (SPEC.md
; 42.13.3.1). The clipboard row is staged through pt_line first so that
; Paint's own variables stay reachable while the merge runs against the
; canvas segment. A clipboard in ANOTHER format is converted a pixel at a
; time through pt_setpx, which reduces a colour to what the canvas holds.
; -----------------------------------------------------------------------------
pt_paste:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cmp word [pt_cbw], 0
    je .out
    call pt_marq_hide
    mov ax, [pt_selx1]              ; where: the selection's corner, or the
    mov bx, [pt_sely1]              ; canvas origin when there is none
    cmp byte [pt_selon], 0
    jne .have
    xor ax, ax
    xor bx, bx
.have:
    mov [pt_pdx], ax
    mov [pt_pdy], bx
    call pt_undo_new
    ; every row we are about to touch, into the undo image, before any write
    mov ax, [pt_pdy]
    call pt_clampy
    mov [pt_ptmp], ax
    mov ax, [pt_pdy]
    add ax, [pt_cbh]
    dec ax
    call pt_clampy
    mov dx, ax
    mov ax, [pt_ptmp]
    call pt_umark
    mov ax, [pt_cbstr]              ; bytes per clipboard row
    mov [pt_pstr], ax
    mov word [pt_pbase], 4
    call pt_cvfmt                   ; the clipboard in the canvas's own format
    cmp al, [pt_cbpl]               ; is every format's fast path, the three
    jne .conv                       ; being one bitstream (SPEC.md 42.13.3.1)
    jmp .prow

    ; --- ANOTHER FORMAT: a picture of a different depth has been opened since
    ; the Copy, or the canvas changed format under it (SPEC.md 42.13.1.3). A
    ; pixel at a time through pt_setpx, which reduces a colour to what the
    ; canvas can hold - the one path that has to know both formats, and the
    ; rare one.
.conv:
    mov ax, [pt_cbseg]
    mov es, ax
    xor dx, dx                      ; DX = clipboard row
.row:
    xor si, si                      ; SI = clipboard column
.col:
    cmp byte [pt_cbpl], 0
    jne .bits
    mov bx, si                      ; packed: a nibble, high one first
    shr bx, 1
    add bx, [pt_pbase]
    mov al, [es:bx]
    test si, 1
    jz .high
    and al, 0x0F
    jmp short .put
.high:
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    jmp short .put
.bits:                              ; one bit or four planes: a bit per plane,
    mov bx, si                      ; plane 0 the colour's low bit - and ONE
    mov cl, 3                       ; plane read four times over is 0 or 15,
    shr bx, cl                      ; which is CBLACK or CWHITE
    add bx, [pt_pbase]
    mov cx, si
    and cl, 7
    mov ah, 0x80
    shr ah, cl                      ; AH = this column's bit
    xor al, al
    mov ch, [pt_cbnp]
    mov cl, 4
.bpl:
    shr al, 1
    test [es:bx], ah
    jz .b0
    or al, 8
.b0:
    cmp ch, 1
    je .bsame                       ; the last plane there is serves the rest
    dec ch
    add bx, [pt_cbpr]
.bsame:
    dec cl
    jnz .bpl
.put:
    mov cx, si
    add cx, [pt_pdx]
    push dx
    add dx, [pt_pdy]
    call pt_setpx                   ; canvas write at (pdx+col, pdy+row)
    pop dx
    inc si
    cmp si, [pt_cbw]
    jb .col
    mov ax, [pt_pstr]
    add [pt_pbase], ax
    inc dx
    cmp dx, [pt_cbh]
    jae .drawn
    jmp .row

    ; --- THE CANVAS'S OWN FORMAT: stage the clipboard row, merge it in ------
.prow:
    xor dx, dx                      ; DX = clipboard row
.prowl:
    mov ax, [pt_pdy]
    add ax, dx
    js .pnext                       ; above the canvas: nothing to write
    cmp ax, [pt_ch]
    jge .pdone                      ; ...and below it, nothing left to
    push dx
    push ax
    mov ax, ds                      ; OUR segment, read before DS moves
    mov bx, [pt_cbseg]
    mov cx, [pt_cbstr]
    mov si, [pt_pbase]
    mov di, pt_line
    push ds
    mov es, ax
    mov ds, bx
    cld
    rep movsb                       ; the clipboard row into pt_line
    pop ds
    pop ax
    call pt_cb_merge                ; ...and pt_line into canvas row AX
    pop dx
.pnext:
    mov ax, [pt_pstr]
    add [pt_pbase], ax
    inc dx
    cmp dx, [pt_cbh]
    jb .prowl
.pdone:
.drawn:
    ; --- one blit over the pasted rectangle --------------------------------
    mov ax, [pt_pdx]
    mov [pt_rx1], ax
    add ax, [pt_cbw]
    dec ax
    mov [pt_rx2], ax
    mov ax, [pt_pdy]
    mov [pt_ry1], ax
    add ax, [pt_cbh]
    dec ax
    mov [pt_ry2], ax
    call pt_blit
    call pt_marq
.out:
    jmp pt_ld_7
%endif   ; PTF_CLIP

; -----------------------------------------------------------------------------
; pt_setpx - write one canvas pixel: clipped, no undo, no screen
; in:  AL = colour, CX = x, DX = y (canvas coords, signed)
; out: nothing; preserves all registers (ES included)
;
; The paste and the text-cell restore both go through here; neither wants a
; gfx call per pixel and neither wants an undo snapshot per pixel. They are
; PTF_CLIP's and PTF_UNDO's, so this is PTF_EDIT's: the small arm, which has
; neither, assembled it for nothing until apps size pass 2.
; -----------------------------------------------------------------------------
%ifdef PTF_EDIT
pt_setpx:
    push ax
    push bx
    push cx
    push dx
    push di
    push es
    or dx, dx
    js .out
    cmp dx, [pt_ch]
    jge .out
    or cx, cx
    js .out
    cmp cx, [pt_cw]
    jge .out
    push ax                         ; SPEC.md 42.18: past this routine's own
    push cx                         ; clip, so the pixel is real
    push dx
    mov ax, cx
    mov bx, dx
    call pt_imark                   ; CX = x2 = x, DX = y2 = y already
    pop dx
    pop cx
    pop ax
    mov [pt_setval], al             ; pt_rowset wants AX for the row
    mov ax, dx
    call pt_rowset                  ; ES:DI = the row
%ifndef PT_ONEBIT
    cmp byte [pt_1bpp], 0
    jne .one
    cmp byte [pt_planar], 0
    jne .planar
    mov bx, cx
    shr bx, 1
    add di, bx
    mov al, [pt_setval]
    mov ah, [es:di]
    test cl, 1
    jnz .low
    and ah, 0x0F
    mov cl, 4
    shl al, cl
    or al, ah
    mov [es:di], al
    jmp short .out
.low:
    and ah, 0xF0
    or al, ah
    mov [es:di], al
    jmp short .out
%endif

    ; --- ONE BIT (SPEC.md 42.23): the same shape as the planar arm below with
    ; the plane loop taken out, which is what every 1bpp arm in this program
    ; turns out to be - one plane is one plane.
.one:
    mov bx, cx
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add di, bx                      ; DI = the byte holding this pixel
    mov ah, 0x80
    and cl, 7
    shr ah, cl                      ; AH = its bit, bit 7 leftmost
    mov al, [pt_setval]
    call pt_pat                     ; AL = 00 / FF / AA / 55 for row DX, which
    and al, ah                      ; is still y here - and MASKING it to this
    mov bl, al                      ; pixel's bit is one rule for all three
    mov al, [es:di]                 ; classes rather than a third arm
    or bl, bl
    jz .oclr
    or al, ah
    mov [es:di], al
    jmp short .out
.oclr:
    not ah
    and al, ah
    mov [es:di], al
%ifndef PT_ONEBIT
    jmp short .out

    ; --- FOUR PLANES: the colour's low bit is plane 0's, and DI walks a
    ; plane row at a time (SPEC.md 42.13). SI is NOT saved by this frame, so
    ; the plane counter is CX and x is banked across it.
.planar:
    mov bx, cx
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add di, bx                      ; DI = the byte column, plane 0
    mov ah, 0x80
    push cx
    and cl, 7
    shr ah, cl                      ; AH = this pixel's bit
    mov bl, [pt_setval]
    mov cx, 4
.pspl:
    mov al, [es:di]
    test bl, 1
    jz .psclr
    or al, ah
    jmp short .psst
.psclr:
    mov dl, ah
    not dl
    and al, dl
.psst:
    mov [es:di], al
    shr bl, 1
    add di, [pt_bpr]
    loop .pspl
    pop cx
%endif
.out:
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endif   ; PTF_EDIT


%ifdef PTF_UNDO
; -----------------------------------------------------------------------------
; pt_upix - one pixel of the UNDO image (the picture as it was when this
;           operation began)
; in:  CX = x, DX = y (inside the canvas)
; out: AL = colour; clobbers AX and flags only
; -----------------------------------------------------------------------------
pt_upix:
    push bx
    push cx
    push di
    push es
    mov ax, dx
    call pt_urowset                 ; ES:DI = the undo image's row, laid out
    jmp pt_getpx.fmt                ; exactly as the canvas is - so the three
                                    ; format arms are pt_getpx's, entered past
                                    ; its pt_rowset with the same four pushes
                                    ; to pop. Reading packed nibbles here put
                                    ; back a different picture on a planar or
                                    ; one-bit canvas: Backspace in the text
                                    ; tool restored bytes three rows away


; -----------------------------------------------------------------------------
; pt_urestore - put a rectangle back the way this operation found it
; in:  [pt_rx1]..[pt_ry2] = canvas rect; gfx lock held
; out: canvas and screen restored; preserves all registers
;
; This is what makes the text tool's backspace honest. Filling the cell with
; white would erase whatever the text was typed ON TOP of; the undo image
; already holds those pixels, because pt_type marks the cell's rows before it
; draws (blank cells included), so the cell can simply be copied back.
; -----------------------------------------------------------------------------
pt_urestore:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp byte [pt_undo_ok], 0
    je .out                         ; nothing was ever snapshotted: with no undo
    call pt_clip                    ; image, backspace cannot uncover anything
    jc .out
    mov si, [pt_cy1]
.row:
    mov cx, [pt_cx1]
.col:
    mov dx, si
    call pt_upix                    ; AL = the pixel as it was
    mov dx, si
    call pt_setpx
    inc cx
    cmp cx, [pt_cx2]
    jbe .col
    inc si
    cmp si, [pt_cy2]
    jbe .row
    call pt_blit                    ; the clipped rect is still in place
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; The flood fill
;
; Scanline seed fill (Smith's algorithm) with an explicit span stack in
; PT_SCSEG: 1,024 entries of (row, x1, x2, direction). Recursion is out of the
; question - a package's stack is 512 bytes in LOW_SEG (SPEC.md 20.6) - and
; a per-pixel stack would need four bytes for every pixel of the region.
;
; Each run is emitted to the screen the moment it is found, so the fill draws
; progressively instead of after a silent pause, and the emit costs exactly
; one gfx_hline per run because the runs ARE the changed pixels.
; =============================================================================
%endif   ; PTF_UNDO

; -----------------------------------------------------------------------------
; pt_flood - fill from [pt_ax],[pt_ay] until the colour under it changes
; in:  [pt_ax],[pt_ay] = the seed, [pt_col] = the new colour; gfx lock held
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_flood:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov cx, [pt_ax]
    mov dx, [pt_ay]
    call pt_getpx
    mov [pt_fold], al
    cmp al, [pt_col]
    je .out                         ; already that colour: nothing to do
    cmp word [pt_scseg], 0          ; the tool in hand holds the stack
    je .out                         ; (SPEC.md 42.6.2.1): none, no fill
    call pt_undo_new
    mov al, [pt_col]
    mov [pt_ink], al
    mov word [pt_fsp], 0
    mov byte [pt_fovf], 0
    mov ax, [pt_ay]                 ; examine the seed row downward...
    mov bx, [pt_ax]
    mov cx, bx
    mov dx, 1
    call pt_fpush
    mov ax, [pt_ay]                 ; ...and the row above it upward, which is
    dec ax                          ; what makes the seed row's own run
    mov bx, [pt_ax]                 ; propagate in both directions
    mov cx, bx
    mov dx, -1
    call pt_fpush
.pop:
    call pt_fpop                    ; AX = row, BX = x1, CX = x2, DX = dir
    jc .out
    mov [pt_fy], ax
    mov [pt_fx1], bx
    mov [pt_fx2], cx
    mov [pt_fdy], dx
    call pt_frow
    jmp short .pop
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_frow - examine one row for runs of [pt_fold] overlapping [x1,x2]
; in:  [pt_fy],[pt_fx1],[pt_fx2],[pt_fdy]; gfx lock held
; out: nothing; preserves all registers
;
; Every run found is filled and then pushes its own continuation one row on in
; the same direction, plus a shoulder back the other way for any part of it
; that reaches outside the parent's span - which is how the fill gets around
; obstacles without ever revisiting a filled pixel (a filled pixel is no
; longer [pt_fold], so a redundant pop finds nothing and pushes nothing).
; -----------------------------------------------------------------------------
pt_frow:
    push ax                         ; SPEC.md 42.18: this row, full width - a
    push bx                         ; flood run's extent is not known until it
    push cx                         ; has scanned, and the row is one band
    push dx
    mov bx, [pt_fy]
    mov dx, bx
    xor ax, ax
    mov cx, [pt_cw]
    dec cx
    call pt_imark
    pop dx
    pop cx
    pop bx
    pop ax
    push ax
    push bx
    push cx
    push dx
    push bp
    push es
    mov ax, [pt_fy]
    call pt_rowset                  ; ES = the row's segment...
    mov bp, di                      ; ...and BP its offset
    mov ax, [pt_fx1]
    mov [pt_fx], ax
.scan:
    mov ax, [pt_fx]
    cmp ax, [pt_fx2]
    jg .out
    call pt_fpix                    ; AL = the pixel there
    cmp al, [pt_fold]
    je .found
    inc word [pt_fx]
    jmp short .scan
.found:
    mov ax, [pt_fx]                 ; --- grow left ---
    mov [pt_fl], ax
.left:
    cmp word [pt_fl], 0
    je .lend
    mov ax, [pt_fl]
    dec ax
    call pt_fpix
    cmp al, [pt_fold]
    jne .lend
    dec word [pt_fl]
    jmp short .left
.lend:
    mov ax, [pt_fx]                 ; --- grow right ---
    mov [pt_fr], ax
.right:
    mov ax, [pt_cw]
    dec ax
    cmp [pt_fr], ax
    jae .rend
    mov ax, [pt_fr]
    inc ax
    call pt_fpix
    cmp al, [pt_fold]
    jne .rend
    inc word [pt_fr]
    jmp short .right
.rend:
    mov ax, [pt_fl]                 ; --- fill it, canvas and screen ---
    mov [pt_rx1], ax
    mov ax, [pt_fr]
    mov [pt_rx2], ax
    mov ax, [pt_fy]
    mov [pt_ry1], ax
    mov [pt_ry2], ax
    call pt_rect                    ; pt_rect preserves ES, but it walked other
    mov ax, [pt_fy]                 ; rows through it: re-point at ours
    call pt_rowset
    mov bp, di
    mov ax, [pt_fy]                 ; --- the run's continuation ---
    add ax, [pt_fdy]
    mov bx, [pt_fl]
    mov cx, [pt_fr]
    mov dx, [pt_fdy]
    call pt_fpush
    mov ax, [pt_fl]                 ; --- the left shoulder, going back ---
    cmp ax, [pt_fx1]
    jge .rsh
    mov ax, [pt_fy]
    sub ax, [pt_fdy]
    mov bx, [pt_fl]
    mov cx, [pt_fx1]
    dec cx
    mov dx, [pt_fdy]
    neg dx
    call pt_fpush
.rsh:
    mov ax, [pt_fr]                 ; --- and the right shoulder ---
    cmp ax, [pt_fx2]
    jle .adv
    mov ax, [pt_fy]
    sub ax, [pt_fdy]
    mov bx, [pt_fx2]
    inc bx
    mov cx, [pt_fr]
    mov dx, [pt_fdy]
    neg dx
    call pt_fpush
.adv:
    mov ax, [pt_fr]
    inc ax
    mov [pt_fx], ax
    jmp .scan
.out:
    pop es
    pop bp
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; pt_fpix - the pixel at column AX of the row BP addresses
; in:  AX = x, BP = row offset, ES = PT_CVSEG
; out: AL = colour; clobbers AX, BX, flags
pt_fpix:
%ifndef PT_ONEBIT
    cmp byte [pt_1bpp], 0
    jne .one
    cmp byte [pt_planar], 0
    jne .planar
    mov bx, ax
    shr bx, 1
    add bx, bp
    mov ah, [es:bx]
    test al, 1
    jnz .lo
    shr ah, 1                       ; even x: the high nibble
    shr ah, 1
    shr ah, 1
    shr ah, 1
.lo:
    mov al, ah
    and al, 0x0F
    ret
%endif

    ; --- ONE BIT (SPEC.md 42.23), and it answers a COLOUR like the other two
    ; arms: [pt_fold] is what pt_flood read through pt_getpx, so a 0/1 here
    ; would make every comparison in the scan false and the fill do nothing.
.one:
    push cx
    mov bx, ax
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add bx, bp
    mov cl, al
    and cl, 7
    xor cl, 7
    mov al, [es:bx]
    shr al, cl
    test al, 1
    mov al, CBLACK
    jz .o0
    mov al, CWHITE
.o0:
    pop cx
    ret
%ifndef PT_ONEBIT

    ; --- FOUR PLANES (SPEC.md 42.13). This is the flood fill's inner loop, so
    ; it gathers rather than converts: one bit from each plane, high first.
.planar:
    push cx
    mov bx, ax
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add bx, bp                      ; ES:BX = the byte column, plane 0
    mov cl, al
    and cl, 7
    mov ah, 0x80
    shr ah, cl                      ; AH = this pixel's bit
    mov cx, [pt_bpr]
    add bx, cx
    add bx, cx
    add bx, cx                      ; ...and BX plane 3's byte
    ; UNROLLED, and not for speed - though this being the flood fill's inner
    ; loop it is that too. The counted version kept the plane stride in CX and
    ; the counter in CH, which IS CX's high half: `mov ch, 4` turned a stride
    ; of 60 into 1084 and every plane but the highest was read from an address
    ; the canvas does not own. What the fill saw was three planes of garbage,
    ; so it stopped at boundaries nothing had drawn (SPEC.md 42.13.2).
    xor al, al
    test [es:bx], ah                ; plane 3
    jz .fp3
    inc al
.fp3:
    sub bx, cx
    shl al, 1
    test [es:bx], ah                ; plane 2
    jz .fp2
    inc al
.fp2:
    sub bx, cx
    shl al, 1
    test [es:bx], ah                ; plane 1
    jz .fp1
    inc al
.fp1:
    sub bx, cx
    shl al, 1
    test [es:bx], ah                ; plane 0
    jz .fp0
    inc al
.fp0:
    pop cx
    ret
%endif

; pt_fpush - stack one span; silently drops rows off the canvas, and sets
;            [pt_fovf] instead of overflowing the stack
; in:  AX = row, BX = x1, CX = x2, DX = direction
; out: nothing; preserves all registers
pt_fpush:
    push ax
    push si
    push es
    or ax, ax
    js .out
    cmp ax, [pt_ch]
    jge .out
    cmp bx, cx
    jg .out
    mov si, [pt_fsp]
    cmp si, [pt_fstkmax]            ; RUNTIME, not PT_FSTK_MAX: the claim this
                                    ; runs on may be the 4KB or the 2KB one
    jae .ovf
    inc word [pt_fsp]
    shl si, 1
    shl si, 1
    shl si, 1                       ; eight bytes an entry
    add si, PT_SC_STACK
    push ax
    mov ax, [pt_scseg]
    mov es, ax
    pop ax
    mov [es:si], ax
    mov [es:si+2], bx
    mov [es:si+4], cx
    mov [es:si+6], dx
.out:
    pop es
    pop si
    pop ax
    ret
.ovf:
    mov byte [pt_fovf], 1           ; the region is more complex than the
    jmp short .out                  ; stack: the fill stops short rather than
                                    ; scribbling past it

; pt_fpop - unstack one span
; out: CF=1 empty, else AX = row, BX = x1, CX = x2, DX = direction
;      preserves SI/DI/BP/ES
pt_fpop:
    push si
    push es
    cmp word [pt_fsp], 0
    je .empty
    dec word [pt_fsp]
    mov si, [pt_fsp]
    shl si, 1
    shl si, 1
    shl si, 1
    add si, PT_SC_STACK
    mov ax, [pt_scseg]
    mov es, ax
    mov ax, [es:si]
    mov bx, [es:si+2]
    mov cx, [es:si+4]
    mov dx, [es:si+6]
    clc
    pop es
    pop si
    ret
.empty:
    stc
    pop es
    pop si
    ret

; =============================================================================
; The text tool
;
; Glyphs are written INTO the canvas, at 1x, 2x or 4x, from the ROM font
; pt_font_init copied - so text is pixels like everything else, and saving the
; picture saves the words in it. Set bits are emitted as scaled runs through
; pt_rect, one call per run rather than one per pixel.
; =============================================================================

; -----------------------------------------------------------------------------
; pt_text_place - put the caret where the user pressed
; in:  [pt_ax],[pt_ay]; gfx lock held
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_text_place:
    push ax
    call pt_caret_hide
    call pt_undo_new                ; a text run is ONE undoable operation -
                                    ; and the generation's row snapshots are
                                    ; also what backspace restores from
    mov ax, [pt_ax]
    call pt_clampx
    mov [pt_txtx], ax
    mov [pt_txtx0], ax
    mov ax, [pt_ay]
    call pt_clampy
    mov [pt_txty], ax
    mov byte [pt_txton], 1
    call pt_caret_show
    pop ax
    ret

; pt_text_end - stop a text run (any other tool, Esc, or a repaint)
pt_text_end:
    call pt_caret_hide
    mov byte [pt_txton], 0
    ret

; -----------------------------------------------------------------------------
; pt_caret_show / pt_caret_hide - a 1px bar on the glass, never in the picture
; out: nothing; preserves all registers
;
; Screen-only, so hiding it is a blit of the column it covered. Putting the
; caret in the canvas would mean a stray black column in every saved file.
; -----------------------------------------------------------------------------
pt_caret_show:
    push ax
    push bx
    push cx
    push dx
    cmp byte [pt_txton], 0
    je .out
    cmp byte [pt_careton], 0
    jne .out
    mov ax, [pt_txtx]
    call pt_clampx
    mov [pt_carx], ax
    mov ax, [pt_txty]
    mov [pt_cary], ax
    call pt_fh                      ; AX = glyph height at this scale
    add ax, [pt_cary]
    dec ax
    call pt_clampy
    mov [pt_cary2], ax
    mov byte [pt_careton], 1
    mov al, [pt_col]
    mov [pt_pen], al
    mov ax, [pt_carx]
    mov bx, [pt_cary]
    mov cx, ax
    mov dx, [pt_cary2]
    call pt_sfill
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

pt_caret_hide:
    push ax
    cmp byte [pt_careton], 0
    je .out
    mov byte [pt_careton], 0
    mov ax, [pt_carx]
    mov [pt_rx1], ax
    mov [pt_rx2], ax
    mov ax, [pt_cary]
    mov [pt_ry1], ax
    mov ax, [pt_cary2]
    mov [pt_ry2], ax
    call pt_blit
.out:
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_gfetch - one glyph's eight rows, out of the ROM font into pt_gl8
; in:  AX = its byte offset within [pt_fseg]
; out: pt_gl8 filled; preserves all registers
; -----------------------------------------------------------------------------
pt_gfetch:
    push ax
    push bx
    push si
    push es
    mov si, ax
    mov es, [pt_fseg]
    xor bx, bx
.b:
    mov al, [es:si]
    mov [pt_gl8+bx], al
    inc si
    inc bx
    cmp bx, 8
    jb .b
    pop es
    pop si
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_setscale - set the text scale from a shift count
; in:  AL = 0, 1 or 2
; out: [pt_gsh] = AL and [pt_fscale] = 1/2/4; preserves all registers
;
; The two are one setting in two forms - the shift the glyph loop multiplies
; with, and the digit the strip prints - and they are written together here
; because keeping them apart is exactly how the strip button came to change
; the label without changing the text.
; -----------------------------------------------------------------------------
pt_setscale:
    push ax
    push cx
    mov [pt_gsh], al
    mov cl, al
    mov al, 1
    shl al, cl
    mov [pt_fscale], al
    pop cx
    pop ax
    ret

; pt_fh - the glyph box at the current scale
; out: AX = 8 << shift; preserves all other registers
pt_fh:
    push cx
    mov cl, [pt_gsh]
    mov ax, 8
    shl ax, cl
    pop cx
    ret

; -----------------------------------------------------------------------------
; pt_type - one printable character into the picture
; in:  AL = 32..126; gfx lock held
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_type:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    cmp byte [pt_txton], 0
    je .out
    sub al, 32
    jb .out
    cmp al, 95
    jae .out
    mov [pt_gch], al
    call pt_caret_hide
    call pt_fh
    mov [pt_gbox], ax               ; the glyph's box, both ways
    mov ax, [pt_txtx]
    add ax, [pt_gbox]
    cmp ax, [pt_cw]
    jle .fits
    call pt_crlf                    ; no room on this line: wrap
.fits:
    mov ax, [pt_txty]
    add ax, [pt_gbox]
    cmp ax, [pt_ch]
    jg .done                        ; no room on the canvas at all: stop
    mov ax, [pt_txty]               ; snapshot the cell's rows even if the
    mov dx, ax                      ; glyph is a space: backspace restores
    add dx, [pt_gbox]               ; from the undo image, and an unmarked row
    dec dx                          ; there would hand back a stale one
    call pt_clampy
    push ax
    mov ax, dx
    call pt_clampy
    mov dx, ax
    pop ax
    call pt_umark
    mov al, [pt_col]
    mov [pt_ink], al
    xor bx, bx
    mov bl, [pt_gch]
    mov ax, bx
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, [pt_foff]               ; [pt_gch] counts from the space, and so
                                    ; does the kernel's table (FONT_FIRST)
    call pt_gfetch                  ; ES belongs to the canvas the moment
    mov si, pt_gl8                  ; pt_rect starts drawing, so the glyph
                                    ; comes out of ROM before that, not during
    xor di, di                      ; DI = row
.row:
    mov ah, [si]
    inc si
    mov word [pt_grs], -1
    xor bx, bx                      ; BX = column
    mov cx, 8
.bit:
    shl ah, 1
    jc .one
    cmp word [pt_grs], -1
    je .adv
    call pt_g_flush
    jmp short .adv
.one:
    cmp word [pt_grs], -1
    jne .adv
    mov [pt_grs], bx
.adv:
    inc bx
    loop .bit
    cmp word [pt_grs], -1
    je .next
    call pt_g_flush
.next:
    inc di
    cmp di, 8
    jb .row
    mov ax, [pt_txtx]
    add ax, [pt_gbox]
    mov [pt_txtx], ax
.done:
    call pt_caret_show
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; pt_g_flush - the open run of glyph row DI, scaled, into the picture
; in:  [pt_grs] = first column, BX = the column that ended it, DI = glyph row
; out: [pt_grs] = -1; preserves all registers
pt_g_flush:
    push ax
    push bx
    push cx
    push dx
    mov cl, [pt_gsh]
    mov ax, [pt_grs]
    shl ax, cl
    add ax, [pt_txtx]
    mov [pt_rx1], ax
    mov ax, bx
    shl ax, cl
    add ax, [pt_txtx]
    dec ax
    mov [pt_rx2], ax
    mov ax, di
    shl ax, cl
    add ax, [pt_txty]
    mov [pt_ry1], ax
    mov dx, ax
    mov ax, 1
    shl ax, cl
    add dx, ax
    dec dx
    mov [pt_ry2], dx
    call pt_rect
    mov word [pt_grs], -1
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; pt_crlf - carriage return + line feed for the text tool
; out: nothing; preserves all registers
pt_crlf:
    push ax
    call pt_caret_hide
    mov ax, [pt_txtx0]
    mov [pt_txtx], ax
    call pt_fh
    add ax, [pt_txty]
    mov [pt_txty], ax
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_bs - backspace: step back one cell and white it out
; in:  gfx lock held; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_bs:
    push ax
    cmp byte [pt_txton], 0
    je .out
    call pt_caret_hide
    call pt_fh
    mov [pt_gbox], ax
    mov ax, [pt_txtx]
    sub ax, [pt_gbox]
    cmp ax, [pt_txtx0]
    jl .show                        ; already at the left margin
    mov [pt_txtx], ax
    mov [pt_rx1], ax
    add ax, [pt_gbox]
    dec ax
    mov [pt_rx2], ax
    mov ax, [pt_txty]
    mov [pt_ry1], ax
    add ax, [pt_gbox]
    dec ax
    mov [pt_ry2], ax
    call pt_urestore                ; the pixels the glyph covered, back - not
                                    ; a white hole punched through the picture
.show:
    call pt_caret_show
.out:
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_onkey - W_ONKEY: typing, and the two editing keys
; in:  AL = ascii, AH = scan, SI = window ptr; gfx lock held
; out: nothing; SI kept, AX-DI and ES may be clobbered (a window callback)
; -----------------------------------------------------------------------------
pt_onkey:
    push si                         ; W_ONKEY: SI back, the rest free (and
                                    ; pt_fsx_key, the other caller, banks
                                    ; what it needs itself)
    cmp byte [pt_mode], PT_M_LIVE
    jne .out
    mov [pt_key], ax
    mov bx, si
    call pt_org
    call pt_abdismiss               ; ...and so does any key
    jc .out
    mov ax, [pt_key]
    cmp byte [pt_fbox], 0           ; a size box has the keyboard: it gets the
    je .canvas                      ; digits, not the text tool
    call pt_szkey
    jmp .out
.canvas:
    cmp al, 27
    je .esc
    cmp al, 8
    je .back
%ifdef PTF_CLIP
    cmp ah, 0x53                    ; grey Delete
    je .del
%endif
    cmp al, 13
    je .enter
    ; --- the control codes int 16h hands us for Ctrl+letter ------------------
%ifdef PTF_UNDO
    cmp al, 0x1A                    ; Ctrl+Z
    je .undo
%endif
%ifdef PTF_CLIP
    cmp al, 0x03                    ; Ctrl+C
    je .copy
    cmp al, 0x18                    ; Ctrl+X
    je .cut
    cmp al, 0x16                    ; Ctrl+V
    je .paste
%endif
%ifdef PTF_FSX
    cmp ax, KEY_ALTENTER            ; Alt+Enter, the other unconditional door
    je .full                        ; (SPEC.md 11.2.1.1). Beside Ctrl+F and
                                    ; above the bare letter for the same
                                    ; reason: a chord is not a keystroke the
                                    ; text tool can ever want
    cmp al, 0x06                    ; Ctrl+F
    je .full
    cmp byte [pt_txton], 0          ; ...and the bare F, the tree's fullscreen
    jne .print                      ; key (SPEC.md 11.2.1), whenever the text
    cmp al, 'f'                     ; tool is not taking the keystroke. pt_type
    je .full                        ; drops it in that state anyway, so this
    cmp al, 'F'                     ; costs the canvas nothing it was using
    je .full
%endif
.print:
    cmp al, 32
    jb .out
    cmp al, 126
    ja .out
    call pt_type
    jmp short .out
.esc:
    call pt_text_end
    call pt_sel_drop
    jmp short .out
.enter:
    cmp byte [pt_txton], 0
    je .out
    call pt_crlf
    call pt_caret_show
    jmp short .out
.back:
    cmp byte [pt_txton], 0
    jne .bs
%ifdef PTF_CLIP
.del:
    call pt_sel_clear
    jmp short .out
%else
    jmp short .out                  ; no selection to clear, so a bare
                                    ; Backspace outside a text run does nothing
%endif
.bs:
    call pt_bs
    jmp short .out
    ; --- the same routines the Edit menu calls, so the two doors cannot drift
%ifdef PTF_UNDO
.undo:
    call pt_undo_cmd
    jmp short .out
%endif
%ifdef PTF_CLIP
.copy:
    call pt_cmd_copy
    jmp short .out
.cut:
    call pt_cmd_cut
    jmp short .out
.paste:
    call pt_cmd_paste
    jmp short .out
%endif
%ifdef PTF_FSX
.full:
    call pt_cmd_fs                  ; the View menu's own routine: the two
%endif
.out:                               ; doors onto one command cannot drift
    pop si
    ret

; =============================================================================
; Menus (SPEC.md 12.2)
;
; Three menus, and every item is something that has no natural place among the
; tool icons: whole-document commands, the clipboard, undo, and the two
; modifiers that also have buttons in the strip. Each handler repaints
; whatever it changed, because the kernel does not repaint after a command
; returns.
; =============================================================================

PT_MF_NEW    equ 0                  ; File
PT_MF_OPEN   equ 1
PT_MF_SAVE   equ 2                  ; the format is the VERB, not the extension:
PT_MF_SAVEAS equ 3                  ; each of these four sets [pt_sfmt] and the
PT_MF_SAVEG  equ 4                  ; name's extension follows it (pt_setext)
PT_MF_SAVEAG equ 5
; Edit - counted, so the menu's LENGTH follows the items that are in it and
; OS88_MENU's count cannot drift from pt_it_edit's table (SPEC.md 42.22.1)
%assign PT_MEN 0
%macro PTEITEM 1
%1 equ PT_MEN
%assign PT_MEN PT_MEN + 1
%endmacro
%ifdef PTF_UNDO
    PTEITEM PT_ME_UNDO
%endif
%ifdef PTF_CLIP
    PTEITEM PT_ME_CUT
    PTEITEM PT_ME_COPY
    PTEITEM PT_ME_PASTE
    PTEITEM PT_ME_CLEAR
%endif
PT_ME_N      equ PT_MEN
PT_MD_FILL   equ 0                  ; Draw
PT_MD_F1     equ 1
PT_MD_F2     equ 2
PT_MD_F4     equ 3
PT_MV_FULL   equ 0                  ; View

; -----------------------------------------------------------------------------
; pt_oncmd - AM_ONCMD: run a menu item
; in:  AL = item index, AH = menu index, SI = window ptr, BX = the set;
;      gfx lock held by the caller, UI task
; out: nothing; clobbers AX/BX/CX/DX/DI/ES like any window callback
; -----------------------------------------------------------------------------
pt_oncmd:
    cmp byte [pt_mode], PT_M_LIVE
    jne .out
    mov [pt_key], ax                ; the (menu, item) pair, out of AX's way
    mov bx, si
    call pt_org
    mov ax, [pt_key]
    ; --- ONE TABLE OF HANDLERS, indexed by (menu, item) (apps size pass 2): a
    ; menu's items are a run of pt_mtab starting at pt_mbase[menu], and AL
    ; still holds the item when the handler is reached. No range test: AH is
    ; a menu of THIS set and AL an enabled item of it (SPEC.md 12.2's
    ; AM_ONCMD), which is what the table is built from
    mov bl, ah
    xor bh, bh
    mov bl, [pt_mbase+bx]
    add bl, al
    add bx, bx
    jmp [pt_mtab+bx]
.out:
    ret
%ifdef PTF_GIF
.save_gif:
    mov byte [pt_sfmt], 1
    jmp short .gifchk
%endif
.save_bmp:
    mov byte [pt_sfmt], 0
.save:
    cmp byte [pt_name], 0
    je .saveas                      ; never named: ask, do not guess
    cmp byte [pt_trunc], 0
    je .save_go
    mov word [pt_msgp], pt_s_trunc  ; the file holds more than we loaded: one
    cmp byte [pt_tred], 0           ; click must not throw the rest away - and
    je .tmsg                        ; the two ways that happens are different
    mov word [pt_msgp], pt_s_reduce ; things to be told about (SPEC.md 42.23.6)
.tmsg:
    mov si, [pt_msgp]
    call pt_msg_show
    ret
.save_go:                           ; no toast BEFORE the save: the write is
                                    ; the file widget's to report, and a toast
                                    ; up through it would outrank the bar that
                                    ; says how long is left (SPEC.md 12.8.7).
                                    ; A GIF's encode says itself (pt_gif_out)
    call pt_save                    ; pt_save only SETS its toast: the dialog's
    mov si, [pt_msgp]               ; completion callback is what shows it on the
    or si, si                       ; Save As path, and this path has none
    jz .out
    call pt_msg_show
    ret
.open:
    mov al, FDLG_OPEN
    jmp short .dlg
%ifdef PTF_GIF
.saveas_gif:
    mov byte [pt_sfmt], 1
    call pt_gate_g
    jc .out
    jmp short .saveas
.gifchk:
    call pt_gate_g
    jc .out
    jmp short .save
%endif
.saveas_bmp:
    mov byte [pt_sfmt], 0
.saveas:
    cmp byte [pt_name], 0           ; offer the dialog the name the verb will
    je .askfmt                      ; actually write, extension and all
    call pt_setext
.askfmt:
    mov al, FDLG_SAVE
.dlg:
    mov si, [pt_win]
    jmp pt_dlg                      ; tail call, and NO repaint after it: the
                                    ; dialog is on top of us now (SPEC.md 38)
; --- Edit ------------------------------------------------------------------
; The WHOLE menu is PTF_EDIT's (SPEC.md 42.22.1): Undo, Cut, Copy, Paste and
; Clear are all of it, and Clear clears the SELECTION rather than the canvas -
; so with the marquee gone there is nothing left to put in it.
; The Edit menu's items go straight to the routines the Ctrl keys reach (the
; table below), so the two doors cannot drift.
; --- Draw ------------------------------------------------------------------
.fill:
    xor byte [pt_filled], 1
    jmp pt_draw_strip
.font:
    dec al                          ; item 1/2/3 -> shift 0/1/2 -> scale 1/2/4
    call pt_setscale
    jmp pt_draw_strip
; View's one item is pt_cmd_fs, which does not return until the user leaves
; and repaints on the way out - so, like the dialog above, NO repaint after it

; --- the handler table, by menu ----------------------------------------------
pt_mtab:
PT_MB_FILE  equ ($ - pt_mtab) / 2
    dw pt_new, pt_oncmd.open, pt_oncmd.save_bmp, pt_oncmd.saveas_bmp
%ifdef PTF_GIF
    dw pt_oncmd.save_gif, pt_oncmd.saveas_gif
%endif
PT_MC_FILE  equ ($ - pt_mtab) / 2 - PT_MB_FILE
%ifdef PTF_EDIT
PT_MB_EDIT  equ ($ - pt_mtab) / 2
%ifdef PTF_UNDO
    dw pt_undo_cmd                  ; PT_ME_UNDO
%endif
%ifdef PTF_CLIP
    dw pt_cmd_cut, pt_cmd_copy, pt_cmd_paste, pt_sel_clear
%endif
PT_MC_EDIT  equ ($ - pt_mtab) / 2 - PT_MB_EDIT
%endif
PT_MB_DRAW  equ ($ - pt_mtab) / 2
    dw pt_oncmd.fill, pt_oncmd.font, pt_oncmd.font, pt_oncmd.font
PT_MC_DRAW  equ ($ - pt_mtab) / 2 - PT_MB_DRAW
%ifdef PTF_FSX
PT_MB_VIEW  equ ($ - pt_mtab) / 2
    dw pt_cmd_fs                    ; PT_MV_FULL
PT_MC_VIEW  equ ($ - pt_mtab) / 2 - PT_MB_VIEW
%endif
pt_mbase:                           ; ...and each menu's first entry, in
    db PT_MB_FILE                   ; PTMENU's order
%ifdef PTF_EDIT
    db PT_MB_EDIT
%endif
    db PT_MB_DRAW
%ifdef PTF_FSX
    db PT_MB_VIEW
%endif
    times ($ - pt_mbase) - PT_MN db 0           ; one entry a menu
    times PT_MN - ($ - pt_mbase) db 0

; =============================================================================
; What a smaller machine does without (SPEC.md 42)
;
; `pt_geom` decides once, from int 12h, and nothing can change it later: the
; buffer bases are fixed from the largest canvas the machine can fund, so the
; undo image is always big enough for any canvas `pt_fit` will allow and the
; clipboard's size is a constant. There is deliberately no re-check on load or
; resize - there is nothing that could have changed.
;
; An unavailable command KEEPS its own label, gains "(NoRam)" after it and is
; marked MENU_DIS so the kernel greys it and refuses to select it (SPEC.md
; 12.2). The label still has to say what the command would do, and the greying
; is what says it cannot right now. The command itself still answers with a
; toast, because the keyboard shortcut never goes near a menu - both doors
; have to be closed.
;
; Open is never one of them. The reader needs somewhere to put the file, and
; when there is no undo image it borrows the scratch area's flood-fill stack,
; which is idle during a load: 12KB still opens a small picture, and a file too
; big for it comes back as the file API's own FERR_BIG.
; =============================================================================

; -----------------------------------------------------------------------------
; pt_menufix - relabel the commands this machine cannot run
; out: nothing; preserves all registers
;
; The item tables are ordinary words in our own image, so this is a handful of
; stores; the kernel reads them at draw time, so any point before the first
; paint will do.
; -----------------------------------------------------------------------------
pt_menufix:
    ; BOTH ways, and called whenever a capability moves - not once at startup.
    ; It used to set the disabled labels only, from the entry proc, so a
    ; clipboard or undo image handed back to fund a bigger canvas left the
    ; menu still offering what it could no longer do; and one re-funded later
    ; stayed greyed for the rest of the session. The kernel reads a
    ; menu set LIVE out of the owning segment (SPEC.md 12.2), so a store here
    ; is enough - there is nothing to re-register.
%ifdef PTF_CLIP
    cmp byte [pt_haveclip], 0
    je .noclip
    mov word [pt_it_edit + 2 * PT_ME_CUT], pt_i_cut
    mov word [pt_it_edit + 2 * PT_ME_COPY], pt_i_copy
    mov word [pt_it_edit + 2 * PT_ME_PASTE], pt_i_paste
    jmp short .undo
.noclip:
    mov word [pt_it_edit + 2 * PT_ME_CUT], pt_i_cut2
    mov word [pt_it_edit + 2 * PT_ME_COPY], pt_i_copy2
    mov word [pt_it_edit + 2 * PT_ME_PASTE], pt_i_paste2
%endif
.undo:
    ; The GIF items follow the LZW claim, which is taken per file and so
    ; cannot be tested here - what decides them is whether the heap could
    ; fund PT_LZW_KB at all, which is also what pt_save will ask.
    push ax
    push bx                         ; MEM_AVAIL answers in AX *and* BX, and
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P            ; AX = largest free run, paragraphs
    cmp ax, PT_LZW_KB * 64          ; this routine promises to preserve both
    pop bx
    pop ax
    jb .nogif
%ifdef PTF_GIF
    mov word [pt_it_file + 2 * PT_MF_SAVEG], pt_i_saveg
    mov word [pt_it_file + 2 * PT_MF_SAVEAG], pt_i_saveag
%endif
    jmp short .undo2
.nogif:
%ifdef PTF_GIF
    mov word [pt_it_file + 2 * PT_MF_SAVEG], pt_i_saveg2
    mov word [pt_it_file + 2 * PT_MF_SAVEAG], pt_i_saveag2
%endif
.undo2:
%ifdef PTF_UNDO
    cmp byte [pt_haveundo], 0
    je .noundo
    mov word [pt_it_edit + 2 * PT_ME_UNDO], pt_i_undo
    clc
    ret
.noundo:
    mov word [pt_it_edit + 2 * PT_ME_UNDO], pt_i_undo2
%endif
    clc                             ; THE FLAGS ARE NOT THIS ROUTINE'S TO
                                    ; LEAK. It ends on a `cmp` against
                                    ; PT_LZW_KB, and with the GIF and undo
                                    ; blocks compiled out that compare IS the
                                    ; last thing it does - so a tight machine
                                    ; returned CF = 1 from a routine whose
                                    ; contract is "preserves all registers"
                                    ; (SPEC.md 42.6.4)
    ret

; -----------------------------------------------------------------------------
; pt_gate_u / pt_gate_c - is undo / the clipboard funded on this machine?
; out: CF=0 go ahead; CF=1 and the toast is already up; preserves all registers
;
; Two doors rather than one taking AL (apps size pass 2): every caller named its
; feature with a constant, and the push/mov/pop around each call cost more than
; the second entry does.
; -----------------------------------------------------------------------------
%ifdef PTF_GATE
%ifdef PTF_UNDO
pt_gate_u:
    push si
    mov si, pt_s_nu
    cmp byte [pt_haveundo], 0
    jmp short pt_gate_c.test
%endif
pt_gate_c:
    push si
%ifdef PTF_CLIP
    mov si, pt_s_nc
    cmp byte [pt_haveclip], 0
    jne .test
    ; ASK AGAIN, HERE. Whether a clipboard was funded is a fact about the heap
    ; at the moment somebody asked, and the moments Paint asked are startup and
    ; the tail of a resize - both of them the busiest instants in the app's
    ; life, with a second canvas or an undo image live. THIS is the moment the
    ; user wants one, and by now another program may have quit or Paint's own
    ; canvas may have shrunk. Without it a single crowded instant disabled Copy
    ; and Paste for the rest of the session, and what the user sees is a Paint
    ; holding 174KB of claims that says it has no RAM for four more.
    call pt_alloc_clip
    cmp byte [pt_haveclip], 0
%endif
.test:
    jne .ok
    call pt_msg_show
    pop si
    stc
    ret
.ok:
    pop si
    clc
    ret

; pt_gate_g - could the GIF encoder's tables be funded? The question
; pt_menufix greys the two GIF items on and pt_save's own claim answers,
; asked BEFORE the dialog. Until apps size pass 2 the GIF verbs asked
; pt_gate_c - the CLIPBOARD's question, a leftover from when the encoder lived
; in the clipboard's memory - so a heap with no room for either refused a GIF
; save with "No RAM for clipboard", and one with 4KB but not 16KB let it
; through to fail later.
%ifdef PTF_GIF
pt_gate_g:
    push si
    mov si, pt_s_ng
    push ax
    push bx                         ; MEM_AVAIL answers in AX and BX
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P            ; AX = largest free run, paragraphs
    cmp ax, PT_LZW_KB * 64
    sbb ax, ax
    inc ax                          ; ZF = 1 exactly when the tables cannot fit
    pop bx
    pop ax
    jmp short pt_gate_c.test
%endif
%endif   ; PTF_GATE

; -----------------------------------------------------------------------------
; pt_cmd_copy / pt_cmd_cut / pt_cmd_paste - the gated Edit commands
; in:  gfx lock held; out: nothing; preserves all registers
;
; One routine per command, reached by BOTH the menu item and the Ctrl key, so
; the gate cannot be present on one path and missing on the other.
; -----------------------------------------------------------------------------
%ifdef PTF_CLIP
pt_cmd_copy:
    call pt_gate_c
    jc .out
    jmp pt_copy
.out:
    ret

pt_cmd_cut:
    call pt_gate_c
    jc .out
    call pt_copy
    jmp pt_sel_clear
.out:
    ret

pt_cmd_paste:
    call pt_gate_c
    jc .out
    jmp pt_paste
.out:
    ret
%endif   ; PTF_CLIP

; -----------------------------------------------------------------------------
; pt_undo_cmd - Undo, or Redo: the same exchange either way (Ctrl+Z, Edit menu)
; in:  gfx lock held; out: nothing; preserves all registers
%ifdef PTF_UNDO
; -----------------------------------------------------------------------------
pt_undo_cmd:
    call pt_gate_u
    jc .out
    call pt_text_end                ; Ctrl+Z lands mid-sentence otherwise, and
                                    ; the caret would be left on a picture that
                                    ; no longer has the text under it
    call pt_marq_hide
    call pt_undo_swap
    call pt_marq
.out:
    ret
%else
; -----------------------------------------------------------------------------
; The undo family's stubs (SPEC.md 42.22.1) - see the selection family's note.
; pt_undo_new alone has seven callers, one at the head of every operation that
; can be undone, and they are the drawing paths rather than a menu.
; -----------------------------------------------------------------------------
pt_undo_new:
pt_umark:
pt_umark_b:
pt_umark_chord:
pt_ublocks:
pt_alloc_undo:
pt_free_undo:
pt_urestore:                        ; ...and this one is behaviour-identical:
                                    ; it already answered `nothing to uncover`
                                    ; on any machine whose undo claim refused
    ret
%endif   ; PTF_UNDO

; -----------------------------------------------------------------------------
; pt_new - a blank picture, undoably
; in:  gfx lock held; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_new:
    push ax
    push dx
    call pt_text_end
    call pt_sel_drop
    call pt_undo_new
    xor ax, ax                      ; the whole old picture into the undo
    mov dx, [pt_ch]                 ; image, so New itself can be undone
    dec dx
    call pt_umark
    mov al, CWHITE
    call pt_wipe
    mov byte [pt_dirty], 0          ; SPEC.md 42.16: what New leaves is blank,
    call pt_blit_all                ; so there is nothing to ask about on the
    pop dx                          ; way out. pt_wipe cannot do this - a
    pop ax                          ; RESIZE wipes too, and that must not
    ret                             ; forget a picture somebody drew

; -----------------------------------------------------------------------------
; pt_track - has the window been resized under us? then resize the canvas
; in:  [pt_contw]/[pt_conth] from pt_org; gfx lock held
; out: the canvas matches the content (or is as close as memory allows);
;      preserves all registers
;
; There is no resize callback in the window ABI (SPEC.md 11.1): ui_grow
; rewrites W_W/W_H and repaints, and a resizable window's paint proc is
; required to lay out from the live record. So this runs at the top of every
; W_PAINT, and a drag of the grow box arrives here as a content size that no
; longer matches the picture.
;
; **THE CONTENT IS NOT ALWAYS SOMEBODY ASKING FOR A BIGGER PICTURE**
; (SPEC.md 42.20). Since 11.94.5 the kernel rounds a window's content width UP
; to a multiple of 8, and PT_CV_X is 48, so a canvas whose width is not a
; multiple of 8 gets a content area 1..7 columns wider than it asked for. Read
; as a resize, those columns become DOCUMENT: open a 466-wide picture, save it,
; and the file is 472 wide with six columns of white welded to its edge, which
; nothing warns about because they are the colour a blank canvas already is.
;
; So the content this canvas is ENTITLED to is computed first, and a content
; area equal to it is our own sizing coming back rather than a hand on the
; grow box.
; -----------------------------------------------------------------------------
pt_track:
    push ax
    push bx
    push cx
    push dx
    xor bx, bx                      ; BX = "the width is our own snap coming
    mov ax, [pt_cw]                 ; back", banked because the HEIGHT may
    add ax, PT_CV_X                 ; still have moved (SPEC.md 42.20). What
    add ax, 7                       ; THIS canvas asks for, rounded the way
    and ax, 0xFFF8                  ; SPEC.md 11.94.5 rounds it...
    cmp ax, [pt_contw]
    jne .follow
    inc bx
    mov ax, [pt_ch]                 ; ...and the height, which nothing snaps,
    add ax, PT_STRIP_H + 1          ; so it is exact
    cmp ax, [pt_conth]
    je .out                         ; nobody resized us. pt_fsbed already fills
                                    ; the band the canvas leaves to its right
                                    ; and pt_stripset already puts the strip at
                                    ; the CONTENT's bottom rather than one row
                                    ; under the canvas - both of them for
                                    ; 42.7's fullscreen surface, where the two
                                    ; are 67 rows apart, so a canvas smaller
                                    ; than its content is an old state here and
                                    ; not a new one
.follow:
    mov ax, [pt_cw]                 ; ...AND THE TEST IS PER AXIS, because a
    or bx, bx                       ; drag can move ONE (SPEC.md 42.20). Taking
    jnz .havew                      ; the width from the content whenever the
    mov ax, [pt_contw]              ; HEIGHT moved handed the padding back as
    sub ax, PT_CV_X                 ; document by the other door: drag the grow
.havew:                             ; box down on a 466-wide picture and it is
    mov dx, [pt_conth]              ; 472 in the file, six white columns welded
    sub dx, PT_STRIP_H + 1          ; on, which is the very thing the entitled
    call pt_setsize                 ; width above was computed to prevent. The
                                    ; height needs no such test: nothing snaps
                                    ; it, so the content's answer is exact
    jnc .out
    cmp byte [pt_fs], 0             ; full screen: the record is not what this
    jne .fsonly                     ; lays out from (pt_org answers the screen,
                                    ; SPEC.md 42.7) and it still holds the
                                    ; windowed size to come back TO, so a
                                    ; refusal owes the toast and nothing else.
                                    ; pt_fsx_main squares the frame on the way
                                    ; out, after [pt_fs] is clear and from
                                    ; outside a paint proc, which is where
                                    ; pt_wfix is legal
    call pt_wfix                    ; the frame follows the canvas, not the drag
    call pt_org                     ; ...AND THE REST OF THIS PAINT LAYS OUT AT
                                    ; THE NEW SIZE. pt_org ran before pt_track
                                    ; and pt_wfix has just rewritten W_W/W_H
                                    ; under it, so [pt_contw] and everything
                                    ; derived from it - the strip's bed, its
                                    ; right-hand controls, [pt_stripy] - were
                                    ; the size the window used to be. Under
                                    ; WF_OWNBG the kernel fills nothing, so the
                                    ; band between the two widths held the
                                    ; DESKTOP until some later whole repaint
                                    ; covered it (SPEC.md 42.9)
    mov al, 1
    cmp byte [pt_szchg], 0
    je .say
    xor al, al                      ; the canvas DID move, so the frame just
.say:                               ; followed it - and that is the answer,
    mov [pt_apsay], al              ; without a notice contradicting it
    mov byte [pt_apend], 1          ; and the toast goes up at the END of this
                                    ; paint, not here: the frame ui_grow already
                                    ; drew is the wrong size, so one repaint is
                                    ; owed, and a toast drawn before it would be
                                    ; wiped by it (SPEC.md 42)
    jmp short .out
.fsonly:
    mov byte [pt_apsay], 1          ; 2 = "the frame is already what it is
    mov byte [pt_apend], 2          ; going to be": say so, redraw nothing
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_setsize - adopt a canvas size, or refuse it to save the artwork
; in:  AX = wanted width, DX = wanted height (unclamped, may be negative)
; out: CF=1 if a shrink was refused on either axis, [pt_szchg] = 1 if the canvas
;      actually changed; preserves all registers
;
; The one place a size is COMMITTED, whichever way it was asked for: the grow
; box, the Apply button, or Enter in a size box. Deciding it is pt_sizeask's
; job, because the kernel asks that question a step earlier now.
; -----------------------------------------------------------------------------
; pt_sizeask - what canvas size will we take, given this one was asked for?
; in:  AX = wanted width, DX = wanted height (unclamped, may be negative)
; out: AX/DX = the size we will accept, [pt_kept] = 1 if an axis was held back
;      to save artwork; preserves every other register
;
; Clamps to the screen, then to what memory will fund, then to what the
; picture will stand to lose. It decides and commits nothing, which is what
; lets OSAPI_WM_ONSIZE (SPEC.md 11.1) run it before the kernel has drawn a
; frame at either size - the answer and the commit used to be the same
; routine, and that is the whole reason a refused drag needed a second
; repaint to undo.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; pt_shrinkw - the narrowest width that loses no ink (SPEC.md 42.17)
; in:  AX = a width that DOES lose ink; [pt_cw] = the current one, which by
;      definition does not
; out: AX = the smallest width that loses none; preserves every other register
;
; A BINARY SEARCH OVER pt_lose_w, which is the whole implementation. The
; predicate is monotone - dropping fewer columns can never lose more ink - and
; both ends are known before it starts, so nine iterations of the scanner that
; already exists find the boundary exactly, in both storage formats, with no
; second scanner to write and keep right.
;
; 42.15's inked bounds would be exact and free and are NOT usable here:
; the table is marked after any stroke, which is exactly when a shrink has
; something to lose.
; -----------------------------------------------------------------------------
pt_shrinkw:
    push bx
    push cx
    mov bx, ax                      ; BX = lo, known to LOSE
    mov cx, [pt_cw]                 ; CX = hi, known to be SAFE
.step:
    mov ax, cx
    sub ax, bx
    cmp ax, 1
    jbe .done                       ; adjacent: hi is the answer
    mov ax, bx
    add ax, cx
    shr ax, 1                       ; the midpoint, and no overflow: both are
    call pt_lose_w                  ; canvas widths
    jc .lo
    mov cx, ax                      ; safe: the answer is at or below it
    jmp short .step
.lo:
    mov bx, ax                      ; loses: the answer is above it
    jmp short .step
.done:
    mov ax, cx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_shrinkh - the same for the height (SPEC.md 42.17)
; in:  AX = the width that will survive, DX = a height that DOES lose ink
; out: DX = the shortest height that loses none; preserves every other register
; -----------------------------------------------------------------------------
pt_shrinkh:
    push bx
    push cx
    mov bx, dx                      ; BX = lo, known to LOSE
    mov cx, [pt_ch]                 ; CX = hi, known to be SAFE
.step:
    mov dx, cx
    sub dx, bx
    cmp dx, 1
    jbe .done
    mov dx, bx
    add dx, cx
    shr dx, 1
    call pt_lose_h                  ; AX is still the surviving width, which is
    jc .lo                          ; what this predicate is asked against
    mov cx, dx
    jmp short .step
.lo:
    mov bx, dx
    jmp short .step
.done:
    mov dx, cx
    pop cx
    pop bx
    ret

pt_sizeask:
    push bx
    push cx
    call pt_growmax                 ; what a NEW canvas claim could fund right
                                    ; now - the bound on a GROW, since
                                    ; pt_resize re-claims (the block we hold
                                    ; is [pt_smaxp], and pt_fit takes either)
    cmp ax, PT_CW_MIN               ; signed: a tiny window makes this negative
    jge .w_ok
    mov ax, PT_CW_MIN
.w_ok:
    cmp ax, [pt_cwmax]
    jle .w_cap
    mov ax, [pt_cwmax]
.w_cap:
    ; The height floor is PT_CH_MIN - the smallest window the KERNEL will
    ; make - and nothing else. It used to be PT_SZ_END, "tall enough to still
    ; show the size boxes", and SPEC.md 42.9 is the removal: a control's
    ; convenience was setting the minimum size of a PICTURE, so every image
    ; under 128 rows opened at the wrong size on every adapter, with a white
    ; band under it that was not in the file.
    cmp dx, PT_CH_MIN               ; signed: a tiny window makes this negative
    jge .h_ok
    mov dx, PT_CH_MIN
.h_ok:
    cmp dx, [pt_chmax]
    jle .h_cap
    mov dx, [pt_chmax]
.h_cap:
    mov [pt_reqw], ax               ; what was asked for, before memory has
    mov [pt_reqh], dx               ; its say
    call pt_fit                     ; what memory will actually fund
    mov byte [pt_szmem], 0          ; ...and whether that is what bound it
    cmp ax, [pt_reqw]
    jb .ramcut
    cmp dx, [pt_reqh]
    jae .nocut
.ramcut:
    mov byte [pt_szmem], 1
.nocut:
    ; --- and what the picture will stand to lose ----------------------------
    ; A shrink that would throw away ink is refused per axis: the other axis
    ; still moves, so widening while shortening does the half that is safe.
    mov byte [pt_kept], 0
    mov byte [pt_pinw], 0
    mov byte [pt_pinh], 0
    cmp ax, [pt_cw]
    jae .w_ok2                      ; growing (or level): nothing to lose
    call pt_lose_w
    jnc .w_ok2
    call pt_shrinkw                 ; SPEC.md 42.17: as far as it CAN go, not
    mov byte [pt_kept], 1           ; back where it started
    mov byte [pt_pinw], 1
    mov byte [pt_szmem], 0          ; ink, not memory, is why THIS axis held
.w_ok2:
    cmp dx, [pt_ch]
    jae .h_ok2
    call pt_lose_h                  ; against the width we just settled on
    jnc .h_ok2
    call pt_shrinkh
    mov byte [pt_kept], 1
    mov byte [pt_pinh], 1
    mov byte [pt_szmem], 0
.h_ok2:
    ; --- and it has to FIT again ------------------------------------------
    ; The guards above put an axis back to a size pt_fit had already ruled
    ; out, so the pair may no longer be one memory can fund - and pt_resize
    ; would then discover that, fail its claim and re-fit blindly, cropping
    ; the very rows the guard just saved. Re-fit with the held axis pinned so
    ; the other one gives instead, and never below what we already have, which
    ; is fundable by definition. That makes typing 600 into the width box on a
    ; machine that cannot fund it a partial grow, not a wipe.
    cmp byte [pt_kept], 0
    je .out
    call pt_paras                   ; CX = paragraphs the pair now needs
    cmp cx, [pt_smaxp]
    jbe .out
    cmp cx, [pt_growp]
    jbe .out
    call pt_fit
    cmp ax, [pt_cw]
    jae .w_ok3
    mov ax, [pt_cw]
.w_ok3:
    cmp dx, [pt_ch]
    jae .out
    mov dx, [pt_ch]
.out:
    mov byte [pt_pinw], 0
    mov byte [pt_pinh], 0
    ; A grow memory would not fund is a refusal too. [pt_kept] used to mean
    ; "ink held an axis back" alone, so a size memory simply could not reach
    ; either said nothing at all or - through a [pt_szmem] left over from the
    ; last commit - borrowed the crop toast and blamed the artwork.
    cmp byte [pt_szmem], 0
    je .askdone
    cmp ax, [pt_cw]
    jne .askdone
    cmp dx, [pt_ch]
    jne .askdone
    mov byte [pt_kept], 1           ; nothing moved, and memory is why
.askdone:
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_onsize - the resize negotiator the kernel calls before it commits a drag
; in:  SI = our window, CX = proposed frame width, DX = proposed frame height;
;      gfx lock held, nothing drawn yet
; out: CX/DX = the frame size we will take; preserves every other register
; -----------------------------------------------------------------------------
pt_onsize:
    push ax
    push bx
    push dx
    push cx                         ; THE CEILINGS FIRST, OFF THE DISPLAY THE
    push dx                         ; KERNEL IS SIZING US FOR (SPEC.md 42.9.2):
    push si                         ; a landing on another card asks HERE,
    mov bx, si                      ; before pt_onresize re-reads the adapter,
    call pt_screen                  ; and OSAPI_WM_DISPLAY answers the card the
    pop si                          ; landing latched. Without it [pt_chmax]
    pop dx                          ; was the card we LEFT, so a WF_KEEPH
    pop cx                          ; Paint took each display's height on the
                                    ; next one - 300 rows on the CGA, 200 on
                                    ; the Hercules
    cmp byte [pt_mode], PT_M_LIVE   ; a notice window has no canvas to resize
    jne .fixed
    mov ax, cx
    sub ax, PT_CHROME_W             ; the canvas the proposal implies
    sub dx, PT_CHROME_H
    call pt_sizeask
    ; --- is a notice owed? ONLY if nothing at all moved ---------------------
    ; The guards are per axis, so a drag that narrows the window and refuses
    ; to shorten it is a drag that was largely honoured - and a toast reading
    ; "Would crop artwork" on top of a window that visibly just got smaller
    ; says the opposite of what happened. The unshrunk axis is its own
    ; explanation; the toast is for the case where the drag did nothing.
    xor bl, bl
    cmp byte [pt_kept], 0
    je .sized
    cmp ax, [pt_cw]
    jne .sized
    cmp dx, [pt_ch]
    jne .sized
    mov bl, 1
.sized:
    add ax, PT_CHROME_W             ; ...and the frame the answer implies
    mov cx, ax
    add dx, PT_CHROME_H
    mov [pt_wanth], dx
    mov [pt_apsay], bl
    or bl, bl
    jz .out
    mov byte [pt_apend], 2          ; refused outright: the toast is owed, but
    jmp short .out                  ; not the repaint that used to undo the
.fixed:                             ; frame - there is nothing to undo now
    mov cx, [pt_cw]
    add cx, PT_CHROME_W
    mov ax, [pt_ch]
    add ax, PT_CHROME_H
    mov [pt_wanth], ax
.out:
    pop dx
    mov dx, [pt_wanth]
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_szsi - SI = the toast that explains the last refused resize
; out: SI; clobbers flags and nothing else
; -----------------------------------------------------------------------------
pt_szsi:
    mov si, pt_s_crop
    cmp byte [pt_szmem], 0
    je .out
    mov si, pt_s_noram              ; refused for want of memory, not ink
.out:
    ret

pt_setsize:
    push ax
    push bx
    push cx
    push dx
    mov byte [pt_szchg], 0
    call pt_sizeask                 ; AX/DX = the size we will take, and
                                    ; [pt_szmem] = whether memory bound it
    cmp ax, [pt_cw]
    jne .go
    cmp dx, [pt_ch]
    je .done                        ; nothing moved; [pt_kept] says whether
.go:                                ; that was a refusal
    call pt_resize
    jc .noram                       ; no staging room: the canvas is untouched
    call pt_stripset                ; a canvas memory would not fund leaves the
                                    ; strip where the canvas ends, not where
                                    ; the window ends - pt_org ran before this
    mov byte [pt_szchg], 1
    jmp short .done
.noram:
    mov byte [pt_kept], 1           ; refused, and for a different reason than
    mov byte [pt_szmem], 1          ; cropping - the toast says which
.done:
    pop dx
    pop cx
    pop bx
    pop ax
    cmp byte [pt_kept], 0
    je .clc
    stc
    ret
.clc:
    clc
    ret

; -----------------------------------------------------------------------------
; pt_mstep - move a granule-normalised (segment, offset) pair one row along
; in:  BX -> the pair, segment word first; CX = the stride to step by;
;      [pt_cvup] = 1 to walk UP the file, 0 to walk down
; out: the pair updated; AX and DX clobbered, everything else preserved
;
; The offset is kept 0..127 and the 128-byte GRANULES it carried go into the
; segment, which is an `and 127` and an ARITHMETIC `sar 4` masked to eight
; paragraphs - arithmetic because a step down borrows, and a logical shift
; would send the segment 4,095 paragraphs UP the arena instead of one down;
; eight because on kern_mega only a multiple of 8 paragraphs is a segment
; (KERN-MEGA-PLAN 3.1). It was one paragraph, which faulted a resize there.
;
; REAL MODE ONLY. A selector's segment is not a number, so pt_cvmove does
; not walk one at all under kern_mega's protected mode (its .pmrow); here bit
; 2 is never set - a claim is 512-byte aligned and a granule is eight
; paragraphs - and the test that used to sit here for it is gone. The small
; arm (APP_SMALL) keeps it: its canvas fits 64KB, so a selector walked flat
; is right there, and that is fewer bytes than .pmrow.
; -----------------------------------------------------------------------------
pt_mstep:
    push cx
    mov ax, [bx+2]
    cmp byte [pt_cvup], 0
    je .up
    sub ax, cx                      ; [pt_cvup]: the destination is ABOVE the
    jmp short .norm                 ; source, so the walk starts at the TOP row
.up:                                ; - the highest address of all - and comes
    add ax, cx                      ; DOWN the file from there
.norm:
%ifdef APP_SMALL
    mov [bx+2], ax
    test byte [bx], 4
    jnz .out                        ; the small arm: a selector is flat
%endif
    mov dx, ax
    and ax, 127
    mov [bx+2], ax
    mov cl, 4
    sar dx, cl
    and dl, 0xF8
    add [bx], dx
%ifdef APP_SMALL
.out:
%endif
    pop cx
    ret

; -----------------------------------------------------------------------------
; pt_cvrow - carry one row from [pt_msseg]:[pt_msoff] to [pt_mdseg]:[pt_mdoff]
; in:  the two pairs, [pt_rpn] planes of [pt_rpb] bytes, [pt_rpso]/[pt_rpdo] the
;      step from one plane to the next at each end, [pt_cvup] the direction
; out: nothing; preserves all registers
;
; FOUR PLANES ARE FOUR MOVES, NOT ONE (SPEC.md 42.13.2). A packed row is a run
; of nibbles, so its first N bytes ARE its leftmost columns and one rep movsw
; carries them across at any width. A planar row is four plane-runs of [pt_bpr]
; bytes end to end, and a width change moves every one of the three boundaries
; inside it - so the same single move lands old plane 1 where new plane 0's tail
; belongs, old plane 2 inside plane 1, and the picture comes back as vertical
; bands of the wrong colour. Each plane is carried on its own, from its own
; offset to its own.
;
; **THE PLANES REVERSE WITH THE ROWS.** Moving UP the file, plane 0's
; destination can be where plane 1's source still is, so the last plane goes
; first - the row order's argument one level down, and the reason [pt_cvup] is
; one flag read in three places rather than three separate decisions.
; -----------------------------------------------------------------------------
pt_cvrow:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    push es
    ; --- EVERYTHING THE MOVE NEEDS, READ ONCE (SPEC.md 42.19.2). DS becomes
    ; the source's below and nothing in this module is reachable through it
    ; again, so the whole plane walk has to be in registers by then.
    mov al, [pt_rpn]
    xor ah, ah
    mov bp, ax                      ; BP = planes still to move
    mov ax, [pt_rpb]                ; AX = bytes in one plane
    mov bx, [pt_rpso]
    sub bx, ax                      ; BX = source bytes from one plane's end to
    mov dx, [pt_rpdo]               ; the next one's start...
    sub dx, ax                      ; ...and the same at the destination, so a
    mov si, [pt_msoff]              ; plane costs one add rather than two
    mov di, [pt_mdoff]              ; offsets stored, reloaded and re-added
    cmp byte [pt_cvup], 0
    je .segs
    ; --- going UP, so the LAST plane goes first and each move runs backwards
    dec bx                          ; a backward move stops one byte BELOW the
    dec dx                          ; region it moved, so each gap is shorter
    cmp bp, 1
    je .u0
    mov cx, [pt_rpso]               ; three planes in, by adds because the 8086
    add si, cx                      ; shifts by one or by CL and this is neither
    add si, cx
    add si, cx
    mov cx, [pt_rpdo]
    add di, cx
    add di, cx
    add di, cx
.u0:
    add si, ax                      ; ...and each pointer at its LAST byte
    dec si
    add di, ax
    dec di
.segs:
    mov cx, [pt_mdseg]
    mov es, cx
    mov cx, [pt_msseg]              ; the last read through our own DS
    cmp byte [pt_cvup], 0
    mov ds, cx                      ; (neither mov writes a flag, so the cmp
    jne .bwd                        ; above still decides at the jump)

    ; A STRIDE IS A MULTIPLE OF FOUR AND A PLANE ROW IS A QUARTER OF ONE, so
    ; the packed move is always an even number of bytes and the planar one
    ; usually is not - 466 pixels is a 236-byte stride and a 59-byte plane.
    ; `rep movsw` then carried 58 of them and the picture lost its last byte
    ; COLUMN, which on a dithered ground is a thin stripe nobody reads as a
    ; missing byte. MOVS does not touch the flags, so the carry `shr` left is
    ; still there to test.
.fwd:
    mov cx, ax
    shr cx, 1                       ; ...and CF is the ODD byte
    rep movsw
    jnc .f1
    movsb
.f1:
    add si, bx                      ; rep movs left both pointers just past the
    add di, dx                      ; plane, so the next one is one add away
    dec bp
    jnz .fwd
    jmp short .out
.bwd:
    std
.bwl:
    mov cx, ax
    shr cx, 1
    jnc .b1
    movsb                           ; the odd byte, which backwards is the FIRST
.b1:
    dec si                          ; a word is named by its LOW byte, one below
    dec di                          ; the byte the movsb left us on
    rep movsw
    sub si, bx
    sub di, dx
    dec bp
    jnz .bwl
    cld                             ; DF is the caller's, and every string op in
                                    ; this program but that one wants it clear
.out:
    pop es
    pop ds
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_cvmove - carry the picture out of the OLD layout into the new one
; in:  [pt_osrc]/[pt_och]/[pt_ostride] name where the rows are NOW (pt_orowset's
;      three inputs); [pt_ch]/[pt_stride] and the row tables name where they go;
;      [pt_cvup] = 1 when the destination is ABOVE the source in the same block
; out: min(och,ch) rows carried, min(ostride,stride) bytes of each;
;      preserves all registers
;
; **THE ROW ADDRESSES ARE WALKED, NOT COMPUTED.** This called pt_orowset and
; pt_rowset once per PLANE per row - 1,120 pairs on a 280-row planar canvas -
; and each of those is a 16-bit MUL and a 32-bit shift down to a paragraph.
; Measured on MartyPC at 4.77MHz, the copy took 386 ms to move 42,560 bytes and
; the same 386 ms to move 62,720: ~1,645 cycles a plane-row against ~475 of
; `rep movsw`, so seven cycles in ten were the addressing and none of those ten
; moved with the picture. Consecutive rows are a fixed stride apart in the file,
; so each end is one subtraction from the row before (pt_mstep) and the two
; calls happen ONCE.
; -----------------------------------------------------------------------------
pt_cvmove:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov bp, [pt_och]                ; BP = rows to carry
    cmp bp, [pt_ch]
    jbe .rows
    mov bp, [pt_ch]
.rows:
    or bp, bp
    jz .out
    mov dx, [pt_ostride]            ; DX = bytes a row can carry
    cmp dx, [pt_stride]
    jbe .bytes
    mov dx, [pt_stride]
.bytes:
    mov byte [pt_rpn], 1            ; planes to move...
    mov [pt_rpb], dx                ; ...bytes each...
    mov ax, [pt_ostride]
    mov [pt_rpso], ax               ; ...the step between them at the source...
    mov ax, [pt_stride]
    mov [pt_rpdo], ax               ; ...and at the destination
%ifndef PT_ONEBIT
    cmp byte [pt_planar], 0
    je .prep
    mov byte [pt_rpn], 4
    shr word [pt_rpb], 1
    shr word [pt_rpb], 1
    shr word [pt_rpso], 1
    shr word [pt_rpso], 1
    shr word [pt_rpdo], 1
    shr word [pt_rpdo], 1
.prep:
%endif
    ; WHICHEVER END OF THE PICTURE HAS THE HIGHEST DESTINATION GOES FIRST, so
    ; that a row is never written over a row still to be read. Row 0 is the
    ; LAST row in the file (SPEC.md 42), so it has the highest address of any
    ; of them: moving the picture UP, row 0 leads and the walk comes down the
    ; file; moving it DOWN, the bottom row leads and the walk goes up. Getting
    ; this the wrong way round is not subtle in its effect and is completely
    ; invisible in its cause - the copy-back's source used to be a separate
    ; buffer, where every order is safe, so the first in-place build wiped the
    ; picture from about the middle down and blamed the wipe.
    xor si, si                      ; SI = the row the walk STARTS at
    cmp byte [pt_cvup], 0
    jne .from
    mov si, bp
    dec si
.from:
    mov ax, si
    call pt_orowset                 ; where that row is now...
    mov ax, [pt_orseg]
    mov [pt_msseg], ax
    mov [pt_msoff], di
    mov ax, si
    call pt_rowset                  ; ...and where it goes. THE ONLY TWO of
    mov [pt_mdseg], es              ; these in the whole move
    mov [pt_mdoff], di
    mov ax, es                      ; ...and onto the GRANULES unless it is a
    test al, 4                      ; selector (kern_mega: .pmrow below, which
%ifndef APP_SMALL                   ; walks no arithmetic at all; the small
    jnz .pmrow                      ; arm's canvas fits 64KB, so pt_mstep's
%else                               ; flat arm serves it). A canvas
    jnz .row
%endif
    mov ax, di                      ; that fits a segment is laid out flat
                                    ; (pt_layout), and pt_mstep's signed step
                                    ; wants an offset
    and di, 127                     ; under 128 to start from
    mov [pt_mdoff], di
    mov cl, 4
    shr ax, cl
    and al, 0xF8
    add [pt_mdseg], ax
.row:
    call pt_cvrow
    dec bp
    jz .out
    mov bx, pt_msseg                ; one row along the file at each end, each
    mov cx, [pt_ostride]            ; by the stride THAT end is laid out with
    call pt_mstep
    mov bx, pt_mdseg
    mov cx, [pt_stride]
    call pt_mstep
    jmp short .row
%ifndef APP_SMALL

    ; --- KERN_MEGA'S PROTECTED MODE (KERN-MEGA-MEMORY-PLAN MC7): a segment
    ; is a selector, so there is no granule to step into and every row is
    ; looked up instead - the destination's out of the row table, the
    ; source's out of pt_orowset, whose windows are pt_layout's. It costs a
    ; kernel call a row on a machine that is a 286 at the least, and the
    ; real-mode walk above is untouched by it.
.pmrow:
    call pt_cvrow
    dec bp
    jz .out
    cmp byte [pt_cvup], 0
    je .pmup
    inc si                          ; the walk comes DOWN the file: row 0 led
    jmp short .pmnext
.pmup:
    dec si                          ; ...or goes up it from the bottom row
.pmnext:
    mov ax, si
    call pt_orowset
    mov ax, [pt_orseg]
    mov [pt_msseg], ax
    mov [pt_msoff], di
    mov ax, si
    call pt_rowset
    mov [pt_mdseg], es
    mov [pt_mdoff], di
    jmp short .pmrow
%endif
.out:
    jmp pt_ld_8

; -----------------------------------------------------------------------------
; pt_cvwipe - white out what a resize EXPOSED, and nothing else
; in:  [pt_kw] = the first column the move did not carry in (0xFFFF = the width
;      did not move, so no column did), [pt_kh] = the first row it did not;
;      [pt_cw]/[pt_ch]/[pt_stride]/[pt_bpr]/[pt_planar] = the canvas as it is
;      now
; out: every pixel at or beyond column [pt_kw], and every row from [pt_kh]
;      down, is CWHITE; preserves all registers
;
; This replaces a pt_wipe of the WHOLE canvas that the copy-back then wrote the
; overlap straight back over. On the traced shrink 448x280 -> 304x280 the wipe
; is 78,400 bytes of which the move re-covers 42,560 - and a resize that moves
; one axis by a few pixels used to pay for all of it.
;
; **WHITE IS 0xFF IN BOTH FORMATS**, which is what makes the boundary byte one
; OR rather than a mask and a merge. Packed, colour 15 is 0x0F in a nibble and
; a white byte is 0xFF; planar, colour 15 is all four planes set, so a white
; byte is 0xFF in each of them. A full row is therefore [pt_stride] bytes of
; 0xFF whichever way the canvas is stored, and a boundary byte keeps the
; columns to its left by simply never being cleared.
;
; The column pass runs even when [pt_kw] equals [pt_cw], because the stride
; PADDING past the last column has to be white too - pt_lose_w scans whole
; bytes on the strength of that (SPEC.md 42.17) and a shrink has just carried
; old ink into it.
; -----------------------------------------------------------------------------
pt_cvwipe:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cld
    mov byte [pt_blankc], CWHITE    ; SPEC.md 42.15: what the ground here is,
                                    ; for the bands pt_iresize is about to clip
    ; --- the rows the move did not reach at all: every byte of them ---------
    mov si, [pt_kh]
.full:
    cmp si, [pt_ch]
    jae .cols
    mov ax, si
    call pt_rowset
    mov cx, [pt_stride]
    shr cx, 1                       ; a stride is a multiple of four
    mov ax, 0xFFFF
    rep stosw
    inc si
    jmp short .full

    ; --- and in the rows it did, everything from column [pt_kw] on ----------
.cols:
    mov ax, [pt_kw]
    cmp ax, 0xFFFF
    je .out
%ifdef PT_ONEBIT
    mov cx, 3                       ; eight columns a byte, ONE plane, and that
    mov dx, [pt_stride]             ; plane is the whole row (SPEC.md 42.23.3)
    mov byte [pt_wpn], 1
%else
    mov cx, 1                       ; CL = columns per byte, as a shift
    mov dx, [pt_stride]             ; DX = the length of one plane
    mov byte [pt_wpn], 1
    cmp byte [pt_1bpp], 0
    je .four
    mov cl, 3                       ; eight columns a byte, ONE plane, and that
    jmp short .shape                ; plane is the whole row (SPEC.md 42.23.3)
.four:
    cmp byte [pt_planar], 0
    je .shape
    mov cl, 3
    mov dx, [pt_bpr]
    mov byte [pt_wpn], 4
.shape:
%endif
    mov [pt_wpl], dx
    mov bx, ax
    shr bx, cl                      ; BX = the byte the boundary falls in
    mov [pt_wpb], bx
    mov dx, 1
    shl dx, cl
    dec dx                          ; DX = 1 (packed) or 7 (planar)
    and ax, dx                      ; AX = columns of that byte already kept
    mov byte [pt_wmk], 0
    jz .whole                       ; on a byte boundary: no partial one
%ifndef PT_ONEBIT
    cmp cl, 3
    je .mask                        ; planar: one column is one BIT...
    shl ax, 1                       ; ...packed: one column is a NIBBLE
    shl ax, 1
.mask:
%endif
    mov cl, al
    mov al, 0xFF
    shr al, cl                      ; the columns of that byte that are NOT
    mov [pt_wmk], al                ; kept, which is exactly what to set
    inc bx                          ; ...and the 0xFF run starts after it
.whole:
    mov [pt_wpo], bx
    mov cx, [pt_wpl]
    sub cx, bx
    jns .run
    xor cx, cx                      ; the boundary is past the plane's end
.run:
    mov [pt_wpr], cx
    or cx, cx
    jnz .go
    cmp byte [pt_wmk], 0
    je .out                         ; NOTHING to write in any of them, which is
                                    ; every resize whose width lands on a byte
                                    ; and takes columns away: 280 rows of four
                                    ; planes of bookkeeping, 63 ms, no bytes
.go:
    xor si, si
.prow:
    cmp si, [pt_kh]
    jae .out
    mov ax, si
    call pt_rowset                  ; ES:DI = the row
    mov dl, [pt_wpn]
    mov bx, di                      ; BX = where this plane starts
.pplane:
    mov al, [pt_wmk]
    or al, al
    jz .norm
    mov di, bx
    add di, [pt_wpb]
    or [es:di], al
.norm:
    mov cx, [pt_wpr]
    jcxz .pnext
    mov di, bx
    add di, [pt_wpo]
    mov ax, 0xFFFF                  ; WORDS: the 8088's bus is eight bits wide,
    shr cx, 1                       ; so a word access costs two cycles of it
    rep stosw                       ; whatever its alignment and there is no
    jnc .pnext                      ; aligned case to protect
    stosb
.pnext:
    add bx, [pt_wpl]
    dec dl
    jnz .pplane
    inc si
    jmp short .prow
.out:
    jmp pt_ld_7

; -----------------------------------------------------------------------------
; pt_hpass - the HEIGHT half of an in-place resize (SPEC.md 42.19.1)
; in:  [pt_nh] = the height being adopted; [pt_ocw]/[pt_och]/[pt_ostride]
;      describe where the picture is now
; out: the rows moved to their new file positions at the SAME stride, [pt_och]
;      updated; preserves all registers
; -----------------------------------------------------------------------------
pt_hpass:
    push ax
    push dx
    mov ax, [pt_nh]
    cmp ax, [pt_och]
    je .out                         ; the height did not move
    mov dx, ax
    mov ax, [pt_ocw]                ; the width this pass leaves alone, so the
    call pt_layout                  ; stride is untouched and every kept row
    mov byte [pt_cvup], 0           ; shifts by the same constant
    mov ax, [pt_nh]
    cmp ax, [pt_och]
    jbe .go
    mov byte [pt_cvup], 1           ; taller: the picture moves UP the file,
.go:                                ; because row 0 is the LAST one in it
    call pt_cvmove
    mov ax, [pt_nh]
    mov [pt_och], ax
.out:
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_spass - the STRIDE half of an in-place resize (SPEC.md 42.19.1)
; in:  [pt_nw] = the width being adopted; [pt_ocw]/[pt_och]/[pt_ostride]
;      describe where the picture is now
; out: the rows re-spaced at the new stride, [pt_ocw]/[pt_ostride] updated;
;      preserves all registers
;
; A width change inside a band of eight leaves the stride alone - it is
; 4*ceil(w/8) - and then there is nothing to re-space, so the test is on the
; STRIDE and not on the width. pt_cvwipe still gets the new columns.
; -----------------------------------------------------------------------------
pt_spass:
    push ax
    push bx
    push dx
    mov ax, [pt_nw]
    mov dx, [pt_och]
    call pt_paras                   ; BX = the stride that width wants
    cmp bx, [pt_ostride]
    je .same
    call pt_layout                  ; the height this pass leaves alone
    mov byte [pt_cvup], 0
    mov ax, [pt_stride]
    cmp ax, [pt_ostride]
    jbe .go
    mov byte [pt_cvup], 1           ; a longer row pushes every row above it up
.go:
    call pt_cvmove
    mov ax, [pt_stride]
    mov [pt_ostride], ax
.same:
    mov ax, [pt_nw]
    mov [pt_ocw], ax
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_resize - adopt a new canvas size, keeping the picture's top-left corner
; in:  AX = new width, DX = new height (both already through pt_fit)
; out: CF=0 the canvas is relaid out and repopulated, undo, clipboard and
;      selection dropped. **It no longer refuses**: CF=1 was the case where
;      there was nowhere to STAGE the old picture, and nothing is staged now;
;      preserves all registers
;
; **It re-claims.** The undo image and the clipboard go back to the kernel
; first - a resize drops both anyway - then a NEW canvas claim is taken, the
; picture is copied across, the old claim is freed, and undo and clipboard are
; asked for again at the new size. So the peak is the old canvas plus the new
; one, and the steady state is what the picture actually needs.
;
; The version this replaces staged the old picture in the undo image, which is
; what forced every claim to be sized for the largest canvas the screen could
; ever show: the undo image had to be able to hold any canvas that could be
; adopted later, and the bases had to be fixed for the staging to be safe.
; Copying block-to-block needs no staging area at all, which also means a
; resize no longer depends on there being an undo image - a machine that could
; not fund one can still resize.
;
; If the new claim is refused the size is re-fitted against the block we
; already hold and the old path runs, so a resize can degrade but never fail
; half-done. The old row geometry is recomputed arithmetically for the
; read-back, because the tables describe the new layout by then.
;
; **The in-place path needs no staging area** (SPEC.md 42.19.1): it moves the
; picture where it lies, one axis at a time so that every kept row moves by the
; same sign, and pt_cvwipe then whitens only what was exposed. What that
; replaced was a full copy of the canvas into the undo image - 412 ms of a
; 953 ms resize - and, on a machine that could not fund an undo image, a
; REFUSAL, because the wipe that followed had nothing to copy back over it.
; -----------------------------------------------------------------------------
pt_resize:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    ; --- THE TABLE CLAIM FIRST (SPEC.md 42.6.7): the passes below lay out
    ; every height between the old one and the new, so it must hold the
    ; TALLER of the two before the first of them. Refused, the height stops
    ; where the claim reaches - never below the canvas we have, which it
    ; already holds - and the resize degrades rather than fails, as .refit
    ; does for the canvas.
    cmp dx, [pt_tbcap]
    jbe .tbok
    call pt_tbset
    jnc .tbok
    mov dx, [pt_tbcap]
.tbok:
    push ax                         ; the new size, held across the move
    push dx

    call pt_paras                   ; CX = paragraphs the new canvas needs
    cmp cx, [pt_smaxp]
    jbe .inplace                    ; the claim we hold already carries it

    ; --- grow: give back what a resize drops, then claim the new canvas -----
    call pt_free_undo
    call pt_free_clip
%ifdef PTF_CLIP
    mov word [pt_cbw], 0            ; ...and here the contents ARE gone: this
                                    ; is a resize, not a Copy replacing them
%endif
    mov ax, cx                      ; AX = the paragraphs
    push ax
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P            ; DX = the new base, CF = refused
    pop bx                          ; BX = them, for the fallback below
    jnc .moved

    ; The heap could not hand us a SECOND block that big - but it may well be
    ; able to extend the one we already hold, which needs only the DIFFERENCE
    ; free rather than old + new at once. That is the whole fragmentation
    ; case: plenty of total room, no single run wide enough for two canvases.
    ; It costs the staging the two-block path avoids, so it is the fallback
    ; and not the first move.
    mov ax, bx
    mov dx, [pt_base]
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P            ; DX = where it is now (same = in place)
    jc .refit
    mov [pt_base], dx               ; unchanged unless it had to move, and the
    mov [pt_smaxp], ax              ; picture came with it either way
    jmp .inplace                    ; one block now, so the relayout happens
                                    ; inside it - the wanted size is still on
                                    ; the stack, which is what .inplace expects

.moved:
    mov bx, [pt_base]               ; ...read AFTER the claim above, which may
                                    ; have compacted the heap and moved this
                                    ; very block - pt_reloc will have put
                                    ; [pt_base] right, and nothing else here
                                    ; has read it yet (SPEC.md 66.3 rule 2)
    mov [pt_obase], bx              ; the old canvas: source, then freed
    mov [pt_osrc], bx
    mov [pt_base], dx
    call pt_movable                 ; the new one is ours to move too
    mov [pt_smaxp], ax
    jmp short .geom

.refit:
    pop dx                          ; no bigger block after all: take what the
    pop ax                          ; one we hold can carry
    mov word [pt_growp], 0
    call pt_fit
    push ax
    push dx

.inplace:
    mov word [pt_obase], 0          ; NO STAGING AREA AT ALL (SPEC.md 42.19.1).
    mov ax, [pt_base]               ; The picture is already inside the block
    mov [pt_osrc], ax               ; being relaid out, so pt_cvmove reads it
                                    ; where it lies and [pt_cvup] is what keeps
                                    ; a row from being written over one still
                                    ; to be read. This used to copy the WHOLE
                                    ; canvas into the undo image first - 412 ms
                                    ; of a 953 ms resize - and a machine that
                                    ; could not fund an undo image had its
                                    ; resize REFUSED rather than lose the
                                    ; picture there was nowhere to put
.geom:
    mov ax, [pt_cw]                 ; where the picture is NOW - the passes
    mov [pt_ocw], ax                ; below walk this forward one axis at a
    mov ax, [pt_ch]                 ; time until it is the new geometry
    mov [pt_och], ax
    mov ax, [pt_stride]
    mov [pt_ostride], ax
    pop dx
    pop ax
    mov [pt_nw], ax                 ; the size being adopted, banked because
    mov [pt_nh], dx                 ; pt_layout is called more than once below

    ; --- what the move will carry in, which is what pt_cvwipe leaves alone --
    mov bx, [pt_och]
    cmp bx, dx
    jbe .kh
    mov bx, dx
.kh:
    mov [pt_kh], bx
    mov bx, 0xFFFF                  ; the width did not move: no column did
    cmp ax, [pt_ocw]
    je .kw
    mov bx, [pt_ocw]
    cmp bx, ax
    jbe .kw
    mov bx, ax
.kw:
    mov [pt_kw], bx

    cmp word [pt_obase], 0
    je .axes
    ; --- a block of its own: one pass, and nothing can overlap --------------
    call pt_layout
    mov byte [pt_cvup], 0
    call pt_cvmove
    jmp short .laid

    ; --- IN PLACE, ONE AXIS AT A TIME (SPEC.md 42.19.1). Each pass moves
    ; every kept row by the SAME sign, which a single pass does not: grow the
    ; width while shortening and the rows near the top of the file move up
    ; while the ones near the bottom move down, so no one walk order is safe
    ; for all of them. Taking the height first when it SHRINKS and the stride
    ; first when it grows also keeps the intermediate canvas no bigger than
    ; either end, which is what makes it fit the claim we already hold.
.axes:
    mov ax, [pt_nh]
    cmp ax, [pt_och]
    ja .growh
    call pt_hpass
    call pt_spass
    jmp short .laid
.growh:
    call pt_spass
    call pt_hpass
.laid:
    mov ax, [pt_nw]
    mov dx, [pt_nh]
    call pt_layout                  ; the final tables, whatever the passes left
    call pt_bmp_hdr
    cmp word [pt_osrc], 0
    je .allnew                      ; nothing was carried: it is all ground
    call pt_cvwipe
    jmp short .done
.allnew:
    mov al, CWHITE
    call pt_wipe
.done:
    ; --- WHAT IS INKED NOW (SPEC.md 42.15.2). pt_wipe made the whole canvas
    ; blank and declared it so; the copy-back above then wrote the OVERLAP,
    ; and it moves rows rather than pixels, so it goes through none of 42.15.1's
    ; six and would leave the canvas claiming to be blank. Everything outside
    ; the overlap genuinely is - and inside it, whatever the old canvas knew.
    ;
    ; **AT `.done` AND NOT BEFORE IT**: the copy-back's row loop EXITS by
    ; jumping here (`jae .done`) and so does the "nothing to carry across"
    ; test, so a call placed after the loop's last instruction is unreachable
    ; from either. It shipped that way for one build and the symptom was the
    ; whole point of 42.15.3 - a canvas claiming to be blank, painted flat,
    ; with the picture still in RAM.
    call pt_iresize
    mov dx, [pt_ch]                 ; ...and the table claim TRIMMED to the
    call pt_tbset                   ; rows there are now (a shrink: never refused)
    mov dx, [pt_obase]              ; the old canvas has been read out of
    or dx, dx
    jz .kept
    call OSAPI_MEM_FREE
    mov word [pt_obase], 0
    call pt_alloc_undo              ; ...and the two claims a resize drops come
    call pt_alloc_clip              ; back at the new size, best effort
.kept:
%ifdef PTF_CLIP
    cmp byte [pt_haveclip], 0
    jne .kept2
    call pt_alloc_clip              ; the grow attempt gave it away; without
.kept2:                             ; this a refused grow disabled Copy for
                                    ; the rest of the session
%endif
%ifdef PTF_UNDO
    cmp word [pt_unseg], 0          ; ...and the same for the undo image, which
    jne .kept3                      ; the in-place path no longer asks for on
    call pt_alloc_undo              ; its way in because it no longer stages in
.kept3:                             ; it (SPEC.md 42.19.1)
%endif
    call pt_undo_new                ; the mask describes a layout that is gone
%ifdef PTF_CLIP
    mov word [pt_cbw], 0            ; (and pt_undo_new clears [pt_undo_ok]: a
                                    ; resize is never undoable)
    mov byte [pt_selon], 0
    mov byte [pt_selshown], 0
%endif
    call pt_text_end
    clc
.out:
    jmp pt_ld_8

; -----------------------------------------------------------------------------
; pt_lose_w - would dropping the columns from AX rightwards lose ink?
; in:  AX = the proposed width
; out: CF=1 if any pixel in columns AX..[pt_cw]-1 is not white; preserves all
;
; Scanned as bytes with `repe scasb` against 0xFF, so a clean band costs half a
; byte-compare per pixel. Only the boundary byte needs nibble treatment, and
; only when the new width is odd: its high nibble is the last column kept.
; The stride padding beyond the canvas width is always white (pt_wipe fills the
; whole stride and pt_rect clips to the width), so whole-byte tests are safe.
; -----------------------------------------------------------------------------
pt_lose_w:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
%ifndef PT_ONEBIT
    cmp byte [pt_1bpp], 0
    jne .planar                     ; SPEC.md 42.23.3: the bit arm, run once -
    cmp byte [pt_planar], 0         ; [pt_bpr] is the whole row there and the
    jne .planar                     ; plane count below is what differs
    mov bx, ax
    shr bx, 1
    mov [pt_lwb], bx
    and al, 1                       ; odd: byte [pt_lwb]'s LOW nibble is lost
    mov [pt_lwn], al
    xor si, si                      ; SI = row
.row:
    mov ax, si
    call pt_rowset
    add di, [pt_lwb]
    cmp byte [pt_lwn], 0
    je .bytes
    mov al, [es:di]
    and al, 0x0F
    cmp al, 0x0F
    jne .dirty
    inc di
.bytes:
    mov cx, [pt_stride]
    sub cx, [pt_lwb]
    cmp byte [pt_lwn], 0
    je .cnt
    dec cx
.cnt:
    jcxz .next
    mov al, 0xFF
    cld
    repe scasb
    jne .dirty
.next:
    inc si
    cmp si, [pt_ch]
    jb .row
    clc
    jmp short .out
%endif

    ; --- FOUR PLANES (SPEC.md 42.13): the columns being dropped are the same
    ; bits in all four, so the test runs four times a row - a partial byte
    ; where the cut lands mid-byte, then whole bytes to the end of that
    ; plane's row. White is 0xFF in every plane, which is why the whole-byte
    ; half is the packed test unchanged.
.planar:
    mov bx, ax
    shr bx, 1
    shr bx, 1
    shr bx, 1
    mov [pt_lwb], bx                ; the byte column the cut lands in
    mov cl, al
    and cl, 7
    mov ah, 0xFF
    shr ah, cl
    mov [pt_lwmask], ah             ; the bits of it that are being dropped
    xor si, si
.prow:
    mov ax, si
    call pt_rowset
    add di, [pt_lwb]
%ifdef PT_ONEBIT
    mov dx, 1                       ; one plane, once round
%else
    mov dx, 4                       ; DL = the plane counter, DH the "the
    cmp byte [pt_1bpp], 0           ; partial byte was already read" flag -
    je .prpl                        ; NOT CH, which the byte count below
    mov dl, 1                       ; overwrites whole
%endif
.prpl:
    push di
    xor dh, dh
    cmp byte [pt_lwmask], 0xFF
    je .pwhole                      ; the cut is on the byte grid
    mov al, [es:di]
    and al, [pt_lwmask]
    cmp al, [pt_lwmask]
    jne .pdirty                     ; something in it is not white
    inc di
    mov dh, 1
.pwhole:
    mov cx, [pt_bpr]
    sub cx, [pt_lwb]
    sub cl, dh
    jcxz .prnext
    mov al, 0xFF
    cld
    repe scasb
    jne .pdirty
.prnext:
    pop di
    add di, [pt_bpr]
    dec dl
    jnz .prpl
    inc si
    cmp si, [pt_ch]
    jb .prow
    clc
    jmp short .out
.pdirty:
    pop di
.dirty:
    stc
.out:
    jmp pt_ld_7

; -----------------------------------------------------------------------------
; pt_lose_h - would dropping the rows from DX downwards lose ink?
; in:  AX = the width that will survive, DX = the proposed height
; out: CF=1 if any pixel in rows DX..[pt_ch]-1 (within that width) is not
;      white; preserves all registers
; -----------------------------------------------------------------------------
pt_lose_h:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
%ifndef PT_ONEBIT
    cmp byte [pt_1bpp], 0
    jne .planar                     ; SPEC.md 42.23.3, and once round
    cmp byte [pt_planar], 0
    jne .planar
    inc ax
    shr ax, 1                       ; bytes the surviving width occupies
    mov [pt_lwb], ax
    mov si, dx                      ; SI = first row to be dropped
.row:
    mov ax, si
    call pt_rowset
    mov cx, [pt_lwb]
    jcxz .next
    mov al, 0xFF
    cld
    repe scasb
    jne .dirty
.next:
    inc si
    cmp si, [pt_ch]
    jb .row
    clc
    jmp short .out
%endif

    ; --- FOUR PLANES: the surviving width is the same bytes in each of them,
    ; so this is the scan above run four times a row (SPEC.md 42.13)
.planar:
    add ax, 8
    shr ax, 1
    shr ax, 1
    shr ax, 1                       ; bytes the surviving width occupies
    mov [pt_lwb], ax
    mov si, dx
.prow:
    mov ax, si
    call pt_rowset
%ifdef PT_ONEBIT
    mov dx, 1
%else
    mov dx, 4
    cmp byte [pt_1bpp], 0
    je .prpl
    mov dx, 1
%endif
.prpl:
    push di
    mov cx, [pt_lwb]
    jcxz .prnext
    mov al, 0xFF
    cld
    repe scasb
    jne .pdirty
.prnext:
    pop di
    add di, [pt_bpr]
    dec dx
    jnz .prpl
    inc si
    cmp si, [pt_ch]
    jb .prow
    clc
    jmp short .out
.pdirty:
    pop di
.dirty:
    stc
.out:
    jmp pt_ld_7

; -----------------------------------------------------------------------------
; pt_wfix - put the frame back where the canvas needs it
; in:  [pt_cw], [pt_ch]; out: the window record's W_* updated; preserves all
;
; The last place this app still writes the record itself, and the only one it
; cannot give up: it runs from pt_track, which runs at the TOP of W_PAINT, and
; OSAPI_WM_RESIZE repaints - calling it there would re-enter our own paint
; proc. The grow box no longer arrives here at all (pt_onsize settles the size
; before the kernel commits it); what does is a size change with no
; negotiation in front of it, wm_fullscreen being the one in the tree. The
; position is clamped as ui_drag would: fully on screen, above the dock.
; -----------------------------------------------------------------------------
pt_wfix:
    push ax
    push bx
    push dx
    push es
    mov ax, KERNEL_SEG          ; the record we are about to rewrite is the
    mov es, ax                  ; kernel's (SPEC.md 20.1)
    mov bx, [pt_win]
    mov ax, [pt_cw]
    add ax, PT_CHROME_W
    mov [es:bx + W_W], ax
    mov dx, [pt_ch]
    add dx, PT_CHROME_H
    mov [es:bx + W_H], dx
    mov ax, [pt_scrw]               ; x + w <= screen width
    sub ax, [es:bx + W_W]
    jns .xc
    xor ax, ax
.xc:
    cmp [es:bx + W_X], ax
    jle .yc
    mov [es:bx + W_X], ax
.yc:
    mov ax, [pt_dockr]              ; y + h <= the row the dock owns
    sub ax, dx
    cmp ax, MBAR_H
    jge .yc2
    mov ax, MBAR_H
.yc2:
    cmp [es:bx + W_Y], ax
    jle .out
    mov [es:bx + W_Y], ax
.out:
    pop es
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_orowset - ES:DI = row AX of the OLD picture, wherever pt_resize left it
; in:  AX = row, [pt_och]/[pt_ostride], [pt_osrc] = its base segment
; out: ES:DI, and [pt_orseg] = ES; clobbers BX, flags
; -----------------------------------------------------------------------------
pt_orowset:
    push ax
    push cx
    push dx
    mov bx, [pt_och]
    dec bx
    sub bx, ax                      ; the file row this picture row is
    mov ax, bx
    mul word [pt_ostride]           ; DX:AX = its byte offset
    add ax, [pt_hdrsz]
    adc dx, 0
    mov di, ax                      ; DI = the whole offset...
    mov bx, [pt_osrc]               ; the old canvas claim, or the block being
    test bl, 4                      ; relaid in place (pt_resize)
%ifndef APP_SMALL
    jnz .sel                        ; ...a SELECTOR: kern_mega, below
%else
    jnz .seg                        ; ...a SELECTOR, flat: the small arm's
%endif                              ; canvas never passes 64KB
    and di, 127                     ; ...or the 0..127 bytes into its granule,
    mov cl, 4                       ; whose segment is a multiple of EIGHT
    shr ax, cl                      ; paragraphs (KERN-MEGA-PLAN 3.1: this was
    mov cl, 12                      ; one, and a resize faulted on kern_mega)
    shl dx, cl
    or ax, dx
    and al, 0xF8
    add bx, ax
.seg:
    mov es, bx
    mov [pt_orseg], bx
    pop dx
    pop cx
    pop ax
    ret
%ifndef APP_SMALL
.sel:                               ; KERN_MEGA'S PROTECTED MODE: the window
    and di, 0x7FFF                  ; the row starts in, 32KB apart - the same
    shl ax, 1                       ; ones pt_layout's .win lays a canvas out
    rcl dx, 1                       ; in, so an in-place relayout reads and
    mov ax, dx                      ; writes through the selectors it already
    mov dx, bx                      ; has (pt_subwin; k = 0 is the claim)
    call pt_subwin
    mov bx, dx
    jmp short .seg
%endif

; pt_num - AX in decimal at DS:DI, DI advanced; clobbers AX, BX, CX, DX
pt_num:
    ; STKBALANCE-LOOP: one digit pushed a turn and the second loop pops them; the count is in CX
    mov bx, 10
    xor cx, cx
.div:
    xor dx, dx
    div bx
    push dx
    inc cx
    or ax, ax
    jnz .div
.emit:
    pop ax
    add al, '0'
    mov [di], al
    inc di
    loop .emit
    ret

; =============================================================================
; The About panel (SPEC.md 12.2/42) - a card drawn ON the content, not a
; window of its own.
;
; A second WINDOW would be the obvious way to do this, and it is wrong here.
; Worth writing down why: a package's SECOND window is never bound
; to its instance record (only the entry's is - SPEC.md 21), so nothing
; destroys it at teardown, and after Paint closes the kernel frees the region
; while the window still carries W_SEG/W_DISP pointing into it. The next
; repaint far-calls into whatever claimed that memory. There is also no
; OSAPI_WM_DESTROY for a package to clean up with. A card drawn on our own
; content has none of that: it is a flag and some pixels, and it dies with
; the instance because it never existed apart from it. Solitaire and Arkanoid
; do the same, so this is the tree's idiom rather than a workaround.
; =============================================================================

; -----------------------------------------------------------------------------
; pt_about - the WC_ABOUT handler (SPEC.md 11.104)
; in:  SI = our window; UI task, gfx lock HELD
; out: nothing; preserves all registers
;
; Registered only in PT_M_LIVE (pt_entry), because dismissing it repaints
; through pt_repaint and that draws a canvas. A Paint that could not claim
; one has a notice on screen already saying so, which is the more useful
; thing for it to be showing.
; -----------------------------------------------------------------------------
%ifdef PTF_ABOUT
pt_about:
    push bx                         ; THE SHARED CARD (SPEC.md 20.5.1.1): it
    push si                         ; measures, clamps and centres itself off
    mov bx, si                      ; the live content box, so nothing here
    mov si, pt_ablines              ; has to track the origin first - and this
    mov byte [pt_abon], 1           ; entry ARMS A CLIP REGION, which the
    call os88ui_about               ; private card drawn here before it did
    pop si                          ; not: a handler gets none (SPEC.md 11.3),
    pop bx                          ; so a window over ours was drawn on
    ret

; -----------------------------------------------------------------------------
; pt_abdismiss - take the card down if it is up
; in:  the origin already tracked; gfx lock held
; out: CF = 1 it WAS up and the content has been repainted, so the caller
;      swallows the click or key that dismissed it; CF = 0 otherwise.
;      Preserves every register.
; -----------------------------------------------------------------------------
pt_abdismiss:
    cmp byte [pt_abon], 0
    je .none
    mov byte [pt_abon], 0
    call pt_repaint
    stc
    ret
.none:
    clc
    ret

; -----------------------------------------------------------------------------
; pt_abdraw - the card, from a PAINTER: drawn last, over everything, through
;             os88ui_about_d (no region of its own - the painter's is armed)
; in:  gfx lock held; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_abdraw:
    push bx
    push si
    mov bx, [pt_win]
    mov si, pt_ablines
    call os88ui_about_d
    pop si
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_repaint - a self-initiated repaint of our whole content
; in:  gfx lock held; out: nothing; preserves all registers
;
; Used after the file dialog goes away: wm_destroy's repaint ran BEFORE the
; completion callback, so the picture on screen is the one from before the
; load (SPEC.md 38.6). Every part of this draws its own background, so no
; white fill is needed first.
; -----------------------------------------------------------------------------
%else
; No About card (APP_SMALL). pt_abdismiss is called by the click and key paths
; before they do anything else and answers CF = 1 when it SPENT the event
; taking the card down - so with no card it must answer "not spent".
pt_abdismiss:
    clc
    ret
%endif   ; PTF_ABOUT

pt_repaint:
    push ax
    push bx
    push cx
    push dx
    mov byte [pt_dall], 1           ; A FULL repaint, so it must not inherit the
                                    ; last W_PAINT's damage rect - which would
                                    ; skip whichever parts that one owed and
                                    ; this one does not (SPEC.md 11.90.2)
    mov byte [pt_cvnew], 0          ; ...and pt_blit_all below is exactly what
                                    ; 11.90.3.2's flag was asking for, so a load
                                    ; that failed before pt_wfollow and came
                                    ; here instead does not leave one owed
    call pt_fsbed                   ; ...and it lays its own beds now: under
                                    ; WF_OWNBG nothing else does, and this
                                    ; routine's own comment already claimed
                                    ; every part draws its background
    call pt_draw_pal
    call pt_draw_strip
    mov byte [pt_pen], CBLACK
    mov ax, PT_DIVX
    xor bx, bx
    mov cx, ax
    mov dx, [pt_ch]
    dec dx
    call pt_cfill
    call pt_blit_all
%ifdef PTF_CLIP
    mov byte [pt_selshown], 0
%endif
    mov byte [pt_careton], 0
    call pt_marq
%ifdef PTF_ABOUT
    cmp byte [pt_abon], 0           ; the card sits on top of everything, so
    je .noab                        ; it is drawn last and by every repaint -
    call pt_abdraw                  ; otherwise a paint triggered while it is
.noab:                              ; up would quietly erase it
%endif
    call pt_growbox                 ; the white-fill idiom ate it (SPEC.md
                                    ; 11.1) - put it back, unless this screen
                                    ; has none (pt_growbox)
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_sucache - name the raise cache THIS ADAPTER can afford (11.96.11.3)
; in:  BX = the window; out: nothing, every register and the flags preserved
;
; On a colour adapter the whole content is ~36KB and can be ~150, so Paint
; names the tool column as a BAND and the kernel banks that alone - ~13KB, and
; 451 of the 604 drawing calls a repaint issues are inside it. pt_bands adds
; the bottom strip on the same reasoning.
;
; **On a 1bpp adapter the whole content is ~9KB**, which is 11.96.11's own
; costing, and there it is worth taking outright. What the bands cannot help
; with is the CANVAS, and the canvas is the expensive half: 466x110 is
; **399 ms** of sw_blit_row on a 4.77MHz 8088 - 31.2 cycles a pixel, of which
; 1.4 are gfx_blit4's and the rest are the 4bpp-to-1bpp reduction itself,
; already at its fetch floor after 5.4.1.2's unroll. Banked whole, a raise
; puts it back as a blit and the reduction does not run at all.
;
; The cache is a PURGEABLE claim (MEM_P_WSAVE, SPEC.md 50.6), so an ask this
; machine cannot fund is refused rather than fatal, the memory goes back the
; instant anything else wants it, and a Paint that gets neither behaves
; exactly as it did before any of this existed.
;
; **A band that is not retired outlives the decision**, which is why the 1bpp
; arm names CX = 0 on both edges rather than simply not asking: pt_onresize
; runs this again when the adapter moves under the window (SPEC.md 11.98), and
; a window dragged from the VGA of a two-card machine onto its Hercules would
; otherwise keep banding a content the kernel could now hold whole.
; -----------------------------------------------------------------------------
pt_sucache:
    pushf
    push ax
    push bx
    push cx
    mov bx, [pt_win]                ; **THE WINDOW, FROM THE ONE PLACE THAT
    or bx, bx                       ; OWNS IT** (SPEC.md 42.13.4), and not from
    jz .out                         ; whatever BX happened to hold. pt_screen
                                    ; ends in OSAPI_WM_DISPLAY, whose BX is the
                                    ; display's HEIGHT - so pt_onresize's
                                    ; `mov bx, si` was two calls stale by the
                                    ; time it got here and the kernel was handed
                                    ; 480 as a window record. What it did with
                                    ; it is SPEC.md 11.96.11.4, and it ends with
                                    ; two zero bytes written into the kernel's
                                    ; own code. The launch call site worked by
                                    ; luck - BX there is still wm_create's
                                    ; answer - which is exactly how it hid
    cmp byte [pt_mono], 0
    jne .whole
    xor al, al                      ; edge 0 = left, as far as the canvas: the
    mov cx, PT_CV_X                 ; divider column is the band's last pixel
    call OSAPI_WM_BAND
    jnc .promise
    mov ax, WFB_SAVEU * 256         ; REFUSED, so the promise cannot be made:
    call OSAPI_WM_FLAG              ; WF_SAVEU without a band asks for the
    jmp short .out                  ; whole-content cache the band exists to
                                    ; avoid, and on this adapter that is 150KB
.whole:
    xor al, al                      ; retire both bands - the cache covers the
    xor cx, cx                      ; content now, and wm_damage owes us all of
    call OSAPI_WM_BAND              ; it when there is genuine damage
    mov al, 3
    xor cx, cx
    call OSAPI_WM_BAND
.promise:
    mov ax, WFB_SAVEU * 256 + 1
    call OSAPI_WM_FLAG              ; our content does not change while we are
.out:                               ; not drawing: no worker, the marquee is a
    pop cx                          ; latched XOR, the caret is keystroke-driven
    pop bx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; pt_bands - keep the kernel's cached bands in step with our layout
; in:  nothing; out: nothing, every register and the flags preserved
;
; SPEC.md 11.96.11.1. The tool column is a constant 44 pixels and is named once
; at entry; the STRIP's height is [pt_conth] - [pt_ch], which the size boxes
; move without moving the window, so it is named from here - every paint, which
; costs a compare, because OSAPI_WM_BAND drops nothing when the figure has not
; changed. It is 451 of a repaint's 604 drawing calls that the column saves and
; 131 that the strip does (PERFORMANCE.md Set 46).
; -----------------------------------------------------------------------------
pt_bands:
    pushf
    push ax
    push bx
    push cx
    cmp byte [pt_fsx], 0            ; the bracket owns the machine and there is
    jne .out                        ; no window under it to cache
    cmp byte [pt_mono], 0
    jne .out                        ; 1bpp: pt_sucache banked the whole content
                                    ; and retired both edges, so re-naming the
                                    ; strip here would band it again
    cmp byte [pt_mode], PT_M_LIVE
    jne .out
    mov bx, [pt_win]
    or bx, bx
    jz .out
    mov cx, [pt_conth]
    sub cx, [pt_ch]
    jbe .out                        ; no strip yet: pt_org has not run
    mov al, 3                       ; edge 3 = bottom
    call OSAPI_WM_BAND
.out:
    pop cx
    pop bx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; pt_fsbed - the pixels pt_repaint does NOT cover, white, once
; in:  [pt_ch], [pt_cw], [pt_contw]; gfx lock held
; out: nothing; preserves all registers
;
; Windowed, wm_draw_win white-fills the whole content before it calls W_PAINT
; and this never runs. The bracket has no wm_draw_win, so the first paint on a
; screen still showing the desktop has to clear what the repaint will not
; write - which is the tool column's bed and, if memory would not fund a
; canvas as wide as the screen, the columns to the right of it. Two fills
; rather than one over the whole screen, because the rest is about to be
; covered by pt_blit_all and the strip's own bed, and painting it twice is
; PERFORMANCE.md's double-draw with the picture as the second layer.
; -----------------------------------------------------------------------------
pt_fsbed:
    push ax
    push bx
    push cx
    push dx
    mov byte [pt_pen], CWHITE
    xor ax, ax
    xor bx, bx
    mov cx, PT_DIVX - 1
    mov dx, [pt_ch]
    dec dx
    call pt_dmg_anch                ; SPEC.md 11.90.2: only if this paint owes
    jnc .right                      ; it. Always, in the 42.7 bracket
    call pt_cfill                   ;
                                    ; **AND IT ASKS THE SAME QUESTION AS THE
                                    ; FURNITURE STANDING ON IT** (SPEC.md
                                    ; 42.19.3). This was pt_dmg_hit while
                                    ; pt_draw_pal above was unconditional; the
                                    ; anchored test made the palette skip a
                                    ; resize that did not MOVE it, and left the
                                    ; bed answering the older question - so a
                                    ; resize with the origin held erased the
                                    ; tool column and drew nothing back, and it
                                    ; stayed blank until something forced a
                                    ; full W_PAINT. A bed and the thing that
                                    ; stands on it are one decision
.right:
    mov ax, [pt_cw]                 ; ...and anything the canvas leaves to its
    add ax, PT_CV_X                 ; right (pt_fit shrank it, not the user)
    mov cx, [pt_contw]
    dec cx
    cmp ax, cx
    jg .out
    xor bx, bx
    mov dx, [pt_ch]
    dec dx
    call pt_dmg_hit
    jnc .out
    call pt_cfill
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Files - the Standard File dialog, and the BMP reader and writer
;
; The writer is the whole reason the canvas is laid out the way it is: rows
; bottom-up behind a 118-byte DIB header means "save" is one OSAPI_FILE_WRITE
; of the canvas claim with no staging pass. It used to need the result to fit
; 64KB as well - a full 448x280 picture is 62,838 bytes, which it just did -
; and since SPEC.md 18.4.1 it does not: DX:CX is the count and the source
; advances by segment, so a picture bigger than one segment saves whole. The
; reader needs a staging buffer for the file it is about to parse and uses
; the clipboard segment for it, which is why Open empties the clipboard.
; =============================================================================

; =============================================================================
; SPEC.md 42.16 - 'Save changes to PICTURE.BMP?'
;
; A FLAG and not a checksum, which is where this departs from Note Pad
; (SPEC.md 27.15) rather than copying it. Fletcher's two sums over a 16KB note
; cost 0.14s; over a 62,720-byte canvas that spans segments and is read a row
; at a time they cost about HALF A SECOND - spent at the moment the user
; clicks the close box, on a question usually answered no.
;
; So Paint takes the flag, and takes the flag's known cost with it: draw a
; pixel, undo it, and Paint still asks. That is honest - the picture WAS
; changed - and it is the trade, not an oversight.
; =============================================================================

; -----------------------------------------------------------------------------
; pt_qcompose - 'Save changes to <name>?' into pt_qbuf (internal)
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_qcompose:
    push ax
    push si
    push di
    cld                             ; lodsb below, and a package callback is
    mov si, pt_q_pre                ; handed no promise about DF (SPEC.md 1)
    mov di, pt_qbuf
.pre:
    lodsb
    or al, al
    jz .name
    mov [di], al
    inc di
    jmp short .pre
.name:
    mov si, pt_name
    cmp byte [si], 0
    jne .copy
    mov si, pt_s_anon               ; never been a file: do NOT promise the
.copy:                              ; name the Save As is about to ask for
    lodsb
    or al, al
    jz .end
    mov [di], al
    inc di
    jmp short .copy
.end:
    mov word [di], '?'              ; the '?' and the NUL in one store - the
    pop di                          ; high byte of the immediate is 0
    pop si
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_onclose - the CLOSE NEGOTIATOR (SPEC.md 75.1, the class slot `WC_ONCLOSE` since §11.104)
; in:  SI = our window; the UI task, gfx lock HELD
; out: CF = 0 close me, CF = 1 not yet
;
; The whole feature seen from the kernel's side: a clean picture closes exactly
; as it always did, and a dirty one puts the question up and REFUSES, leaving
; itself on screen to be answered. pt_onask below finishes the job.
;
; A REFUSAL FROM os88ui_ask LEAVES US OPEN, and that is the deliberate half.
; Note Pad saves on its way out instead, because a note always has a name to
; save under; a Paint picture usually does not, and writing PICTURE.BMP into
; whatever folder is current, on a close the user may not have meant, is the
; worse outcome of the two.
; -----------------------------------------------------------------------------
pt_onclose:
    cmp byte [pt_dirty], 0
    je .go                          ; nothing unsaved: nothing to say
    push si
    push di
    push bx
    call pt_qcompose
    mov bx, si                      ; BX = our window; SI becomes the message
    mov si, pt_qbuf
    mov di, pt_onask
    mov al, OS88UI_ASAVE
    call os88ui_ask                 ; ...and this is asked EVEN WHEN ONE IS
                                    ; ALREADY UP, which looks redundant and is
                                    ; the whole point: the refusal RAISES the
                                    ; alert that is up (SPEC.md 75.3.1), so a
                                    ; second click on the close box brings the
                                    ; question back to the front - and
                                    ; un-minimizes it - instead of doing
                                    ; nothing
    pop bx
    pop di
    pop si
                                    ; NO [np_asking] EQUIVALENT, which Note
                                    ; Pad carries: it keeps one to tell the two
                                    ; refusals apart, and both of them stay
                                    ; open here - a full window table has
                                    ; nothing to ask with and nothing safe to
                                    ; do, so the user closes something first.
                                    ; A byte written and never read is worse
                                    ; than no byte
    stc
    ret
.go:
    clc
    ret

; -----------------------------------------------------------------------------
; pt_onask - the alert's completion (SPEC.md 75.3)
; in:  AL = the answer, SI = our window; the UI task, gfx lock HELD, the alert
;      already destroyed
; out: nothing
;
; OS88UI_ACANCEL arrives when the alert was DISMISSED rather than answered -
; its close box, its minimize box or Esc - and it lands on the same branch
; Cancel does, because both mean "I am not closing after all". There is no
; flag for any branch to clear: os88ui owns "an alert is up" and raises its
; own on a second ask, which is what pt_onclose leans on.
;
; It repaints NOTHING on the branches that close: the alert's own teardown has
; already repainted what it covered (SPEC.md 75.3) and the window is about to
; be destroyed. The one that stays open toasts, because a failed write is a
; thing the user has to be told before they try again.
; -----------------------------------------------------------------------------
pt_onask:
    or al, al
    jz .save                        ; 0 = Save (the default, and Enter)
    cmp al, 1
    je .close                       ; 1 = Discard
    ret                             ; 2 = Cancel, or OS88UI_ACANCEL: stay open
.save:
    cmp byte [pt_name], 0
    je .saveas                      ; never been a file: ASK where it goes
    cmp byte [pt_trunc], 0          ; ...AND THE MENU'S FENCE IS THIS PATH'S
    jne .saveas                     ; TOO (SPEC.md 42.16). The file on disk
                                    ; holds MORE than we loaded - the screen
                                    ; capped the size, or the claim would not
                                    ; fund it - so File > Save refuses and says
                                    ; so rather than writing the crop over the
                                    ; original. The close question offered the
                                    ; same Save with no such test, and it is
                                    ; the one the user reaches by accident:
                                    ; click the close box, press Enter, and the
                                    ; picture is cropped on disk with no second
                                    ; chance, because .close follows straight
                                    ; on. Ask WHERE instead - .saveas already
                                    ; sets [pt_qclose], so the close still
                                    ; finishes once the file is named
    call pt_save                    ; (a GIF's encode says itself: pt_gif_out)
    cmp byte [pt_dirty], 0          ; pt_save clears it if and only if it
    jne .failed                     ; believes it wrote (SPEC.md 42.16), so
.close:                             ; there is no second success test to keep
    mov bx, si
    call OSAPI_WM_CLOSE             ; DEFERRED (SPEC.md 75.2): this returns and
    ret                             ; the window goes on the next UI pass
.failed:
    push si                         ; stay open, so the user still has the
    mov si, [pt_msgp]               ; picture and can pick Discard if they
    or si, si                       ; mean it
    jz .nomsg
    call pt_msg_show
.nomsg:
    pop si
    ret
.saveas:
    push si
    mov al, FDLG_SAVE
    call pt_dlg                     ; SI is still our window; pt_dlg clears
    mov byte [pt_qclose], 1         ; [pt_qclose], so this has to follow it
    pop si
    ret

; -----------------------------------------------------------------------------
; pt_dlg - raise the Standard File dialog (SPEC.md 38.6)
; in:  AL = FDLG_OPEN or FDLG_SAVE, SI = our window ptr; gfx lock held
; out: nothing; preserves all registers
;
; The fence at the top is SPEC.md 53's, made explicit rather than assumed: the
; dialog is MODAL and its answer comes back through the event ladder (SPEC.md
; 38), and no events are dispatched inside a bracket - fdlg_open would create
; the window, return, and leave a dialog on screen that nothing can ever
; answer. fsx_run refuses to START while one is up for the same reason, from
; the other end. Nothing routes here from the bracket today (the menu bar is
; unreachable in there and Paint puts no file verb on a key), so this is a
; fence and not a path; it is here because the rule belongs with the routine
; it constrains rather than with the callers that happen to respect it.
; -----------------------------------------------------------------------------
pt_dlg:
    cmp byte [pt_fsx], 0
    jne .nofsx
    mov byte [pt_qclose], 0         ; SPEC.md 42.16: whatever this dialog is
                                    ; for, it is not a quit until pt_onask
                                    ; says so - and it is cleared HERE, at the
                                    ; one place all three callers pass
                                    ; through, because a CANCELLED dialog
                                    ; never reaches pt_ondlg and so could
                                    ; never clear it itself
    push bx
    push si
    push di
    mov bx, si
    mov di, pt_ondlg
    mov si, pt_name
    cmp byte [pt_name], 0
    jne .named
    mov si, pt_s_defname
%ifdef PTF_GIF
    cmp byte [pt_sfmt], 0
    je .named
    mov si, pt_s_defgif
%endif
.named:
    call OSAPI_FILE_DLG
    pop di
    pop si
    pop bx
    ret
.nofsx:
    push si
    mov si, pt_s_nodlg
    call pt_msg_show
    pop si
    ret

; -----------------------------------------------------------------------------
; pt_arg - accept a picture handed to us at launch (SPEC.md 54.5)
; in:  nothing; called from pt_entry BEFORE the window exists
; out: nothing; preserves all registers AND the flags
;
; It RECORDS and does not load; pt_argload, a few instructions later, is the
; load. The two are still separate because the slot is READ-AND-CLEAR
; (SPEC.md 54.5) and pt_load has a dozen ways not to finish - so what the
; kernel handed over is banked whole before anything can fail with it half
; taken.
;
; It ran after wm_create until SPEC.md 42.11, on the reasoning that a load
; needs the gfx lock. It does not: the decoders write memory, and the toast
; is staged rather than drawn when no lock is held (SPEC.md 59.3).
; -----------------------------------------------------------------------------
pt_arg:
    pushf
    push ax
    push bx
    push cx
    push si
    push di
    push es
    call OSAPI_ARG_FILE             ; CF=1 = launched empty, the usual case
    jc .out
    mov [pt_argclus], dx
    mov [pt_argdrv], bl
    mov ax, KERNEL_SEG              ; the name is a KERNEL pointer, so ES is
    mov es, ax                      ; loaded rather than trusted
    mov di, pt_name
    mov cx, PT_NAMEMAX
.copy:
    mov al, [es:si]
    mov [di], al
    or al, al
    jz .named
    inc si
    inc di
    loop .copy
    mov byte [di], 0
.named:
    push ds
    pop es                          ; ES = DS again, the callback default
    call pt_readable                ; refuse a format we do not decode BEFORE
    jc .clear                       ; the disk, exactly as the dialog does
    mov byte [pt_argp], 1
    jmp short .out
.clear:
    mov byte [pt_name], 0           ; not ours: start blank rather than named
.out:
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; pt_argload - spend it, from pt_onwake (SPEC.md 54.10)
; in:  the window is up and drawn and the gfx lock is HELD; [pt_argp] = 1 and
;      pt_name the document, or [pt_argp] = 0 and there is nothing to do
; out: [pt_wchg] raised if the picture is a different size from the window,
;      [pt_msgp] = the outcome; preserves all registers
;
; **IT LEAVES [pt_wchg] ALONE NOW, and that is SPEC.md 54.10** - the one line
; of this routine that 42.11 owned. While the load ran above wm_create the
; TEMPLATE was the answer: pt_load ends in pt_wfollow, so the window was
; created at the picture's size and the resize debt pt_wfollow raised was paid
; before it was owed. It runs after the window instead now, so the debt is a
; real one and pt_onwake spends it on OSAPI_WM_RESIZE - which is exactly what
; pt_ondlg does with the same debt, and is why a double-clicked picture and a
; File > Open of the same file now end in the identical window.
;
; THE [pt_argp] GATE IS THIS ROUTINE'S OWN, and it is here rather than at the
; call site because it has already been lost once by being left there. It was
; a `cmp byte [pt_argp], 0 / je` around the call in pt_paint; SPEC.md 42.11
; moved the call up to the entry proc and the gate did not come with it, so
; EVERY Paint launch ran the launch-document load. With no document pt_name is
; the empty string a zeroed bss holds, and an empty name is exactly what
; dskw_name83 refuses - so an ordinary double-click on PAINT.O88 answered
; FERR_NAME and toasted 'Bad file name', with the OSAPI_FILE_GOTO this was
; then having quietly moved the machine to A: root (drive 0, cluster 0) on
; the way past. A gate
; the ROUTINE holds cannot be left behind by the next caller that moves - and
; the call site has now moved a second time, which is the whole argument.
; -----------------------------------------------------------------------------
pt_argload:
    cmp byte [pt_argp], 0           ; nothing was handed to us (SPEC.md 54.5):
    jne .have                       ; no document, no volume switch, no read
    ret
.have:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov byte [pt_argp], 0           ; once, whatever happens below
    mov dx, [pt_argclus]
    mov bl, [pt_argdrv]
    call OSAPI_FILE_GOTO_QM         ; the folder it was opened from -
    jc .out                         ; QUIETLY, and the instance with us, so
                                    ; pt_load's by-name read resolves there.
                                    ; Nothing here lists the folder, so the
                                    ; remount's scan, sort and icon harvest
                                    ; were ~0.5 s of floppy for no reader
                                    ; (docs/plans/NAV-COST-PLAN.md, SPEC.md
                                    ; 19.9.1). CF=1 moved NOTHING: pt_load
                                    ; would find pt_name in Paint's own folder,
                                    ; a same-named stranger, so refuse. SI is
                                    ; loaded after the call and the rest are
                                    ; banked (QM's AX, a redirected volume's
                                    ; CX, SI and DI - SPEC.md 62.9.1)
    mov si, pt_name                 ; pt_load reads the name from SI, not from
    call pt_load                    ; the buffer - ...and this is the dialog's
                                    ; own load
.out:
    jmp pt_ld_6

; -----------------------------------------------------------------------------
; pt_onwake - W_ONWAKE: open the launch document (SPEC.md 54.10/74.1)
; in:  SI = our window; the UI task, gfx lock NOT held
; out: nothing; no register need be preserved
;
; The kernel calls this once assoc_run has shown our window, so everything
; below happens in front of a Paint the user can see: the file-activity widget
; steps through the read (SPEC.md 12.8), pt_load's decoders toast what they are
; doing (SPEC.md 42.15), and the picture arrives by the same resize the file
; dialog's own completion takes.
;
; **IT TAKES THE LOCK FOR THE WHOLE BURST**, which SPEC.md 74.1 permits a wake
; handler to do for a burst it can state, and this one is stated: one file
; read, one decode, one repaint. Holding it is not merely allowed here, it is
; required twice over - OSAPI_WM_RESIZE and pt_repaint both draw, and
; toast_now only reaches the glass for a caller that provably owns the lock
; (SPEC.md 59.4), which is what puts 'Decoding GIF' up BEFORE the decode
; rather than after it.
;
; A wake with nothing pending is two compares and a return: SPEC.md 74.1 says
; a handler must be indifferent to being called with nothing to do, and this
; app installs no other use for one.
; -----------------------------------------------------------------------------
pt_onwake:
    cmp byte [pt_argp], 0           ; not the document's wake, or the document
    je .out                         ; is already open
    cmp byte [pt_mode], PT_M_LIVE   ; a machine that cannot fund a canvas has
    jne .out                        ; nothing to decode into
    call OSAPI_GFX_LOCK
    mov bx, [pt_win]
    call pt_org                     ; every callback starts here (SPEC.md 42)
    call pt_argload
    cmp byte [pt_wchg], 0           ; the picture is a different size from the
    je .plain                       ; window: pt_ondlg's own branch, exactly
    mov byte [pt_wchg], 0
    mov bx, [pt_win]
    mov cx, [pt_tpl + WT_W]
    mov dx, [pt_tpl + WT_H]
    call OSAPI_WM_RESIZE            ; clamp, re-fit and repaint the lot
    jmp short .toast                ; (SPEC.md 11.1), which re-enters our
                                    ; W_PAINT at the picture's size
.plain:
    call pt_repaint
.toast:
    mov si, [pt_msgp]               ; the outcome - 'Opened ...', or why not -
    or si, si                       ; ON TOP of the picture, which is why it is
    jz .unlock                      ; here and not inside pt_argload
    call pt_msg_show
    mov word [pt_msgp], 0           ; ...and it is not owed twice
.unlock:
    call OSAPI_GFX_UNLOCK
.out:
    ret

; -----------------------------------------------------------------------------
; pt_ondlg - the dialog's completion callback (SPEC.md 38.6)
; in:  AL = the mode it ran in, SI = our window ptr, DI = the chosen name;
;      UI task, gfx lock HELD, the dialog window already destroyed
; out: nothing; no register need be preserved
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; pt_readable - can we even try this name? (SPEC.md 38.6)
; in:  [pt_name] = the chosen name, NUL
; out: CF = 0 the extension is one we decode, CF = 1 it is not.
;      All registers preserved.
;
; A NAME test, deliberately, and not a content one: its whole job is to refuse
; BEFORE the file is read. The decoders keep the last word - a .BMP that is
; not one still ends at pt_s_badpic, just not for free - and this stays a
; cheap filter rather than a second opinion about the format.
; -----------------------------------------------------------------------------
pt_readable:
    push ax
    push si
    push di
    xor di, di                      ; DI = past the last dot, 0 = no extension
    mov si, pt_name
.find:
    lodsb
    or al, al
    jz .end
    cmp al, '.'
    jne .find
    mov di, si
    jmp short .find
.end:
    or di, di
    jz .no
    mov si, pt_exts                 ; walk the table of NUL 3-char extensions
.try:
    cmp byte [si], 0
    je .no
    mov al, [si]
    cmp al, [di]
    jne .nextext
    mov al, [si+1]
    cmp al, [di+1]
    jne .nextext
    mov al, [si+2]
    cmp al, [di+2]
    jne .nextext
    cmp byte [di+3], 0              ; and nothing after it
    jne .nextext
    pop di
    pop si
    pop ax
    clc
    ret
.nextext:
    add si, 4
    jmp short .try
.no:
    pop di
    pop si
    pop ax
    stc
    ret

pt_exts:                            ; what the decoders below actually read;
    db 'BMP', 0                     ; the mount's display names are upper-case
    db 'GIF', 0                     ; 8.3 (SPEC.md 19), so no case folding
    db 0

pt_ondlg:
    mov [pt_dmode], al              ; to MEMORY, not to a register: the name
                                    ; copy below wants AL and pt_org wants BX,
                                    ; so the mode has to outlive both
    mov [pt_fsize], cx              ; DX:CX = the file's size (SPEC.md 38.6),
    mov [pt_fsize+2], dx            ; banked FIRST for the same reason - the
                                    ; copy below uses CX as its counter
    mov si, di
    mov di, pt_name
    mov cx, PT_NAMEMAX              ; bounded even though SPEC.md 38.6 promises
.copy:                              ; 12 or fewer: a package that trusts a
    mov al, [es:si]                 ; promise is a package with an overrun.
    mov [di], al                    ; The name buffer is the KERNEL's and ES
    or al, al                       ; points there on entry (SPEC.md 20.1/38.6)
    jz .copied
    inc si
    inc di
    loop .copy
    mov byte [di], 0
.copied:
    mov bx, [pt_win]
    call pt_org                     ; the window moved while the dialog was up
    cmp byte [pt_dmode], FDLG_SAVE
    je .save

    ; --- refuse before the disk, not after it (SPEC.md 38.6) ----------------
    ; The decoders below judge a picture by its first bytes, which used to
    ; mean reading the WHOLE file to find out it was not one - and on a
    ; 4.77MHz machine a wrong pick then costs exactly what a right one does.
    ; The dialog now hands us the name and the size, so both refusals are
    ; free: no toast, no staging claim, no motor.
    call pt_readable
    jc .badfile
    mov ax, [pt_fsize]              ; a size we could never stage is the other
    mov dx, [pt_fsize+2]            ; one. PT_STAGE_MAX is the cap, and the
    mov bx, ax                      ; heap's largest run is the real limit
    or bx, dx
    jz .sizeok                      ; 0 = the dialog had no size (a typed
                                    ; name): let the old path answer
    add ax, 15                      ; bytes -> paragraphs, rounded up, across
    adc dx, 0                       ; 32 bits
    mov cl, 4
    shr ax, cl
    mov cl, 12
    shl dx, cl
    or ax, dx                       ; AX = paragraphs the file needs
    cmp ax, PT_STAGE_MAX * 64
    ja .toobig
    push ax
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P            ; AX = the largest free run
    pop bx
    cmp ax, bx
    jb .toobig
.sizeok:

                                    ; NO 'Loading...' here, and that is still
                                    ; right. It said what SPEC.md 12.8's
                                    ; file-activity widget says better - a live
                                    ; bar rather than a static line - and it
                                    ; said it over the widget's own pixels,
                                    ; which is why fpg_begin used to retire it a
                                    ; moment after it went up. Since SPEC.md
                                    ; 59.8 the strip is in the clock's field and
                                    ; would simply survive beside the widget,
                                    ; saying the same thing twice; the decision
                                    ; stands on the first reason alone.
                                    ;
                                    ; **THE DECODE IS THE OTHER HALF AND IT
                                    ; DOES SAY SO** (SPEC.md 42.15): pt_load
                                    ; toasts 'Decoding BMP'/'Decoding GIF' at
                                    ; the point the read ENDS, where the widget
                                    ; has nothing left to report and the machine
                                    ; is quiet for seconds. That is the SAVE
                                    ; below's argument exactly - an encode comes
                                    ; first there and the widget cannot see it -
                                    ; arriving at the other end of the file
    mov si, pt_name
    call pt_load
    jmp short .draw
.badfile:
    mov word [pt_msgp], pt_s_badpic ; nothing was claimed and nothing was
    jmp short .draw                 ; read: the canvas is untouched
.toobig:
    mov word [pt_msgp], pt_s_bigpic
    jmp short .draw
.save:                              ; ...and a save is the mirror of it: a GIF
                                    ; says `Encoding GIF` for the encode the
                                    ; widget cannot see, then retires it so
                                    ; the write shows the bar (pt_gif_out,
                                    ; SPEC.md 42.14)
    call pt_save
.draw:
    cmp byte [pt_wchg], 0           ; a load that resized the window has to
    je .plain                       ; repaint the DESKTOP too, not just us:
    mov byte [pt_wchg], 0           ; the old frame is still on the glass
    mov bx, [pt_win]
    mov cx, [pt_tpl + WT_W]
    mov dx, [pt_tpl + WT_H]
    call OSAPI_WM_RESIZE            ; clamp, re-fit and repaint the lot
    jmp short .toast                ; (SPEC.md 11.1), which re-enters our
                                    ; W_PAINT at the picture's size
.plain:
    call pt_repaint
.toast:
    mov si, [pt_msgp]               ; the outcome, on top of the fresh picture
    or si, si
    jz .out
    call pt_msg_show
.out:
    cmp byte [pt_qclose], 0         ; SPEC.md 42.16: this Save As was the close
    je .stay                        ; question's, so finish the close it
    mov byte [pt_qclose], 0         ; interrupted - but only if the write
    cmp byte [pt_dirty], 0          ; happened, which is the flag itself and
    jne .stay                       ; not a second test
    mov bx, [pt_win]
    call OSAPI_WM_CLOSE
.stay:
    ret

; -----------------------------------------------------------------------------
; pt_save - write pt_name out in the format the menu verb asked for
; in:  [pt_sfmt] = 0 BMP / 1 GIF; UI task, gfx lock held
; out: [pt_msgp] = the toast to show; preserves all registers
;
; The name is coerced to the verb's extension first (pt_setext), so "Save Gif"
; on PICTURE.BMP writes PICTURE.GIF rather than GIF bytes into a file whose
; name promises a bitmap.
; -----------------------------------------------------------------------------
pt_save:
    push ax
    push bx
    push cx
    push dx
    push si
    push es
    mov word [pt_msgp], pt_s_wrote
    call pt_setext
    mov si, pt_name
%ifdef PTF_GIF
    cmp byte [pt_sfmt], 0
    je .bmp
    call pt_alloc_lzw               ; the tables, for the length of this file
    jnc .gif
    mov word [pt_msgp], pt_s_ng
    jmp .out
.gif:
    call pt_gif_out
    call pt_free_lzw                ; ...and straight back
    jmp .out
%endif                              ; ...with no encoder [pt_sfmt] is always 0
.bmp:                               ; and this is the only road out
    ; --- one write, and no 64KB ceiling on it any more (SPEC.md 18.4.1). The
    ; canvas is one contiguous claim with the DIB at offset 0, which is
    ; exactly the segment run the write walks - so DX:AX goes straight into
    ; DX:CX and a full-screen picture saves whole.
    mov ax, [pt_ch]
    mul word [pt_stride]            ; DX:AX = pixel bytes
    add ax, [pt_hdrsz]
    adc dx, 0
    mov cx, ax                      ; DX:CX = the file's 32-bit length
    call pt_bmp_hdr                 ; re-stamp it: the live size is the truth
%ifndef PT_ONEBIT
    ; **A PLANAR CANVAS IS NOT A BMP** (SPEC.md 42.13.5). On a colour adapter
    ; the rows are four planes (42.13), and this write is the one codec that
    ; never went through pt_line_get - it writes the canvas AS the file - so
    ; on VGA and EGA it saved four quarter-width bit-planes under a 4bpp
    ; header, and the picture reopened as four squeezed copies. The canvas
    ; goes PACKED for the write and back after it, in place: no claim, so no
    ; new way to fail, and 42.13.1.2's fused converters both ways. Undo's row
    ; marks are banked across the pair - each converter drops them, but the
    ; undo image is never touched and is in the planar format again by the
    ; time anything reads them. A packed canvas makes the pair two tests.
    push word [pt_uy1]
    push word [pt_uy2]
    mov al, [pt_planar]
    push ax                         ; AL = was it planar
    call pt_topacked                ; (nothing when it is not)
%endif
    call pt_pin                     ; PINNED across the write (SPEC.md
    mov ax, [pt_base]               ; 66.5.7.1): the kernel holds ES:BX into
    mov es, ax                      ; the canvas for the whole call
    xor bx, bx                      ; ES:BX = the DIB, header and all
    call OSAPI_FILE_WRITE           ; SI is still the name - in one call
                                    ; past 64KB on kern_mega too, whose file
                                    ; layer steps a selector buffer's window
                                    ; (dskw_hicarry, KERN-MEGA-MEMORY-PLAN MC7)
    call pt_unpin                   ; ...and movable again, CF untouched
%ifndef PT_ONEBIT
    pop bx                          ; BL = was it planar (`pop` writes no flag)
    pushf                           ; the write's CF, across the way back
    or bl, bl
    jz .packed
    call pt_toplanar                ; preserves every register: AX is still
.packed:                            ; the FERR_* pt_ferr reads
    popf
    pop word [pt_uy2]
    pop word [pt_uy1]
%endif
    jnc .wrote
    call pt_ferr
    jmp short .out
.wrote:
    mov byte [pt_trunc], 0          ; what is on disk now IS what we hold
.out:
    cmp word [pt_msgp], pt_s_wrote  ; SPEC.md 42.16: still the toast this
    jne .stillowed                  ; opened with, so nothing overwrote it
    mov byte [pt_dirty], 0          ; with a reason it did not write
.stillowed:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_load - read a picture in under the name in SI
; in:  SI = NUL 8.3 name; UI task, gfx lock held
; out: [pt_msgp] = the toast; the canvas replaced on success;
;      preserves all registers
; -----------------------------------------------------------------------------
pt_load:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov word [pt_msgp], pt_s_opened
    mov ax, PT_STAGE_MAX * 64
    call pt_stage                   ; ES:0000 = somewhere to put the file, and
    jc .nostage                     ; DX:CX = how much of it there is
    mov es, [pt_gseg]
    xor bx, bx
.rd:
    ; The destination advances by SEGMENT (SPEC.md 18.4.1), so a picture whose
    ; file runs past 64KB - which a full-screen canvas's BMP does - loads in
    ; one call instead of being refused. ES:BX is the base and the buffer
    ; starts at ES:0000, which is what both decoders already assume; DX:CX is
    ; the capacity, and the size comes back in DX:AX.
    call OSAPI_FILE_READ
    jnc .got
    call pt_ferr
    jmp .out                        ; NEAR: the decode toasts below put .out
                                    ; out of a short jump's reach from here
.got:
    mov [pt_fsz], ax                ; DX:AX is the file's 32-bit size, and the
    mov [pt_fsz+2], dx              ; decoders read it from here
    call pt_stagefit                ; ...and the staging claim gives back what
                                    ; the file did not need, BEFORE pt_adopt
                                    ; goes looking for a canvas and an undo
                                    ; image. Nothing knows the size until the
                                    ; read reports it, so the claim was for
                                    ; the largest run the heap had
    or dx, dx
    jnz .sz32
    cmp ax, 64
    jb .bad
.sz32:
    cmp word [es:0], 0x4D42         ; 'BM'
    je .bmp
%ifdef PTF_GIF
    cmp word [es:0], 0x4947         ; 'GI'
    je .gifin
%else
    cmp word [es:0], 0x4947         ; ...and with no decoder a GIF is a format
    je .nofmt                       ; THIS BUILD has not got (SPEC.md 42.22).
%endif                              ; Named, rather than left to fall into
                                    ; .bad: "Only BMP" is the true answer and
                                    ; "Unreadable picture" is not
    cmp word [es:0], 0xD8FF         ; JPEG SOI
    je .nofmt
.bad:
    mov word [pt_msgp], pt_s_badpic
    jmp short .out
.nofmt:
    mov word [pt_msgp], pt_s_nofmt
    jmp short .out
%ifdef PTF_GIF
.gifin:
    cmp word [pt_fsz+2], 0          ; the GIF decoder is 16-bit end to end and
    jne .gifbig                     ; deliberately so (SPEC.md 42.6): every
                                    ; offset into the stream is a word, and
                                    ; pt_gdeblk flattens the sub-blocks with
                                    ; one rep movsb inside one segment. A GIF
                                    ; is COMPRESSED - the 448x280 test picture
                                    ; is 1,285 bytes where its BMP is 62,838 -
                                    ; so 64KB of GIF is a picture far past
                                    ; PT_GDIM_MAX. Refuse it; do not truncate
    call pt_alloc_lzw               ; the tables, for the length of this file
    jnc .gif
    mov word [pt_msgp], pt_s_ng
    jmp short .out
.gif:
    mov si, pt_s_decgif             ; **SAY WHAT IS HAPPENING NOW** (SPEC.md
    call pt_msg_show                ; 42.14). The read is over, so SPEC.md
                                    ; 12.8's widget has nothing left to report
                                    ; and the machine is about to go quiet for
                                    ; the length of an LZW decode - 125,000
                                    ; pixels on a full-screen picture. This is
                                    ; pt_save's 'Saving...' at the other end of
                                    ; the same argument, and toast_now is what
                                    ; puts it on the glass before the silence
                                    ; rather than after it (SPEC.md 59.4)
    call OSAPI_CUR_BUSY             ; ...AND THE POINTER SAYS IT TOO (SPEC.md
                                    ; 7.5.4). The message names the operation
                                    ; ONCE and then sits there; the clock
                                    ; is what a hand moving over a dead machine
                                    ; asks and gets an answer to. No teardown:
                                    ; the kernel took the lock around this
                                    ; callback and its gfx_unlock is what puts
                                    ; the arrow back, so an early return and a
                                    ; refused decode both end with the pointer
                                    ; right. CF is ignored deliberately - a
                                    ; refusal costs the picture and nothing
                                    ; else - and the `pushf` below is what
                                    ; would have carried it anyway
    call pt_gif_in                  ; the magic decides, not the extension
    pushf
    call pt_free_lzw                ; ...and straight back, error or not
    popf
    jc .gifbad
    mov byte [pt_sfmt], 1           ; SPEC.md 42.16.1: the document is a GIF,
    jmp short .out                  ; so the close question writes one back
.gifbad:
    mov [pt_msgp], si
    jmp short .out
%endif   ; PTF_GIF
.bmp:
    mov si, pt_s_decbmp             ; ...and the same for a bitmap, which is
    call pt_msg_show                ; row-by-row rather than LZW and still
                                    ; seconds at 466x110 on the target machine
    call OSAPI_CUR_BUSY             ; ...and the same (SPEC.md 7.5.4): row by
                                    ; row is not faster than LZW, it is only
                                    ; simpler
    call pt_bmp_in                  ; DX:AX = the byte count read
    jc .bmpbad
    mov byte [pt_sfmt], 0           ; ...and a bitmap stays a bitmap
    jmp short .out
.bmpbad:
    mov [pt_msgp], si               ; SI = why not
    jmp short .out
.nostage:
    mov word [pt_msgp], pt_s_nostage
    jmp short .out
.gifbig:
    mov word [pt_msgp], pt_s_gifbig
.out:
    cmp word [pt_msgp], pt_s_opened ; SPEC.md 42.16, and the same test: the
    jne .stillowed                  ; decode WROTE the canvas through
    mov byte [pt_dirty], 0          ; pt_line_put, so this has to come after
.stillowed:                         ; it and not before
    call pt_unstage                 ; the staging buffer goes straight back:
    jmp pt_ld_7                     ; it is the biggest thing this app holds
                                    ; and it is wanted for one decode

; -----------------------------------------------------------------------------
; pt_stage - a transient buffer for a file being decoded or encoded
; in:  AX = the most PARAGRAPHS worth taking (a KB constant * 64)
; out: CF=0 with [pt_gseg] set and DX:CX = its byte capacity, or CF=1;
;      preserves every other register
;
; A TRANSIENT claim, sized from what the heap actually has (SPEC.md 42.6).
; This used to borrow the undo image - "the biggest single buffer we have" -
; and, when there was no undo image, the flood-fill stack: PT_SC_KB, twelve
; kilobytes, which was the real ceiling on what Paint could open. Both were
; written before there was an allocator to ask, and borrowing the undo image
; is also why opening a picture threw away the undo history. Neither is a
; reason any more.
;
; The claim is capped at PT_STAGE_MAX and floored at nothing: a machine that
; can spare 8KB opens an 8KB picture, which is what the fallbacks used to be
; for. Refusal is an ordinary path and says so.
; -----------------------------------------------------------------------------
pt_stage:
    push ax
    push bx
    mov [pt_stgkb], ax              ; the caller's cap, across the AVAIL call
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P            ; AX = the largest free run, paragraphs
    cmp ax, [pt_stgkb]
    jbe .kb
    mov ax, [pt_stgkb]
.kb:
    or ax, ax
    jz .no
    mov [pt_stgkb], ax
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P            ; out CF=0 and DX = the base segment
    jc .no
    mov [pt_gseg], dx
    mov ax, [pt_stgkb]              ; DX:CX = paragraphs * 16, 32-bit
    mov dx, ax
    mov cl, 4
    shl ax, cl
    mov cl, 12
    shr dx, cl
    mov cx, ax
    clc
    jmp short .out
.no:
    mov word [pt_gseg], 0
    stc
.out:
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_stagefit - shrink the staging claim to the bytes actually read
; in:  [pt_fsz] = the 32-bit size
; out: nothing (every register but BX - OSAPI_MEM_P's verb, which pt_load,
;      the one caller, banks - and the flags preserved)
;
; A shrink always succeeds in place (SPEC.md 50.3.1), so this cannot fail and
; cannot move the buffer. It matters because pt_adopt runs next and wants a
; canvas claim and an undo image, and until this call the staging is holding
; the largest free run the heap had.
; -----------------------------------------------------------------------------
pt_stagefit:
    pushf
    push ax
    push cx
    push dx
    mov ax, [pt_fsz]
    mov dx, [pt_fsz+2]
    add ax, 16                      ; -> paragraphs, 32-bit, and ONE BYTE OVER:
    adc dx, 0                       ; pt_gbits reads a word and a byte at its
                                    ; cursor, which can be the file's last
                                    ; byte, and a claim of 64KB or less is a
                                    ; selector on kern_mega whose limit is the
                                    ; claim - so a file of whole KB faulted
    mov cl, 4
    shr ax, cl
    mov cl, 12
    shl dx, cl
    or ax, dx                       ; AX = paragraphs (a file this big cannot exist on
    or ax, ax                       ; the media, so this cannot overflow)
    jnz .kb
    inc ax                          ; an empty claim is not a claim
.kb:
    cmp ax, [pt_stgkb]              ; ...and only ever a SHRINK: a file that
    jae .out                        ; filled the claim keeps it as it is
    mov dx, [pt_gseg]
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P
    jc .out
    mov [pt_gseg], dx
.out:
    pop dx
    pop cx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; pt_unstage - hand the staging buffer back
; out: nothing (all registers and the flags preserved)
; -----------------------------------------------------------------------------
pt_unstage:
    pushf
    push ax
    push dx
    mov dx, [pt_gseg]
    or dx, dx
    jz .out
    call OSAPI_MEM_FREE
    mov word [pt_gseg], 0
.out:
    pop dx
    pop ax
    popf
    ret

; pt_ferr - a FERR_* code in AX into [pt_msgp], in the KERNEL'S words
; out: nothing; preserves all registers
;
; OSAPI_FERR_TEXT (SPEC.md 18.4.11) answers the Disk window's own string at
; ES:SI - anything unexpected reads as a disk error there too - and [pt_msgp]
; is a pointer into THIS segment that the toast is said from later, so the
; words are copied into pt_ferrbuf rather than carried as a table of our own
pt_ferr:
    push ax
    push si
    push di
    push es
    call OSAPI_FERR_TEXT
    mov di, pt_ferrbuf
    mov [pt_msgp], di
.cp:
    es lodsb                        ; DF = 0 is the system contract
    mov [di], al
    inc di
    or al, al
    jnz .cp
    pop es
    pop di
    pop si
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_bmp_in - decode the staged BMP into the canvas
; in:  ES = the staging segment, [pt_fsz] = the 32-bit byte count read;
;      gfx lock held
; out: CF=0 done, CF=1 with SI = the reason; preserves all other registers
;      except ES, which the row loop re-points per row (pt_srowset)
;
; Everything about the header is checked before anything is believed: the
; magic, both halves of every dword that must be zero, the bit depth, the
; compression, and above all that the pixel data the header describes fits
; inside the bytes actually read. The file came off a floppy someone else
; wrote (SPEC.md 19: every byte is hostile), and the destination is a segment
; nobody else can see.
;
; The image is placed at the top-left corner: a bigger picture is cropped, a
; smaller one leaves white, and the canvas geometry never changes - the window
; is sized to the screen, not to the file.
; -----------------------------------------------------------------------------
pt_bmp_in:
    push ax
    push bx
    push cx
    push dx
    push di
    mov ax, [es:10]                 ; bfOffBits, both halves: a picture past
    mov [pt_boff], ax               ; the 64KB horizon has pixel data past it
    mov ax, [es:12]                 ; too, and this is where that used to be
    mov [pt_boff+2], ax             ; refused (SPEC.md 42.6)
    cmp word [es:16], 0
    jne .bad
    mov ax, [es:14]                 ; biSize: BITMAPINFOHEADER or later
    cmp ax, 40
    jb .bad
    mov [pt_bhsz], ax
    cmp word [es:20], 0
    jne .bad
    mov ax, [es:18]                 ; biWidth
    or ax, ax
    jz .bad
    mov [pt_bw], ax
    mov ax, [es:22]                 ; biHeight, signed: negative = top-down
    mov dx, [es:24]
    mov byte [pt_btd], 0
    or dx, dx
    jz .hpos
    cmp dx, 0xFFFF
    jne .bad
    neg ax
    mov byte [pt_btd], 1
.hpos:
    or ax, ax
    jz .bad
    mov [pt_bh], ax
    cmp word [es:30], 0             ; biCompression must be BI_RGB: no RLE4,
    jne .nocomp                     ; no RLE8, no bitfields
    cmp word [es:32], 0
    jne .nocomp
    mov ax, [es:28]                 ; biBitCount
    mov [pt_bpp], ax
    cmp ax, 1
    je .depth
    cmp ax, 4
    je .depth
    cmp ax, 8
    je .depth
    cmp ax, 24
    je .depth
    jmp .nodepth
.depth:
    ; --- source stride: ((w*bpp + 31) / 32) * 4 ---------------------------
    mov ax, [pt_bw]
    mul word [pt_bpp]
    or dx, dx
    jnz .big
    add ax, 31
    jc .big
    and al, 0xE0                    ; (/ 32 * 4 is "drop the low five bits,
    shr ax, 1                       ; then / 8")
    shr ax, 1
    shr ax, 1
    mov [pt_bstr], ax
    ; --- and the pixel data must be inside what we read, in 32 bits -------
    ; rows x stride is the number this used to give up on: 448 x 326 is
    ; 73,024 and every picture worth the resizable canvas passes 65,535. It
    ; is a dword here, added to a dword bfOffBits and compared against the
    ; dword the read reported (SPEC.md 42.6).
    mov ax, [pt_bh]
    mul word [pt_bstr]              ; DX:AX = the pixel bytes
    add ax, [pt_boff]
    adc dx, [pt_boff+2]
    jc .big                         ; past 4GB: a hostile header, not a file
    cmp dx, [pt_fsz+2]
    ja .big
    jb .fits
    cmp ax, [pt_fsz]
    ja .big
.fits:
    ; --- the palette, mapped to our sixteen -------------------------------
    cmp word [pt_bpp], 24
    je .size
    call pt_bmp_pal
    ; --- the canvas becomes the picture's size, as far as it can go --------
.size:
    xor al, al                      ; SPEC.md 42.23.6: a 1bpp BMP whose two
    cmp word [pt_bpp], 1            ; palette entries are a dark/light pair -
    jne .fmt                        ; the depth alone would accept red on blue
    call pt_mono2
.fmt:
    call pt_fmtpick                 ; ...and this must run BEFORE pt_adopt
    mov ax, [pt_bw]
    mov dx, [pt_bh]
    call pt_adopt
    call pt_tredo                   ; ...and the Save fence AFTER it
    xor di, di                      ; DI = destination row
.row:
    cmp di, [pt_ch]
    jae .done
    cmp di, [pt_bh]
    jae .done
    mov ax, di                      ; source row: bottom-up unless biHeight
    cmp byte [pt_btd], 0            ; said otherwise
    jne .top
    mov ax, [pt_bh]
    dec ax
    sub ax, di
.top:
    mul word [pt_bstr]              ; DX:AX = the row's 32-bit byte offset...
    add ax, [pt_boff]
    adc dx, [pt_boff+2]
    call pt_srowset                 ; ...as a (segment, offset) pair, which is
    call pt_bmp_row                 ; how the CANVAS has been addressed since
                                    ; it outgrew a segment (the row table)
    call pt_line_put                ; -> the canvas row DI
    inc di
    jmp short .row
.done:
    call pt_wfollow                 ; the window follows the picture's size
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.bad:
    mov si, pt_s_badpic
    jmp short .fail
.nocomp:
    mov si, pt_s_nocomp
    jmp short .fail
.nodepth:
    mov si, pt_s_nodepth
    jmp short .fail
.big:
    mov si, pt_s_badpic
.fail:
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; pt_bmp_pal - build pt_pmap: the file's palette entries -> our sixteen
; in:  ES = PT_CBSEG, [pt_bhsz], [pt_bpp]
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_bmp_pal:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov ax, [es:46]                 ; biClrUsed, or the depth's full table
    cmp word [es:48], 0
    jne .full
    or ax, ax
    jnz .have
.full:
    mov cl, [pt_bpp]                ; no biClrUsed: the depth's full table
    mov ax, 1
    shl ax, cl                      ; (bpp is 1, 4 or 8 on this path)
.have:
    cmp ax, 256
    jbe .cap
    mov ax, 256
.cap:
    mov cx, ax
    mov si, 14
    add si, [pt_bhsz]               ; the table follows the info header
    jc .out
    xor di, di
.ent:
    ; --- AND ENDS INSIDE THE FILE. biSize and biClrUsed are the header's
    ; word and nothing checked the table against the bytes read: in real
    ; mode an entry past them maps whatever memory follows, but a staging
    ; claim of 64KB or less is an LDT selector on kern_mega (OS88_HIGHMEM)
    ; whose limit is the claim, and that read is a #GP. The entries a file
    ; does not hold keep the map they had
    mov ax, si
    add ax, 4                       ; this entry's end...
    jc .out
    cmp word [pt_fsz+2], 0
    jne .in
    cmp ax, [pt_fsz]
    ja .out                         ; ...past the bytes read: stop
.in:
    push cx                         ; CX is the entry counter AND half of
                                    ; pt_map16's argument (CH = green): load
                                    ; the colour only with the count stacked,
                                    ; or the loop runs 65,000 times and walks
                                    ; pt_pmap straight out of the package
    mov dl, [es:si]                 ; RGBQUAD: blue, green, red, reserved
    mov ch, [es:si+1]
    mov cl, [es:si+2]
    call pt_map16
    mov [pt_pmap+di], al
    pop cx
    add si, 4
    inc di
    dec cx
    jnz .ent
.out:
    jmp pt_ld_6

; -----------------------------------------------------------------------------
; pt_map16 - the nearest of the sixteen EGA colours
; in:  CL = red, CH = green, DL = blue
; out: AL = colour index; preserves all other registers
;
; Weighted city-block distance (2R + 3G + B), which fits a word at every step
; and orders sixteen widely-spaced colours the same way a sum of squares
; would - without the 32-bit accumulator one would need.
; -----------------------------------------------------------------------------
pt_map16:
    push bx
    push cx
    push dx
    push si
    push di
    mov si, pt_pal_rgb
    mov word [pt_mbest], 0xFFFF
    mov byte [pt_mbi], 0
    xor bx, bx
.cand:
    mov al, cl
    sub al, [si]
    jnc .r
    neg al
.r:
    xor ah, ah
    mov di, ax
    add di, ax                      ; 2 * |dr|
    mov al, ch
    sub al, [si+1]
    jnc .g
    neg al
.g:
    xor ah, ah
    add di, ax
    add di, ax
    add di, ax                      ; + 3 * |dg|
    mov al, dl
    sub al, [si+2]
    jnc .b
    neg al
.b:
    xor ah, ah
    add di, ax                      ; + |db|
    cmp di, [pt_mbest]
    jae .next
    mov [pt_mbest], di
    mov [pt_mbi], bl
.next:
    add si, 3
    inc bx
    cmp bx, 16
    jb .cand
    mov al, [pt_mbi]
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_srowset - point ES:[pt_srow] at the staged file's byte DX:AX
; in:  DX:AX = a 32-bit offset into the staging buffer
; out: ES = the segment, [pt_srow] = an offset of 0..127 (under kern_mega,
;      where the staging claim is a selector, the row's 32KB window and the
;      offset in it - pt_layout's .win); clobbers ES and [pt_srow] only
;
; dskw_norm's arithmetic (SPEC.md 18.4.1) inside an app, and the same reason:
; the paragraph part of the offset goes into the segment, so what is left is
; small enough that nothing added to it can carry. A row is at most
; [pt_cols] x 3 bytes wide and [pt_cols] is the canvas's width, so the
; per-column offsets pt_bmp_row builds on top of this cannot reach a segment
; boundary from an offset under 128. EIGHT paragraphs and not one: on kern_mega
; only a multiple of 8 paragraphs is a segment (KERN-MEGA-PLAN 3.1) - any
; other is a #GP or, with bit 2 set, an LDT alias at another base - and
; [pt_gseg] is a claim, so 512-aligned.
; -----------------------------------------------------------------------------
pt_srowset:
    push ax
    push cx
    push dx
    mov cx, [pt_gseg]               ; A SELECTOR (every claim, on kern_mega in
    test cl, 4                      ; protected mode) is addressed through the
    jz .seg                         ; 32KB window the row starts in, as the
    mov cx, ax                      ; canvas is (pt_layout's .win): a row is
    and cx, 0x7FFF                  ; at most [pt_cols] x 3 bytes, so it fits
    mov [pt_srow], cx               ; the window it starts in with room over
    shl ax, 1
    rcl dx, 1
    mov ax, dx                      ; AX = the window
    mov dx, [pt_gseg]
    call pt_subwin
    mov es, dx
    jmp short .out
.seg:
    mov cx, ax
    and cx, 127                     ; the offset that survives...
    mov [pt_srow], cx
    mov cl, 4                       ; ...and the paragraphs that do not
    shr ax, cl
    mov cl, 12
    shl dx, cl                      ; the high word's paragraphs are its low
    or ax, dx                       ; four bits shifted up: 20 bits of
    and al, 0xF8                    ; address is 16 bits of paragraph, in
    add ax, [pt_gseg]               ; eights
    mov es, ax
.out:
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_bmp_row - one source row into pt_line as colour indices
; in:  ES:[pt_srow] = the row (pt_srowset), [pt_cols], [pt_bpp]
; out: pt_line filled; preserves all registers except ES, which the caller
;      re-points per row anyway
;
; A line buffer rather than a direct canvas write, because the source is in ES
; and the destination is in another segment entirely; DS has to stay on the
; kernel segment for pt_pmap and pt_rowtab. pt_line_put then packs it.
; -----------------------------------------------------------------------------
pt_bmp_row:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    xor di, di                      ; DI = column
.col:                               ; ONE dispatch, at the loop top: the depth
    cmp word [pt_bpp], 24           ; cannot change inside a row, but a second
    je .rgb                         ; copy of this ladder at the bottom cost 21
    cmp word [pt_bpp], 8            ; bytes to say so
    je .idx8
    cmp word [pt_bpp], 4
    je .idx4
; --- 1bpp -------------------------------------------------------------------
    mov bx, di
    shr bx, 1
    shr bx, 1
    shr bx, 1
    add bx, [pt_srow]
    mov ah, [es:bx]
    mov cx, di
    and cl, 7
    xor cl, 7                       ; bit 7 is the leftmost pixel
    shr ah, cl
    mov al, ah
    and al, 1
    jmp short .store
; --- 4bpp -------------------------------------------------------------------
.idx4:
    mov bx, di
    shr bx, 1
    add bx, [pt_srow]
    mov al, [es:bx]
    test di, 1
    jnz .lo4
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
.lo4:
    and al, 0x0F
    jmp short .store
; --- 8bpp -------------------------------------------------------------------
.idx8:
    mov bx, di
    add bx, [pt_srow]
    mov al, [es:bx]
    jmp short .store
; --- 24bpp ------------------------------------------------------------------
.rgb:
    mov ax, di
    mov bx, 3
    mul bx
    add ax, [pt_srow]
    mov bx, ax
    mov dl, [es:bx]                 ; blue, green, red
    mov ch, [es:bx+1]
    mov al, [es:bx+2]
    mov cl, al
    call pt_map16                   ; AL = our nearest colour: no pt_pmap
    mov [pt_line+di], al            ; indirection for a true-colour source
    jmp short .next
.store:
    xor bx, bx
    mov bl, al
    mov al, [pt_pmap+bx]
    mov [pt_line+di], al
.next:
    inc di
    cmp di, [pt_cols]
    jb .col
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_line_put - pack pt_line into canvas row DI (canvas only, no screen)
; in:  DI = canvas row, [pt_cols] = pixels in pt_line
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_line_put:
    push ax                         ; SPEC.md 42.18: a decoded file row and the
    push bx                         ; line tool's, both the width of pt_line
    push cx
    push dx
    mov bx, di
    mov dx, di
    xor ax, ax
    mov cx, [pt_cw]
    dec cx
    call pt_imark
    pop dx
    pop cx
    pop bx
    pop ax
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov ax, di
    call pt_rowset                  ; ES:DI = the row, which is where BOTH
    mov bx, di                      ; paths start writing, and BX the copy the
%ifndef PT_ONEBIT                   ; (one bit is all the small arm has)
    cmp byte [pt_1bpp], 0           ; planar one keeps while DI walks a plane
    jne .one
    cmp byte [pt_planar], 0
    jne .planar
    ; --- TWO PIXELS ARE ONE BYTE, so take them in pairs (SPEC.md 42.13.1.4):
    ; `lodsw` brings both, one shift and an `or` make the byte, and `stosb`
    ; places it. The loop this replaced decided PER PIXEL which nibble it was
    ; holding, re-derived the destination byte from the column every time, and
    ; asked on every even pixel whether it was the last one in the row - 185
    ; cycles a pixel on a 4.77MHz 8088, against 32 clocks of actual work.
.col:
    mov si, pt_line                 ; ES:DI already walks the row's BYTES and
    mov cl, 4                       ; DS:SI now walks its PIXELS
    mov bx, [pt_cols]
    shr bx, 1                       ; whole pairs, and ZF says there are none
    jz .codd
.cpair:
    lodsw                           ; AL = the even pixel, AH = the odd one
    shl al, cl
    and ah, 0x0F
    or al, ah
    stosb
    dec bx
    jnz .cpair
.codd:
    test byte [pt_cols], 1
    jz .done                        ; the row ended on a byte boundary
    lodsb                           ; a LONE final pixel is merged rather than
    shl al, cl                      ; written: the low nibble past [pt_cols]
    mov ah, [es:di]                 ; is not this row's to touch, which is the
    and ah, 0x0F                    ; same promise the planar path's partial
    or al, ah                       ; byte column makes
    mov [es:di], al
    jmp .done
%endif

    ; --- ONE BIT (SPEC.md 42.23): eight pixels build ONE byte, bit 7 leftmost,
    ; and a row that ends mid-byte is merged rather than written - the pixels
    ; past [pt_cols] are not this row's to touch, which is the promise both
    ; other paths make.
    ;
    ; THE REDUCTION IS INLINE and not a `pt_lit` call, for SPEC.md 42.13.1.4's
    ; reason rather than for the clocks: this is the BMP and GIF decoders'
    ; inner loop, every row of every picture opened, and a `call`/`ret` per
    ; pixel is thirty cycles around fourteen of work.
    ; --- ONE BIT A PIXEL (SPEC.md 42.23, 42.25) -----------------------------
    ; EIGHT PIXELS STRAIGHT-LINE, and the reason is §42.13.1.4's exactly: on
    ; an 8088 this loop is bound by INSTRUCTION FETCH, 4.34 clocks a byte, so
    ; what it costs is what it is spelled with. The first version read two
    ; 16-bit class masks and did `shr ax, cl` on each - 8 + 4 PER BIT, up to
    ; 68 clocks apiece - inside a rolled per-pixel loop, and measured 199
    ; cycles a pixel against the packed path's 49.
    ;
    ; `xlatb` is the whole answer: one byte, DS:[BX+AL], the table indexed by
    ; the colour. The PHASE - is this pixel's (x+y) even or odd - is the row's
    ; parity picking the base and `or al, 16` on the odd steps, both folded
    ; into a straight-line eight so no per-pixel test survives.
    ;
    ; `and al, 15` STAYS, and it is not defensive habit: pt_line holds what
    ; pt_pmap mapped, and pt_pmap is 256 bytes of which a picture fills only
    ; biClrUsed entries - so an 8bpp BMP declaring two colours and then using
    ; index 200 reads an UNINITIALISED entry (SPEC.md 42.6's rule that a byte
    ; off a disk is hostile). The old code masked; dropping it would index a
    ; 16-byte table with whatever that byte held.
.one:
    cld
    mov bx, pt_bitEO                ; AX IS STILL THE ROW - pt_rowset preserves
    test al, 1                      ; it - so the phase is free here: x=0 on an
    jz .oph                         ; even row is (x+y) EVEN, on an odd row ODD
    mov bx, pt_bitOE
.oph:
    mov si, pt_line
    mov dx, [pt_cols]
    or dx, dx
    jz .done
%macro PTBIT1 1                     ; one pixel; %1 = 0 even x, 16 odd
    lodsb
    and al, 15
  %if %1
    or al, 16
  %endif
    xlatb
    shl cl, 1
    or cl, al
%endmacro
.o8:
    cmp dx, 8
    jb .otail
    xor cl, cl
    PTBIT1 0
    PTBIT1 16
    PTBIT1 0
    PTBIT1 16
    PTBIT1 0
    PTBIT1 16
    PTBIT1 0
    PTBIT1 16
    mov al, cl
    stosb                           ; a WHOLE byte: nothing to preserve in it
    sub dx, 8
    jmp short .o8

    ; --- the ragged end, 1..7 pixels, which MERGES rather than writes: the
    ; pixels past [pt_cols] are not this row's to touch (SPEC.md 42.23.6)
.otail:
    or dx, dx
    jz .done
    ; **THE PHASE STARTS EVEN HERE, ALWAYS.** The loop above consumed a whole
    ; number of BYTES, so x is a multiple of 8 and this pixel's (x+y) parity
    ; is the row's - which is what the table base already encodes. Deriving it
    ; from the pixels REMAINING instead reads the phase backwards on an odd
    ; count, and the picture comes out with its dither inverted in the last
    ; byte of every row.
    mov cx, dx                      ; CX = n, 1..7 (DH is 0 here: n < 8)
    xor dh, dh                      ; DH = the phase, 0 then 16 then 0...
    xor ah, ah                      ; AH = the byte being built
.otbit:
    lodsb
    and al, 15
    or al, dh
    xlatb
    shl ah, 1
    or ah, al
    xor dh, 16
    loop .otbit
    ; DL is still n. The n bits sit at the BOTTOM of AH and belong at the top,
    ; and the 8-n below them belong to whatever the row already holds.
    mov cl, 8
    sub cl, dl
    shl ah, cl                      ; CL = 8-n: the bits to their places
    mov cl, dl
    mov al, 0xFF
    shr al, cl                      ; CL = n: AL = the low 8-n, NOT ours
    and al, [es:di]
    or al, ah
    stosb
%ifndef PT_ONEBIT
    jmp .done
    ; --- FOUR PLANES: eight pixels build four bytes, and the LAST byte of a
    ; row whose width is not a multiple of 8 is merged rather than written -
    ; the pixels past [pt_cols] are not this row's to touch, which is the same
    ; promise the packed path's final-nibble case makes.
.planar:
    mov di, bx
    mov ax, [pt_cols]               ; SI walks pt_line as a POINTER from here
    add ax, pt_line                 ; down, so the byte column's eight loads
    mov [pt_ppend], ax              ; are `lodsb` - one byte of code each,
    mov si, pt_line                 ; against five (SPEC.md 42.13.1.4)
.ppcol:
    ; --- EIGHT WHOLE PIXELS? then no bounds test and no merge (SPEC.md 42.13).
    ; This is the GIF and BMP decoders' inner loop - every row of every
    ; picture opened - and the general path below spends a compare per PIXEL
    ; and a read-modify-write per PLANE to handle the one byte column at the
    ; end of a row that may be partial.
    mov ax, [pt_ppend]
    sub ax, si
    cmp ax, 8
    jb .ppslow
    xor cx, cx
    xor dx, dx
    ; --- THE COLUMN IS STRAIGHT-LINE, and the reason is the 8088's FETCH
    ; floor rather than its clocks (SPEC.md 42.13.1.4): the rolled loop was
    ; 25 bytes a pixel against 32 clocks of work, so `dec cl` and `jnz` were
    ; not costing 19 clocks, they were costing the four bytes they take to
    ; arrive. The accumulators are CL/CH/DL/DH so that AL can be `lodsb`'s
    ; and BX stays free to index the planes at the bottom.
%rep 8
    lodsb
    shr al, 1
    rcl cl, 1                       ; plane 0
    shr al, 1
    rcl ch, 1                       ; plane 1
    shr al, 1
    rcl dl, 1
    shr al, 1
    rcl dh, 1
%endrep
    mov bx, [pt_bpr]
    mov [es:di], cl
    mov [es:bx+di], ch
    add di, bx
    add di, bx
    mov [es:di], dl
    mov [es:bx+di], dh
    sub di, bx
    sub di, bx
    inc di
    cmp si, [pt_ppend]
    jb .ppcol
    jmp .done
.ppslow:
    xor ax, ax
    xor dx, dx
    mov ch, 0                       ; CH = real pixels in this byte
    mov cl, 8
.pppx:
    xor bl, bl
    cmp si, [pt_ppend]
    jae .ppshift                    ; past the end: shift a zero in and mask
    mov bl, [si]
    inc si
    inc ch
.ppshift:
    shr bl, 1
    rcl al, 1                       ; plane 0
    shr bl, 1
    rcl ah, 1                       ; plane 1
    shr bl, 1
    rcl dl, 1
    shr bl, 1
    rcl dh, 1
    dec cl
    jnz .pppx
    ; --- the keep mask: FF when all eight were ours
    mov bl, 0xFF
    mov cl, 8
    sub cl, ch
    shl bl, cl                      ; BL = the bits this byte column owns
    mov bh, bl
    not bh
    call pt_pput                    ; plane 0..3 = AL, AH, DL, DH under BL/BH
    or ch, ch
    jz .done                        ; nothing real in it: the row is finished
    inc di
    cmp si, [pt_ppend]
    jb .ppcol
%endif
.done:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

%ifndef PT_ONEBIT                   ; (pt_line_put's planar arm is its caller)
; -----------------------------------------------------------------------------
; pt_pput - one byte column of four planes, merged under a mask
; in:  ES:DI = plane 0's byte, AL/AH/DL/DH = the four new bytes, BL = the bits
;      that are OURS, BH = the bits that are not
; out: nothing; preserves every register
; -----------------------------------------------------------------------------
pt_pput:
    push ax
    push cx
    push dx                         ; DX is the rotating store below, and the
    push di                         ; caller's copy of it has to survive that
    mov cx, 4
.pl:
    mov ch, [es:di]
    and ch, bh
    and al, bl
    or al, ch
    mov [es:di], al
    mov al, ah                      ; ...and rotate the four bytes down
    mov ah, dl
    mov dl, dh
    add di, [pt_bpr]
    dec cl
    jnz .pl
    pop di
    pop dx
    pop cx
    pop ax
    ret
%endif   ; PT_ONEBIT

; -----------------------------------------------------------------------------
; pt_cvgrow - make the canvas CLAIM carry the size pt_fit just accepted
; in:  AX = width, DX = height (already through pt_fit)
; out: CF = 0 the claim carries it; CF = 1 it does not and the caller must cut
;      the size instead. Every register preserved.
;
; SPEC.md 42.15.4. pt_fit accepts a size that either the block we HOLD or a
; block we COULD CLAIM would carry - `cmp cx, [pt_growp] / jbe .out` - and
; nothing between it and pt_layout ever made that claim. So pt_layout built
; row tables addressing 26,078 bytes over a 25,600-byte block, and pt_wipe and
; the decoder then wrote 478 bytes past the end of it, into whatever the heap
; had put next. Measured on a 466x110 GIF: pt_smaxp 1,600 paragraphs against
; 1,630 needed, and the picture's top two rows landing outside the claim.
;
; OSAPI_MEM_REGROW rather than claim-copy-free, which is the SDK's own advice
; at that cell: it extends in place when the paragraphs above are free, so it
; needs the DIFFERENCE rather than old and new at once, and when it does have
; to move it carries the bytes. Nothing here has to re-declare the claim
; movable - the record carries that across a regrow.
; -----------------------------------------------------------------------------
pt_cvgrow:
    push ax
    push bx
    push cx
    push dx
    call pt_paras                   ; CX = paragraphs this size needs
    cmp cx, [pt_smaxp]
%ifndef APP_SMALL
    jbe .ok                         ; the block we hold already carries it, and
                                    ; kern_big KEEPS the slack (SPEC.md 42.24)
%else
    ja .grow
    ; --- ...AND THE SMALL ARM GIVES IT BACK (SPEC.md 42.24). pt_geom claims
    ; the DEFAULT canvas at launch and a load can adopt a much smaller
    ; picture, so the claim carries the difference for ever: 466x110 one bit
    ; deep needs 417 paragraphs and the 448x258 default's claim holds 960 -
    ; 8.5 KB of a floor machine's ~40, held for nothing.
    ;
    ; ONE CALLER, pt_adopt, so this fires on a LOAD and on nothing else. A
    ; resize goes through pt_resize, which re-claims on its own terms.
    mov bx, [pt_smaxp]
    sub bx, cx
    cmp bx, PT_SHRINKP
    jb .ok                          ; not worth the churn
    mov bx, cx                      ; BX = the paragraphs
    call pt_free_undo               ; the undo image is sized from [pt_smaxp]
    mov ax, bx                      ; and comes back at the new one. A no-op on
    mov dx, [pt_base]               ; this build - PTF_UNDO is off - and called
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P            ; anyway, so the arm reads the same as the
    jc .shrno                       ; grow path above it
    mov [pt_base], dx               ; SPEC.md 50.3: a shrink "always succeeds
                                    ; in place". TESTING CF is what makes that
                                    ; a check rather than a belief, and taking
                                    ; the base back from DX is what makes a
    mov [pt_smaxp], ax              ; move - if the contract ever changes -
.shrno:                             ; correct rather than silent
    call pt_alloc_undo
    jmp short .ok
.grow:
%endif
    mov bx, cx                      ; BX = the paragraphs
    call pt_free_undo               ; ...and give the regrow the room it was
                                    ; holding: the undo image is sized from
                                    ; [pt_smaxp], which is about to move
    mov ax, bx
    mov dx, [pt_base]
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P
    jc .keep
    mov [pt_base], dx               ; the same segment when it grew where it
    mov [pt_smaxp], ax              ; stood, a different one when it moved              ; what the claim actually holds now
    call pt_alloc_undo              ; A NEW BASE NEEDS A NEW [pt_undelta], and
    jmp short .ok                   ; pt_alloc_undo is the only thing that sets
                                    ; it - pt_layout says so in as many words,
                                    ; and pt_reloc shifts the row table and
                                    ; [pt_unseg] but not the DIFFERENCE between
                                    ; them. Without this a regrow that moved
                                    ; the canvas left pt_urowset pointing the
                                    ; undo image at whatever now sits that many
                                    ; paragraphs along, and the undo write
                                    ; landed there
.keep:
    call pt_alloc_undo              ; refused: put back what the attempt above
    jmp short .no                   ; gave away, at the size we still hold
.ok:
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.no:
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; pt_adopt - make the canvas the picture's size, as far as it can go
; in:  AX = the picture's width, DX = its height
; out: the canvas relaid out and wiped white, [pt_cols] = columns to take,
;      [pt_trunc] = 1 if anything had to be given up; preserves all registers
;
; Shared by both readers, which is the point: one place decides what "as far as
; it can go" means, so a GIF and a BMP of the same size open the same way.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; pt_fmtpick - the canvas format a picture about to be LOADED will take
; in:  AL = 1 if the file is colourless, 0 if it has colour
; out: [pt_1bpp]/[pt_planar]/[pt_ncol] set, [pt_dcvt] = 1 if colour is about
;      to be thrown away; preserves all registers
;
; SPEC.md 42.23.6. CALL IT BEFORE pt_adopt and not after: pt_fit, pt_paras,
; pt_cvgrow, pt_layout and pt_bmp_hdr all read the depth, and pt_adopt is the
; one routine that calls every one of them - so the format is an INPUT to the
; load's arithmetic and setting it afterwards would size the claim for one
; depth and fill it at another.
;
; **"Colourless" is the FILE'S OWN DECLARATION and not a scan** - a 1bpp BMP,
; or a GIF whose colour table has two entries. Walking a 4/8/24bpp picture to
; find out whether it happens to be monochrome is a pass over the whole thing
; before the canvas is even claimed, and it buys one case (a black-and-white
; photograph saved at 8bpp) that is rare enough not to pay for it.
;
; [pt_dcvt] rather than writing [pt_trunc] here, because pt_adopt CLEARS that
; byte at its entry - it is the routine that decides whether the screen or the
; heap cropped the picture. The caller ORs this in afterwards.
; -----------------------------------------------------------------------------
; pt_mono2 - do the file's first two palette entries make a BI-LEVEL pair?
; out: AL = 1 if pt_pmap[0] and pt_pmap[1] reduce to different bits, else 0;
;      preserves all other registers
;
; SPEC.md 42.23.6. "Two entries" is not the same claim as "black and white":
; a 1bpp BMP or a two-colour GIF may perfectly well be red on blue, and both
; of those reduce to the SAME bit through PT_LIT16 - so opening it one bit deep
; would collapse the picture to one flat colour rather than reproduce it. This
; is the test that stops that, and it is two pt_lit calls at load time.
; -----------------------------------------------------------------------------
pt_mono2:
    push bx
    mov al, [pt_pmap]
    call pt_cls
    mov bl, al
    mov al, [pt_pmap+1]
    call pt_cls
    cmp al, bl
    mov al, 0
    je .out                         ; the same class: the picture would come
    inc al                          ; out one flat colour
.out:
    pop bx
    ret

; -----------------------------------------------------------------------------
; pt_tredo - fold pt_fmtpick's answer into SPEC.md 42.16's Save fence
; in:  [pt_dcvt]; out: [pt_trunc]/[pt_tred] set if colour was dropped;
;      preserves all registers
;
; The MECHANISM ALREADY EXISTED and is not new here: [pt_trunc] means "the
; file on disk holds more than we are holding", it fences File > Save and the
; close question's Save alike, and its whole job is to send the user to Save As
; rather than write less than the original over it. A colour picture opened
; into a one-bit canvas is exactly that sentence. [pt_tred] only picks the
; wording - "Reduced" against "Cropped" - because the two are different things
; to be told.
; -----------------------------------------------------------------------------
pt_tredo:
    cmp byte [pt_dcvt], 0
    je .out
    mov byte [pt_trunc], 1
    mov byte [pt_tred], 1
.out:
    ret

; -----------------------------------------------------------------------------
pt_fmtpick:
    push ax
%ifdef PT_ONEBIT
    ; SPEC.md 42.22: the small arm is always one bit, so a colour picture is
    ; DOWN-CONVERTED and the document stops being the file it came from - and
    ; there is no depth to record, the depth being the build's (42.22.3)
    xor al, 1
    mov [pt_dcvt], al
%else
    mov byte [pt_dcvt], 0
    mov [pt_1bpp], al               ; AL = 1: the file has no colour in it, so
    or al, [pt_mono]                ; hold it at the depth it really is,
    xor al, 1                       ; whatever the adapter would have picked;
    mov [pt_planar], al             ; planar only for a colour file on a colour
%endif                              ; screen (AL and [pt_mono] are both 0 or 1)
    call pt_ncolset                 ; ...AND THE STRIP FOLLOWS THE DEPTH. This
                                    ; used to store 16 here, which is wrong
                                    ; twice over: a colour file on a HERCULES
                                    ; would have offered sixteen swatches the
                                    ; card reduces to three, and a one-bit load
                                    ; on a VGA has to come DOWN to two. One
                                    ; rule, one place (SPEC.md 42.23.1)
    pop ax
    ret

; -----------------------------------------------------------------------------
pt_adopt:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov [pt_pw], ax
    call pt_text_end
    call pt_sel_drop
    mov byte [pt_trunc], 0
    mov byte [pt_tred], 0
    mov byte [pt_cvnew], 1          ; SPEC.md 11.90.3.2: THE CANVAS IS ABOUT TO
                                    ; BECOME A DIFFERENT PICTURE, and the resize
                                    ; pt_wfollow asks for at the end of the load
                                    ; is a shrink or no change more often than
                                    ; not - for which wm_damage answers the
                                    ; empty rect, correctly, and pt_blit_dmg
                                    ; then draws nothing over a canvas whose
                                    ; every pixel is new. Here rather than at
                                    ; either caller because this is the one
                                    ; routine both readers go through, and
                                    ; because the fact belongs to the CANVAS
    mov ax, [pt_pw]                 ; what the SCREEN can show...
    cmp ax, [pt_cwmax]
    jbe .w_ok
    mov ax, [pt_cwmax]
    mov byte [pt_trunc], 1
.w_ok:
    cmp ax, PT_CW_MIN
    jae .w_min
    mov ax, PT_CW_MIN
.w_min:
    cmp dx, [pt_chmax]
    jbe .h_ok
    mov dx, [pt_chmax]
    mov byte [pt_trunc], 1
.h_ok:
    cmp dx, PT_CH_MIN
    jae .h_min
    mov dx, PT_CH_MIN
.h_min:
    call pt_fit                     ; ...and then what MEMORY can hold
    jnc .fits
    mov byte [pt_trunc], 1          ; cropped: File > Save must not overwrite
.fits:                              ; the original with less than it held
    call pt_cvgrow                  ; ...AND ACTUALLY CLAIM IT (SPEC.md
    jnc .have                       ; 42.15.4): pt_fit only asked whether a
    mov word [pt_growp], 0          ; bigger block COULD be had. Refused after
    call pt_fit                     ; all, so cut to what we really hold - the
    mov byte [pt_trunc], 1          ; same fallback pt_resize's .refit takes
.have:
    call pt_tbset                   ; SPEC.md 42.6.7: the table claim for the
    jnc .tabs                       ; rows this picture keeps - grown or
    mov dx, [pt_tbcap]              ; trimmed. A refused grow keeps the rows
    mov byte [pt_trunc], 1          ; the claim holds, and says so as a crop
.tabs:
    call pt_layout
    call pt_bmp_hdr
    call pt_undo_new
%ifdef PTF_UNDO
    mov byte [pt_undo_ok], 0        ; a picture just arrived: there is nothing
%endif
                                    ; to go BACK to. The clipboard used to be
                                    ; emptied here too, because the codec's
                                    ; tables lived in it and the file was
                                    ; staged in the undo image; both have had
                                    ; their own claims for a while and the
                                    ; line outlived the reason (SPEC.md 42.6)
    mov ax, [pt_pw]                 ; columns we will actually take
    cmp ax, [pt_cw]
    jbe .cols
    mov ax, [pt_cw]
.cols:
    mov [pt_cols], ax
    mov al, CWHITE                  ; anything the file does not cover
    call pt_wipe
    jmp pt_ld_6

; -----------------------------------------------------------------------------
; pt_wfollow - the window is to take the canvas's size
; out: pt_tpl sized from the canvas, [pt_wchg] = 1 so the caller asks the
;      kernel for it; preserves all registers
;
; It used to write W_W/W_H/W_X/W_Y in the record itself - the second of the
; two liberties docs/plans/completed/PAINT-NOTES.md recorded - and OSAPI_WM_RESIZE
; (SPEC.md 11.1) retired it. The caller does the asking rather than this
; routine, because it is deep inside a decoder and the answer is a full
; repaint.
; -----------------------------------------------------------------------------
pt_wfollow:
    call pt_wsize
    mov byte [pt_wchg], 1
    ret

; -----------------------------------------------------------------------------
; pt_setext - make pt_name carry the extension [pt_sfmt] asks for
; out: nothing; preserves all registers
;
; Left alone if there is no room for one, which cannot happen with a name the
; Standard File dialog produced (SPEC.md 38.6 promises 8.3) but is checked
; anyway - the buffer is 14 bytes and this writes four.
; -----------------------------------------------------------------------------
pt_setext:
    push ax
    push bx
    push cx
    push si
    push di
    mov si, pt_name
    xor bx, bx                      ; BX = the last '.' seen
.find:
    mov al, [si]
    or al, al
    jz .end
    cmp al, '.'
    jne .next
    mov bx, si
.next:
    inc si
    jmp short .find
.end:
    or bx, bx
    jnz .have
    mov bx, si                      ; no extension at all: append one
    mov byte [bx], '.'
.have:
    mov ax, bx
    sub ax, pt_name
    cmp ax, PT_NAMEMAX - 4          ; '.' + three characters + the NUL
    ja .out
    mov byte [bx], '.'
    mov di, bx
    inc di
    mov si, pt_s_ebmp
%ifdef PTF_GIF
    cmp byte [pt_sfmt], 0
    je .cp
    mov si, pt_s_egif
%endif
.cp:
    mov cx, 4
.c:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .c
.out:
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; GIF - LZW in both directions (SPEC.md 42)
;
; Where everything lives, and why:
;
;   READ   the staged file is in the undo image, exactly as the BMP reader's is.
;          prefix[4096] words + suffix[4096] bytes + a 4096-byte output stack
;          fill the clipboard's reserved floor to the byte.
;   WRITE  apps/os88lzw.inc's encoder (PIXEL-PLAN decision 11, SPEC.md
;          106.24): its hash goes in the same claim, the GIF being built in
;          the staging claim, and the canvas is read one row at a time into
;          pt_line.
;
; What decides those placements is that DS must stay on the kernel segment for
; the bss, so ES is the only far pointer there is and no inner loop may need
; two. The reader's bit window borrows ES for three bytes and gives it straight
; back; the writer's output goes through a 255-byte block in bss, flushed once
; per GIF sub-block - which is the shape the format wants anyway.
;
; The writer stops growing codes at 11 bits rather than the format's 12
; (LZW_EMAXC = 2047). That costs a Clear code every 2029 strings, which for
; flat-shaded drawings is nothing, and it is what every GIF Paint has ever
; written looks like - so it is what it still writes, to the byte. The READER
; is full 12-bit: it has to take whatever a host tool wrote.
; =============================================================================

; -----------------------------------------------------------------------------
; pt_gif_in - decode the staged GIF into the canvas
; in:  ES = the staging segment, AX = bytes read; gfx lock held
; out: CF=0 done, CF=1 with SI = the reason; preserves all other registers
;
; Every offset is checked against the byte count actually read before it is
; used, because the file came off someone else's floppy (SPEC.md 19). The
; dimensions are capped at PT_GDIM_MAX as well: a header claiming 60000 rows
; would otherwise be decoded row by row into nothing for a very long time.
; -----------------------------------------------------------------------------
%ifdef PTF_GIF
pt_gif_in:
    push ax
    push bx
    push cx
    push dx
    push di
    mov ax, [pt_fsz]                ; the caller set it, both words, and has
    cmp ax, 14                      ; already refused a high one (SPEC.md 42.6)
    jb .bad
    cmp byte [es:2], 'F'
    jne .bad
    mov byte [pt_ghavp], 0
    mov si, 13                      ; past the logical screen descriptor
    mov al, [es:10]
    test al, 0x80                   ; a global colour table?
    jz .blk
    call pt_gctsz                   ; CX = entries
    call pt_gif_pal
    jc .bad
; --- the block stream ---------------------------------------------------------
.blk:
    cmp si, [pt_fsz]
    jae .bad
    mov al, [es:si]
    inc si
    cmp al, 0x2C                    ; the image descriptor: what we came for
    je .img
    cmp al, 0x21                    ; an extension: skip its sub-blocks
    jne .bad
    cmp si, [pt_fsz]
    jae .bad
    inc si                          ; the label byte
.skip:
    cmp si, [pt_fsz]
    jae .bad
    mov al, [es:si]
    inc si
    or al, al
    jz .blk
    mov ah, 0
    add si, ax
    jmp short .skip
; --- the image descriptor -----------------------------------------------------
.img:
    mov ax, si
    add ax, 9
    jc .bad
    cmp ax, [pt_fsz]
    ja .bad
    mov ax, [es:si+4]               ; width and height; left/top are ignored,
    mov [pt_gw], ax                 ; the picture goes at the corner
    or ax, ax
    jz .bad
    cmp ax, PT_GDIM_MAX
    ja .bad
    mov ax, [es:si+6]
    mov [pt_gh], ax
    or ax, ax
    jz .bad
    cmp ax, PT_GDIM_MAX
    ja .bad
    mov al, [es:si+8]
    mov ah, al
    and ah, 0x40
    mov [pt_gilace], ah
    add si, 9
    test al, 0x80                   ; a local colour table wins
    jz .pal_ok
    call pt_gctsz
    call pt_gif_pal
    jc .bad
.pal_ok:
    cmp byte [pt_ghavp], 0
    je .bad                         ; no table anywhere: nothing to map from
    cmp si, [pt_fsz]
    jae .bad
    mov al, [es:si]                 ; the LZW minimum code size
    inc si
    cmp al, 2
    jb .bad
    cmp al, 8
    ja .bad
    mov [pt_gmin], al
    call pt_gdeblk                  ; the sub-blocks, flattened in place
    cmp word [pt_glen], 0
    je .bad
    xor al, al                      ; SPEC.md 42.23.6: a two-entry colour table
    cmp word [pt_gncol], 2          ; that is a dark/light pair
    ja .fmt
    call pt_mono2
.fmt:
    call pt_fmtpick
    mov ax, [pt_gw]                 ; the canvas takes the picture's size...
    mov dx, [pt_gh]
    call pt_adopt
    call pt_tredo
    call pt_gdec                    ; ...and the stream fills it
    call pt_wfollow
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.bad:
    mov si, pt_s_badpic
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; pt_gctsz - colour table entries from a packed descriptor byte
; in:  AL = the packed field; out: CX = 2 << (AL & 7); preserves all others
; -----------------------------------------------------------------------------
pt_gctsz:
    push ax
    and al, 7
    mov cl, al
    xor ch, ch
    mov ax, 2
    shl ax, cl
    mov cx, ax
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_gif_pal - a GIF colour table into pt_pmap
; in:  ES = the file, SI = the table's offset, CX = entries
; out: CF=1 if the table runs past the file (nothing written); else SI is
;      advanced past it and [pt_ghavp] = 1; preserves all other registers
;
; Indices the table does not define map to WHITE rather than to colour 0: an
; index out of range is a corrupt file, and paper is a safer guess than ink.
; -----------------------------------------------------------------------------
pt_gif_pal:
    push ax
    push bx
    push cx
    push dx
    push di
    mov ax, cx
    mov bx, 3
    mul bx                          ; DX:AX = the table's bytes
    or dx, dx
    jnz .over
    add ax, si
    jc .over
    cmp ax, [pt_fsz]
    ja .over
    mov [pt_gpend], ax
    mov di, 0
    mov bx, 256
    mov al, CWHITE
.pre:
    mov [pt_pmap+di], al
    inc di
    dec bx
    jnz .pre
    xor di, di
.ent:
    push cx                         ; CX is the counter AND pt_map16's green
    mov cl, [es:si]                 ; GIF orders them red, green, blue
    mov ch, [es:si+1]
    mov dl, [es:si+2]
    call pt_map16
    mov [pt_pmap+di], al
    pop cx
    add si, 3
    inc di
    loop .ent
    mov byte [pt_ghavp], 1
    mov [pt_gncol], cx              ; ...and how many entries it had, which is
                                    ; what pt_fmtpick asks about (SPEC.md
                                    ; 42.23.6). Recorded HERE and not at the
                                    ; two call sites, because a local table
                                    ; wins over the global one and this is the
                                    ; routine both of them go through
    mov si, [pt_gpend]
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.over:
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; pt_gdeblk - flatten the LZW sub-blocks in place
; in:  ES = the file, SI = the first sub-block's length byte
; out: [pt_gbase] = where the flattened stream starts (SI as passed),
;      [pt_glen] = its length; preserves all registers
;
; Each block's data is copied back over the byte that announced it, so the
; destination always trails the source and one `rep movsb` per block is safe.
; Flattening first is what lets the bit reader be three bytes and a shift
; instead of a sub-block state machine inside the hot loop, and it costs one
; pass over a file that cannot exceed 64KB.
; -----------------------------------------------------------------------------
pt_gdeblk:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push ds
    mov [pt_gbase], si
    mov dx, [pt_fsz]                ; the limit, read before DS moves
    mov ax, es
    mov ds, ax                      ; both halves of the copy are the file
    mov di, si
    cld
.blk:
    cmp si, dx
    jae .done
    mov cl, [si]
    inc si
    xor ch, ch
    jcxz .done                      ; the block terminator
    mov ax, si
    add ax, cx
    jc .trunc
    cmp ax, dx
    jbe .copy
.trunc:
    mov cx, dx                      ; a truncated last block: take what is
    sub cx, si                      ; there, then stop
    rep movsb
    jmp short .done
.copy:
    rep movsb
    jmp short .blk
.done:
    pop ds
    mov ax, di
    sub ax, [pt_gbase]
    mov [pt_glen], ax
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_gbits - the next [pt_gcsize] bits of the flattened stream
; in:  [pt_gbyte]/[pt_gbit]
; out: AX = the code, CF=1 at the end of the stream; preserves all others
;
; A code spans at most three bytes (7 leftover bits plus twelve), so the window
; is a word and a byte shifted down as a pair. ES is borrowed and given back:
; the caller keeps it on the table segment.
; -----------------------------------------------------------------------------
pt_gbits:
    push bx
    push cx
    push dx
    push es
    mov bx, [pt_gbyte]
    cmp bx, [pt_glen]
    jae .end
    add bx, [pt_gbase]
    mov ax, [pt_gseg]
    mov es, ax
    mov ax, [es:bx]
    mov dl, [es:bx+2]
    xor dh, dh
    xor ch, ch
    mov cl, [pt_gbit]
    jcxz .aligned
.sh:
    shr dx, 1
    rcr ax, 1
    loop .sh
.aligned:
    mov cl, [pt_gcsize]
    mov bx, 1
    shl bx, cl
    dec bx
    and ax, bx                      ; AX = the code
    add cl, [pt_gbit]               ; and on past it
    mov bl, cl
    and cl, 7
    mov [pt_gbit], cl
    mov cl, 3
    shr bl, cl
    xor bh, bh
    add [pt_gbyte], bx
    pop es
    pop dx
    pop cx
    pop bx
    clc
    ret
.end:
    pop es
    pop dx
    pop cx
    pop bx
    stc
    ret

; -----------------------------------------------------------------------------
; pt_greset - the reader's table back to its initial state (a Clear code)
; out: nothing; preserves all registers
; -----------------------------------------------------------------------------
pt_greset:
    push ax
    push cx
    xor ch, ch
    mov cl, [pt_gmin]
    mov ax, 1
    shl ax, cl
    mov [pt_gclr], ax               ; 1 << min
    inc ax
    mov [pt_geoi], ax
    inc ax
    mov [pt_gfree], ax              ; the first code a string can take
    inc cl
    mov [pt_gcsize], cl
    mov word [pt_gold], 0xFFFF
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_grun - a decoded RUN of pixels into the picture
; in:  ES:SI = the run, forward order, already mapped to our sixteen colours;
;      CX = its length; DS = the package
; out: SI and CX are consumed; preserves every other register
;
; SPEC.md 42.21. The old reader emitted a PIXEL AT A TIME, through a near call
; that re-read the column, both widths and the palette for each one - 999
; cycles a pixel measured on a 4.77MHz 8088, and 10.6 seconds of a 466x110
; picture. A string arrives here contiguous and in order, so a pixel costs a
; `rep movsb` and every per-pixel decision is taken once per RUN instead.
;
; The run is cut twice, in this order. First at the SOURCE row's end, because
; that is what advances the destination row and what walks the interlace.
; Then at the CANVAS's width, because a picture wider than the canvas is
; cropped - and the columns past it are still counted, so a cropped picture
; stays in step with the stream exactly as it did before.
; -----------------------------------------------------------------------------
pt_grun:
    push ax
    push bx
    push dx
    push di
    push ds
    push es
    jcxz .out
.chunk:
    cmp byte [pt_gdone], 0
    jne .out                        ; every row is placed: drop the rest
    mov bx, [pt_gcol]
    mov ax, [pt_gw]
    sub ax, bx                      ; AX = what is left of this SOURCE row,
    cmp ax, cx                      ; and never 0 - the row is closed below
    jbe .have                       ; the moment the column reaches it
    mov ax, cx
.have:                              ; AX = this chunk, 1..CX
    mov dx, [pt_cols]
    sub dx, bx                      ; ...and how much of it the canvas keeps
    jbe .placed                     ; none: we are past its right edge
    cmp dx, ax
    jbe .copy
    mov dx, ax
.copy:
    push cx
    push si
    mov cx, dx
    mov di, pt_line
    add di, bx
    mov dx, ds                      ; the destination is the PACKAGE and the
    mov bx, es                      ; source the LZW tables, which is the one
    mov es, dx                      ; place in the decoder DS is not ours
    mov ds, bx
    rep movsb
    mov ds, dx
    mov es, bx
    pop si
    pop cx
.placed:
    add si, ax                      ; past the whole chunk, kept or dropped
    sub cx, ax
    add [pt_gcol], ax
    mov ax, [pt_gcol]
    cmp ax, [pt_gw]
    jb .more
    mov word [pt_gcol], 0           ; the row is complete
    mov di, [pt_grw]
    cmp di, [pt_ch]
    jae .adv
    call pt_line_put
.adv:
    call pt_gnrow
.more:
    or cx, cx
    jnz .chunk
.out:
    pop es
    pop ds
    pop di
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_gnrow - the next destination row, interlace and all
; out: [pt_gdone] = 1 once every row has been placed; preserves all registers
; -----------------------------------------------------------------------------
pt_gnrow:
    push ax
    push bx
    cmp byte [pt_gilace], 0
    jne .ilace
    inc word [pt_grw]
    mov ax, [pt_grw]
    cmp ax, [pt_gh]
    jb .out
    mov byte [pt_gdone], 1
    jmp short .out
.ilace:
    xor bh, bh
    mov bl, [pt_gpass]
    mov al, [pt_gstep+bx]
    xor ah, ah
    add [pt_grw], ax
.chk:
    mov ax, [pt_grw]
    cmp ax, [pt_gh]
    jb .out
    inc byte [pt_gpass]
    cmp byte [pt_gpass], 4
    jb .pass
    mov byte [pt_gdone], 1
    jmp short .out
.pass:
    xor bh, bh
    mov bl, [pt_gpass]
    mov al, [pt_gstart+bx]
    xor ah, ah
    mov [pt_grw], ax
    jmp short .chk                  ; a pass starting past the bottom is empty
.out:
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_gdec - the reader's LZW loop
; in:  the header fields, the canvas laid out and wiped
; out: nothing; preserves all registers
;
; SPEC.md 42.21. A code's string is unwound from the dictionary END FIRST -
; that is the only direction a prefix chain runs - so it is written BACKWARDS
; into the top of the table claim and comes out FORWARDS, which is what lets
; pt_grun move it with one `rep movsb`. The 4,096 bytes are the same ones the
; old reader used as a character stack: nothing here costs heap.
;
; TWO INVARIANTS ARE WHAT MAKE THE WALK SIX UNGUARDED INSTRUCTIONS, and both
; are established once per CODE rather than once per character:
;
;   - a code is refused unless it is at most [pt_gfree]. That is GIF's one
;     forward reference - the string closed by its own first character - and
;     anything above it describes a table the file never built; and
;   - an entry is refused unless its prefix is BELOW its own index, so a chain
;     strictly descends and cannot cycle.
;
; The buffer therefore cannot underrun and no instruction checks that it did
; not: roots live below [pt_gclr], [pt_gfree] starts at Clear + 2, and a
; prefix is never Clear or EOI because neither is ever accepted as a code - so
; the longest chain is 4,092 characters at the smallest legal Clear of 4, plus
; one for the forward reference, into 4,096. The old per-character
; `cmp [pt_gsp], 4096` was buying a weaker version of this on every pixel of
; every honest picture.
; -----------------------------------------------------------------------------
pt_gdec:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov ax, [pt_lzwseg]
    mov es, ax                      ; the tables, for the whole loop
    xor ax, ax                      ; six zeroed fields through AX: the 8086's
    mov [pt_gbyte], ax              ; A2/A3 accumulator forms address memory
    mov [pt_gbit], al               ; directly, so a store is three bytes
    mov [pt_gcol], ax               ; against the five or six an immediate
    mov [pt_gpass], al              ; costs. AX was spent on ES above and is
    mov [pt_grw], ax                ; reloaded below
    mov [pt_gdone], al
    call pt_greset
.next:
    cmp byte [pt_gdone], 0
    jne .out
    call pt_gbits
    jc .out
    cmp ax, [pt_gclr]
    je .clear
    cmp ax, [pt_geoi]
    je .out
    mov [pt_gcode], ax
    cmp word [pt_gold], 0xFFFF
    jne .chain
    cmp ax, [pt_gclr]               ; the first code after a Clear is a ROOT.
    jae .out                        ; Taken on trust it indexed pt_pmap, which
    mov [pt_gold], ax               ; is 256 bytes, with up to twelve bits
    mov bx, ax
    mov al, [pt_pmap+bx]            ; the palette is applied HERE and at .root
    mov [pt_gfirst], al             ; - once per string, never per pixel
    mov di, PT_GD_END - 1
    mov [es:di], al
    mov si, di
    mov cx, 1
    call pt_grun
    jmp .next
.chain:
    mov dx, [pt_gclr]
    mov di, PT_GD_END - 1           ; the string is built downwards from the
    mov bx, ax                      ; top, so it reads upwards afterwards
    cmp ax, [pt_gfree]
    ja .out                         ; past the table: the file is not one
    std                             ; (std touches neither CF nor ZF, so the
    jb .walk                        ; compare above is still the live one)
    mov al, [pt_gfirst]             ; AX == [pt_gfree]: the forward reference,
    stosb                           ; a string closed by its own first
    mov bx, [pt_gold]               ; character
.walk:
    cmp bx, dx
    jb .root
.walkin:
    mov al, [es:bx+PT_GD_SUFF]
    stosb
    add bx, bx
    mov bx, [es:bx+PT_GD_PREF]
    cmp bx, dx
    jae .walkin
.root:
    mov al, [pt_pmap+bx]
    mov [pt_gfirst], al
    stosb
    cld
    mov si, di
    inc si                          ; ES:SI = the string, CX = its length
    mov cx, PT_GD_END
    sub cx, si
    call pt_grun
    mov bx, [pt_gfree]              ; --- and the code this one defines
    cmp bx, 4096
    jae .noadd
    mov ax, [pt_gold]
    cmp ax, bx
    jae .noadd                      ; a prefix at or above its own index is
    mov di, bx                      ; a chain that cycles: refuse the entry
    add di, di
    mov [es:di+PT_GD_PREF], ax
    mov al, [pt_gfirst]
    mov [es:bx+PT_GD_SUFF], al
    inc bx
    mov [pt_gfree], bx
    cmp byte [pt_gcsize], 12
    jae .noadd
    xor ch, ch
    mov cl, [pt_gcsize]
    mov ax, 1
    shl ax, cl
    cmp bx, ax                      ; the table crossed a power of two
    jb .noadd
    inc byte [pt_gcsize]
.noadd:
    mov ax, [pt_gcode]
    mov [pt_gold], ax
    jmp .next
.clear:
    call pt_greset
    jmp .next
.out:
    cld
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; PT_UNPACKPX - one pixel of a byte column into pt_line, colour index
;
; The four plane bytes sit in DH, DL, AH and AL, high plane first, and each
; shift's carry rolls into BL: four of them and BL is plane3..plane0, which IS
; the colour. BL needs zeroing here - only four bits get replaced - which the
; packing direction (PT_PACKPAIR) does not.
%macro PT_UNPACKPX 0
    xor bl, bl
    shl dh, 1
    rcl bl, 1
    shl dl, 1
    rcl bl, 1
    shl ah, 1
    rcl bl, 1
    shl al, 1
    rcl bl, 1                       ; BL = plane3..plane0, which IS the colour
    mov [pt_line+si], bl
    inc si
%endmacro

; -----------------------------------------------------------------------------
; pt_line_get - canvas row DI into pt_line, one colour index per column
; in:  DI = canvas row; out: pt_line holds [pt_cw] indices; preserves all
; -----------------------------------------------------------------------------
pt_line_get:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov ax, di
    call pt_rowset                  ; ES:DI = the row
    mov bx, di
    xor si, si
    cmp byte [pt_1bpp], 0
    jne .one
    cmp byte [pt_planar], 0
    jne .planar
.col:
    mov di, si
    shr di, 1
    add di, bx
    mov al, [es:di]
    test si, 1
    jnz .lo
    mov cl, 4
    shr al, cl                      ; the high nibble is the left pixel
    jmp short .put
.lo:
    and al, 0x0F
.put:
    mov [pt_line+si], al
    inc si
    cmp si, [pt_cw]
    jb .col
    jmp .done

    ; --- ONE BIT (SPEC.md 42.23): one read serves EIGHT pixels, so the byte
    ; is fetched on the byte boundary and shifted left out of the top - the
    ; same shape the planar arm below uses for the same reason, one plane deep.
    ; The answer is a palette index like both other arms', because this
    ; routine's only caller is the GIF encoder and it writes indices.
.one:
    mov di, bx
.ogcol:
    mov ah, [es:di]
    inc di
    mov cx, 8
.obit:
    mov al, CBLACK
    shl ah, 1
    jnc .o0
    mov al, CWHITE
.o0:
    mov [pt_line+si], al
    inc si
    cmp si, [pt_cw]
    jae .done
    dec cx
    jnz .obit
    jmp short .ogcol

    ; --- FOUR PLANES (SPEC.md 42.13): FOUR reads a byte column, not four a
    ; PIXEL. The eight pixels then fall out of the four bytes by shifting each
    ; left and rolling the carry into the answer, high plane first.
.planar:
    mov di, bx                      ; DI = plane 0's byte column
.pgcol:
    mov bx, [pt_bpr]
    mov al, [es:di]                 ; plane 0
    mov ah, [es:bx+di]              ; plane 1
    add di, bx
    add di, bx
    mov dl, [es:di]                 ; plane 2
    mov dh, [es:bx+di]              ; plane 3
    sub di, bx
    sub di, bx
    ; --- EIGHT WHOLE PIXELS LEFT? then neither the bounds test nor the
    ; counter, because a pixel here is EIGHT SHIFTS and nothing else, and
    ; `cmp si, [pt_cw]` / `jae` / `dec cl` / `jnz` under them is a third of
    ; its cost. Every SAVE reads every row of the picture through this loop
    ; (SPEC.md 42.13.1.2); the general path below is the last byte column of
    ; a row whose width is not a multiple of 8, and that is one column a row.
    mov bx, [pt_cw]
    sub bx, si
    cmp bx, 8
    jb .pgslow
    PT_UNPACKPX
    PT_UNPACKPX
    PT_UNPACKPX
    PT_UNPACKPX
    PT_UNPACKPX
    PT_UNPACKPX
    PT_UNPACKPX
    PT_UNPACKPX
    inc di
    cmp si, [pt_cw]
    jae .done
    jmp .pgcol
.pgslow:
    mov cl, 8
.pgpx:
    PT_UNPACKPX
    cmp si, [pt_cw]
    jae .done
    dec cl
    jnz .pgpx
    inc di
    jmp .pgcol
.done:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_gwr - one byte into the GIF being built
; in:  AL; out: nothing ([pt_govf] set if it does not fit); preserves all
; -----------------------------------------------------------------------------
pt_gwr:
    push ax
    push bx
    push cx
    push es
    mov cl, al                      ; the byte, before AX becomes the segment
    mov bx, [pt_gout]
    cmp bx, [pt_gcap]
    jae .full
    mov ax, [pt_gseg]
    mov es, ax
    mov [es:bx], cl
    inc bx
    mov [pt_gout], bx
    jmp short .done
.full:
    mov byte [pt_govf], 1
.done:
    pop es
    pop cx
    pop bx
    pop ax
    ret

; pt_gwrw - a little-endian word; preserves all registers
pt_gwrw:
    push ax
    call pt_gwr
    mov al, ah
    call pt_gwr
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_ghdr - magic, screen descriptor, our palette, image descriptor
; out: nothing; preserves all registers
;
; The logical screen IS the picture and the global table IS our sixteen, in the
; order pt_pal_rgb already keeps them - which is GIF's own red, green, blue.
; -----------------------------------------------------------------------------
pt_ghdr:
    push ax
    push cx
    push si
    mov si, pt_g_magic              ; the fixed bytes are DATA, laid out in
    mov cx, 6                       ; file order around pt_pal_rgb, and only
    call .run                       ; the size is written by hand - twice:
    mov cx, PT_G_RUN                ; the screen descriptor's, then the image's
    call .run                       ; (apps size pass 2: it was a pt_gwr call a
    mov cx, 2                       ; fixed byte)
    call .run
    pop si
    pop cx
    pop ax
    ret
.run:                               ; CX bytes from SI, then - unless this was
    mov al, [si]                    ; the last run - the width and height
    inc si
    call pt_gwr
    loop .run
    cmp si, pt_g_tail + 2
    je .ret
    mov ax, [pt_cw]
    call pt_gwrw
    mov ax, [pt_ch]
    call pt_gwrw
.ret:
    ret

; -----------------------------------------------------------------------------
; pt_gbo / pt_gflush - the writer's sub-block staging
; in:  AL = one data byte (pt_gbo)
; out: nothing; preserves all registers
;
; GIF wants its LZW data in blocks of at most 255 bytes, so the natural staging
; unit is one block in bss - which is also what keeps ES on the table segment
; through the whole encode: the far write happens once per block, not per byte.
; -----------------------------------------------------------------------------
pt_gbo:
    push bx
    xor bx, bx
    mov bl, [pt_gbn]
    mov [pt_gbuf+bx], al
    inc bl
    mov [pt_gbn], bl
    cmp bl, 255
    jb .out
    call pt_gflush
.out:
    pop bx
    ret

pt_gflush:
    push ax
    push bx
    push cx
    push si
    push di
    push es
    xor cx, cx
    mov cl, [pt_gbn]
    jcxz .out
    mov ax, [pt_gout]
    add ax, cx
    inc ax
    cmp ax, [pt_gcap]
    ja .full
    mov ax, [pt_gseg]
    mov es, ax
    mov di, [pt_gout]
    mov al, cl
    mov [es:di], al                 ; the block's own length byte
    inc di
    mov si, pt_gbuf
    cld
    rep movsb
    mov [pt_gout], di
    mov byte [pt_gbn], 0
    jmp short .out
.full:
    mov byte [pt_govf], 1
    mov byte [pt_gbn], 0
.out:
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pt_genc - the writer's LZW loop, one canvas row at a time
; out: nothing; preserves all registers
;
; The encoder is apps/os88lzw.inc's (SPEC.md 106.24); every code byte it
; makes goes through pt_gbo, which stages GIF's 255-byte sub-blocks.
; -----------------------------------------------------------------------------
pt_genc:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov ax, [pt_lzwseg]
    mov es, ax                      ; the tables, for the whole loop
    mov byte [pt_gbn], 0
    mov al, 4                       ; LZW minimum code size: sixteen colours
    call lzw_enc_init
    xor di, di
.row:
    cmp di, [pt_ch]
    jae .last
    call pt_line_get
    push di
    mov si, pt_line
    mov cx, [pt_cw]
    call lzw_enc_run
    pop di
    inc di
    jmp short .row
.last:
    call lzw_enc_end
    call pt_gflush                  ; the block holding the last bytes
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

%define LZW_NODECODE                ; the READER is still pt_gdec (SPEC.md
                                    ; 42.21.4 says why)
%define LZW_ENCODE
%define LZW_PUTB pt_gbo
%define LZW_EMAXC 2047              ; eleven-bit codes, a Clear every 2,029
                                    ; strings: what Paint has always written
%define LZW_ENARROW 1               ; ...and its End code as wide as the last
                                    ; string, which is one bit short when the
                                    ; table ends on a power of two
%define LZW_EHSIZE 3271             ; a prime past every (c << 4) ^ prefix of a
                                    ; 16-colour picture under 2,047 codes, so
                                    ; the hash fits PT_LZW_KB
%include "os88lzw.inc"
%if LZW_EKB > PT_LZW_KB
%error "the shared LZW encoder's tables no longer fit PT_LZW_KB"
%endif

; -----------------------------------------------------------------------------
; pt_gif_out - write the canvas as a GIF under the name in SI
; in:  SI = NUL 8.3 name; UI task, gfx lock held
; out: [pt_msgp] = the toast; preserves all registers
;
; The file is built in the undo image, so its ceiling is that buffer or the
; file API's 64KB, whichever is lower (SPEC.md 18.4). LZW normally beats the
; raw 4bpp rows by a wide margin on drawings, but it can expand noise, so the
; capacity is checked at every block and an overflow reports rather than
; writing a truncated GIF.
; -----------------------------------------------------------------------------
pt_gif_out:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    ; Where the file is BUILT, and how much of it there is room for. It used
    ; to be [pt_unseg] unconditionally, with pt_save gating only on the
    ; clipboard - so on a machine whose undo image had been handed back to
    ; fund a big canvas this encoded the GIF at 0000:0000, over the interrupt
    ; vector table, and the machine died mid-save. The load path already had
    ; the answer (pt_load's .scratch): stage in the flood-fill scratch, which
    ; is idle here and re-initialised by the next fill.
    ;
    ; **The gate is [pt_unseg], not [pt_haveundo].** The two agree today, so
    ; testing the flag happens to work - but they are different questions.
    ; [pt_haveundo] means "the user can Undo" and is what the menu and pt_gate
    ; ask; this needs "there is a buffer I can put a segment register on", and
    ; the only variable that means that is the segment. The three sites that
    ; stage in the undo image (here, pt_load, and pt_resize's in-place path)
    ; all ask the second question, so all three test the segment. The moment
    ; anything makes an undo image that is not conventionally addressable,
    ; testing the flag puts ES back at 0000 and this fault returns - which is
    ; not hypothetical: it is what the paragraph above is about.
    mov ax, PT_GIF_MAX_KB * 64      ; a TRANSIENT claim, like the load's
    call pt_stage                   ; (SPEC.md 42.6). This used to build the
    jc .nostage                     ; GIF in the undo image - and, with no
                                    ; undo image, in the twelve kilobytes of
                                    ; the flood-fill stack - which is why
                                    ; saving a GIF threw away the undo history
                                    ; and why a small machine could not save
                                    ; one at all
    or dx, dx                       ; DX:CX = the bytes claimed, capped at
    jnz .full                       ; what a 16-bit write cursor can address
    cmp cx, 65520
    jbe .cap
.full:
    mov cx, 65520
.cap:
    mov [pt_gcap], cx
    mov word [pt_gout], 0
    mov byte [pt_govf], 0
    push si                         ; **THE ENCODE SAYS ITSELF** (SPEC.md
    mov si, pt_s_encgif             ; 42.14): 125,000 pixels go through LZW
    call pt_msg_show                ; before the floppy starts, and the file
    pop si                          ; widget cannot see work that has not
    call pt_ghdr                    ; reached the disk
    call pt_genc
    xor al, al                      ; the LZW block terminator...
    call pt_gwr
    mov al, 0x3B                    ; ...and the trailer
    call pt_gwr
    push si                         ; ...and is RETIRED before the write, so
    mov si, pt_s_none               ; the widget has the bar for it: a toast
    call pt_msg_show                ; up and within its time outranks the bar
    pop si                          ; that says how long is left (12.8.7)
    cmp byte [pt_govf], 0
    jne .toobig                     ; the ENCODER's own ceiling, not the file
    mov cx, [pt_gout]               ; API's: pt_gout is a 16-bit offset into
    xor dx, dx                      ; one staging segment (SPEC.md 18.4.1)
    mov ax, [pt_gseg]
    mov es, ax
    xor bx, bx
    call OSAPI_FILE_WRITE           ; SI is still the name
    jnc .wrote
    call pt_ferr
    jmp short .out
.wrote:
    mov word [pt_msgp], pt_s_wrote
    mov byte [pt_trunc], 0          ; what is on disk now IS what we hold
    jmp short .out
.toobig:
    mov word [pt_msgp], pt_s_toobig
    jmp short .out
.nostage:
    mov word [pt_msgp], pt_s_nostage
.out:
    call pt_unstage
    jmp pt_ld_7

%endif   ; PTF_GIF

; =============================================================================
; Data
; =============================================================================

pt_s_title:                         ; the window's title...
pt_appname:  db 'Paint', 0          ; ...and the menu bar's app label (SPEC.md
                                    ; 12.2): one string, nothing writes it

; --- the About card (SPEC.md 12.2/42): os88ui_about's line table -------------
; Its 12px pitch fits a CGA content of about 132 rows (SPEC.md 39.2), and it
; clamps to whatever the window has actually been resized to anyway.
%ifdef PTF_ABOUT
pt_ablines:
    dw pt_ab_1, pt_ab_2, pt_ab_3, pt_ab_4, 0
pt_ab_1:     db 'Paint for os8088', 0
pt_ab_2:     db 'a bitmap editor for the 8086', 0
pt_ab_3:     db 0                   ; a blank line is a line with no glyphs
pt_ab_4:     db 'Contributed by Elendilon', 0
%endif
pt_q_pre:     db 'Save changes to ', 0   ; SPEC.md 42.16, + a name + '?'
pt_s_anon:    db 'this picture', 0
TOASTSTR pt_s_nowin, 'No LDT entry: damaged'
pt_s_defname: db 'PICTURE.'
pt_s_ebmp:    db 'BMP', 0           ; the extension is the default name's tail
%ifdef PTF_GIF
pt_s_defgif:  db 'PICTURE.'
pt_s_egif:    db 'GIF', 0
pt_gstep:     db 8, 8, 4, 2         ; the interlaced row passes: step...
pt_gstart:    db 0, 4, 2, 1         ; ...and where each one starts
%endif
TOASTSTR pt_s_crop, 'Would crop artwork'
TOASTSTR pt_s_noram, 'No memory to resize'
pt_s_wlab:   db 'W', 0
pt_s_hlab:   db 'H', 0
pt_s_apply:  db 'Apply', 0
%ifdef PTF_FSX
TOASTSTR pt_s_nofsx, 'The screen is not free'
%endif
TOASTSTR pt_s_nodlg, 'Leave Full Screen first'
%ifdef PTF_UNDO
TOASTSTR pt_s_nu, 'No RAM for undo here'
%endif
%ifdef PTF_CLIP
TOASTSTR pt_s_nc, 'No RAM for clipboard'
%endif
%ifdef PTF_GIF
TOASTSTR pt_s_ng, 'No RAM for GIF here'
%endif

; --- the window template (SPEC.md 11; x/y/w/h patched by pt_geom) -------------
pt_tpl:
    dw 0                            ; WT_X
    dw PT_WIN_Y                     ; WT_Y
    dw PT_CW_DEF + PT_CHROME_W      ; WT_W
    dw PT_CH_DEF + PT_CHROME_H      ; WT_H
    dw pt_s_title                   ; WT_TITLE
    dw pt_wcls                      ; WT_CLASS

; ...and its CLASS (SPEC.md 11.104). Apply fires on the RELEASE and follows
; the pointer between the edges (13.7/13.8.1); the KERNEL posts the wake once
; this window is on the glass, so a launch document loads in front of
; something the user can see (54.10); the close asks about unsaved work
; (75.1/42.16); the resize notice is outside the LIVE gate on purpose - a
; Paint that could not fund a canvas still has a screen (11.98). The About
; and the size negotiator are the LIVE Paint's, written by pt_entry.
;
; WE OWN OUR BACKGROUND (SPEC.md 11.90.1): pt_fsbed + the palette + the strip
; + the canvas cover every pixel of the content, so the kernel's white fill in
; front of W_PAINT is a white HOLE for as long as the canvas takes to blit -
; measured at 8.7 s on a textured bitmap.
;
; NO WF_SAVEU here, and the promise WOULD hold - Paint owns no worker, its
; marquee is a latched XOR and its caret is keystroke-driven. What
; disqualifies it is MEMORY: a cache over this content is ~9KB on 1bpp, ~36KB
; on VGA and ~150KB for a window grown over most of a 640x480 screen, on top
; of the ~127KB Paint already holds - so on a 256KB machine it is refused and
; the feature is not there. (PERFORMANCE.md Set 32 measures the repaint at
; 9 s, and SPEC.md 11.96.3 made the cache one per WINDOW.) ...AND THAT IS WHAT
; SPEC.md 11.96.11 IS FOR. The tool column is 451 of the 604 drawing calls a
; repaint issues - 75% of a measured 421.8 ms on a 4.77MHz 8088 - and it is
; 44 pixels wide, so banking THAT is ~1KB on 1bpp and ~13KB on VGA instead of
; 9KB and 150KB. The promise is made only if the band was taken (pt_sucache):
; refused, a WF_SAVEU asks for the whole-content cache this app cannot
; afford. ...ON A COLOUR ADAPTER. On a 1bpp one the whole content IS ~9KB
; and Paint takes the lot - and it is a fact about the SCREEN, so
; pt_onresize re-asks.
    OS88_CLASS pt_wcls, WF_OWNBG | WF_KEEPH, PAINT, pt_paint, ONKEY, pt_onkey, \
               ONCLICK, pt_click, ABOUT, 0, ONWAKE, pt_onwake, \
               ONCLOSE, pt_onclose, ONMOUSEUP, pt_onup, ONRESIZE, pt_onresize, \
               ONSIZE, 0, ONDRAG, pt_ondrag

; --- menus (SPEC.md 12.2) ----------------------------------------------------
    OS88_MENUSET pt_menus, pt_appname, pt_oncmd
        OS88_MENU pt_s_file, pt_it_file, PT_MC_FILE  ; (every count IS its run
                                                      ; of pt_mtab, so a menu
                                                      ; cannot outgrow its
                                                      ; handlers)
%ifdef PTF_EDIT
        OS88_MENU pt_s_edit, pt_it_edit, PT_MC_EDIT
%endif
        OS88_MENU pt_s_draw, pt_it_draw, PT_MC_DRAW
%ifdef PTF_FSX
        OS88_MENU pt_s_view, pt_it_view, PT_MC_VIEW
%endif
    OS88_MENUSET_END pt_menus

pt_s_file:   db 'File', 0
%ifdef PTF_EDIT
pt_s_edit:   db 'Edit', 0
%endif
pt_s_draw:   db 'Draw', 0
%ifdef PTF_FSX
pt_s_view:   db 'View', 0
%endif
pt_it_file:  dw pt_i_new, pt_i_open, pt_i_save, pt_i_saveas
%ifdef PTF_GIF
             dw pt_i_saveg, pt_i_saveag
%endif
%ifdef PTF_EDIT
pt_it_edit:
%ifdef PTF_UNDO
             dw pt_i_undo
%endif
%ifdef PTF_CLIP
             dw pt_i_cut, pt_i_copy, pt_i_paste, pt_i_clear
%endif
%endif
pt_it_draw:  dw pt_i_fill, pt_i_f1, pt_i_f2, pt_i_f4
%ifdef PTF_FSX
pt_it_view:  dw pt_i_full
%endif
pt_i_new:    db 'New', 0
pt_i_open:   db 'Open...', 0
pt_i_save:   db 'Save Bmp', 0
pt_i_saveas: db 'Save as Bmp...', 0
%ifdef PTF_GIF
pt_i_saveg:  db 'Save Gif', 0
pt_i_saveag: db 'Save as Gif...', 0
%endif
; --- and the same items on a machine that cannot fund them (SPEC.md 42) -----
; The leading MENU_DIS byte is the kernel's disabled marker (SPEC.md 12.2):
; the item draws grey and cannot be highlighted or picked. The suffix stays,
; shortened - greying says "not now", the words say why - and at 24 glyphs
; the longest of them fits the pull-down without truncation.
%ifdef PTF_UNDO
pt_i_undo2:   db MENU_DIS, 'Undo / Redo (NoRam)', 0
%endif
%ifdef PTF_CLIP
pt_i_cut2:    db MENU_DIS, 'Cut (NoRam)', 0
pt_i_copy2:   db MENU_DIS, 'Copy (NoRam)', 0
pt_i_paste2:  db MENU_DIS, 'Paste (NoRam)', 0
%endif
%ifdef PTF_GIF
pt_i_saveg2:  db MENU_DIS, 'Save Gif (NoRam)', 0
pt_i_saveag2: db MENU_DIS, 'Save as Gif... (NoRam)', 0
%endif
%ifdef PTF_UNDO
pt_i_undo:   db 'Undo / Redo', 0
%endif
%ifdef PTF_CLIP
pt_i_cut:    db 'Cut', 0
pt_i_copy:   db 'Copy', 0
pt_i_paste:  db 'Paste', 0
pt_i_clear:  db 'Clear', 0
%endif
pt_i_fill:   db 'Filled Shapes', 0
pt_i_f1:     db 'Text Size 1x', 0
pt_i_f2:     db 'Text Size 2x', 0
pt_i_f4:     db 'Text Size 4x', 0
; Never greyed, on any machine: this sets no video mode, so OSAPI_FSX_CAPS has
; nothing to say about it and there is no FACT to grey on (SPEC.md 47 rule 3).
%ifdef PTF_FSX
pt_i_full:   db 'Full Screen  ^F', 0
%endif

; --- the notice windows (indexed by [pt_mode] - 1) ---------------------------
pt_notice:   dw pt_s_nomem, pt_s_small
TOASTSTR pt_s_nofill, 'No RAM for flood fill'
pt_s_nomem:  db 'Not enough memory.', 0
pt_s_small:  db 'The screen is too small.', 0
pt_s_note2:  db 'Close this window.', 0

; --- toasts ------------------------------------------------------------------
TOASTSTR pt_s_wrote, 'Saved'
TOASTSTR pt_s_opened, 'Opened'
TOASTSTR pt_s_decbmp, 'Decoding BMP' ; SPEC.md 42.15: the half of an open that
%ifdef PTF_GIF
TOASTSTR pt_s_decgif, 'Decoding GIF' ; SPEC.md 12.8's widget cannot see
TOASTRUN pt_s_encgif               ; ...nor the encode before a save -
              db 'Encoding GIF'    ; whose NUL is pt_s_none, the empty
TOASTSTR pt_s_none                 ; toast that RETIRES one (59.3)
TOASTEND
%endif   ; PTF_GIF
%ifdef PTF_GIF
TOASTSTR pt_s_nofmt, 'Only BMP and GIF'
%else
TOASTSTR pt_s_nofmt, 'Only BMP'     ; ...and it must SAY so (SPEC.md 42.22)
%endif
TOASTSTR pt_s_badpic, 'Unreadable picture'
TOASTSTR pt_s_bigpic, 'Picture too big'
TOASTSTR pt_s_nocomp, 'No compressed BMP'
TOASTSTR pt_s_nodepth, 'Need 1/4/8/24-bit BMP'
%ifdef PTF_GIF
TOASTSTR pt_s_toobig, 'GIF too big - try Bmp'
%endif
TOASTSTR pt_s_nostage, 'No memory to open file'
TOASTSTR pt_s_gifbig, 'GIF larger than 64KB'
TOASTSTR pt_s_trunc, 'Cropped - use Save As'
TOASTSTR pt_s_reduce, 'Reduced - use Save As'
%ifdef PTF_CLIP
TOASTSTR pt_s_bigsel, 'Selection too big'
%endif

; --- brush widths: the pencil's four, then the eraser's ----------------------
; The eraser's set starts where the pencil's ends, which is the whole of "a
; default thickness much greater than the drawing tool's".
pt_thtab:    db 1, 2, 4, 8
             db 8, 16, 24, 32

; --- bit masks for the undo row bitmap --------------------------------------
%ifdef PTF_UNDO
pt_bit8:     db 1, 2, 4, 8, 16, 32, 64, 128
%endif

; --- the three colours a 1bpp adapter can really show (SPEC.md 39.4) --------
; black, the 50% dither class, white
pt_mono_pal: db CBLACK, CLGRAY, CWHITE

; A ONE-BIT CANVAS OFFERS THESE THREE TOO (SPEC.md 42.23.1), which is why
; there is no second table: it stores the dither class as the checkerboard
; 39.4 reduces it to (pt_pat), so all three are things it can actually hold.
; pt_cls answers 0/1/2 and those ARE the indices here.

; --- the standard EGA/VGA palette, R,G,B per entry --------------------------
; Written into every BMP we save, and the target of pt_map16 for every one we
; load, so a file round-trips through a host paint program unchanged.
; --- the BMP header's fixed 54 bytes; pt_bmp_hdr patches the other four fields
pt_hdrtpl:
    db 'BM'
    dd 0                            ; bfSize (patched)
    dw 0, 0                         ; bfReserved1/2
%ifdef PT_ONEBIT                    ; SPEC.md 42.22.3: the small arm's canvas is
    dd PT_BMPHDR1                   ; always one bit, so ITS template is the
%else                               ; one-bit header outright and pt_bmp_hdr
    dd PT_BMPHDR                    ; patches no field the depth decides
%endif
    dd 40                           ; biSize: BITMAPINFOHEADER
    dd 0                            ; biWidth (patched)
    dd 0                            ; biHeight (patched, positive = bottom-up)
    dw 1                            ; biPlanes
%ifdef PT_ONEBIT
    dw 1                            ; biBitCount
%else
    dw 4                            ; biBitCount
%endif
    dd 0                            ; biCompression = BI_RGB
    dd 0                            ; biSizeImage (patched)
    dd 0                            ; biXPelsPerMeter
    dd 0                            ; biYPelsPerMeter
%ifdef PT_ONEBIT
    dd 2                            ; biClrUsed
    dd 0                            ; biClrImportant
    db 0x00,0x00,0x00,0x00          ; ...and pt_pal1's pair, so one rep movsw
    db 0xFF,0xFF,0xFF,0x00          ; is the whole header (SPEC.md 42.23.2)
%if $ - pt_hdrtpl != PT_BMPHDR1
%error "the one-bit header template is not PT_BMPHDR1 bytes"
%endif
%else
    dd 16                           ; biClrUsed
    dd 0                            ; biClrImportant
%endif

; --- SPEC.md 39.4's THREE CLASSES, and the two bit tables they generate -----
; ALL FOUR 16-BYTE HALVES ARE gfx_inktab's, and tests/unit/t_inktab.py
; re-derives every one of them from kernel/viddet.inc. Nothing here may be
; edited on its own.
;
;   pt_cls16   0 = solid BLACK, 1 = the 50% DITHER, 2 = solid WHITE
;   pt_bitE    does this colour light a pixel where (x+y) is EVEN?  cls != 0
;   pt_bitO    ...and where (x+y) is ODD?                           cls == 2
;
; The two bit tables are laid out TWICE, as 32-byte pairs, so pt_line_put's
; decoder needs no per-pixel test for the phase: an even row takes pt_bitEO
; and an odd one pt_bitOE, and within a byte an odd-x pixel is `or al, 16`
; away from an even-x one. That is 32 bytes of duplication buying a byte a
; pixel of instruction fetch, which on an 8088 is the thing being spent
; (SPEC.md 42.25).
pt_cls16:
    db 0,0,0,0,0,0,0,1, 1,1,1,1,2,1,2,2
pt_bitEO:
    db 0,0,0,0,0,0,0,1, 1,1,1,1,1,1,1,1      ; E: lit where (x+y) is even
    db 0,0,0,0,0,0,0,0, 0,0,0,0,1,0,1,1      ; O: lit where (x+y) is odd
pt_bitOE:
    db 0,0,0,0,0,0,0,0, 0,0,0,0,1,0,1,1      ; O
    db 0,0,0,0,0,0,0,1, 1,1,1,1,1,1,1,1      ; E

; --- one 1bpp NIBBLE -> four packed-4bpp pixels (SPEC.md 42.23.4) -----------
; Four source bits, bit 3 leftmost, become two bytes of two pixels each - so
; the entry is a WORD and one `mov` places both. Set = CWHITE, clear = CBLACK,
; which is the canvas's own polarity (SPEC.md 42.23.1) written out once.
pt_nyb4:
    dw 0x0000, 0x0F00, 0xF000, 0xFF00, 0x000F, 0x0F0F, 0xF00F, 0xFF0F
    dw 0x00F0, 0x0FF0, 0xF0F0, 0xFFF0, 0x00FF, 0x0FFF, 0xF0FF, 0xFFFF

; --- ...and the TWO a 1bpp file carries, already BGRA (SPEC.md 42.23.2) -----
; Index 0 black, index 1 white, which is both the convention every host reads
; and the polarity gfx_blit1 blits without complementing.
%ifndef PT_ONEBIT                  ; (the small arm's is in pt_hdrtpl)
pt_pal1:
    db 0x00,0x00,0x00,0x00          ; 0  black
    db 0xFF,0xFF,0xFF,0x00          ; 1  white
%endif

; --- THE GIF HEADER IS THIS DATA, IN FILE ORDER (apps size pass 2) ---------
; pt_ghdr writes it as three runs with the picture's width and height between
; them, so the fixed bytes around the palette sit against it rather than being
; spelled out a pt_gwr call each: the magic and the screen descriptor's flags
; before pt_pal_rgb, the image descriptor's fixed head and tail after it.
%ifdef PTF_GIF
pt_g_magic:  db 'GIF87a'            ; ...then the logical screen's width, height
pt_g_lsd:    db 0x83                ; a global table of 2 << 3 entries
             db 0                   ; background index
             db 0                   ; no aspect ratio given
%endif
pt_pal_rgb:
    db 0x00,0x00,0x00               ; 0  black
    db 0x00,0x00,0xAA               ; 1  blue
    db 0x00,0xAA,0x00               ; 2  green
    db 0x00,0xAA,0xAA               ; 3  cyan
    db 0xAA,0x00,0x00               ; 4  red
    db 0xAA,0x00,0xAA               ; 5  magenta
    db 0xAA,0x55,0x00               ; 6  brown
    db 0xAA,0xAA,0xAA               ; 7  light grey
    db 0x55,0x55,0x55               ; 8  dark grey
    db 0x55,0x55,0xFF               ; 9  light blue
    db 0x55,0xFF,0x55               ; 10 light green
    db 0x55,0xFF,0xFF               ; 11 light cyan
    db 0xFF,0x55,0x55               ; 12 light red
    db 0xFF,0x55,0xFF               ; 13 light magenta
    db 0xFF,0xFF,0x55               ; 14 yellow
    db 0xFF,0xFF,0xFF               ; 15 white
%ifdef PTF_GIF
pt_g_desc:   db 0x2C                ; the image descriptor
             dw 0, 0                ; left, top - then the width and height
pt_g_tail:   db 0                   ; no local table, not interlaced
             db 4                   ; LZW minimum code size: sixteen colours
PT_G_RUN     equ pt_g_desc + 5 - pt_g_lsd
%endif

; --- the eight tool glyphs, 16x16, bit 15 = leftmost ------------------------
pt_ic_tab:   dw pt_ic_pencil, pt_ic_eraser, pt_ic_drop, pt_ic_rect
             dw pt_ic_oval
%ifdef PTF_CLIP
             dw pt_ic_sel
%endif
             dw pt_ic_fill, pt_ic_text

; a pencil, tip down-left
pt_ic_pencil:
    dw 0x0000, 0x001C, 0x003E, 0x007C, 0x00F8, 0x01F0, 0x03E0, 0x07C0
    dw 0x0F80, 0x1F00, 0x3E00, 0x7C00, 0x7800, 0x7000, 0x4000, 0x0000
; an eraser block above the swept line
pt_ic_eraser:
    dw 0x0000, 0x01F0, 0x03F8, 0x07FC, 0x0F1E, 0x1E3C, 0x3C78, 0x78F0
    dw 0x79E0, 0x3FC0, 0x1F80, 0x0000, 0x3FFC, 0x3FFC, 0x0000, 0x0000
; an eyedropper: bulb, barrel, tip - upright, so it cannot be mistaken for
; the pencil, which the diagonal version of this glyph was
pt_ic_drop:
    dw 0x01E0, 0x0330, 0x0330, 0x0330, 0x03F0, 0x01E0, 0x01E0, 0x01E0
    dw 0x01E0, 0x01E0, 0x00C0, 0x00C0, 0x00C0, 0x0040, 0x0000, 0x0000
; a hollow rectangle
pt_ic_rect:
    dw 0x0000, 0x0000, 0x3FFC, 0x3FFC, 0x300C, 0x300C, 0x300C, 0x300C
    dw 0x300C, 0x300C, 0x3FFC, 0x3FFC, 0x0000, 0x0000, 0x0000, 0x0000
; a hollow ellipse
pt_ic_oval:
    dw 0x0000, 0x07E0, 0x1FF8, 0x3C3C, 0x700E, 0x6006, 0x6006, 0x6006
    dw 0x6006, 0x700E, 0x3C3C, 0x1FF8, 0x07E0, 0x0000, 0x0000, 0x0000
%ifdef PTF_CLIP
; a dashed marquee
pt_ic_sel:
    dw 0x0000, 0x39CE, 0x2004, 0x2004, 0x0002, 0x2002, 0x2002, 0x0002
    dw 0x2002, 0x2002, 0x0002, 0x2006, 0x2004, 0x39CE, 0x0000, 0x0000
%endif
; a tipping paint can
pt_ic_fill:
    dw 0x0000, 0x0060, 0x00F0, 0x0198, 0x030C, 0x0606, 0x0C0C, 0x1818
    dw 0x3030, 0x1860, 0x0CC0, 0x0780, 0x0300, 0x0780, 0x0780, 0x0300
; a capital A
pt_ic_text:
    dw 0x0000, 0x07E0, 0x07E0, 0x0E70, 0x0E70, 0x1C38, 0x1C38, 0x1FF8
    dw 0x1FF8, 0x381C, 0x381C, 0x700E, 0x700E, 0x0000, 0x0000, 0x0000

; =============================================================================
; .bss (SPEC.md 20.5: the loader zeroes PT_BSS_TOTAL bytes after the image and
; every name below is an offset from os88_image_end)
;
; The offsets are assigned by the three macros rather than written out, because
; there are ninety of them and a hand-maintained running total is a defect
; waiting to happen. PT_BSS_TOTAL falls out of the same counter.
; =============================================================================

%assign PT_BSS 0
%macro PTWORD 1                     ; one word
%1 equ os88_image_end + PT_BSS
%assign PT_BSS PT_BSS + 2
%endmacro
%macro PTBYTE 1                     ; one byte
%1 equ os88_image_end + PT_BSS
%assign PT_BSS PT_BSS + 1
%endmacro
%macro PTBUF 2                      ; %2 bytes
%1 equ os88_image_end + PT_BSS
%assign PT_BSS PT_BSS + (%2)
%endmacro

    PTWORD pt_win                   ; our window record
    PTWORD pt_ch                    ; canvas height, decided by pt_geom
    PTWORD pt_ox                    ; content origin, screen coords
    PTWORD pt_oy
    PTWORD pt_cx0                   ; canvas origin, screen coords
    PTWORD pt_cy0
    PTWORD pt_stripy                ; content y of the bottom strip

    ; the pending rectangle (in) and its clipped form (out) - pt_rect/pt_blit
    PTWORD pt_rx1
    PTWORD pt_ry1
    PTWORD pt_rx2
    PTWORD pt_ry2
    PTWORD pt_cx1
    PTWORD pt_cy1
    PTWORD pt_cx2
    PTWORD pt_cy2
%ifndef PT_ONEBIT
    PTWORD pt_lb                    ; left byte index within a row
    PTWORD pt_span                  ; right byte - left byte
%endif
    PTWORD pt_bx0                   ; pt_blit: the band's (even) left edge...
    PTWORD pt_bwid                  ; ...its width in pixels...
    PTWORD pt_bsi                   ; ...its first canvas row...
    PTWORD pt_bn                    ; ...how many rows it covers...
    PTWORD pt_brmax                 ; ...and the most that fit one segment
    PTWORD pt_brmax4                ; ...which for a 4bpp or planar band is
                                    ; the layout's to say (pt_layout)
%ifndef APP_SMALL
    PTWORD pt_nwin                  ; kern_mega: how many 32KB windows the
    PTBUF  pt_cwin, PT_WMAX * 2     ; canvas is laid out in, and each one's
                                    ; selector (pt_layout's .win)
%endif
%ifdef PTF_UNDO
    PTBUF  pt_uwin, PT_WMAX * 2     ; ...the undo image's over the same
    PTBYTE pt_pmw                   ; offsets, and 1 while that layout holds
    PTWORD pt_urseg                 ; pt_uswap_row: the undo row's segment
%endif
    PTBYTE pt_wno                   ; pt_subwin: a window refused (toasted)
    PTWORD pt_lbx                   ; pt_lnblit: a stroke segment's own band
    PTWORD pt_lby                   ; (SPEC.md 42.23.8), kept apart from the
    PTWORD pt_lbw                   ; four above because pt_blit is this
    PTWORD pt_lbn                   ; routine's own fallback and would eat them

    PTWORD pt_ax                    ; the press point, canvas coords
    PTWORD pt_ay
    PTWORD pt_bx                    ; chrome scratch: a button's origin
    PTWORD pt_by
    PTWORD pt_hitx                  ; the click, while pt_btn_xy uses CX/DX
    PTWORD pt_hity
    PTWORD pt_key                   ; the key, or the (menu, item) pair

    ; the stroke engine
    PTWORD pt_wx                    ; the brush's live position
    PTWORD pt_wy
    PTWORD pt_tox                   ; ...and where this segment ends
    PTWORD pt_toy
    PTWORD pt_ddx
    PTWORD pt_ddy
    PTBYTE pt_idlen                 ; SPEC.md 42.8.1: consecutive polls that saw
                                    ; the pointer where it already was
    PTWORD pt_sx                    ; step direction, +1 or -1
    PTWORD pt_sy
    PTWORD pt_err
    PTWORD pt_runn                  ; SPEC.md 42.8.5: leading edges banked
    PTBYTE pt_defer                 ; SPEC.md 42.8.8: the canvas is behind
    PTWORD pt_bnkn                  ; ...by this many banked samples
    PTWORD pt_bnkh                  ; ...of which this many are already IN it
    PTBYTE pt_bnkd                  ; has the press point's dab been replayed?
    PTBUF  pt_bnk, PT_BNKMAX * 4    ; ...which are these
    PTBYTE pt_ikeep                 ; SPEC.md 42.18: a resize's pt_wipe leaves
                                    ; the table alone; pt_iresize clips it
    PTBYTE pt_dirty                 ; SPEC.md 42.16: drawn on since the picture
                                    ; last agreed with the disk. Set by
                                    ; pt_imark, which every writer calls
    PTBYTE pt_blankc                ; SPEC.md 42.15: the colour every pixel
                                    ; OUTSIDE the table below is
    ; SPEC.md 42.18's INKED TABLE - one inclusive (x1, x2) pair per 16-row
    ; band, x1 > x2 meaning nothing is inked in it - is in the TABLE CLAIM
    ; now, at [pt_tabseg]:[pt_tbib], [pt_tbnb] pairs (SPEC.md 42.6.7)
    PTWORD pt_ibb                   ; pt_blit's band cursor, and the run it is
    PTWORD pt_ibr1                  ; building: rows ibr1..ibr2 all answer with
    PTWORD pt_ibr2                  ; ibrun1..ibrun2 (or nothing, x1 > x2)
    PTWORD pt_ibrun1
    PTWORD pt_ibrun2
    PTWORD pt_ibrx1                 ; ...and pt_iband's answer for ONE band,
    PTWORD pt_ibrx2                 ; which the look-ahead overwrites
    PTWORD pt_bkx1                  ; the clipped rect, banked across
    PTWORD pt_bky1                  ; pt_blit_1's use of the clip words
    PTWORD pt_bkx2
    PTWORD pt_bky2
    PTBYTE pt_spon                  ; SPEC.md 42.8.9: this chord is going out
    PTWORD pt_spy                   ; as a span list - one x interval per row,
    PTWORD pt_spn                   ; from this row down
    PTWORD pt_sprow                 ; ...which is this row in CANVAS y
%ifndef PT_ONEBIT
    PTBYTE pt_spdst                 ; SPEC.md 42.8.9.2: 0 = the SCREEN, 1 = the
%endif
    PTWORD pt_spxo                  ; CANVAS; and the x offset that goes with
%ifndef PT_ONEBIT
    PTWORD pt_cvend                 ; it. pt_cvspans stops after this row
%endif
    PTWORD pt_spha                  ; SPEC.md 42.8.9.3: pass 2's two walking
    PTWORD pt_sphb                  ; window ends - rows still pinned to record
    PTWORD pt_spoam                 ; 0, and the offset each sticks at
    PTWORD pt_spobm
    PTWORD pt_spoff                 ; the smaller x's offset in a walk record
    PTWORD pt_spasc                 ; ...and 1 if x rises with the index
    PTWORD pt_wkmin                 ; the canvas y of walk record 0
    PTWORD pt_wkstep                ; +4 going down the picture, -4 going up
    PTBUF  pt_spbuf, PT_SPMAX * 4   ; the spans, and where the brush WAS
    PTBUF  pt_wkbuf, PT_SPMAX * 4
    PTWORD pt_blo                   ; the dab spans x-blo .. x+bhi
    PTWORD pt_bhi

    ; the rubber band and the selection
    PTWORD pt_anchx
    PTWORD pt_anchy
    PTWORD pt_curx
    PTWORD pt_cury
    PTWORD pt_shx1
    PTWORD pt_shy1
    PTWORD pt_shx2
    PTWORD pt_shy2
%ifdef PTF_CLIP
    PTWORD pt_selx1
    PTWORD pt_sely1
    PTWORD pt_selx2
    PTWORD pt_sely2
%endif

    ; the ellipse
    PTWORD pt_oa
    PTWORD pt_ob
    PTWORD pt_ob2
    PTWORD pt_ody
    PTWORD pt_ow
    PTWORD pt_owp                   ; the previous row's half-width
    PTWORD pt_oxc1
    PTWORD pt_oxc2
    PTWORD pt_oyc1
    PTWORD pt_oyc2
    PTWORD pt_or1
    PTWORD pt_or2

    ; the flood fill
    PTWORD pt_fsp                   ; span-stack depth
    PTWORD pt_fy
    PTWORD pt_fx1
    PTWORD pt_fx2
    PTWORD pt_fdy
    PTWORD pt_fx
    PTWORD pt_fl
    PTWORD pt_fr

    ; the clipboard and the paste
%ifdef PTF_CLIP
    PTWORD pt_cbw
    PTWORD pt_cbh
    PTWORD pt_pdx
    PTWORD pt_pdy
    PTWORD pt_pn                    ; pt_cb_merge: columns this row takes, the
    PTWORD pt_pdb                   ; destination byte, how many of them, and
    PTWORD pt_pnb                   ; the bits of the first and last that are
    PTBYTE pt_pml                   ; inside the block
    PTBYTE pt_pmr
    PTWORD pt_cbstr                 ; bytes in one clipboard ROW, and in one
    PTWORD pt_cbpr                  ; PLANE of one when it is four (SPEC.md
    PTBYTE pt_cbpl                  ; 42.13.3) - which is what pt_cbpl says
    PTBYTE pt_cbnp                  ; ...as plane rows a clipboard row, and
    PTBYTE pt_cbsh                  ; log2 of the bits a pixel (42.13.3.1)
    PTWORD pt_pbase
    PTWORD pt_pstr
    PTWORD pt_ptmp
%endif   ; PTF_CLIP

    ; the text tool
    PTWORD pt_txtx
    PTWORD pt_txty
    PTWORD pt_txtx0                 ; the left margin a wrap returns to
    PTWORD pt_carx
    PTWORD pt_cary
    PTWORD pt_cary2
    PTWORD pt_gbox                  ; the glyph box at the live scale
    PTWORD pt_grs                   ; the open run in a glyph row

    ; icon drawing, the toast, undo bookkeeping
    PTWORD pt_ic_x
    PTWORD pt_ic_y
    PTWORD pt_ic_rs
    PTWORD pt_msgp                  ; the toast a file operation asked for
    PTBUF  pt_ferrbuf, 16           ; ...and the kernel's words for a FERR_*,
                                    ; copied (pt_ferr): 'Write protected' and
                                    ; its NUL are the longest
%ifdef PTF_ABOUT
    PTBYTE pt_abon                  ; 1 = the About card is up (SPEC.md 12.2)
%endif
%ifdef PTF_UNDO
    PTWORD pt_uy1                   ; the rows an undo swap touched
    PTWORD pt_uy2
%endif
    PTWORD pt_mbest                 ; pt_map16's best distance so far

    ; the BMP reader
    PTWORD pt_fsz                   ; bytes actually read, low word...
    PTWORD pt_fszh                  ; ...and high ([pt_fsz+2], SPEC.md 42.6)
    PTWORD pt_boff                  ; bfOffBits, low word...
    PTWORD pt_boffh                 ; ...and high ([pt_boff+2])
    PTWORD pt_bhsz                  ; biSize
    PTWORD pt_bw                    ; biWidth
    PTWORD pt_bh                    ; |biHeight|
    PTWORD pt_bpp                   ; biBitCount
    PTWORD pt_bstr                  ; source row stride
    PTWORD pt_srow                  ; the source row being read: an offset of
                                    ; 0..15, the segment part having gone into
                                    ; ES (pt_srowset)
    PTWORD pt_stgkb                 ; pt_stage: the transient staging claim's
                                    ; size in KB, across the claim call
    PTWORD pt_cols                  ; columns we take from it

    ; the canvas, its geometry and the memory that funds it
    PTWORD pt_cw                    ; canvas width in pixels
    PTWORD pt_stride                ; ...and the BMP row stride that implies
%ifndef PT_ONEBIT                   ; (the small arm's depth is the build's:
                                    ; SPEC.md 42.22.3)
    PTBYTE pt_planar                ; SPEC.md 42.13: is the canvas FOUR PLANES?
                                    ; 1 on a VGA, 0 on a 1bpp adapter, and it
                                    ; can change under us - pt_onresize
%endif
    PTWORD pt_bpr                   ; bytes per PLANE row - [pt_stride]/4 when
                                    ; the canvas is four planes, and the WHOLE
                                    ; [pt_stride] when it is one bit deep
                                    ; (SPEC.md 42.23.3), which is what lets
                                    ; every planar-shaped arm serve the third
                                    ; format for the price of a plane COUNT
%ifndef PT_ONEBIT
    PTBYTE pt_wantpl                ; SPEC.md 42.13.1.3: the adapter moved, so
                                    ; ASK whether the canvas can hold four
                                    ; planes again. pt_onresize arms it,
                                    ; pt_blit spends it, and a refused probe
                                    ; leaves it armed for the next repaint
    PTBYTE pt_1bpp                  ; SPEC.md 42.23: is the canvas ONE BIT a
                                    ; pixel? The third format, and the only one
                                    ; that is a fact about the DOCUMENT rather
                                    ; than about the adapter - [pt_planar]
                                    ; follows the card both ways and this does
                                    ; not follow it at all. Never 1 at the same
                                    ; time as [pt_planar]: pt_geom picks one,
                                    ; and the planar probe is not armed on a
                                    ; canvas that is already a quarter the size
%endif
    PTWORD pt_hdrsz                 ; the DIB in front of row 0, which is no
                                    ; longer a constant: PT_BMPHDR at 4bpp and
                                    ; PT_BMPHDR1 at 1bpp, the palette being 16
                                    ; entries against 2
    PTBYTE pt_lwmask                ; pt_lose_w, planar: the bits of the cut's
                                    ; own byte column that are being dropped
    PTBYTE pt_pval                  ; pt_rect, planar: this plane's fill byte
    PTBYTE pt_plins                 ; ...the bits of the left and right edge
    PTBYTE pt_prins                 ; bytes that are INSIDE the rect, and the
    PTBYTE pt_plkeep                ; two complements, because the row loop
    PTBYTE pt_prkeep                ; reads them four times a row
    PTWORD pt_plb                   ; ...and the left byte column and the span
    PTWORD pt_pspan
    PTWORD pt_cvparas               ; what the canvas costs, in paragraphs
    PTWORD pt_cwmax                 ; the biggest canvas this SCREEN can show
    PTWORD pt_chmax                 ; ...to the display's bottom (SPEC.md 42.9.1)
    PTWORD pt_chband                ; ...and the band a FRESH one opens in,
                                    ; above the dock
    PTWORD pt_smaxp                 ; ...and what the canvas CLAIM holds, paras
    PTWORD pt_growp                 ; ...and what a NEW claim could hold, paras
    PTWORD pt_needp                 ; pt_alloc scratch: paragraphs per canvas
    PTWORD pt_obase                 ; pt_resize: the canvas claim being replaced
    PTWORD pt_osrc                  ; ...the segment pt_orowset reads through
    PTWORD pt_scrw                  ; screen width, for centring the window
%ifdef PTF_UNDO
    PTWORD pt_unseg                 ; the undo image's base segment
%endif
%ifdef PTF_CLIP
    PTWORD pt_cbseg                 ; the clipboard's
    PTWORD pt_cbparas               ; ...and how many paragraphs it got
%endif
    PTWORD pt_scseg                 ; scratch: claim record + fill stack
%ifdef PTF_UNDO
    PTWORD pt_undelta               ; canvas segment -> undo segment
%endif
    PTWORD pt_contw                 ; the live content rect, from the record
    PTWORD pt_conth
    PTWORD pt_filx                  ; the strip's right-anchored controls
    PTWORD pt_fntx
    PTWORD pt_nsw                   ; colour swatches that fit...
    PTWORD pt_swdx                  ; ...at this pitch, this wide
    PTWORD pt_swsz
    PTWORD pt_ocw                   ; pt_resize: the outgoing geometry
    PTWORD pt_och
    PTWORD pt_ostride
    PTWORD pt_orseg                 ; pt_orowset's answer
    PTBYTE pt_rpn                   ; pt_resize's row copy: planes to move,
    PTWORD pt_rpb                   ; bytes each, the step between them at
    PTWORD pt_rpso                  ; the source and at the destination, and
    PTWORD pt_rpdo                  ; where the plane being moved starts in
                                    ; each. One plane and one step for a
                                    ; packed canvas, which is the old shape
    PTWORD pt_msseg                 ; pt_cvmove's walking ends: the row it is
    PTWORD pt_msoff                 ; reading and the row it is writing, each a
    PTWORD pt_mdseg                 ; paragraph-normalised (segment, offset)
    PTWORD pt_mdoff                 ; pair. SEG THEN OFF, adjacent, because
                                    ; pt_mstep is handed a pointer to one
    PTBYTE pt_cvup                  ; 1 = the destination is ABOVE the source in
                                    ; the SAME block, so every walk reverses
    PTWORD pt_nw                    ; pt_resize: the size being adopted, kept
    PTWORD pt_nh                    ; because pt_layout is called more than once
    PTWORD pt_kw                    ; ...and what the move carries IN, which is
    PTWORD pt_kh                    ; what pt_cvwipe must leave alone. 0xFFFF in
                                    ; pt_kw = the width did not move at all
    PTWORD pt_wpb                   ; pt_cvwipe: the boundary byte in a plane,
    PTWORD pt_wpo                   ; where the 0xFF run starts, how long it is
    PTWORD pt_wpr                   ; and how long a plane is
    PTWORD pt_wpl
    PTBYTE pt_wpn                   ; planes, 1 packed and 4 planar
    PTBYTE pt_wmk                   ; the boundary byte's OR mask, 0 = none
    PTBYTE pt_dgrew                 ; SPEC.md 42.19.3: the half of [pt_dmoved]
                                    ; that ANCHORED furniture owes - the origin
                                    ; moved, or the column got taller
    PTWORD pt_lox                   ; ...against which: the origin and the
    PTWORD pt_loy                   ; canvas SIZE the last paint drew with
    PTWORD pt_lcw
    PTWORD pt_lch
    PTWORD pt_dockr                 ; the first row the dock owns
    PTWORD pt_lwb                   ; pt_lose_*: first byte of the doomed band
    PTWORD pt_scrh                  ; screen height, for the bracket's pointer
%ifdef PTF_FSX
    PTWORD pt_ptrx                  ; ...and where its crosshair is DRAWN, which
    PTWORD pt_ptry                  ; is what the XOR erase has to replay
    PTWORD pt_pnx                   ; pt_ptr_move: where it is going...
    PTWORD pt_pny
    PTBUF  pt_pold, 8               ; ...and the two squares, l/t/r/b
    PTBUF  pt_pnew, 8
    PTWORD pt_ovl                   ; pt_ptr_sub: where they overlap
    PTWORD pt_ovt
    PTWORD pt_ovr
    PTWORD pt_ovb
%endif

    PTBYTE pt_mode                  ; PT_M_*
    PTBYTE pt_tool                  ; PT_T_*
    PTBYTE pt_col                   ; the colour the user picked
    PTBYTE pt_ink                   ; the colour the operation in hand paints
    PTBYTE pt_thick                 ; pencil width index
    PTBYTE pt_ethick                ; eraser width index
    PTBYTE pt_filled                ; shapes: filled or outlined
    PTBYTE pt_fscale                ; text scale, 1/2/4 (what the strip shows)
    PTBYTE pt_gsh                   ; ...as a shift count, 0/1/2 (what it uses)
    PTBYTE pt_ncol                  ; palette entries this adapter shows
    PTBYTE pt_mono                  ; 1bpp adapter
%ifdef PTF_CLIP
    PTBYTE pt_selon                 ; a selection exists
%endif
    PTBYTE pt_dall                  ; 1 = this paint owes the WHOLE content
    PTWORD pt_dx1                   ; ...else the rect it owes, CONTENT-relative
    PTWORD pt_dy1                   ; (SPEC.md 11.90.2)
    PTWORD pt_dx2
    PTWORD pt_dy2
%ifdef PTF_CLIP
    PTBYTE pt_selshown              ; ...and its marquee is on the glass
%endif
    PTBYTE pt_txton                 ; a text run is open
    PTBYTE pt_careton               ; ...and its caret is on the glass
    PTBYTE pt_fs                    ; a full-screen session is on: set by
                                    ; pt_cmd_fs BEFORE the bracket, so the
                                    ; W_PAINT inside it already knows. NOT the
                                    ; SPEC.md 11.2 surface - this app never
                                    ; takes one (SPEC.md 42.7)
    PTBYTE pt_fsx                   ; ...and pt_fsx_main is actually running,
                                    ; which is what pt_org branches on
%ifdef PTF_FSX
    PTBYTE pt_ptron                 ; the bracket's crosshair is on the glass
    PTBYTE pt_pbtn                  ; ...and the mouse buttons it last saw
%endif
%ifdef PTF_UNDO
    PTBYTE pt_undo_ok               ; the undo image holds something
    PTBYTE pt_undo_off              ; we ARE the undo: do not re-snapshot
%endif
    PTBYTE pt_noscr                 ; pt_rect: pixels only, no gfx call
    PTWORD pt_lsx0                  ; pt_segdo: the segment's start, banked
    PTWORD pt_lsy0                  ; before the walk moves the brush
    PTWORD pt_lx                    ; pt_lineseg's walk: the live point...
    PTWORD pt_ly
    PTWORD pt_lx2                   ; ...its far end...
    PTWORD pt_ly2
    PTWORD pt_ldx                   ; ...and the Bresenham state
    PTWORD pt_ldy
    PTWORD pt_lsgx
    PTWORD pt_lerr
    PTBYTE pt_pen                   ; chrome colour
%ifndef PT_ONEBIT
    PTBYTE pt_fbyte                 ; pt_rect: the fill colour in both nibbles
                                    ; (in memory because the row loop needs BX)
    PTBYTE pt_lmask                 ; pt_rect's nibble edge masks and values
    PTBYTE pt_lval
    PTBYTE pt_rmask
    PTBYTE pt_rval
%endif
    PTBYTE pt_fold                  ; the colour a flood fill replaces
    PTBYTE pt_fovf                  ; the span stack ran out
    PTWORD pt_fstkmax               ; ...and how many spans it holds, which is
                                    ; a property of the CLAIM and not a
                                    ; constant (SPEC.md 42.6.2)
    PTBYTE pt_fitsq                 ; 1 = pt_fit is sizing a canvas being BORN
                                    ; and should cut toward a square (42.6.5);
                                    ; 0 = a load or a resize, where the height
                                    ; gives first
    PTBYTE pt_havefill              ; 1 = there is a span stack, so the flood
                                    ; tool is live. 0 greys it and toasts
%ifdef PTF_CLIP
    PTBYTE pt_cbbyte                ; pt_copy's half-packed byte
%endif
    PTBYTE pt_gch                   ; the glyph being drawn
    PTBYTE pt_mbi                   ; pt_map16's best index so far
    PTBYTE pt_btd                   ; the BMP is top-down
    PTBYTE pt_dmode                 ; the mode the file dialog ran in
    PTWORD pt_fsize                 ; the chosen file's size, from the dialog
    PTWORD pt_fsize_hi              ; (SPEC.md 38.6); 0 = it reported none
    PTBYTE pt_trunc                 ; the loaded picture was cropped: File >
                                    ; Save must not overwrite the original
    PTBYTE pt_tred                  ; ...and it was a COLOUR REDUCTION that did
                                    ; it rather than a crop, which only picks
                                    ; the wording (SPEC.md 42.23.6)
    PTBYTE pt_dcvt                  ; pt_fmtpick's answer, ORed into pt_trunc
                                    ; by pt_tredo once pt_adopt has cleared it
%ifdef PTF_GIF
    PTWORD pt_gncol                 ; entries in the colour table in effect
%endif
    PTBYTE pt_fitcut                ; pt_fit had to give something up
%ifdef PTF_EDIT
    PTBYTE pt_setval                ; pt_setpx's colour, across pt_rowset
%endif
    PTBYTE pt_wchg                  ; the window was resized: repaint the lot
    PTBYTE pt_kept                  ; a resize was refused to save the artwork
    PTBYTE pt_apend                 ; ...and the notice for it is owed
    PTWORD pt_wanth                 ; pt_onsize: the height it settled on, held
                                    ; over the register shuffle on the way out
    PTWORD pt_base                  ; the claimed block's base (SPEC.md 50.3)
%ifdef PTF_UNDO
    PTBYTE pt_haveundo              ; this machine can fund an undo image...
%endif
%ifdef PTF_CLIP
    PTBYTE pt_haveclip              ; ...and a clipboard (SPEC.md 42)
%endif
    PTBYTE pt_fbox                  ; the size box with the keyboard, 0 = none
    PTBYTE pt_fbold                 ; ...as it was before this click
    PTBYTE pt_fresh                 ; the next digit replaces the value
    PTBYTE pt_szi                   ; pt_szdraw's box counter
    PTBYTE pt_adown                 ; 1 = Apply is DRAWN pressed (SPEC.md 13.8)
    PTBYTE pt_szchg                 ; pt_setsize moved the canvas
    PTBYTE pt_szmem                 ; ...and refused for want of memory, not ink
    PTWORD pt_reqw                  ; the size asked for, before pt_fit had its
    PTWORD pt_reqh                  ; say - so the two can be compared
%ifdef PTF_GIF
    PTWORD pt_lzwseg                ; the LZW tables' own claim, 0 = none
%endif
    PTWORD pt_gseg                  ; where a GIF is staged, either direction:
                                    ; the undo image when there is one, the
                                    ; flood-fill scratch when there is not
    PTBYTE pt_apsay                 ; 1 = pt_apend also owes the user a notice
    PTBYTE pt_pinw                  ; pt_fit: an axis pt_sizeask's ink guard
    PTBYTE pt_pinh                  ; has already settled - do not cut it
    PTWORD pt_szy                   ; the box being drawn: its top row...
    PTWORD pt_szp                   ; ...and the text it shows
    PTBUF  pt_wtxt, 4               ; the two edit buffers, three digits and a
    PTBUF  pt_htxt, 4               ; NUL
%ifndef PT_ONEBIT
    PTBYTE pt_lwn                   ; pt_lose_w: the boundary nibble matters
%endif
    PTBYTE pt_sfmt                  ; the save verb's format: 0 BMP, 1 GIF
    PTWORD pt_pw                    ; a loaded picture's own width
%ifdef PTF_GIF
    PTWORD pt_gw                    ; --- GIF (SPEC.md 42) ---
    PTWORD pt_gh                    ; the image descriptor's own size
    PTWORD pt_gpend                 ; one past a colour table
    PTWORD pt_gbase                 ; the flattened LZW stream: where...
    PTWORD pt_glen                  ; ...and how long
    PTWORD pt_gbyte                 ; the bit reader's position
    PTBYTE pt_gbit
    PTBYTE pt_gmin                  ; the stream's minimum code size
    PTBYTE pt_gcsize                ; the code width in force
    PTWORD pt_gclr                  ; the Clear code...
    PTWORD pt_geoi                  ; ...and End Of Information
    PTWORD pt_gfree                 ; the next code to hand out
    PTWORD pt_gold                  ; the previous code, 0xFFFF = none
    PTBYTE pt_gfirst                ; its string's first character, ALREADY
                                    ; MAPPED to our sixteen (SPEC.md 42.21.2)
    PTWORD pt_gcode                 ; the code as it arrived
    PTWORD pt_gcol                  ; where in the row we are
    PTWORD pt_grw                   ; and which row that is
    PTBYTE pt_gpass                 ; the interlace pass
    PTBYTE pt_gilace                ; non-zero if interlaced
    PTBYTE pt_gdone                 ; every row placed
    PTBYTE pt_ghavp                 ; a colour table was found
    PTWORD pt_gout                  ; the write cursor in the undo image
    PTWORD pt_gcap                  ; and what it may not pass
    PTBYTE pt_govf                  ; it tried to
    PTBYTE pt_gbn                   ; bytes staged for the current sub-block
pt_gbuf equ pt_spbuf                ; the sub-block itself, 255 bytes. A
                                    ; SAVE's buffer in a STROKE's: pt_spbuf is
                                    ; live only inside one pt_seg call and a
                                    ; save never reaches pt_seg, so the two
                                    ; cannot overlap (SPEC.md 42.22.2)
%endif   ; PTF_GIF - pt_gseg above is NOT in here: despite the name it is the
         ; staging claim any picture is read into, BMP as much as GIF
    PTBUF  pt_fdigit, 2             ; the strip's scale digit, NUL-terminated

%ifdef PTF_UNDO
                                    ; (SPEC.md 42.8.6's mask, one BYTE per
                                    ; canvas row, is in the table claim at
                                    ; [pt_tbum] - SPEC.md 42.6.7)
    PTBYTE pt_ushf                  ; block = stride bytes >> this
    PTBYTE pt_ubneed
    PTBYTE pt_ubmiss
    PTBYTE pt_ubacc
%endif
    PTBYTE pt_uoff                  ; 42.8.8.2: the caller marked already
%ifdef PTF_UNDO
    PTWORD pt_ub1
    PTWORD pt_ub2
    PTWORD pt_urbase
%endif
    ; --- THE TABLE CLAIM (SPEC.md 42.6.7): everything whose size is the
    ; canvas's HEIGHT, in one heap claim sized to the rows there are rather
    ; than to PT_CH_MAX. Laid out as
    ;   0                  a (offset, segment) pair per row: the row table,
    ;                      the whole of the bottom-up story AND of spanning
    ;                      segments - pt_rowset is [y*4] and [y*4+2]
    ;   [pt_tbib]          the inked table: an (x1, x2) pair per band
    ;   [pt_tbum]          the undo mask, a byte per row and one spare
    PTWORD pt_tabseg                ; the claim, 0 = none
    PTWORD pt_tbparas               ; ...what it holds, in paragraphs
    PTWORD pt_tbcap                 ; ...the rows its layout is for
    PTWORD pt_tbnb                  ; ...and the bands
    PTWORD pt_tbib                  ; ...where the inked table starts
%ifdef PTF_UNDO
    PTWORD pt_tbum                  ; ...and the undo mask
%endif
    PTWORD pt_tbncap                ; pt_tbset's working copies: the rows,
    PTWORD pt_tbnnb                 ; bands and paragraphs being moved to
    PTWORD pt_tbnpar
    PTWORD pt_fseg                  ; the ROM 8x8 font, where the BIOS keeps it
    PTWORD pt_foff
    PTBUF  pt_gl8, 8                ; ...and the one glyph being drawn
    PTBUF  pt_line, PT_CW_MAX       ; one decoded source pixel per column
%ifndef PT_ONEBIT
    PTWORD pt_ppend                 ; ...and one past its last REAL one, which
                                    ; is what the planar packer walks SI to
%endif
    PTBUF  pt_dimbuf, 8             ; "x464", NUL - the palette's size readout
pt_pmap equ pt_spbuf                ; a loaded palette -> our sixteen, 256
                                    ; bytes - a LOAD's table in a STROKE's
                                    ; buffer, for pt_gbuf's reason above. The
                                    ; two share it too: one is a load's and
                                    ; the other a save's (SPEC.md 42.22.2)
%if 256 > PT_SPMAX * 4
%error "pt_pmap/pt_gbuf no longer fit pt_spbuf"
%endif
    PTBUF  pt_name, 14              ; the current document
    PTBYTE pt_qclose                ; SPEC.md 42.16: this Save As is finishing
                                    ; a close the question interrupted
    PTBUF  pt_qbuf, PT_QMAX         ; 'Save changes to PICTURE.BMP?', NUL
    PTBYTE pt_dmoved                ; SPEC.md 11.90.3: this paint re-laid the
                                    ; content, so the ANCHORED parts owe
                                    ; themselves whatever the damage says
    PTBYTE pt_cvnew                 ; SPEC.md 11.90.3.2: a LOAD replaced the
                                    ; picture, so the next paint owes the whole
                                    ; canvas whatever the damage says - which
                                    ; is a different question from pt_dmoved's,
                                    ; because a 448-wide picture into a
                                    ; 448-wide canvas moves no layout at all
    PTBUF  pt_argp, 1               ; 1 = we were LAUNCHED to open pt_name
                                    ; (SPEC.md 54.5) and the first paint owes
                                    ; the load
    PTBUF  pt_argdrv, 1             ; ...and where it lives
    PTBUF  pt_argclus, 2

; --- the shared controls (SPEC.md 20.5.1) -------------------------------------
%define OS88UI_ALERT            ; SPEC.md 75.3's alert, for 42.16's question on
                                ; the way out. A windowed dialog has a floor of
                                ; ~800 bytes wherever it lives and Paint is a
                                ; heap claim, not the kernel
%ifdef PTF_FSX
%include "os88alt.inc"              ; SPEC.md 11.2.1.1's edge, for the bracket
%endif
%ifdef PTF_ABOUT
%define OS88UI_ABOUT            ; the shared About card (SPEC.md 20.5.1.1)
%endif
%define OS88UI_NOGLYPH          ; no check box or radio drawn here (SPEC.md 13.8.9)
%define OS88UI_NOGEST           ; presses routed by hand: no gesture install (SPEC.md 20.5.1.3.4)
%define OS88UI_NOBFIND          ; hit-tests its own rects: no os88ui_bfind (SPEC.md 20.5.1.3.4)
%include "os88ui.inc"

    OS88_BSS PT_BSS
    OS88_IMAGE_END
