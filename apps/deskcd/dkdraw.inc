; =============================================================================
; os8088 - apps/deskcd/dkdraw.inc
;
; Desk CD Sticky App skeuomorphic composer, TALL/MID/COMPACT layouts,
; incremental redraws, and hit-testing (SPEC.md 110.18).
;
; Inherits Desk Calculator / Mixer XT optimizations:
;   - 1- or 4-plane RAM composer (dk_band: 22 B x 38 rows x 4 planes = 3,344 B)
;   - dk_rect: multi-row, multi-plane inner loop with precomputed masks
;   - dk_mblk / dk_mblk16: 1-byte and 2-byte glyph/icon mask blitter
;   - Column- & row-clipped incremental redraws ([dk_cx0..dk_cx1], [dk_r0..dk_r1])
;   - Desktop ground sampling on 4bpp planar and VESA 8/16bpp displays
;
; Label prefix: dk_.
; =============================================================================

; --- Hit target X/Y geometry -------------------------------------------------
DK_VOL_TX0   equ 34             ; Full/MID volume rail 0% (100 px travel -> 134)
DK_VOL_TX1   equ 134
DK_VOL_HIT0  equ 28
DK_VOL_HIT1  equ 140
DK_VOL_PCT_R equ 170            ; right edge + 1 for VOL % text

DK_PROG_X0   equ 13             ; Full/MID progress bar inner X (150 px wide)
DK_PROG_W    equ 150
DK_PROG_X1   equ 162

DK_BTN_X0    equ 7              ; first transport button X
DK_BTN_W     equ 30             ; transport button width
DK_BTN_STEP  equ 33             ; 30 + 3 px gap

DK_CR_X0     equ 126            ; Compact [R] X range (19 px wide)
DK_CR_X1     equ 144
DK_CO_X0     equ 150            ; Compact [↗] X range (19 px wide)
DK_CO_X1     equ 168

; --- Logical colours (VGA c1, VGA c2, 1bpp mono pattern) ---------------------
DKM_BLK      equ 0
DKM_WHT      equ 1
DKM_50       equ 2              ; 50% checkerboard
%macro DKLC 4
%1 equ ($ - dk_lc) / 3
    db %2, %3, %4
%endmacro
dk_lc:
    DKLC LC_BLK,    CBLACK,   CBLACK,   DKM_BLK  ; outer frame, ink
    DKLC LC_WHT,    CWHITE,   CWHITE,   DKM_WHT  ; highlights
    DKLC LC_BODY,   CLGRAY,   CLGRAY,   DKM_WHT  ; light-grey chassis (white on 1bpp)
    DKLC LC_BHI,    CWHITE,   CWHITE,   DKM_WHT  ; top-left bevel highlight
    DKLC LC_BSH,    CDGRAY,   CDGRAY,   DKM_BLK  ; bottom-right bevel shadow
    DKLC LC_TRKHI,  CWHITE,   CWHITE,   DKM_WHT  ; recessed slider rail highlight
    DKLC LC_THM,    CLGRAY,   CLGRAY,   DKM_WHT  ; slider thumb face
    DKLC LC_BTN,    CLGRAY,   CLGRAY,   DKM_WHT  ; 3D button face
    DKLC LC_DIS,    CDGRAY,   CDGRAY,   DKM_50   ; disabled button: frame, shadow, ink
    DKLC LC_LCD,    CBLACK,   CBLACK,   DKM_BLK  ; dark LCD glass
    DKLC LC_LCDG,   CLGREEN,  CLGREEN,  DKM_WHT  ; green LCD segments/bar
    DKLC LC_LCDA,   CYELLOW,  CYELLOW,  DKM_WHT  ; amber LCD segments/bar
    DKLC LC_LCDDIM, CGREEN,   CGREEN,   DKM_BLK  ; dim LCD badge
    DKLC LC_ON,     CBLACK,   CBLACK,   DKM_BLK  ; active [R] inverted button
    DKLC LC_ONT,    CWHITE,   CWHITE,   DKM_WHT  ; active [R] inverted text
dk_mpat:    dw 00000h, 0FFFFh, 055AAh

; =============================================================================
; Layout tables (TALL=0 VGA, MID=1 EGA/Herc, COMPACT=2 CGA)
; =============================================================================
dk_lays:
    STIK_LAYOUT 430, 56, 12, 104, 4       ; TALL (Full 104, Compact 58)
    STIK_LAYOUT 310, 36, 11,  90, 3       ; MID  (Full  90, Compact 56)
    STIK_LAYOUT 150, 16, 11,  56, 3       ; COMPACT (always Compact 56)

; Per-layout geometry records (18 bytes -> wait: power/shift or multiply; use 16 B):
DL_FULLH     equ 0              ; db Full card height (104, 90, 56)
DL_COMPH     equ 1              ; db Compact card height (58, 56, 56)
DL_LCDY0     equ 2              ; db LCD top (7, 6, 0)
DL_LCDY1     equ 3              ; db LCD bottom (43, 36, 0)
DL_PROGY0    equ 4              ; db progress frame top (28, 23, 0)
DL_PROGY1    equ 5              ; db progress frame bottom (35, 29, 0)
DL_BTNY0     equ 6              ; db Full transport buttons top (50, 42, 0)
DL_BTNY1     equ 7              ; db Full transport buttons bottom (74, 63, 0)
DL_VOLY0     equ 8              ; db VOL row top (80, 69, 0)
DL_VOLY1     equ 9              ; db VOL row bottom (95, 83, 0)
DL_THUMBH    equ 10             ; db thumb height (13, 11, 11)
DL_CBTNY0    equ 11             ; db Compact transport row top (27, 26, 26)
DL_CBTNY1    equ 12             ; db Compact transport row bottom (50, 48, 48)
DL_TAGH      equ 13             ; db tag height (12, 11, 11)
DL_GAP       equ 14             ; db gap under card (4, 3, 3)
DL_FY        equ 15             ; db default face Y (56, 36, 16)
dk_ltab:
    ; TALL (VGA): Full = 104 (outer 120), Compact = 58 (outer 74)
    db 104, 58,  7, 43, 28, 35, 50, 74, 80, 95, 13, 27, 50, 12, 4, 56
    ; MID (EGA/Herc): Full = 90 (outer 104), Compact = 56 (outer 70)
    db  90, 56,  6, 36, 23, 29, 42, 63, 69, 83, 11, 26, 48, 11, 3, 36
    ; COMPACT (CGA): Compact = 56 (outer 70)
    db  56, 56,  0,  0,  0,  0,  0,  0,  0,  0, 11, 26, 48, 11, 3, 16

; dk_is_compact - ZF = 0 if Compact active (CGA or DKF_COMPACT), else ZF = 1.
; Preserves all registers.
dk_is_compact:
    cmp byte [stik_li], 2
    je .yes
    test byte [KAP + DKP_FLAGS], DKF_COMPACT
    ret
.yes:
    or byte [stik_li], 0
    ret

; =============================================================================
; dk_sizeup - STIK_SIZEUP callback: set layout & card height for [stik_li]
; =============================================================================
dk_sizeup:
    push ax
    push bx
    push cx
    push si
    call dk_check_pay
    mov bl, [stik_li]
    xor bh, bh
    mov cl, 4
    shl bx, cl
    lea si, [dk_ltab + bx]
    mov [dk_lp], si
    call dk_is_compact
    jz .full
    mov al, [si + DL_COMPH]
    jmp short .have_h
.full:
    mov al, [si + DL_FULLH]
.have_h:
    xor ah, ah
    mov [dk_ch], ax
    mov word [stik_fw], DK_W
    mov byte [stik_np], 0
    mov byte [dk_lay + STIKL_N], 1
    mov ah, [si + DL_TAGH]
    mov [dk_lay + STIKL_TAG], ah
    mov [dk_lay + STIKL_CARDS], al
    mov ah, [si + DL_GAP]
    mov [dk_lay + STIKL_CARDS + 1], ah
    mov al, [si + DL_FY]
    xor ah, ah
    mov [dk_lay + STIKL_FY], ax
    mov word [stik_lay], dk_lay
    pop si
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Low-level RAM band composer (1 or 4 planes, rect & 1- or 2-byte mask blits)
; =============================================================================

; dk_ink - AL = LC_* logical colour -> fill [dk_pat] & set [dk_pp]
dk_ink:
    push ax
    push bx
    push cx
    push dx
    push si
    mov bl, al
    xor bh, bh
    mov si, bx
    shl si, 1
    add si, bx
    add si, dk_lc
    mov word [dk_pp], dk_pat
    mov byte [dk_par], 0
    cmp byte [dk_np], 1
    je .mono
    mov dl, [si]
    mov dh, [si+1]
    mov bx, dk_pat
    mov cx, 4
.p:
    xor ax, ax
    test dl, 1
    jz .p2
    or ax, 055AAh
.p2:
    test dh, 1
    jz .p3
    or ax, 0AA55h
.p3:
    mov [bx], ax
    shr dl, 1
    shr dh, 1
    add bx, 2
    loop .p
    jmp short .x
.mono:
    mov bl, [si+2]
    xor bh, bh
    shl bx, 1
    mov ax, [dk_mpat + bx]
    mov [dk_pat], ax
.x:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dk_ground:
    push ax
    mov word [dk_pp], dk_gnd
    mov al, [dk_gpar]
    mov [dk_par], al
    pop ax
    ret

dk_gwhite:
    push ax
    push cx
    push di
    push es
    push ds
    pop es
    mov di, dk_gnd
    mov ax, 0FFFFh
    mov cx, 4
    cld
    rep stosw
    mov byte [dk_gpar], 0
    pop es
    pop di
    pop cx
    pop ax
    ret

dk_span:
    push bx
    mov bx, dx
    call dk_rect
    pop bx
    ret

; dk_rect - fill inclusive rect AX=x1, BX=y1, CX=x2, DX=y2 with current ink.
; Clips to [dk_y0..dk_y1] and [dk_cx0..dk_cx1]. Preserves all registers.
dk_rect:
    cmp bx, [dk_y1]
    jg .ret
    cmp dx, [dk_y0]
    jl .ret
    cmp ax, cx
    jg .ret
    cmp cx, [dk_cx0]
    jl .ret
    cmp ax, [dk_cx1]
    jg .ret
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    push ds
    pop es
    cld
    cmp bx, [dk_y0]
    jge .y0ok
    mov bx, [dk_y0]
.y0ok:
    cmp dx, [dk_y1]
    jle .y1ok
    mov dx, [dk_y1]
.y1ok:
    sub dx, bx
    jl .out
    inc dx
    mov [dk_sp_b0], dx
    cmp ax, [dk_cx0]
    jge .x0ok
    mov ax, [dk_cx0]
.x0ok:
    cmp cx, [dk_cx1]
    jle .x1ok
    mov cx, [dk_cx1]
.x1ok:
    mov dl, bl
    add dl, [dk_par]
    and dl, 1
    mov [dk_sp_par], dl
    ; BP -> first byte in plane 0: dk_band + (y - [dk_y0]) * 22 + x1 >> 3
    sub bx, [dk_y0]
    shl bx, 1                   ; *2
    mov bp, bx
    shl bx, 1                   ; *4
    add bp, bx                  ; *6
    shl bx, 1                   ; *8
    shl bx, 1                   ; *16
    add bp, bx                  ; *22
    add bp, dk_band
    mov si, ax
    shr si, 1
    shr si, 1
    shr si, 1
    add bp, si
    mov di, cx
    shr di, 1
    shr di, 1
    shr di, 1
    mov bx, cx
    mov cl, al
    and cl, 7
    mov ch, 0FFh
    shr ch, cl
    mov cl, bl
    and cl, 7
    xor cl, 7
    mov bl, 0FFh
    shl bl, cl
    sub di, si
    jnz .multi
    and ch, bl
    mov cl, ch
    not ch
    mov si, [dk_pp]
    mov al, [dk_np]
    mov [dk_sp_pl], al
.sp:
    mov dx, [si]
    test byte [dk_sp_par], 1
    jz .sp0
    xchg dl, dh
.sp0:
    mov di, bp
    mov bx, [dk_sp_b0]
.srow:
    mov al, dl
    and al, cl
    and [di], ch
    or [di], al
    add di, DK_STRIDE
    xchg dl, dh
    dec bx
    jnz .srow
    add bp, [dk_ps]
    add si, 2
    dec byte [dk_sp_pl]
    jnz .sp
    jmp short .out
.multi:
    mov [dk_sp_lm], ch
    mov [dk_sp_rm], bl
    dec di
    mov [dk_sp_b1], di
    neg di
    add di, DK_STRIDE - 1
    mov [dk_sp_adv], di
    mov si, [dk_pp]
    mov al, [dk_np]
    mov [dk_sp_pl], al
.mp:
    mov dx, [si]
    test byte [dk_sp_par], 1
    jz .mp0
    xchg dl, dh
.mp0:
    mov di, bp
    mov bx, [dk_sp_b0]
.mrow:
    mov al, [dk_sp_lm]
    mov ah, al
    not ah
    and [di], ah
    and al, dl
    or [di], al
    inc di
    mov cx, [dk_sp_b1]
    mov al, dl
    rep stosb
    mov al, [dk_sp_rm]
    mov ah, al
    not ah
    and [di], ah
    and al, dl
    or [di], al
    add di, [dk_sp_adv]
    xchg dl, dh
    dec bx
    jnz .mrow
    add bp, [dk_ps]
    add si, 2
    dec byte [dk_sp_pl]
    jnz .mp
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret

; dk_mblk16 - stamp CL rows (<= 11) of a 2-byte-per-row icon at BX at (AX, DX).
dk_mblk16:
    push ax
    push bx
    mov byte [dk_mb_step], 2
    call dk_mblk_core
    add ax, 8
    inc bx
    call dk_mblk_core
    pop bx
    pop ax
    ret

; dk_mblk - stamp CL rows (<= 11) of a 1-byte-per-row glyph/marker at BX at (AX, DX).
dk_mblk:
    mov byte [dk_mb_step], 1
dk_mblk_core:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov si, bx
    xor ch, ch
    mov di, [dk_y0]
    sub di, dx
    jle .top
    cmp di, cx
    jge .x
    sub cx, di
    add dx, di
    cmp byte [dk_mb_step], 2
    jne .s1
    add si, di
.s1:
    add si, di
.top:
    mov di, [dk_y1]
    sub di, dx
    jl .x
    inc di
    cmp cx, di
    jbe .rows
    mov cx, di
.rows:
    jcxz .x
    jmp short .go
.x:
    jmp .out
.go:
    mov [dk_mb_n], cx
    mov cl, dl
    add cl, [dk_par]
    and cl, 1
    mov [dk_sp_par], cl
    sub dx, [dk_y0]
    shl dx, 1                   ; *2
    mov bp, dx
    shl dx, 1                   ; *4
    add bp, dx                  ; *6
    shl dx, 1                   ; *8
    shl dx, 1                   ; *16
    add bp, dx                  ; *22
    add bp, dk_band
    mov dx, ax
    sar dx, 1
    sar dx, 1
    sar dx, 1
    add bp, dx
    mov bx, [dk_cx0]
    shr bx, 1
    shr bx, 1
    shr bx, 1
    mov cx, [dk_cx1]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    mov byte [dk_mb_k], 0
    mov byte [dk_mb_k+1], 0
    cmp dx, bx
    jl .k1
    cmp dx, cx
    jg .k1
    mov byte [dk_mb_k], 0FFh
.k1:
    inc dx
    cmp dx, bx
    jl .k2
    cmp dx, cx
    jg .k2
    mov byte [dk_mb_k+1], 0FFh
.k2:
    mov cl, al
    and cl, 7
    mov di, dk_mb
    push bp
    mov bp, [dk_mb_n]
    mov dl, [dk_mb_step]
    xor dh, dh
.pre:
    mov ah, [si]
    xor al, al
    shr ax, cl
    and ah, [dk_mb_k]
    and al, [dk_mb_k+1]
    mov [di], ah
    mov [di+1], al
    add di, 2
    add si, dx
    dec bp
    jnz .pre
    pop bp
    mov si, [dk_pp]
    mov al, [dk_np]
    mov [dk_sp_pl], al
.pl:
    mov dx, [si]
    test byte [dk_sp_par], 1
    jz .pl0
    xchg dl, dh
.pl0:
    mov di, bp
    mov bx, dk_mb
    mov cx, [dk_mb_n]
.row:
    mov al, [bx]
    or al, al
    jz .c1
    mov ah, al
    not ah
    and [di], ah
    and al, dl
    or [di], al
.c1:
    mov al, [bx+1]
    or al, al
    jz .c2
    mov ah, al
    not ah
    and [di+1], ah
    and al, dl
    or [di+1], al
.c2:
    add bx, 2
    add di, DK_STRIDE
    xchg dl, dh
    loop .row
    add bp, [dk_ps]
    add si, 2
    dec byte [dk_sp_pl]
    jnz .pl
.out:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dk_caps_str - draw NUL-terminated 5x7 string DS:SI at (AX=x, DX=y), 6px pitch.
dk_caps_str:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
.ch:
    mov bl, [si]
    or bl, bl
    jz .done
    inc si
    cmp bl, DKART_CAPS_FIRST
    jb .adv
    cmp bl, DKART_CAPS_LAST
    ja .adv
    sub bl, DKART_CAPS_FIRST
    xor bh, bh
    mov bl, [dkart_caps_ix + bx]
    or bl, bl
    jz .adv
    dec bl
    mov di, bx
    shl di, 1
    shl di, 1
    shl di, 1
    sub di, bx
    add di, dmart_caps_ref
    mov bx, di
    mov cl, 7
    call dk_mblk
.adv:
    add ax, 6
    jmp short .ch
.done:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
dmart_caps_ref equ dkart_caps

; dk_caps_w - measure pixel width of DS:SI -> AX.
dk_caps_w:
    push si
    xor ax, ax
.lp:
    cmp byte [si], 0
    je .done
    add ax, 6
    inc si
    jmp short .lp
.done:
    or ax, ax
    jz .z
    dec ax
.z:
    pop si
    ret

; =============================================================================
; Display mode probe + desktop ground sampler (4bpp planar + VESA 8/16bpp)
; =============================================================================
dk_mode:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov byte [dk_np], 1
    mov bx, [dk_win]
    call OSAPI_WM_DISPLAY
    mov [dk_dbpp], dh
    cmp dh, 1
    jbe .x
    mov si, [dk_win]
    call stik_org
    mov bx, dx
    mov cx, DK_W
    mov dx, [dk_ch]
    mov di, 0C000h
    call OSAPI_GFX_BLITP
    jc .x
    mov byte [dk_np], 4
.x:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dk_probe:
    push ax
    push bx
    push cx
    push dx
    mov ax, [stik_fx]
    dec ax
    jns .x
    mov ax, [stik_fx]
    add ax, DK_W
.x:
    mov bx, [stik_fy]
    mov cx, ax
    mov dx, bx
    call OSAPI_GFX_DESK
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dk_gsample:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov si, dk_gcand
.c:
    cmp si, dk_gcand + 8
    jae .none
    mov ax, [stik_fx]
    cmp word [si], 0
    jne .rx
    dec ax
    jmp short .y
.rx:
    add ax, DK_W
.y:
    or ax, ax
    js .n
    mov bx, [stik_fy]
    cmp word [si+2], 0
    je .t
    add bx, [dk_ch]
    sub bx, 2
.t:
    mov cx, ax
    mov dx, bx
    inc dx
    call OSAPI_WM_CLIP_TEST
    jnc .take
.n:
    add si, 4
    jmp short .c
.none:
    cmp byte [dk_gok], 0
    jne .keep
    call dk_gwhite
.keep:
    mov al, [stik_fy]
    and al, 1
    mov [dk_gpar], al
    jmp .x
.take:
    mov [dk_gsx], ax
    mov [dk_gsy], bx
    push es
    push ds
    pop es
    mov di, dk_gsv
    call OSAPI_GFX_SAVE
    jc .sv
    test byte [dk_dbpp], 8 | 16
    jz .sv
    mov bx, [dk_gsx]
    and bx, 7
    lea si, [dk_gsv + bx]
    mov dx, 8
    cmp byte [dk_dbpp], dl
    je .b8
    add si, bx
    add dx, dx
.b8:
    call .ix
    xchg ax, bx
    add si, dx
    call .ix
    mov ah, al
    mov al, bl
    mov di, dk_gsv
    mov cx, 4
.gpl:
    shr al, 1
    sbb bl, bl
    shr ah, 1
    sbb bh, bh
    xchg ax, bx
    stosw
    xchg ax, bx
    loop .gpl
    clc
.sv:
    pop es
    jc .none
    mov al, [dk_dbpp]
    mov ah, 1
    cmp al, 1
    jbe .pn
    mov ah, 4
.pn:
    cmp ah, [dk_np]
    je .ok
    call dk_gwhite
    jmp short .keep
.ok:
    mov cx, [dk_gsx]
    not cl
    and cl, 7
    mov ax, [dk_gsx]
    add ax, [dk_gsy]
    and al, 1
    mov [dk_gq], al
    mov si, dk_gsv
    mov di, dk_gnd
    mov dl, [dk_np]
.pl:
    mov al, [si]
    shr al, cl
    and al, 1
    mov ah, [si+1]
    shr ah, cl
    and ah, 1
    xor bx, bx
    cmp byte [dk_gq], 0
    je .p0
    xchg al, ah
.p0:
    or al, al
    jz .p1
    or bx, 055AAh
.p1:
    or ah, ah
    jz .p2
    or bx, 0AA55h
.p2:
    mov [di], bx
    add si, 2
    add di, 2
    dec dl
    jnz .pl
    mov byte [dk_gok], 1
    jmp .keep
.ix:
    mov ax, [si]
    cmp byte [dk_dbpp], 8
    je .ixd
    push cx
    push di
    mov di, dk_rgb565
    mov cx, 16
    cld
    repne scasw
    mov al, 15
    jne .ixf
    mov al, 15
    sub al, cl
.ixf:
    pop di
    pop cx
.ixd:
    xor ah, ah
    ret
.x:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dk_gcand:   dw 0, 0, 1, 0, 0, 1, 1, 1
dk_rgb565:  dw 0x0000, 0x0015, 0x0540, 0x0555, 0xA800, 0xA815, 0xAAA0, 0xAD55
            dw 0x52AA, 0x52BF, 0x57EA, 0x57FF, 0xFAAA, 0xFABF, 0xFFEA, 0xFFFF

; =============================================================================
; dk_pcard - STIK_PAINTCARD callback: AL = card 0, BX..DX = damaged card rows
; =============================================================================
dk_pcard:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov [dk_r0], bx
    mov [dk_r1], dx
    mov ax, KERNEL_SEG
    mov es, ax
    call dk_mode
    call dk_probe
    jc .white
    call dk_gsample
    jmp short .gnd
.white:
    call dk_gwhite
.gnd:
    mov ax, [stik_dmg]
    mov cx, [stik_dmg + 4]
    mov di, [stik_fx]
    cmp ax, di
    jge .a0
    mov ax, di
.a0:
    sub ax, di
    cmp cx, di
    jge .c0
    mov cx, di
    dec cx
.c0:
    sub cx, di
    and ax, 0FFF8h
    or cx, 7
    cmp cx, DK_W - 1
    jle .c1
    mov cx, DK_W - 1
.c1:
    mov [dk_cx0], ax
    mov [dk_cx1], cx
    cmp ax, cx
    jg .done
    mov ax, [dk_r0]
.slab:
    cmp ax, [dk_r1]
    jg .done
    mov [dk_y0], ax
    mov bx, [dk_r1]
    sub bx, ax
    inc bx
    cmp bx, DK_SLAB
    jbe .sh_ok
    mov bx, DK_SLAB
.sh_ok:
    mov [dk_sh], bx
    mov cx, ax
    add cx, bx
    dec cx
    mov [dk_y1], cx
    ; plane step = dk_sh * 22 (16 + 4 + 2)
    shl bx, 1                   ; *2
    mov dx, bx
    shl bx, 1                   ; *4
    add dx, bx                  ; *6
    shl bx, 1                   ; *8
    shl bx, 1                   ; *16
    add dx, bx                  ; *22
    mov [dk_ps], dx
    call dk_compose_slab
    push ax
    push es
    push ds
    pop es
    mov si, [dk_cx0]
    mov ax, [stik_fx]
    add ax, si
    mov bx, [stik_cy]
    add bx, [dk_y0]
    mov cx, [dk_cx1]
    sub cx, si
    inc cx
    mov dx, [dk_sh]
    shr si, 1
    shr si, 1
    shr si, 1
    add si, dk_band
    mov bp, DK_STRIDE
    cmp byte [dk_np], 1
    je .b1
    mov di, [dk_ps]
    or di, 4000h
    call OSAPI_GFX_BLITP
    jmp short .bnext
.b1:
    call OSAPI_GFX_BLIT1
.bnext:
    pop es
    pop ax
    add ax, [dk_sh]
    jmp .slab
.done:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Slab composition layers
; =============================================================================
dk_compose_slab:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call dk_draw_body_slab
    call dk_is_compact
    jnz .compact
    call dk_draw_lcd_slab
    call dk_draw_fbtns_slab
    call dk_draw_vol_slab
    jmp short .x
.compact:
    call dk_draw_cmp_top_slab
    call dk_draw_cbtns_slab
.x:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- 1. Bevelled hardware chassis with 1px rounded corners (zero overdraw) ---
dk_draw_body_slab:
    mov dx, [dk_ch]
    dec dx
    call dk_ground
    xor ax, ax
    xor bx, bx
    mov cx, ax
    call dk_rect
    mov ax, DK_W - 1
    mov cx, ax
    call dk_rect
    mov ax, 0
    mov bx, dx
    mov cx, ax
    call dk_rect
    mov ax, DK_W - 1
    mov cx, ax
    call dk_rect
    mov al, LC_BLK
    call dk_ink
    mov ax, 1
    mov cx, DK_W - 2
    push dx
    xor dx, dx
    call dk_span                ; top border
    pop dx
    call dk_span                ; bottom border
    mov bx, 1
    dec dx
    mov ax, 0
    mov cx, 0
    call dk_rect
    mov ax, DK_W - 1
    mov cx, ax
    call dk_rect
    mov al, LC_BHI
    call dk_ink
    mov ax, 1
    mov cx, DK_W - 3
    push dx
    mov dx, 1
    call dk_span
    pop dx
    mov bx, 2
    mov cx, 1
    dec dx                      ; left highlight ends above the shadow row
    call dk_rect
    inc dx
    mov al, LC_BSH
    call dk_ink
    mov ax, 1
    mov cx, DK_W - 2
    call dk_span                ; bottom shadow at H-2, inside the black H-1
    mov ax, DK_W - 2
    mov cx, DK_W - 2
    dec bx
    call dk_rect
    mov al, LC_BODY
    call dk_ink
    mov ax, 2
    mov cx, DK_W - 3
    inc bx
    dec dx
    call dk_rect
    ret

; --- Active LCD ink helper -> AL = LC_LCDG or LC_LCDA ---
dk_lcd_ink:
    mov al, LC_LCDG
    test byte [KAP + DKP_FLAGS], DKF_AMBER
    jz .ok
    mov al, LC_LCDA
.ok:
    jmp dk_ink

; --- Format track/status into dk_lbuf ('TRK 04/12' or status) and dk_tbuf ('02:18') ---
dk_fmt_readout:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    cmp byte [dk_state], CPS_AUDIO
    jne .not_aud
    ; Format 'TRK XX/YY'
    mov di, dk_lbuf
    mov word [di], 'TR'
    mov word [di+2], 'K '
    mov al, [dk_sel]
    call .two_digits
    mov [di+4], ax
    mov byte [di+6], '/'
    mov al, [dk_last]
    call .two_digits
    mov [di+7], ax
    mov byte [di+9], 0
    ; Format 'MM:SS'
    mov ax, [dk_secs]
    cmp ax, 5999
    jbe .secs_ok
    mov ax, 5999
.secs_ok:
    xor dx, dx
    mov cx, 60
    div cx                      ; AL = min (0..99), DL = sec (0..59)
    mov di, dk_tbuf
    push dx
    call .two_digits
    mov [di], ax
    mov byte [di+2], ':'
    pop ax
    call .two_digits
    mov [di+3], ax
    mov byte [di+5], 0
    jmp short .x
.not_aud:
    mov al, [dk_state]
    mov si, dk_s_nodrv
    or al, al
    jz .cp_str
    mov si, dk_s_nodisc
    cmp al, CPS_NODISC
    je .cp_str
    mov si, dk_s_data
    cmp al, CPS_DATA
    je .cp_str
    mov si, dk_s_noaud
    cmp al, CPS_NOAUD
    je .cp_str
    mov si, dk_s_err
.cp_str:
    mov di, dk_lbuf
.cp:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    or al, al
    jnz .cp
    mov byte [dk_tbuf], 0
.x:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

.two_digits:
    aam                         ; AH = tens, AL = ones
    add ax, '00'
    xchg al, ah                 ; AL = tens char, AH = ones char
    ret

; --- 2. Full / MID LCD strip + progress bar ----------------------------------
dk_draw_lcd_slab:
    mov si, [dk_lp]
    mov bl, [si + DL_LCDY0]
    xor bh, bh
    mov dl, [si + DL_LCDY1]
    xor dh, dh
    cmp bx, [dk_y1]
    jle .vis_ok
    ret
.vis_ok:
    cmp dx, [dk_y0]
    jge .vis_go
    ret
.vis_go:
    mov cx, 7
    cmp cx, [dk_cx1]
    jle .vis_x
    ret
.vis_x:
    mov ax, 168
    cmp ax, [dk_cx0]
    jge .paint
    ret
.paint:
    ; Fill dark LCD rectangle (x=7..168, y=bx..dx)
    mov al, LC_LCD
    call dk_ink
    mov ax, 7
    mov cx, 168
    call dk_rect
    call dk_fmt_readout
    ; Text Y = bx + 5 on TALL, bx + 4 on MID
    mov dx, bx
    add dx, 4
    cmp byte [stik_li], 0
    jne .ty_ok
    inc dx
.ty_ok:
    call dk_lcd_ink
    cmp byte [dk_state], CPS_AUDIO
    jne .degraded
    ; Audio: 'TRK XX/YY' at x=12, optional 'R' at x=78, 'MM:SS' at x=112, status icon at x=154
    mov ax, 12
    mov si, dk_lbuf
    call dk_caps_str
    test byte [KAP + DKP_FLAGS], DKF_REPEAT
    jz .no_rep
    mov ax, 78
    mov si, dk_s_r
    call dk_caps_str
.no_rep:
    mov ax, 112
    mov si, dk_tbuf
    call dk_caps_str
    ; 7x7 status marker at x=154, y=dx
    mov bx, dkart_st_play7
    cmp byte [dk_play], CDS_PLAYING
    je .st_go
    mov bx, dkart_st_pause7
    cmp byte [dk_play], CDS_PAUSED
    je .st_go
    mov bx, dkart_st_stop7
.st_go:
    mov ax, 154
    mov cl, 7
    call dk_mblk
    jmp short .prog_bar
.degraded:
    mov si, dk_lbuf
    call dk_caps_w
    mov cx, 162
    sub cx, ax
    shr cx, 1
    add cx, 7
    mov ax, cx
    call dk_caps_str
.prog_bar:
    ; Framed progress bar at x=12..163, y=DL_PROGY0..DL_PROGY1
    mov si, [dk_lp]
    mov bl, [si + DL_PROGY0]
    xor bh, bh
    mov dl, [si + DL_PROGY1]
    xor dh, dh
    call dk_lcd_ink
    mov ax, 12
    mov cx, 163
    push dx
    mov dx, bx
    call dk_span                ; top border
    pop dx
    call dk_span                ; bottom border
    inc bx
    dec dx
    push cx
    mov cx, ax
    call dk_rect                ; left border
    pop cx
    push ax
    mov ax, cx
    call dk_rect                ; right border
    pop ax
    ; Filled width inside x=13..162 (0..150 px)
    call dk_fillw
    or ax, ax
    jz .done_lcd
    mov cx, DK_PROG_X0
    add cx, ax
    dec cx
    mov ax, DK_PROG_X0
    call dk_rect
.done_lcd:
    ret

; dk_fillw - AX = the progress bar's filled width, 0..DK_PROG_W px (0 unless
; an audio disc). Preserves the rest.
dk_fillw:
    push cx
    push dx
    xor ax, ax
    cmp byte [dk_state], CPS_AUDIO
    jne .x
    mov cx, [dk_tlen]
    jcxz .x
    mov ax, [dk_secs]
    cmp ax, cx
    jbe .sc_ok
    mov ax, cx
.sc_ok:
    mov dx, DK_PROG_W
    mul dx                      ; DX:AX = secs * 150
    div cx                      ; AX = filled pixels 0..150 (never overflows)
.x:
    pop dx
    pop cx
    ret

; dk_lcd_ty - BX = the Full/MID LCD text's top row (LCD top + 5 on TALL, + 4
; on MID), as dk_draw_lcd_slab places it. Preserves the rest.
dk_lcd_ty:
    push si
    mov si, [dk_lp]
    mov bl, [si + DL_LCDY0]
    xor bh, bh
    add bx, 4
    cmp byte [stik_li], 0
    jne .x
    inc bx
.x:
    pop si
    ret

; --- 3. Full / MID 5 transport buttons ---------------------------------------
dk_draw_fbtns_slab:
    mov si, [dk_lp]
    mov bl, [si + DL_BTNY0]
    xor bh, bh
    mov dl, [si + DL_BTNY1]
    xor dh, dh
    cmp bx, [dk_y1]
    jg .x
    cmp dx, [dk_y0]
    jl .x
    xor si, si                  ; SI = button index 0..4
.lp:
    mov ax, si
    call dk_btn_x               ; AX=x1, CX=x2
    cmp cx, [dk_cx0]
    jl .nx
    cmp ax, [dk_cx1]
    jg .nx
    mov bp, si
    mov di, bp
    shl di, 1
    mov si, [dk_ficons + di]
    cmp bp, B_PLAY
    jne .ico_ok
    cmp byte [dk_play], CDS_PLAYING
    jne .ico_ok
    mov si, dkart_ic_pause11
.ico_ok:
    push ax
    mov ax, bp
    mov [dk_bid], al
    pop ax
    call dk_draw_icon_btn11
    mov si, bp
.nx:
    inc si
    cmp si, 5
    jb .lp
.x:
    ret

; --- 4. Full / MID VOL slider row --------------------------------------------
dk_draw_vol_slab:
    mov si, [dk_lp]
    mov bl, [si + DL_VOLY0]
    xor bh, bh
    mov dl, [si + DL_VOLY1]
    xor dh, dh
    cmp bx, [dk_y1]
    jg .x
    cmp dx, [dk_y0]
    jl .x
    ; 'VOL' label at x=8
    mov al, LC_BLK
    cmp byte [dk_volok], 0
    jne .lbl_ink
    mov al, LC_DIS
.lbl_ink:
    call dk_ink
    mov ax, 8
    push dx
    sub dx, bx
    sub dx, 6
    shr dx, 1
    add dx, bx
    mov si, dk_s_vol
    call dk_caps_str
    pop dx
    ; Slider rail & thumb (x=34..134)
    mov al, [dk_vol]
    mov cx, DK_VOL_TX0
    mov bp, DK_VOL_TX1
    call dk_draw_slider
    ; Percentage text right-aligned at DK_VOL_PCT_R
    mov al, [dk_vol]
    call dk_draw_pct
.x:
    ret

; --- 5. Compact top readout + [R] + [↗] --------------------------------------
dk_draw_cmp_top_slab:
    mov bx, 7
    mov dx, 20
    cmp bx, [dk_y1]
    jg .x
    cmp dx, [dk_y0]
    jl .x
    call dk_fmt_readout
    mov al, LC_BLK
    call dk_ink
    mov dx, 10
    mov ax, 7
    mov si, dk_lbuf
    call dk_caps_str
    cmp byte [dk_state], CPS_AUDIO
    jne .btns
    mov ax, 69
    mov si, dk_tbuf
    call dk_caps_str
.btns:
    ; [R] toggle button at 126..144, 7..20
    mov bx, 7
    mov dx, 20
    mov ax, DK_CR_X0
    mov cx, DK_CR_X1
    mov byte [dk_bid], B_REPEAT
    mov si, dk_s_r
    xor di, di
    test byte [KAP + DKP_FLAGS], DKF_REPEAT
    jz .r_go
    mov di, 1                   ; active inverted black/white
.r_go:
    call dk_draw_text_btn
    ; [↗] Open CDRack button at 150..168, 7..20
    mov ax, DK_CO_X0
    mov cx, DK_CO_X1
    mov byte [dk_bid], B_OPEN
    mov si, dkart_ic_open9
    call dk_draw_icon_btn9
.x:
    ret

; --- 6. Compact 5 transport buttons ------------------------------------------
dk_draw_cbtns_slab:
    mov si, [dk_lp]
    mov bl, [si + DL_CBTNY0]
    xor bh, bh
    mov dl, [si + DL_CBTNY1]
    xor dh, dh
    cmp bx, [dk_y1]
    jg .x
    cmp dx, [dk_y0]
    jl .x
    xor si, si
.lp:
    mov ax, si
    call dk_btn_x
    cmp cx, [dk_cx0]
    jl .nx
    cmp ax, [dk_cx1]
    jg .nx
    mov bp, si
    mov di, bp
    shl di, 1
    mov si, [dk_cicons + di]
    cmp bp, B_PLAY
    jne .ico_ok
    cmp byte [dk_play], CDS_PLAYING
    jne .ico_ok
    mov si, dkart_ic_pause9
.ico_ok:
    push ax
    mov ax, bp
    mov [dk_bid], al
    pop ax
    call dk_draw_icon_btn9
    mov si, bp
.nx:
    inc si
    cmp si, 5
    jb .lp
.x:
    ret

; dk_btn_x - AL (0..4) -> AX = x1, CX = x2. Preserves BX, DX, SI.
dk_btn_x:
    push bx
    push dx
    xor ah, ah
    mov cl, DK_BTN_STEP
    mul cl
    add ax, DK_BTN_X0
    mov cx, ax
    add cx, DK_BTN_W - 1
    pop dx
    pop bx
    ret

; =============================================================================
; Button / slider / pct drawing primitives
; =============================================================================

; dk_draw_btn_bevel - shared 1px border + 3D bevel ring at AX..CX, BX..DX.
; input: DI = style (0 normal, 1 active inverted, 2 disabled), [dk_bid] set.
dk_draw_btn_bevel:
    push ax
    push bx
    push cx
    push dx
    mov byte [dk_bprs], 0
    cmp di, 2
    je .not_p
    push ax
    mov al, [dk_bid]
    cmp al, [dk_press]
    pop ax
    jne .not_p
    mov byte [dk_bprs], 1
.not_p:
    cmp di, 1
    je .st_on
    cmp di, 2
    je .st_dis
    mov byte [dk_bf], LC_BTN
    mov byte [dk_bh], LC_BHI
    mov byte [dk_bs], LC_BSH
    mov byte [dk_bi], LC_BLK
    jmp short .draw
.st_on:
    mov byte [dk_bf], LC_ON
    mov byte [dk_bh], LC_BLK
    mov byte [dk_bs], LC_WHT
    mov byte [dk_bi], LC_ONT
    jmp short .draw
.st_dis:
    mov byte [dk_bf], LC_BTN
    mov byte [dk_bh], LC_BHI
    mov byte [dk_bs], LC_DIS
    mov byte [dk_bi], LC_DIS
    push ax
    mov al, LC_DIS              ; the frame greys with the icon (SPEC.md 47)
    jmp short .frame
.draw:
    push ax
    mov al, LC_BLK
.frame:
    call dk_ink
    pop ax
    push dx
    mov dx, bx
    call dk_span
    pop dx
    call dk_span
    push bx
    push dx
    inc bx
    dec dx
    push cx
    mov cx, ax
    call dk_rect
    pop cx
    push ax
    mov ax, cx
    call dk_rect
    pop ax
    pop dx
    pop bx
    inc ax
    dec cx
    inc bx
    dec dx
    push ax
    mov al, [dk_bf]
    call dk_ink
    pop ax
    push ax
    push bx
    push cx
    push dx
    inc ax
    dec cx
    inc bx
    dec dx
    call dk_rect
    pop dx
    pop cx
    pop bx
    pop ax
    cmp byte [dk_bprs], 0
    jne .bevel_p
    push ax
    mov al, [dk_bh]
    call dk_ink
    pop ax
    push dx
    mov dx, bx
    call dk_span
    pop dx
    push cx
    mov cx, ax
    call dk_rect
    pop cx
    push ax
    mov al, [dk_bs]
    call dk_ink
    pop ax
    call dk_span
    push ax
    mov ax, cx
    call dk_rect
    pop ax
    jmp short .x
.bevel_p:
    push ax
    mov al, LC_BLK
    call dk_ink
    pop ax
    push dx
    mov dx, bx
    call dk_span
    pop dx
    push cx
    mov cx, ax
    call dk_rect
    pop cx
    push ax
    mov al, [dk_bh]
    call dk_ink
    pop ax
    call dk_span
    push ax
    mov ax, cx
    call dk_rect
    pop ax
.x:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dk_draw_icon_btn11 - Full/MID 11x11 icon button at AX..CX, BX..DX, SI=bitmap.
dk_draw_icon_btn11:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push ax
    xor di, di
    mov al, [dk_bid]
    call dk_bok
    jnc .st_ok
    mov di, 2
.st_ok:
    pop ax
    call dk_draw_btn_bevel
    push ax
    mov al, [dk_bi]
    call dk_ink
    pop ax
    push cx
    sub cx, ax
    inc cx
    sub cx, 11
    shr cx, 1
    add ax, cx
    pop cx
    sub dx, bx
    inc dx
    sub dx, 11
    shr dx, 1
    add dx, bx
    cmp byte [dk_bprs], 0
    je .go
    inc ax
    inc dx
.go:
    mov bx, si
    mov cl, 11
    call dk_mblk16
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dk_draw_icon_btn9 - Compact 9x9 icon button at AX..CX, BX..DX, SI=bitmap.
dk_draw_icon_btn9:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push ax
    xor di, di
    mov al, [dk_bid]
    call dk_bok
    jnc .st_ok
    mov di, 2
.st_ok:
    pop ax
    call dk_draw_btn_bevel
    push ax
    mov al, [dk_bi]
    call dk_ink
    pop ax
    push cx
    sub cx, ax
    inc cx
    sub cx, 9
    shr cx, 1
    add ax, cx
    pop cx
    sub dx, bx
    inc dx
    sub dx, 9
    shr dx, 1
    add dx, bx
    cmp byte [dk_bprs], 0
    je .go
    inc ax
    inc dx
.go:
    mov bx, si
    mov cl, 9
    call dk_mblk16
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dk_draw_text_btn - centered 5x7 text button at AX..CX, BX..DX, DS:SI=str, DI=style.
dk_draw_text_btn:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call dk_draw_btn_bevel
    push ax
    call dk_caps_w
    mov di, ax
    pop ax
    push cx
    sub cx, ax
    inc cx
    sub cx, di
    shr cx, 1
    add ax, cx
    pop cx
    sub dx, bx
    inc dx
    sub dx, 7
    shr dx, 1
    add dx, bx
    cmp byte [dk_bprs], 0
    je .go
    inc ax
    inc dx
.go:
    push ax
    mov al, [dk_bi]
    call dk_ink
    pop ax
    call dk_caps_str
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dk_draw_slider - horizontal VOL rail + 5 ticks + 9px thumb at BX..DX, CX..BP.
dk_draw_slider:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov [dk_sl_lvl], al
    mov [dk_sl_x0], cx
    mov [dk_sl_x1], bp
    mov di, bx
    add di, dx
    shr di, 1                   ; track Y
    mov al, LC_BLK
    cmp byte [dk_volok], 0
    jne .ink_ok
    mov al, LC_DIS
.ink_ok:
    call dk_ink
    mov si, 2
    mov cx, [dk_lp]
    push bx
    mov bx, cx
    cmp byte [bx + DL_THUMBH], 13
    pop bx
    jb .end_ok
    inc si
.end_ok:
    push bx
    push dx
    mov bx, di
    sub bx, si
    mov dx, di
    add dx, si
    mov ax, [dk_sl_x0]
    mov cx, ax
    call dk_rect
    mov ax, [dk_sl_x1]
    mov cx, ax
    call dk_rect
    mov bx, di
    sub bx, 2
    mov dx, di
    add dx, 2
    mov ax, [dk_sl_x1]
    sub ax, [dk_sl_x0]
    shr ax, 1
    mov si, ax
    shr si, 1
    mov ax, [dk_sl_x0]
    add ax, si
    mov cx, ax
    call dk_rect
    add ax, si
    mov cx, ax
    call dk_rect
    add ax, si
    mov cx, ax
    call dk_rect
    pop dx
    pop bx
    mov ax, [dk_sl_x0]
    mov cx, [dk_sl_x1]
    push dx
    mov dx, di
    call dk_span
    mov al, LC_TRKHI
    call dk_ink
    mov ax, [dk_sl_x0]
    mov cx, [dk_sl_x1]
    inc dx
    call dk_span
    pop dx
    cmp byte [dk_volok], 0
    je .out
    ; Thumb center X = x0 + (lvl * span + 50) / 100
    mov al, [dk_sl_lvl]
    xor ah, ah
    mov cx, [dk_sl_x1]
    sub cx, [dk_sl_x0]
    push dx
    mul cx
    add ax, 50
    mov cx, 100
    div cx
    pop dx
    add ax, [dk_sl_x0]
    sub ax, 4
    mov cx, ax
    add cx, 8
    mov si, [dk_lp]
    mov bl, [si + DL_THUMBH]
    xor bh, bh
    mov si, bx
    shr si, 1
    mov dx, di
    sub dx, si
    push dx
    add dx, bx
    dec dx
    pop bx
    push ax
    mov al, LC_BLK
    call dk_ink
    pop ax
    push dx
    mov dx, bx
    call dk_span
    pop dx
    call dk_span
    push bx
    push dx
    inc bx
    dec dx
    push cx
    mov cx, ax
    call dk_rect
    pop cx
    push ax
    mov ax, cx
    call dk_rect
    pop ax
    inc ax
    dec cx
    push ax
    mov al, LC_BHI
    call dk_ink
    pop ax
    push dx
    mov dx, bx
    call dk_span
    pop dx
    push cx
    mov cx, ax
    call dk_rect
    pop cx
    push ax
    mov al, LC_BSH
    call dk_ink
    pop ax
    call dk_span
    push ax
    mov ax, cx
    call dk_rect
    pop ax
    inc ax
    dec cx
    inc bx
    dec dx
    push ax
    mov al, LC_THM
    call dk_ink
    pop ax
    call dk_rect
    inc bx
    dec dx
    push ax
    mov al, LC_BLK
    call dk_ink
    pop ax
    inc ax
    mov cx, ax
    call dk_rect
    add ax, 2
    mov cx, ax
    call dk_rect
    pop dx
    pop bx
.out:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dk_draw_pct - right-aligned VOL % ('--%' when dk_volok==0) ending at DK_VOL_PCT_R-1.
dk_draw_pct:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov di, dk_pbuf
    cmp byte [dk_volok], 0
    jne .live
    mov word [di], '--'
    mov word [di+2], '%'
    jmp short .draw
.live:
    cmp al, 100
    jb .lt100
    mov byte [di], '1'
    mov byte [di+1], '0'
    mov byte [di+2], '0'
    mov byte [di+3], '%'
    mov byte [di+4], 0
    jmp short .draw
.lt100:
    aam
    or ah, ah
    jz .ones
    add ah, '0'
    mov [di], ah
    inc di
.ones:
    add al, '0'
    mov [di], al
    mov byte [di+1], '%'
    mov byte [di+2], 0
.draw:
    sub dx, bx
    sub dx, 6
    shr dx, 1
    add dx, bx
    mov al, LC_BLK
    cmp byte [dk_volok], 0
    jne .p_ink
    mov al, LC_DIS
.p_ink:
    call dk_ink
    mov si, dk_pbuf
    call dk_caps_w
    mov cx, DK_VOL_PCT_R
    sub cx, ax
    mov ax, cx
    call dk_caps_str
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- Tables & strings ---
dk_ficons:
    dw dkart_ic_prev11, dkart_ic_play11, dkart_ic_stop11
    dw dkart_ic_next11, dkart_ic_eject11
dk_cicons:
    dw dkart_ic_prev9, dkart_ic_play9, dkart_ic_stop9
    dw dkart_ic_next9, dkart_ic_eject9

dk_s_vol:    db 'VOL', 0
dk_s_r:      db 'R', 0
dk_s_nodrv:  db 'NO CD DRIVER', 0
dk_s_nodisc: db 'NO DISC', 0
dk_s_data:   db 'DATA DISC', 0
dk_s_noaud:  db 'NO CD AUDIO', 0
dk_s_err:    db 'DRIVE ERROR', 0

; =============================================================================
; Incremental redraw helpers (1 narrow card region via stik_redrawr)
; =============================================================================

; dk_rrowsx - redraw card-local box AX..CX (x), BX..DX (y). Preserves all regs.
dk_rrowsx:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov si, KERNEL_SEG
    mov es, si
    mov si, [dk_win]
    test byte [es:si + W_FLAGS], 2
    jz .x
    test byte [stik_fl], STIK_F_QUIT
    jnz .x
    mov di, dx
    push bx
    push cx
    push ax
    call stik_org
    pop bx
    add bx, ax                  ; x1
    pop cx
    add cx, ax                  ; x2
    mov ax, bx
    pop bx
    add bx, dx                  ; y1
    add dx, di                  ; y2
    call stik_redrawr
.x:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dk_rall:
    push ax
    push bx
    push cx
    push dx
    xor ax, ax
    xor bx, bx
    mov cx, DK_W - 1
    mov dx, [dk_ch]
    dec dx
    call dk_rrowsx
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dk_draw_lcd - redraw ONLY the LCD strip (Full/MID) or top readout (Compact).
dk_draw_lcd:
    push ax
    push bx
    push cx
    push dx
    push si
    call dk_is_compact
    jnz .cmp
    mov si, [dk_lp]
    mov bl, [si + DL_LCDY0]
    xor bh, bh
    mov dl, [si + DL_LCDY1]
    xor dh, dh
    mov ax, 8                   ; inside the glass's fixed x=7 and x=168:
    mov cx, 167                 ; 20 byte columns, not the chassis's 22
    call dk_rrowsx
    jmp short .x
.cmp:
    mov ax, 7
    mov cx, 123
    mov bx, 7
    mov dx, 20
    call dk_rrowsx
.x:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dk_draw_secs - a seconds-only change: redraw ONLY the MM:SS cells, and the
; progress fill's columns between [dk_ofw] and the new width when it moved
; (1 px or less a second on a track over 150 s). One narrow blit, or two
; when the bar moved. Preserves all registers.
dk_draw_secs:
    push ax
    push bx
    push cx
    push dx
    push si
    call dk_is_compact
    jnz .cmp
    call dk_lcd_ty
    mov dx, bx
    add dx, 6
    mov ax, 112                 ; 'MM:SS' at x=112..140
    mov cx, 140
    call dk_rrowsx
    call dk_fillw
    mov cl, [dk_ofw]
    xor ch, ch
    cmp ax, cx
    je .x
    jb .lo
    xchg ax, cx                 ; AX = the narrower width, CX the wider
.lo:
    add ax, DK_PROG_X0
    add cx, DK_PROG_X0 - 1
    mov si, [dk_lp]
    mov bl, [si + DL_PROGY0]
    xor bh, bh
    inc bx
    mov dl, [si + DL_PROGY1]
    xor dh, dh
    dec dx
    call dk_rrowsx
    jmp short .x
.cmp:
    mov ax, 69                  ; Compact 'MM:SS' at x=69..97, y=10..16
    mov cx, 97
    mov bx, 10
    mov dx, 16
    call dk_rrowsx
.x:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dk_draw_btn - redraw ONLY button AL (B_PREV..B_OPEN).
dk_draw_btn:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp al, B_REPEAT
    je .rep
    cmp al, B_OPEN
    je .open
    cmp al, 5
    jae .x
    mov si, [dk_lp]
    call dk_btn_x               ; AX=x1, CX=x2
    call dk_is_compact
    jnz .cmp_t
    mov bl, [si + DL_BTNY0]
    xor bh, bh
    mov dl, [si + DL_BTNY1]
    xor dh, dh
    jmp short .go
.cmp_t:
    mov bl, [si + DL_CBTNY0]
    xor bh, bh
    mov dl, [si + DL_CBTNY1]
    xor dh, dh
.go:
    call dk_rrowsx
    jmp short .x
.rep:
    call dk_is_compact
    jnz .cmp_r
    call dk_lcd_ty              ; Full: ONLY the LCD's 'R' cell, x=78..82
    mov dx, bx
    add dx, 6
    mov ax, 78
    mov cx, 82
    jmp short .go
.cmp_r:
    mov ax, DK_CR_X0
    mov cx, DK_CR_X1
    mov bx, 7
    mov dx, 20
    call dk_rrowsx
    jmp short .x
.open:
    call dk_is_compact
    jz .x
    mov ax, DK_CO_X0
    mov cx, DK_CO_X1
    mov bx, 7
    mov dx, 20
    call dk_rrowsx
.x:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dk_draw_vol - redraw ONLY the VOL slider track + % (Full/MID).
dk_draw_vol:
    push ax
    push bx
    push cx
    push dx
    push si
    call dk_is_compact
    jnz .x
    mov si, [dk_lp]
    mov bl, [si + DL_VOLY0]
    xor bh, bh
    mov dl, [si + DL_VOLY1]
    xor dh, dh
    mov ax, DK_VOL_HIT0
    mov cx, DK_VOL_PCT_R - 1
    call dk_rrowsx
.x:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Hit-testing (CX, DX = card-relative coords) -> AL = DK_H_*
; =============================================================================
dk_hit:
    push bx
    push cx
    push si
    mov si, [dk_lp]
    call dk_is_compact
    jnz .cmp
    ; Full/MID: LCD progress bar?
    mov al, [si + DL_LCDY0]
    xor ah, ah
    cmp dx, ax
    jl .none
    mov al, [si + DL_LCDY1]
    cmp dx, ax
    jg .chk_fbtn
    cmp cx, DK_PROG_X0
    jl .none
    cmp cx, DK_PROG_X1
    jg .none
    mov al, [si + DL_PROGY0]
    sub al, 2
    cmp dx, ax
    jl .none
    mov al, [si + DL_PROGY1]
    add al, 2
    cmp dx, ax
    jg .none
    mov al, DK_H_PROG
    jmp .out
.chk_fbtn:
    mov al, [si + DL_BTNY0]
    xor ah, ah
    cmp dx, ax
    jl .chk_vol
    mov al, [si + DL_BTNY1]
    cmp dx, ax
    jle .hit_row
.chk_vol:
    mov al, [si + DL_VOLY0]
    xor ah, ah
    cmp dx, ax
    jl .none
    mov al, [si + DL_VOLY1]
    cmp dx, ax
    jg .none
    cmp cx, DK_VOL_HIT0
    jl .none
    cmp cx, DK_VOL_HIT1
    jg .none
    mov al, DK_H_VOL
    jmp short .out

.cmp:
    ; Compact top row buttons ([R] at 126..144, [↗] at 150..168, y=7..20)
    cmp dx, 7
    jl .none
    cmp dx, 20
    jg .chk_cbtn
    cmp cx, DK_CR_X0
    jl .chk_o
    cmp cx, DK_CR_X1
    jg .chk_o
    mov al, B_REPEAT
    jmp short .out
.chk_o:
    cmp cx, DK_CO_X0
    jl .none
    cmp cx, DK_CO_X1
    jg .none
    mov al, B_OPEN
    jmp short .out
.chk_cbtn:
    mov al, [si + DL_CBTNY0]
    xor ah, ah
    cmp dx, ax
    jl .none
    mov al, [si + DL_CBTNY1]
    cmp dx, ax
    jg .none

.hit_row:
    ; Map CX to button 0..4 (x = 7 + 33*k .. 36 + 33*k)
    cmp cx, DK_BTN_X0
    jl .none
    mov ax, cx
    sub ax, DK_BTN_X0
    mov bl, DK_BTN_STEP
    div bl                      ; AL = k, AH = offset inside stride
    cmp al, 5
    jae .none
    cmp ah, DK_BTN_W
    jae .none
    jmp short .out
.none:
    mov al, DK_H_NONE
.out:
    pop si
    pop cx
    pop bx
    ret

; dk_vol_x - map card-relative CX onto VOL percentage 0..100.
dk_vol_x:
    cmp cx, DK_VOL_TX0
    jle .zero
    cmp cx, DK_VOL_TX1
    jge .max
    mov ax, cx
    sub ax, DK_VOL_TX0
    ret
.zero:
    xor al, al
    ret
.max:
    mov al, 100
    ret

; dk_seek_x - map card-relative CX onto track seconds CX (0..dk_tlen-1).
dk_seek_x:
    push ax
    push dx
    mov ax, [dk_tlen]
    or ax, ax
    jz .zero
    cmp cx, DK_PROG_X0
    jle .zero
    mov dx, cx
    sub dx, DK_PROG_X0          ; 0..149
    cmp dx, DK_PROG_W
    jb .in_range
    mov dx, DK_PROG_W - 1
.in_range:
    mul dx                      ; DX:AX = dk_tlen * offset
    mov cx, DK_PROG_W
    div cx                      ; AX = target seconds (< dk_tlen)
    mov cx, ax
    pop dx
    pop ax
    ret
.zero:
    xor cx, cx
    pop dx
    pop ax
    ret

