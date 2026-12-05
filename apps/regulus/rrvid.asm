; =============================================================================
; os8088 - apps/regulus/rrvid.asm - REGULUS RUN, module VID (slot V)
;
; Pick the mode for the adapter, describe it in the geometry record, PRESENT -
; copy COMPOSE's dirty rectangles and dust bytes to the card through a table
; of card row offsets (docs/REGULUS-SPEC.md 8) - and THE COCKPIT round the
; view: its art put on the card at the mode set and its instruments redrawn,
; one a frame at most, when their values move (rrvidhud.inc, REGULUS-SPEC 13).
;
;   Hercules  FSXM_HERC    720x348 1bpp, 4 banks   view 448x208, 56 bytes a row
;   CGA, EGA  FSXM_CGA320  320x200 2bpp, 2 banks   view 256x128, 64 bytes a row
;   VGA       FSXM_VGA0D   320x200 planar          view 256x128, 32 bytes a row
;
; THE PLANAR PATH IS A STUB: one visible page, COMPOSE read as a 1bpp mask and
; written to all four planes (white on black). The planar core draws into the
; hidden page and flips (kernel item K3a); nothing here is that yet.
;
; A module calls no OSAPI_*: os88api.inc is here for the FSI_*, FSXM_* and
; VID_* constants, and tools/rrbudget.py fails the build on a kernel call.
; =============================================================================
%include "os88api.inc"
%include "rrabi.inc"

    RR_MODULE RRM_VID, RRS_V
        RR_VERB vid_init            ; 0 INIT
        RR_VERB vid_ok              ; 1 EXIT
        RR_VERB vid_info            ; 2 INFO
        RR_VERB vid_ok              ; 3 SELFTEST
        RR_VERB vid_present         ; 4 RRV_V_PRESENT
        RR_VERB vid_hud             ; 5 RRV_V_HUD (rrvidhud.inc)
        RR_VERB vid_pick            ; 6 RRV_V_PICK
        RR_VERB vid_setup           ; 7 RRV_V_SETUP
    RR_VERBS_END

%define G(x) (rr_ctx + RRC_GEOM + (x))
VID_VER     equ 0x0002
VID_VH_MAX  equ 208                 ; rows vid_rows holds

vid_init:
    mov byte [G(RRG_MODE)], RRG_NOMODE
    mov word [vid_ph], 0
    push ds                         ; the kernel's glyphs, while the desktop's
    pop es                          ; mode stands (REGULUS-SPEC 13.4): INIT
    mov di, vid_glyph               ; runs at the door
    RR_SVC RRSV_GLYPHS
    mov al, 0
    jc .ng
    inc ax
.ng:
    mov [vid_glf], al
vid_ok:
    xor ax, ax                      ; (CF = 0)
    retf

vid_info:
    mov ax, VID_VER
    clc
    retf

; RRV_V_PICK - AX = the FSX caps mask, DX = the VID_* kind, CX = the attempt:
; the CX'th candidate this adapter offers, best first. CF=1 = no more.
vid_pick:
    mov bp, ax
    mov di, cx
    mov si, vid_cand
.l:
    lodsb
    cmp al, 0FFh
    je .none
    mov cl, al
    mov bx, 1
    shl bx, cl
    test bp, bx
    jz .l                           ; the kernel does not offer it here
    cmp al, FSXM_VGA0D
    jne .ok
    cmp dx, VID_VGA                 ; (an EGA takes the CGA path for now)
    jne .l
.ok:
    or di, di
    jz .take
    dec di
    jmp short .l
.take:
    xor ah, ah                      ; (CF = 0)
    retf
.none:
    stc
    retf
vid_cand:   db FSXM_VGA0D, FSXM_HERC, FSXM_CGA320, 0FFh

; RRV_V_SETUP - the mode is set and the screen is clear. DX:SI -> the FSI_*
; block. Fills the geometry record in OUR context block (the spine copies it
; to every module), builds the row table and draws the view's frame.
vid_setup:
    push ds
    pop es
    mov di, vid_fsi
    mov cx, FSI_SIZE / 2
    push ds
    mov ds, dx
    rep movsw
    pop ds
    mov al, [vid_fsi + FSI_MODE]
    mov si, vid_geo
.f:
    cmp byte [si], 0FFh
    je .bad
    cmp al, [si]
    je .g
    add si, VG_SIZE
    jmp short .f
.bad:
    stc
    retf
.g:
    mov [G(RRG_MODE)], al
    mov al, [si + VG_FMT]
    mov [G(RRG_FMT)], al
    mov byte [G(RRG_FLAGS)], 0
    mov ax, 0x8001                  ; the frame's two edge pixels: the last
    cmp byte [si + VG_FMT], RRF_2BPP ; of the byte left of the view, the
    jne .m                          ; first of the byte right of it
    mov ax, 0xC003
.m:
    mov [vid_lmask], ax             ; (AL left, AH right)
    add si, VG_WORDS
    mov di, G(RRG_VX)
    mov cx, VG_NWORD
    rep movsw                       ; VX VY VW VH VSTRIDE FX FY VXB
    mov ax, [vid_fsi + FSI_SEG]
    mov [G(RRG_VSEG)], ax
    mov ax, [vid_fsi + FSI_W]
    mov [G(RRG_SW)], ax
    mov ax, [vid_fsi + FSI_H]
    mov [G(RRG_SH)], ax
    mov ax, [vid_fsi + FSI_STRIDE]
    mov [G(RRG_SSTRIDE)], ax
    mov ax, [vid_fsi + FSI_BANKS]   ; AL = banks, AH = pages
    mov [G(RRG_BANKS)], ax
    mov byte [vid_fast], 0          ; the two interleaves vid_present walks
    cmp word [vid_fsi + FSI_BSTEP], 2000h ; in registers: Hercules' four
    jne .nf                         ; banks of 90 bytes a line, the CGA's
    cmp al, 4                       ; two of 80
    jne .f2
    cmp word [vid_fsi + FSI_STRIDE], 90
    jne .nf
    mov byte [vid_fast], 4
    jmp short .nf
.f2:
    cmp al, 2
    jne .nf
    cmp word [vid_fsi + FSI_STRIDE], 80
    jne .nf
    mov byte [vid_fast], 2
.nf:
    shr al, 1                       ; 1, 2, 4 banks -> a shift of 0, 1, 2
    mov [vid_bsh], al
    mov word [G(RRG_RSVD)], 0
    cmp word [G(RRG_VH)], VID_VH_MAX
    ja .bad
    ; the row table: card offset of each view row's first byte
    ; ...and vid_crow, the row's first byte in COMPOSE: no MUL a rectangle
    ; or a dust byte in the present
    xor si, si
    mov di, vid_rows
    mov bp, RR_COMP_PIX
.r:
    mov [di + (vid_crow - vid_rows)], bp
    add bp, [G(RRG_VSTRIDE)]
    mov ax, [G(RRG_VY)]
    add ax, si
    call vid_lineoff
    add ax, [G(RRG_VXB)]
    mov [di], ax
    inc di
    inc di
    inc si
    cmp si, [G(RRG_VH)]
    jb .r
    call vid_panel                  ; the cockpit (Hercules, CGA)...
    jnc .done
    ; ...or the plain frame, one pixel outside the view all round
    mov es, [G(RRG_VSEG)]
    mov si, [G(RRG_VY)]
    dec si                          ; SI = the screen line
    mov bp, [G(RRG_VH)]
    inc bp
    inc bp                          ; BP = lines left
.fl:
    mov ax, si
    call vid_lineoff
    add ax, [G(RRG_VXB)]
    mov di, ax
    mov al, [vid_lmask]
    or [es:di - 1], al
    mov cx, [G(RRG_VSTRIDE)]        ; (the view's width in card bytes too)
    cmp bp, 1
    je .h                           ; the bottom line...
    mov ax, [G(RRG_VH)]
    inc ax
    inc ax
    cmp bp, ax
    je .h                           ; ...and the top one are solid
    add di, cx
    jmp short .rm
.h:
    mov al, 0FFh
    rep stosb
.rm:
    mov al, [vid_rmask]
    or [es:di], al
    inc si
    dec bp
    jnz .fl
.done:
    clc
    retf

; vid_lineoff - AX = a screen line -> AX = the card offset of its first byte.
; Clobbers BX, CX, DX.
vid_lineoff:
    mov cl, [vid_bsh]
    mov bx, ax
    shr ax, cl                      ; the row inside its bank
    mul word [vid_fsi + FSI_STRIDE]
    mov dx, 1
    shl dx, cl
    dec dx
    and bx, dx                      ; the bank
    jz .x
.b:
    add ax, [vid_fsi + FSI_BSTEP]
    dec bx
    jnz .b
.x:
    ret

; RRV_V_PRESENT - COMPOSE's dirty list to the card (rrabi.inc RRD_*). The list
; is copied here first, so the copy loops run with DS = COMPOSE and read
; nothing of ours through a segment override.
vid_present:
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je .out
    mov dx, ds                      ; DX = home
    mov bp, [rr_ctx + RRC_COMPOSE]  ; BP = COMPOSE
    push ds
    pop es
    mov di, vid_dl
    mov ds, bp
    xor si, si
    mov cx, RRD_DUST / 2
    rep movsw                       ; the counts and the rectangles
    mov cl, [es:vid_dl + RRD_NDUST]
    cmp cl, RRD_MAXDUST
    jbe .nd
    mov cl, RRD_MAXDUST
.nd:
    xor ch, ch
    rep movsw                       ; ...and that many dust entries
    mov ds, dx
    mov es, [G(RRG_VSEG)]
    mov al, [vid_dl + RRD_NRECT]
    cmp al, RRD_MAXRECT
    jbe .nr
    mov al, RRD_MAXRECT
.nr:
    mov [vid_n], al
    mov word [vid_p], vid_dl + RRD_RECT
.rect:
    cmp byte [vid_n], 0
    je .dust
    dec byte [vid_n]
    mov bx, [vid_p]
    add word [vid_p], 4
    xor ah, ah
    mov al, [bx]                    ; xb
    mov [vid_xb], ax
    mov al, [bx + 2]                ; wb
    mov [vid_wb], ax
    mov cx, [G(RRG_VSTRIDE)]
    sub cx, ax
    mov [vid_skip], cx
    mov al, [bx + 3]                ; h
    or al, al
    jz .rect
    mov [vid_h], ax
    mov al, [bx + 1]                ; y
    mov bx, ax
    shl bx, 1
    add bx, vid_rows                ; BX -> this row's card offset
    mov si, [bx + (vid_crow - vid_rows)]
    add si, [vid_xb]                ; SI = the rectangle in COMPOSE
    mov dx, ds
    cmp byte [vid_fast], 0
    jne .fast
.row:
    mov di, [bx]
    add di, [vid_xb]
    mov cx, [vid_wb]
    mov ds, bp
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    mov ds, dx
    add si, [vid_skip]
    inc bx
    inc bx
    dec word [vid_h]
    jnz .row
    jmp .rect
; the fast present: DS = COMPOSE, every count in a register, the next card
; line by the interleave's own arithmetic (a line in the last bank wraps to
; the first bank's next line)
.fast:
    mov dx, [bx]
    add dx, [vid_xb]                ; DX = the card offset of the first line
    mov ax, [vid_wb]                ; AX = bytes a line
    mov bx, [vid_h]                 ; BX = lines
    mov bp, [vid_skip]              ; BP = COMPOSE's step to the next row
    cmp byte [vid_fast], 4
    push ds
    mov ds, [rr_ctx + RRC_COMPOSE]
    jne .c2
.h4:
    mov di, dx
    mov cx, ax
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    add si, bp
    add dx, 2000h
    jns .h4k
    sub dx, 8000h - 90
.h4k:
    dec bx
    jnz .h4
    jmp short .fx
.c2:
    mov di, dx
    mov cx, ax
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    add si, bp
    add dx, 2000h
    cmp dx, 4000h
    jb .c2k
    sub dx, 4000h - 80
.c2k:
    dec bx
    jnz .c2
.fx:
    pop ds
    mov bp, [rr_ctx + RRC_COMPOSE]
    jmp .rect
.dust:
    mov cl, [vid_dl + RRD_NDUST]
    cmp cl, RRD_MAXDUST
    jbe .dn
    mov cl, RRD_MAXDUST
.dn:
    xor ch, ch
    jcxz .out
    mov si, vid_dl + RRD_DUST
.d:
    lodsw                           ; AL = xb, AH = y
    mov bl, al
    xor bh, bh
    mov [vid_xb], bx
    mov al, ah
    xor ah, ah
    mov bx, ax
    shl bx, 1
    mov di, [vid_rows + bx]
    add di, [vid_xb]
    mov bx, [vid_crow + bx]
    add bx, [vid_xb]
    push ds
    mov ds, bp
    mov al, [bx]
    pop ds
    stosb
    loop .d
.out:
    clc
    retf

; the geometry rows: db mode, db RRF_*, then RRG_VX..RRG_VXB as they lie in
; the record. START VALUES (the combat plan's 3.1; D3 tunes the Hercules row).
; FX = the view's width (a 53 degree field); FY = FX x the pixel's aspect.
VG_FMT      equ 1
VG_WORDS    equ 2
VG_NWORD    equ 8
VG_SIZE     equ VG_WORDS + VG_NWORD * 2
%if RRG_VXB != RRG_VX + (VG_NWORD - 1) * 2
 %error "vid_geo's words are RRG_VX..RRG_VXB in the record's order"
%endif
vid_geo:
    db FSXM_HERC, RRF_1BPP
    dw 136, 16, 448, 208, 56, 448, 289, 17
    db FSXM_CGA320, RRF_2BPP
    dw 32, 8, 256, 128, 64, 256, 213, 8
    db FSXM_VGA0D, RRF_PLANAR16
    dw 32, 8, 256, 128, 32, 256, 213, 4
    db 0FFh

%include "rrvidhud.inc"

; --- bss ---------------------------------------------------------------------
vid_fsi     equ rr_image_end + 0            ; the kernel's FSI_* block
vid_lmask   equ vid_fsi + FSI_SIZE          ; db left, db right (one word)
vid_rmask   equ vid_lmask + 1
vid_bsh     equ vid_lmask + 2
vid_n       equ vid_bsh + 1
vid_p       equ vid_n + 1
vid_xb      equ vid_p + 2
vid_wb      equ vid_xb + 2
vid_h       equ vid_wb + 2
vid_skip    equ vid_h + 2
vid_fast    equ vid_skip + 2                ; db 4 / 2: a fast present (vid_present)
vid_rows    equ vid_fast + 2                ; VID_VH_MAX words
vid_dl      equ vid_rows + VID_VH_MAX * 2   ; the dirty list, copied
%assign VB 0                                ; the cockpit's, after the list
%macro VVAR 2
%1 equ vid_dl + RR_COMP_PIX + VB
 %assign VB VB + (%2)
%endmacro
VVAR vid_crow, VID_VH_MAX * 2   ; each view row's first byte in COMPOSE
VVAR vid_ph, 2                  ; the panel's header (rrpanel.inc), 0 = none
VVAR vid_pps, 1                 ; pixels a byte as a shift
VVAR vid_bpp, 1                 ; bits a pixel
VVAR vid_glf, 1                 ; the glyphs came
VVAR vid_hx, 1                  ; Hercules: the text's XOR byte
VVAR vid_wrap, 2                ; banks x the bank step (VNEXT)
VVAR vid_back, 2                ; ...less a row
VVAR vid_sbw, 2                 ; the scanner's save box, bytes a row
VVAR vid_y, 2
VVAR vid_x, 2
VVAR vid_cnt, 2
VVAR vid_lx, 2
VVAR vid_ly, 2
VVAR vid_tn, 2                  ; a field's cells
VVAR vid_ct, 2                  ; CGA: the nibble table
VVAR vid_tch, 1                 ; a field: a cell changed
VVAR vid_r, 2
VVAR vid_rr, 1                  ; the round robin: the next to look at first
VVAR vid_fon, 1
VVAR vid_clean, 1               ; instruments checked since the copy moved
VVAR vid_ni, 1
VVAR vid_left, 1
VVAR vid_ii, 1                  ; the one being looked at (a probe reads it)
VVAR vid_ib, 2                  ; the first record
VVAR vid_isp, 2                 ; the round robin's record...
VVAR vid_icp, 2                 ; ...and its cache
VVAR vid_msg, 1                 ; the message's number (vid_derive)
VVAR vid_tgt, 1                 ; there is a target
VVAR vid_fps, 2                 ; frames a second x 10, the last window
VVAR vid_fpsd, 2                ; ...as the last pass saw it
VVAR vid_ft0, 2
VVAR vid_ff0, 2
VVAR vid_a, 2
VVAR vid_b, 2
VVAR vid_p0, 2
VVAR vid_nb, 2
VVAR vid_h2, 2
VVAR vid_pp, 2
VVAR vid_row0, 2
VVAR vid_lm, 1
VVAR vid_rm, 1
VVAR vid_spr, 2                 ; the scanner: the new dot's sprite...
VVAR vid_sty, 2
VVAR vid_ddx, 2
VVAR vid_ddy, 2
VVAR vid_tmp, 2
VVAR vid_od, 2                  ; ...the old dot...
VVAR vid_od2, 2
VVAR vid_npx, 2                 ; ...and the new one, ready to lay
VVAR vid_ndy, 2
VVAR vid_ndh, 2
VVAR vid_ndc, 2
VVAR vid_ndk, 1
VVAR vid_bmode, 1
VVAR vid_ndh2, 2
VVAR vid_ndm, 10                ; 5 rows x (column 0, column 1) masks
VVAR vid_dg, 4
VVAR vid_iv, RRSI_SIZE + RRSI_NOTESZ ; SCENE's INSTRUMENT block and NOTE
VVAR vid_tb, RP_TEXTMAX         ; a field's new characters
VVAR vid_tz, RP_TEXTMAX         ; a label's (zero) cache
VVAR vid_ic, RP_MAXINST * RP_CACHE
VVAR vid_glyph, RR_GLYPH_BYTES  ; the kernel's 8x8 glyphs, 32..95
VVAR vid_scan, 1408             ; the scanner's background (rrpanel SCAN_SAVE)
VID_BSS     equ (vid_dl - rr_image_end) + RR_COMP_PIX + VB
    RR_MODULE_END VID_BSS
