; =============================================================================
; vxabi.inc - the private kernel <-> VESA.DRV ABI (SPEC.md 120.3)
;
; INCLUDED BY BOTH SIDES, as source and never as a copy: kernel/vidext.inc and
; drivers/vesa/vesa.asm. vmmabi.inc's shape and in kernel/ for its reason -
; every tool that re-assembles kernel.asm already has kernel/ on its include
; path, and the driver's own rule carries the one extra `-I kernel/`.
;
; The kernel sends VX_ABI_VER in AH at DRVV_ATTACH and the image refuses a
; mismatch, so a stale VESA.DRV beside a new kernel is a refused load with a
; Drivers-page line and not a wrong pixel.
; =============================================================================

VX_ABI_VER  equ 9               ; bump on ANY change to the contract below
                                ; (2: the S2 block pointers and selectors;
                                ;  3: the VE class at attach, PICK and NEXT;
                                ;  4: VX_BLITD, the package's depth blit;
                                ;  5: the hook is the far call itself - the
                                ;     selector's address IS the far return,
                                ;     VX_CONT, VXB_KRET and VXB_NULL;
                                ;  6: VXB_FONTLIM, the live glyph bounds
                                ;     the CP850 face moves, SPEC.md 6.7;
                                ;  7: VXV_FSX's SET writes FSXM_VBE8's row
                                ;     and the detach clears VXA_VBE8 too;
                                ;     VXB_KIND and VXB_CFGVE, which the
                                ;     driver never read, out of the block -
                                ;     size pass vsp1 round 2;
                                ;  8: VX_BK, vid_bk's packed-display arm, on
                                ;     kern_big and kern_emu - a version-7
                                ;     image would refuse it and leave the
                                ;     display lit - size pass vsp1 round 3;
                                ;  9: a 15bpp record's class is VXC_D15 (it
                                ;     was VXC_D16) and VXV_INFO 0FFh's AX = 0
                                ;     is a native card with no VBE - an
                                ;     old CTRL.DRV/HIBER.DRV misread both,
                                ;     so a mix is refused - and VX_LEAVE,
                                ;     VX_BK moving to 19: SPEC.md 120.28)

; --- the widest primary VESA.DRV will choose (SPEC.md 120.2.2) ---------------
; Here and not in the driver, because the KERNEL is sized for it: the menu
; bar's MENU_BCMAX (menu.inc) and the desktop grid's DESK_FITS check against
; DESK_CMAX (desk.inc, SPEC.md 26.9.1). Raising either is a kernel build that
; checks it can hold the new screen - the 63-cell grid was a 1024x768
; desktop whose icons could only be dropped in its right-hand 600 px.
VXG_WMAX    equ 1024            ; VESA.DRV's VX_XMAX / VX_YMAX are these
VXG_HMAX    equ 768

; --- the verbs, past DRVV_* -------------------------------------------------
; DRVV_ATTACH (0) probes and chooses a mode and answers SI = the VXS_* table
; below, in the driver's segment; DRVV_DETACH (1) points the kernel's far
; pointer at VXB_NULL (which draws nothing) and clears the VID_A_VESA bit,
; through the block it was handed. Neither
; sets a video mode: that is vid_switch's (SPEC.md 120.4).
VXV_INIT    equ 0x40            ; in DX:SI = the kernel's vx_blk, in its
                                ; `.boot3` (ES = KERNEL_SEG): bank the kernel's
                                ; segment and COPY its pointers - the block
                                ; is given back with `.boot3` -
                                ; fill vid_tab row 4 from the chosen mode.
                                ; Well clear of the DRVV_* range
VXV_PICK    equ 0x41            ; in CL = a mode CLASS (below), after INIT:
                                ; choose again, re-fill vid_tab row 4 and the
                                ; kernel's vx_bpp. Never refuses: a class the
                                ; card lacks is Auto (120.2.3). The caller
                                ; switches the display afterwards
VXV_NEXT    equ 0x42            ; in CL = a class: out CL = the next offered
                                ; class after it (Auto -> the first record,
                                ; the last -> Auto), with DL/DH/CH = its X/8,
                                ; Y/8 and bpp for a label (0 for Auto); CF = 1
                                ; = the class given matched no record (the
                                ; first is answered). The Display page's walk
VXV_PM      equ 0x43            ; kern_mega's alone (KERN-MEGA-PLAN 14.115):
                                ; DX = 0 asks, in real mode after INIT, CF = 0
                                ; = this image draws in protected mode; DX =
                                ; a data selector over window A ARMS it at
                                ; mega_enter, ES = the kernel's data selector.
                                ; ADDITIVE, so VX_ABI_VER stays: an image
                                ; that predates it refuses the question and
                                ; kern_mega keeps its VGA desktop
VXV_INFO    equ 0x44            ; the wide Display page's read (SPEC.md
                                ; 120.10, 120.28): CL = 0FFh asks the CARD -
                                ; out AX = the VBE version word (0 = native
                                ; SVGA, no VBE 1.2+), DX = video memory in
                                ; 64KB units, CL = the offered count, CH = the
                                ; running record's index, SI = the index Auto
                                ; would pick, DI = (when AX = 0) offset of NUL
                                ; chip name in VESA.DRV's segment; CL = i <
                                ; count asks RECORD i - out AX = X, DX = Y,
                                ; CL = its class byte (VXC_, the VE byte
                                ; exactly), CH = its depth (8, 15 or 16),
                                ; SI = the KB its framebuffer needs, DI = the
                                ; VBE or native mode number; CL >= count and
                                ; not 0FFh: CF = 1. SI and DI are CLOBBERED.
                                ; The verb was ADDITIVE like VXV_PM; AX = 0
                                ; and the D15 class are not: VX_ABI_VER 9
VXV_DAC16   equ 0x45            ; Force Color's live half (SPEC.md 120.15): at
                                ; 8bpp load DAC 0..15 with the desktop's
                                ; sixteen again (nothing at 15/16bpp). In: none.
                                ; Out: CF = 0, every register kept. ADDITIVE
VXV_FSX     equ 0x46            ; a fullscreen bracket's VBE mode (SPEC.md 120.16),
                                ; the first 640x480x8 record. CL = 0 ASKS: CF =
                                ; 0 there is one, CF = 1 none; AH
                                ; clobbered. CL = 1 SETS it (4F02h) and WRITES
                                ; ITS ROW - bytes 0..13 of an FSI block, the
                                ; card's own stride, pages and 4F05h step of a
                                ; 64KB page in it, VXR_FSXF the flags, window
                                ; A's segment - at DX:DI, DI left past it; AX,
                                ; DX and SI clobbered. CF = 1: no such record,
                                ; or 4F02h failed (the mode untouched, nothing
                                ; written). BX, CX, BP and ES kept
VXR_FSXF    equ 0x0C            ; ...the row's FSI_FLAGS: FSIF_BANKED |
                                ; FSIF_WINDOW (fsx.inc asserts it)

; --- a mode CLASS: the user's name for a mode, a card's number being the
; card's (SPEC.md 120.2.3). ONE BYTE, because SYSTEM.CFG's buffer was boot
; blob bytes and the blob had one (`.boot3b` since BOOT3-PLAN wave 2): 0 is
; Auto; else bit 7 set, bits 0-1 the
; width, bits 2-3 the height, bit 4 the depth, from the four of each this
; image offers (120.2.2). The 'VM' record's fourth byte carries it, and
; DRVV_ATTACH takes it in CL
VXC_AUTO    equ 0
VXC_SET     equ 0x80
VXC_XMASK   equ 0x03            ; 0 = 640, 1 = 720, 2 = 800, 3 = 1024
VXC_YSHIFT  equ 2               ; 0 = 400, 1 = 480, 2 = 600, 3 = 768
VXC_YMASK   equ 0x0C
VXC_D16     equ 0x10            ; set = 16 bits a pixel (fallback to 15 if no 16)
VXC_D15     equ 0x20            ; set = 15 bits a pixel (SPEC.md 120.28.3)
VXC_DMASK   equ 0x30            ; 00 = 8bpp, 10h = 16bpp, 20h = 15bpp

; ...and the four of each, as X/8 and Y/8, emitted by whoever decodes a class
; (the driver, and CTRL.DRV's Display page for its label) - one source
%macro VXC_TABLES 0
vxc_x8tab   db 80, 90, 100, 128 ; 640, 720, 800, 1024
vxc_y8tab   db 50, 60, 75, 96   ; 400, 480, 600, 768
%endmacro

; --- the attach answer: SI -> this, in the driver's segment -----------------
VXS_ENT     equ 0               ; dw: the near proc every hook far-calls
VXS_BPP     equ 2               ; db: 8 or 16 (15 is rendered as 16)
VXS_RSV     equ 3               ; db
VXS_X       equ 4               ; dw: the chosen mode's width
VXS_Y       equ 6               ; dw: ...and height
VXS_MODE    equ 8               ; dw: the VBE mode number
VXS_SIZE    equ 10

; --- the kernel's block: pointer WORDS into the kernel's segment ------------
; vid_dbg_blk's idiom (SPEC.md 57.4): every word names state that already
; exists and nothing is copied. Handed over once, at VXV_INIT.
VXB_VER     equ 0               ; dw VX_ABI_VER - the driver's second check
VXB_TABROW  equ 2               ; -> vid_tab row VID_VESA, 18 bytes: seg,
                                ;    stride, bmask, bshift, rowadd, wrapbit,
                                ;    wrapfix, cw, ch (SPEC.md 39.2)
VXB_EP      equ 4               ; -> vx_ep (dd far entry), then vx_bpp (dw),
                                ;    then vx_class (db): the live class byte
VXB_AVAIL   equ 6               ; -> vid_avail (db), bit VXA_BIT is ours
VXB_COLOR   equ 8               ; -> gfx_color (db)
VXB_XORM    equ 10              ; -> vga_xorm (db): 0 = replace, else XOR mask
VXB_PN      equ 12              ; -> vga_pn (db planes a save walks), vga_pm
VXB_SUB     equ 14              ; -> gfx_sub_st, gfx_sub_rs, gfx_sub_ps (3 dw)
VXB_FONT    equ 16              ; -> font_seg, font_base (2 dw)
VXB_CLIPR0  equ 18              ; -> wm_clip_r0 (db first row), rows (db)
VXB_CLIPCM  equ 20              ; -> wm_clip_cm (db column mask, bit 7 left)
VXB_CURTAB  equ 22              ; -> cur_tabp (dw -> white rows; +12 = black)
VXB_CURHOT  equ 24              ; -> cur_hx, cur_hy (2 dw)
VXB_CURPOS  equ 26              ; -> cur_drawn_x, cur_drawn_y (2 dw)
VXB_ICOG    equ 28              ; -> ico_ww, ico_h, ico_rows, ico_rb (4 dw)
VXB_ICOP    equ 30              ; -> ico_maskp, ico_datap (2 dw, kernel offs)
VXB_ICOXY   equ 32              ; -> ico_x, ico_y (2 dw, x signed)
VXB_ICOC    equ 34              ; -> ico_c1 (db), ico_c2 (db)
VXB_PAT     equ 36              ; -> gfx_pat (dw -> 8 pattern bytes, kernel)
VXB_BLIT    equ 38              ; -> gfx_blit_x, gfx_blit_w, gfx_blit_h,
                                ;    gfx_blit_sv (4 dw): gfx_blit4's block
VXB_B1      equ 40              ; -> gfx_b1ink, gfx_b1pap (2 db). NOT the
                                ;    composer's polarity byte, which only a
                                ;    BAND=1 knob kernel declares: a band is
                                ;    taken in SCREEN polarity, set = ink
VXB_B1HM    equ 42              ; -> gfx_b1hm (db): the head column's mask
VXB_SCROLL  equ 44              ; -> vgas_col, vgas_nb, vgas_sdy, vgas_ydst,
                                ;    vgas_step, vgas_rows (6 dw)
VXB_SPANS   equ 46              ; -> gfx_sp_seg, gfx_sp_si, gfx_sp_n (3 dw)
VXB_FONTFG  equ 48              ; -> font_rn_fg (db fg), font_rn_bg (db)
VXB_KRET    equ 50              ; = vx_kret: a kernel `ret`, where a hook whose
                                ;    selector has VX_CONT clear goes back to
VXB_NULL    equ 52              ; = vx_null: what the detach points vx_ep at
VXB_FONTLIM equ 54              ; -> font_last (db), font_span (db): the LIVE
                                ;    glyph bounds - 126/94 on the ROM face,
                                ;    255/223 while KEYBOARD.DRV's CP850 table
                                ;    is bound (SPEC.md 6.7)
VXB_ORG     equ 56              ; -> vid_ox, vid_oy (2 dw): the CURRENT
                                ;    display's origin in the virtual desktop,
                                ;    which the arrow's cell subtracts from
                                ;    cur_drawn (SPEC.md 120.22: a packed
                                ;    display 1 sits at (720, MBAR_H) or (0,
                                ;    348)). ADDITIVE, so VX_ABI_VER stays
VXB_SIZE    equ 58

; font_char's first glyph, which the run body indexes from; the LAST one is
; live, through VXB_FONTLIM. The kernel's FONT_FIRST, asserted equal in
; vidext.inc
VX_FONT_FIRST equ 32

VXA_BIT     equ 0x10            ; VID_A_VESA: 1 << VID_VESA, VID_VESA being 4
VXA_VBE8    equ 0x40            ; VID_A_VBE8: lit beside it by the attach when
                                ; VXV_FSX's ask finds the record; the detach
                                ; clears both (SPEC.md 120.16)

; --- the selectors: the byte after the hook's `call far [vx_ep]` ------------
; Each names a kernel body and takes that body's registers (SPEC.md 120.3.1).
; The far return the call pushed is the byte's own address. VX_CONT set: the
; driver goes back to the byte AFTER it (a hook inside a frame, VIDEXTC's);
; clear: to VXB_KRET, a kernel `ret` that pops the hooked body's own return
; address (VIDEXT's, at the top of a body before any push)
VX_CONT     equ 0x80
VX_SELM     equ 0x7F
VX_FILL     equ 0               ; vga_solid_rect: AX/BX/CX/DX, [gfx_color],
                                ; [vga_xorm]
VX_GRAY     equ 1               ; gfx_fill_gray_raw: the rect
VX_PAT      equ 2               ; gfx_fill_pat_raw: the rect, [gfx_pat]
VX_SAVE     equ 3               ; vga_save_vram: rect, ES:DI; DI advanced
VX_RESTORE  equ 4               ; vga_restore_vram: rect, ES:SI; SI advanced
VX_FONTCHAR equ 5               ; font_char .vram: CX = x, DX = y, SI = glyph
                                ; rows (+r0), [wm_clip_r0] rows, [wm_clip_cm]
VX_ICON     equ 6               ; ico_core's planar arm: the ico_* cells
VX_CURPUT   equ 7               ; cur_put_1: save under and draw at cur_drawn
VX_CURGET   equ 8               ; cur_get_1: put the save-under back
VX_CURMOVE  equ 9               ; cur_move_1: AX/BX = the new position
VX_SETMODE  equ 10              ; vid_setmode: enter the chosen mode
VX_BLIT4    equ 11              ; gfx_blit4: BX = y, the gfx_blit_* block,
                                ; ES = the source segment, BP = its stride;
                                ; unclipped in x and y
VX_BLIT1    equ 12              ; gfx_blit1_x (cold, through vx_b1) at
                                ; .ybot: AX/BX clipped x/y, CX width, DX rows,
                                ; ES:SI the band, BP its stride, the pen and
                                ; the head mask through the block
VX_SCROLL   equ 13              ; gfx_scroll: the vgas_* block
VX_SPANS    equ 14              ; gfx_spans: AX = the first row, the gfx_sp_*
                                ; block (already clipped in y), [gfx_color]
VX_FONTRUN  equ 15              ; font_run's planar arm, no region armed and
                                ; not disabled: CX = x, DX = y, ES:SI the
                                ; string, font_rn_fg/bg; leaves [gfx_color]
                                ; = fg
VX_BLITD    equ 16              ; OSAPI_GFX_BLITD (SPEC.md 120.7): ES:SI =
                                ; pixels at the depth, BP = stride, AX/BX =
                                ; x/y, CX/DX = w/h, clipped by the driver;
                                ; CX = 0 is the palette form (AX = the first
                                ; DAC entry, DX triples). CF = 1 refused
VX_BLITP    equ 17              ; gfx_blitp (SPEC.md 120.11.2), past its guards
                                ; and its probe: AX = x (any), BX/CX/DX = y,
                                ; w, rows, ES:SI = plane 0 at the byte column
                                ; x is in, DI = the plane step, BP = the row
                                ; stride; the planes drawn as packed pixels.
                                ; ADDITIVE: VX_ABI_VER stays (a stale driver
                                ; refuses a selector past its table)
VX_LEAVE    equ 18              ; vid_cga_equip, before EVERY colour BIOS
                                ; mode set while the image is attached (and
                                ; kern_mega's real-mode bracket's drop): put
                                ; back what the card's own BIOS mode set will
                                ; not - the SC11487 HiColor DAC the image
                                ; armed (SPEC.md 120.28.2). In: none; every
                                ; register kept. Both images: kern_mega's
                                ; table stops after it
VX_BK       equ 19              ; vid_bk's .seq (SPEC.md 120.12.4), flags
                                ; pushed and IF = 0: AL = 0 dark, nonzero lit
                                ; - SR01's Screen Off. kern_big and kern_emu
                                ; alone: kern_mega keeps the arm in line (its
                                ; real-mode bracket points the hook at
                                ; vx_null, and EXTD.DRV darks a VESA display
                                ; 1 from inside one), so its image's table
                                ; stops before this row. NOT additive: VX_ABI_VER 8
                                ; (18 until VX_ABI_VER 9 put VX_LEAVE there)
VX_NSEL     equ 20
