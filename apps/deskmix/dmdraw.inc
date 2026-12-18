; =============================================================================
; os8088 - apps/deskmix/dmdraw.inc
;
; Mixer Sticky App skeuomorphic composer, layouts, incremental redraws and
; hit-testing (SPEC.md 110.17).
;
; Inherits Desk Calculator's XT-optimized composer (apps/deskcalc/kadraw.inc):
;   - 1- or 4-plane RAM composer (dm_band: 24 B x 36 rows x 4 planes = 3,456 B)
;   - dm_rect: multi-row, multi-plane inner loop with precomputed masks
;   - dm_mblk: whole 5x7 glyph mask split once across 3 bytes, then all planes
;   - Column- & row-clipped incremental redraws ([dm_cx0..dm_cx1], [dm_r0..dm_r1])
;   - Desktop ground sampling on 4bpp planar and VESA 8/16bpp displays
;
; Label prefix: dm_.
; =============================================================================

; --- Hit target IDs (returned by dm_hit) -------------------------------------
DM_H_SL0     equ 0              ; Master slider
DM_H_SL1     equ 1              ; Wave (PCM) slider
DM_H_SL2     equ 2              ; 3rd channel slider (FM / CD / Line / Aux B)
DM_H_MUTE    equ 3              ; Mute button (Full [Mute] or Compact [M])
DM_H_MIXER   equ 4              ; [Mixer ^] button (Full only)
DM_H_NONE    equ 0xFF           ; bezel / drag area

; --- Track geometry ----------------------------------------------------------
DM_F_TX0     equ 53             ; Full track center 0% (100 px travel: 53..153)
DM_F_TX1     equ 153
DM_F_THIT0   equ 46             ; Full slider hit X range (thumb + margin)
DM_F_THIT1   equ 159

DM_C_TX0     equ 75             ; Compact track center 0% (72 px travel: 75..147)
DM_C_TX1     equ 147
DM_C_THIT0   equ 69             ; Compact slider hit X range
DM_C_THIT1   equ 153

DM_PCT_RIGHT equ 184            ; right edge + 1 for percentage text (ends x=183)

; --- Logical colours (VGA c1, VGA c2, 1bpp mono pattern) ---------------------
DMM_BLK      equ 0
DMM_WHT      equ 1
DMM_50       equ 2              ; 50% checkerboard
%macro DMLC 4
%1 equ ($ - dm_lc) / 3
    db %2, %3, %4
%endmacro
dm_lc:
    DMLC LC_BLK,   CBLACK,   CBLACK,   DMM_BLK  ; outer border, ticks, ink
    DMLC LC_WHT,   CWHITE,   CWHITE,   DMM_WHT  ; highlights
    DMLC LC_BODY,  CLGRAY,   CLGRAY,   DMM_WHT  ; light-grey chassis (white on 1bpp)
    DMLC LC_BHI,   CWHITE,   CWHITE,   DMM_WHT  ; top-left bevel highlight
    DMLC LC_BSH,   CDGRAY,   CDGRAY,   DMM_BLK  ; bottom-right bevel shadow
    DMLC LC_TRKHI, CWHITE,   CWHITE,   DMM_WHT  ; recessed rail lower highlight
    DMLC LC_THM,   CLGRAY,   CLGRAY,   DMM_WHT  ; slider thumb face
    DMLC LC_BTN,   CLGRAY,   CLGRAY,   DMM_WHT  ; 3D button face
    DMLC LC_MUTE,  CLRED,    CLRED,    DMM_BLK  ; active muted button face
    DMLC LC_MUTES, CRED,     CRED,     DMM_BLK  ; active muted button shadow
    DMLC LC_MUTET, CWHITE,   CWHITE,   DMM_WHT  ; active muted button text
    DMLC LC_DIS,   CDGRAY,   CDGRAY,   DMM_50   ; disabled button: frame, shadow, text
dm_mpat:    dw 00000h, 0FFFFh, 055AAh
dm_wedge:   db 80h, 0C0h, 0E0h, 0C0h, 80h   ; keyboard focus mark (dm_mblk)

; =============================================================================
; Layout tables (TALL=0 VGA, MID=1 EGA/Herc, COMPACT=2 CGA)
; =============================================================================
dm_lays:
    STIK_LAYOUT 430, 56, 12, 104, 4       ; TALL (Full 104, Compact 30)
    STIK_LAYOUT 310, 36, 11,  87, 3       ; MID  (Full  87, Compact 28)
    STIK_LAYOUT 166, 16, 11,  27, 3       ; COMPACT (always Compact 27)

; Per-layout geometry records (16 bytes each, indexed by [stik_li] << 4):
DL_FULLH     equ 0              ; db Full card height (104, 87, 27)
DL_COMPH     equ 1              ; db Compact card height (30, 28, 27)
DL_ROW0Y     equ 2              ; db first slider row Y in Full (9, 7, 6)
DL_RPITCH    equ 3              ; db slider row pitch in Full (21, 18, 14)
DL_ROWH      equ 4              ; db slider row height (16, 14, 15)
DL_THUMBH    equ 5              ; db thumb height (13, 11, 11)
DL_BTNY      equ 6              ; db bottom buttons Y in Full (74, 62, 0)
DL_BTNH      equ 7              ; db bottom buttons height in Full (21, 18, 0)
DL_CROWY     equ 8              ; db Compact row Y (7, 7, 6)
DL_CMBTNH    equ 9              ; db Compact [M] button height (13, 12, 13)
DL_TAGH      equ 10             ; db tag height (12, 11, 11)
DL_GAP       equ 11             ; db gap under card (4, 3, 3)
DL_FY        equ 12             ; dw default face Y (56, 36, 16)
DL_RSV       equ 14             ; dw reserved (0)
dm_ltab:
    ; TALL (VGA): Full = 104 (outer 120), Compact = 30 (outer 46)
    db 104, 30,  9, 21, 16, 13, 74, 21,  7, 13, 12, 4
    dw 56, 0
    ; MID (EGA/Herc): Full = 87 (outer 101), Compact = 28 (outer 42)
    db  87, 28,  7, 18, 14, 11, 62, 18,  7, 12, 11, 3
    dw 36, 0
    ; COMPACT (CGA): Compact only = 27 (outer 41)
    db  27, 27,  6, 14, 15, 11,  0,  0,  6, 13, 11, 3
    dw 16, 0

; dm_is_compact - ZF = 0 if Compact mode active (CGA or DMF_COMPACT), else ZF = 1.
; Preserves all registers.
dm_is_compact:
    cmp byte [stik_li], 2
    je .yes
    test byte [KAP + DMP_FLAGS], DMF_COMPACT
    ret
.yes:
    or byte [stik_li], 0        ; stik_li == 2 -> non-zero -> ZF = 0
    ret

; =============================================================================
; dm_sizeup - STIK_SIZEUP callback (SPEC.md 110.14.1): compute layout & card
; height from [stik_li] and [KAP + DMP_FLAGS], populate dm_lay.
; =============================================================================
dm_sizeup:
    push ax
    push bx
    push cx
    push si
    call dm_check_pay
    mov bl, [stik_li]
    xor bh, bh
    mov cl, 4
    shl bx, cl
    lea si, [dm_ltab + bx]
    mov [dm_lp], si
    call dm_is_compact
    jz .full
    mov al, [si + DL_COMPH]
    jmp short .have_h
.full:
    mov al, [si + DL_FULLH]
.have_h:
    xor ah, ah
    mov [dm_ch], ax
    mov word [stik_fw], DM_W
    mov byte [stik_np], 0
    mov byte [dm_lay + STIKL_N], 1
    mov ah, [si + DL_TAGH]
    mov [dm_lay + STIKL_TAG], ah
    mov [dm_lay + STIKL_CARDS], al
    mov ah, [si + DL_GAP]
    mov [dm_lay + STIKL_CARDS + 1], ah
    mov ax, [si + DL_FY]
    mov [dm_lay + STIKL_FY], ax
    mov word [stik_lay], dm_lay
    pop si
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Low-level RAM band composer (1 or 4 planes, rect- & glyph-block based)
; =============================================================================

; dm_ink - AL = LC_* logical colour -> fill [dm_pat] (8 bytes) & set [dm_pp]
dm_ink:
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
    add si, dm_lc
    mov word [dm_pp], dm_pat
    mov byte [dm_par], 0
    cmp byte [dm_np], 1
    je .mono
    mov dl, [si]
    mov dh, [si+1]
    mov bx, dm_pat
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
    mov ax, [dm_mpat + bx]
    mov [dm_pat], ax
.x:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_ground - set pen to sampled desktop ground
dm_ground:
    push ax
    mov word [dm_pp], dm_gnd
    mov al, [dm_gpar]
    mov [dm_par], al
    pop ax
    ret

; dm_gwhite - fallback white ground pattern
dm_gwhite:
    push ax
    push cx
    push di
    push es
    push ds
    pop es
    mov di, dm_gnd
    mov ax, 0FFFFh
    mov cx, 4
    cld
    rep stosw
    mov byte [dm_gpar], 0
    pop es
    pop di
    pop cx
    pop ax
    ret

; dm_span - paint horizontal span AX..CX (inclusive, card-local X) at row DX.
dm_span:
    push bx
    mov bx, dx
    call dm_rect
    pop bx
    ret

; dm_rect - fill inclusive card-local rect AX=x1, BX=y1, CX=x2, DX=y2 with
; current ink. Clips to slab [dm_y0..dm_y1] and columns [dm_cx0..dm_cx1].
; Preserves all registers.
dm_rect:
    cmp bx, [dm_y1]
    jg .ret
    cmp dx, [dm_y0]
    jl .ret
    cmp ax, cx
    jg .ret
    cmp cx, [dm_cx0]
    jl .ret
    cmp ax, [dm_cx1]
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
    cmp bx, [dm_y0]
    jge .y0ok
    mov bx, [dm_y0]
.y0ok:
    cmp dx, [dm_y1]
    jle .y1ok
    mov dx, [dm_y1]
.y1ok:
    sub dx, bx
    jl .out
    inc dx
    mov [dm_sp_b0], dx          ; row count
    cmp ax, [dm_cx0]
    jge .x0ok
    mov ax, [dm_cx0]
.x0ok:
    cmp cx, [dm_cx1]
    jle .x1ok
    mov cx, [dm_cx1]
.x1ok:
    mov dl, bl
    add dl, [dm_par]
    and dl, 1
    mov [dm_sp_par], dl
    ; BP -> first byte in plane 0: dm_band + (y - [dm_y0]) * DM_STRIDE + x1 >> 3
    ; DM_STRIDE = 24 = 8 + 16
    sub bx, [dm_y0]
    shl bx, 1
    shl bx, 1
    shl bx, 1                   ; *8
    mov bp, bx
    shl bx, 1                   ; *16
    add bp, bx                  ; *24
    add bp, dm_band
    mov si, ax
    shr si, 1
    shr si, 1
    shr si, 1                   ; SI = b0
    add bp, si
    mov di, cx
    shr di, 1
    shr di, 1
    shr di, 1                   ; DI = b1
    mov bx, cx                  ; BL = x2
    mov cl, al
    and cl, 7
    mov ch, 0FFh
    shr ch, cl                  ; CH = left mask
    mov cl, bl
    and cl, 7
    xor cl, 7
    mov bl, 0FFh
    shl bl, cl                  ; BL = right mask
    sub di, si
    jnz .multi
    and ch, bl
    mov cl, ch
    not ch
    mov si, [dm_pp]
    mov al, [dm_np]
    mov [dm_sp_pl], al
.sp:
    mov dx, [si]
    test byte [dm_sp_par], 1
    jz .sp0
    xchg dl, dh
.sp0:
    mov di, bp
    mov bx, [dm_sp_b0]
.srow:
    mov al, dl
    and al, cl
    and [di], ch
    or [di], al
    add di, DM_STRIDE
    xchg dl, dh
    dec bx
    jnz .srow
    add bp, [dm_ps]
    add si, 2
    dec byte [dm_sp_pl]
    jnz .sp
    jmp short .out
.multi:
    mov [dm_sp_lm], ch
    mov [dm_sp_rm], bl
    dec di
    mov [dm_sp_b1], di
    neg di
    add di, DM_STRIDE - 1
    mov [dm_sp_adv], di
    mov si, [dm_pp]
    mov al, [dm_np]
    mov [dm_sp_pl], al
.mp:
    mov dx, [si]
    test byte [dm_sp_par], 1
    jz .mp0
    xchg dl, dh
.mp0:
    mov di, bp
    mov bx, [dm_sp_b0]
.mrow:
    mov al, [dm_sp_lm]
    mov ah, al
    not ah
    and [di], ah
    and al, dl
    or [di], al
    inc di
    mov cx, [dm_sp_b1]
    mov al, dl
    rep stosb
    mov al, [dm_sp_rm]
    mov ah, al
    not ah
    and [di], ah
    and al, dl
    or [di], al
    add di, [dm_sp_adv]
    xchg dl, dh
    dec bx
    jnz .mrow
    add bp, [dm_ps]
    add si, 2
    dec byte [dm_sp_pl]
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

; dm_mblk - stamp CL rows (<= DM_MBMAX = 7) of 1-byte-per-row ink masks at BX
; at card-local (AX=x, DX=y) using current [dm_pp]/[dm_par]. Clips to slab and
; byte columns [dm_cx0..dm_cx1]. Preserves all registers.
dm_mblk:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov si, bx
    xor ch, ch                  ; CX = rows
    mov di, [dm_y0]
    sub di, dx
    jle .top
    cmp di, cx
    jge .x
    sub cx, di
    add dx, di
    add si, di
.top:
    mov di, [dm_y1]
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
    mov [dm_mb_n], cx
    mov cl, dl
    add cl, [dm_par]
    and cl, 1
    mov [dm_sp_par], cl
    sub dx, [dm_y0]
    shl dx, 1
    shl dx, 1
    shl dx, 1                   ; *8
    mov bp, dx
    shl dx, 1                   ; *16
    add bp, dx                  ; *24
    add bp, dm_band
    mov dx, ax
    sar dx, 1
    sar dx, 1
    sar dx, 1                   ; DX = b0
    add bp, dx
    ; Which of the 2 byte columns b0..b0+1 are inside [dm_cx0>>3 .. dm_cx1>>3]
    mov bx, [dm_cx0]
    shr bx, 1
    shr bx, 1
    shr bx, 1                   ; BX = c0
    mov cx, [dm_cx1]
    shr cx, 1
    shr cx, 1
    shr cx, 1                   ; CX = c1
    mov byte [dm_mb_k], 0
    mov byte [dm_mb_k+1], 0
    cmp dx, bx
    jl .k1
    cmp dx, cx
    jg .k1
    mov byte [dm_mb_k], 0FFh
.k1:
    inc dx
    cmp dx, bx
    jl .k2
    cmp dx, cx
    jg .k2
    mov byte [dm_mb_k+1], 0FFh
.k2:
    mov cl, al
    and cl, 7                   ; shift right 0..7
    mov di, dm_mb
    push bp
    mov bp, [dm_mb_n]
.pre:
    mov ah, [si]
    xor al, al
    shr ax, cl
    and ah, [dm_mb_k]
    and al, [dm_mb_k+1]
    mov [di], ah
    mov [di+1], al
    add di, 2
    inc si
    dec bp
    jnz .pre
    pop bp
    mov si, [dm_pp]
    mov al, [dm_np]
    mov [dm_sp_pl], al
.pl:
    mov dx, [si]
    test byte [dm_sp_par], 1
    jz .pl0
    xchg dl, dh
.pl0:
    mov di, bp
    mov bx, dm_mb
    mov cx, [dm_mb_n]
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
    add di, DM_STRIDE
    xchg dl, dh
    loop .row
    add bp, [dm_ps]
    add si, 2
    dec byte [dm_sp_pl]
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

; dm_caps_str - draw NUL-terminated 5x7 small-caps string DS:SI at card-local
; (AX = x, DX = y) using current ink, 6 px pitch. Preserves all registers.
dm_caps_str:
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
    cmp bl, DMART_CAPS_FIRST
    jb .adv
    cmp bl, DMART_CAPS_LAST
    ja .adv
    sub bl, DMART_CAPS_FIRST
    xor bh, bh
    mov bl, [dmart_caps_ix + bx]
    or bl, bl
    jz .adv
    dec bl
    mov di, bx
    shl di, 1
    shl di, 1
    shl di, 1
    sub di, bx
    add di, dmart_caps
    mov bx, di
    mov cl, 7
    call dm_mblk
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

; dm_caps_w - measure pixel width of NUL string DS:SI in 5x7 caps (6*n - 1, or 0)
; out: AX = pixel width; preserves all other registers.
dm_caps_w:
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

dm_mode:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov byte [dm_np], 1
    mov bx, [dm_win]
    call OSAPI_WM_DISPLAY       ; DH = bpp (1, 4, 8, 16)
    mov [dm_dbpp], dh
    cmp dh, 1
    jbe .x
    mov si, [dm_win]
    call stik_org               ; AX = fx, DX = fy
    mov bx, dx
    mov cx, DM_W
    mov dx, [dm_ch]
    mov di, 0C000h              ; bit 15 = probe, bit 14 = walk armed clip
    call OSAPI_GFX_BLITP
    jc .x
    mov byte [dm_np], 4
.x:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dm_probe:
    push ax
    push bx
    push cx
    push dx
    mov ax, [stik_fx]
    dec ax
    jns .x
    mov ax, [stik_fx]
    add ax, DM_W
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

dm_gsample:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov si, dm_gcand
.c:
    cmp si, dm_gcand + 8
    jae .none
    mov ax, [stik_fx]
    cmp word [si], 0
    jne .rx
    dec ax
    jmp short .y
.rx:
    add ax, DM_W
.y:
    or ax, ax
    js .n
    mov bx, [stik_fy]
    cmp word [si+2], 0
    je .t
    add bx, [dm_ch]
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
    cmp byte [dm_gok], 0
    jne .keep
    call dm_gwhite
.keep:
    mov al, [stik_fy]
    and al, 1
    mov [dm_gpar], al
    jmp .x
.take:
    mov [dm_gsx], ax
    mov [dm_gsy], bx
    push es
    push ds
    pop es
    mov di, dm_gsv
    call OSAPI_GFX_SAVE
    jc .sv
    test byte [dm_dbpp], 8 | 16
    jz .sv
    mov bx, [dm_gsx]
    and bx, 7
    lea si, [dm_gsv + bx]
    mov dx, 8
    cmp byte [dm_dbpp], dl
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
    mov di, dm_gsv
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
    mov al, [dm_dbpp]
    mov ah, 1
    cmp al, 1
    jbe .pn
    mov ah, 4
.pn:
    cmp ah, [dm_np]
    je .ok
    call dm_gwhite
    jmp short .keep
.ok:
    mov cx, [dm_gsx]
    not cl
    and cl, 7
    mov ax, [dm_gsx]
    add ax, [dm_gsy]
    and al, 1
    mov [dm_gq], al
    mov si, dm_gsv
    mov di, dm_gnd
    mov dl, [dm_np]
.pl:
    mov al, [si]
    shr al, cl
    and al, 1
    mov ah, [si+1]
    shr ah, cl
    and ah, 1
    xor bx, bx
    cmp byte [dm_gq], 0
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
    mov byte [dm_gok], 1
    jmp .keep
.ix:
    mov ax, [si]                ; not LODSB: caller steps SI
    cmp byte [dm_dbpp], 8
    je .ixd
    push cx
    push di
    mov di, dm_rgb565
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
dm_gcand:   dw 0, 0, 1, 0, 0, 1, 1, 1
dm_rgb565:  dw 0x0000, 0x0015, 0x0540, 0x0555, 0xA800, 0xA815, 0xAAA0, 0xAD55
            dw 0x52AA, 0x52BF, 0x57EA, 0x57FF, 0xFAAA, 0xFABF, 0xFFEA, 0xFFFF

; =============================================================================
; dm_pcard - STIK_PAINTCARD callback (AL = card 0, BX..DX = damaged card rows)
; =============================================================================
dm_pcard:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov [dm_r0], bx
    mov [dm_r1], dx
    mov ax, KERNEL_SEG
    mov es, ax
    call dm_mode
    call dm_probe
    jc .white
    call dm_gsample
    jmp short .gnd
.white:
    call dm_gwhite
.gnd:
    ; Widen [stik_dmg] X range to card-local whole bytes [dm_cx0..dm_cx1]
    mov ax, [stik_dmg]
    mov cx, [stik_dmg+4]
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
    cmp cx, DM_W - 1
    jle .c1
    mov cx, DM_W - 1
.c1:
    mov [dm_cx0], ax
    mov [dm_cx1], cx
    cmp ax, cx
    jg .done
    ; Loop slabs of up to DM_SLAB rows over [dm_r0..dm_r1]
    mov ax, [dm_r0]
.slab:
    cmp ax, [dm_r1]
    jg .done
    mov [dm_y0], ax
    mov bx, [dm_r1]
    sub bx, ax
    inc bx
    cmp bx, DM_SLAB
    jbe .sh_ok
    mov bx, DM_SLAB
.sh_ok:
    mov [dm_sh], bx
    mov cx, ax
    add cx, bx
    dec cx
    mov [dm_y1], cx
    ; plane step = dm_sh * DM_STRIDE (24 = 8 + 16)
    mov dx, bx
    shl dx, 1
    shl dx, 1
    shl dx, 1
    mov cx, dx
    shl dx, 1
    add dx, cx
    mov [dm_ps], dx
    call dm_compose_slab
    ; Blit slab columns [dm_cx0..dm_cx1]
    push ax
    push es
    push ds
    pop es
    mov si, [dm_cx0]
    mov ax, [stik_fx]
    add ax, si
    mov bx, [stik_cy]
    add bx, [dm_y0]
    mov cx, [dm_cx1]
    sub cx, si
    inc cx
    mov dx, [dm_sh]
    shr si, 1
    shr si, 1
    shr si, 1
    add si, dm_band
    mov bp, DM_STRIDE
    cmp byte [dm_np], 1
    je .b1
    mov di, [dm_ps]
    or di, 4000h                ; walk armed clip
    call OSAPI_GFX_BLITP
    jmp short .bnext
.b1:
    call OSAPI_GFX_BLIT1
.bnext:
    pop es
    pop ax
    add ax, [dm_sh]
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
; dm_compose_slab - compose Mixer card layers touching [dm_y0..dm_y1]
; =============================================================================
dm_compose_slab:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call dm_draw_body_slab
    cmp word [dm_mask], 0
    jne .live
    call dm_draw_unavail_slab
    jmp short .x
.live:
    call dm_is_compact
    jnz .compact
    ; --- Full 3-row layout + bottom buttons ---
    xor si, si
.sloop:
    mov ax, si
    call dm_draw_fslider_slab
    inc si
    cmp si, 3
    jb .sloop
    call dm_draw_fbtns_slab
    jmp short .x
.compact:
    call dm_draw_compact_slab
.x:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- 1. Bevelled hardware chassis with 1px rounded corners (zero overdraw) ---
dm_draw_body_slab:
    mov dx, [dm_ch]
    dec dx                      ; DX = bottom row
    ; Inner body fill (inside 2px border+bevel ring)
    mov al, LC_BODY
    call dm_ink
    mov ax, 2
    mov bx, 2
    mov cx, DM_W - 3
    push dx
    sub dx, 2
    call dm_rect
    pop dx
    ; Inner top/left 1px highlight bevel (x=1, y=1)
    mov al, LC_BHI
    call dm_ink
    mov ax, 2
    mov cx, DM_W - 3
    push dx
    mov dx, 1
    call dm_span
    pop dx
    mov ax, 1
    mov cx, 1
    mov bx, 2
    push dx
    sub dx, 2
    call dm_rect
    pop dx
    ; Inner bottom/right 1px shadow bevel (x=DM_W-2, y=dm_ch-2)
    mov al, LC_BSH
    call dm_ink
    mov ax, 2
    mov cx, DM_W - 3
    push dx
    dec dx
    call dm_span
    pop dx
    mov ax, DM_W - 2
    mov cx, ax
    mov bx, 2
    push dx
    sub dx, 2
    call dm_rect
    pop dx
    ; Outer 1px black frame (inset 2px for rounded corners)
    mov al, LC_BLK
    call dm_ink
    mov ax, 2
    mov cx, DM_W - 3
    push dx
    xor dx, dx
    call dm_span                ; top border
    pop dx
    call dm_span                ; bottom border
    mov ax, 0
    mov cx, 0
    mov bx, 2
    push dx
    sub dx, 2
    call dm_rect                ; left border
    mov ax, DM_W - 1
    mov cx, ax
    call dm_rect                ; right border
    pop dx
    ; 4 corner border pixels at y=1 and y=dm_ch-2, x=1 and DM_W-2
    push dx
    mov dx, 1
    mov ax, 1
    mov cx, 1
    call dm_span
    mov ax, DM_W - 2
    mov cx, ax
    call dm_span
    pop dx
    push dx
    dec dx
    mov ax, 1
    mov cx, 1
    call dm_span
    mov ax, DM_W - 2
    mov cx, ax
    call dm_span
    pop dx
    ; Desktop ground in the 4 rounded corners (2px on outer row, 1px on next)
    call dm_ground
    push dx
    xor dx, dx
    xor ax, ax
    mov cx, 1
    call dm_span
    mov ax, DM_W - 2
    mov cx, DM_W - 1
    call dm_span
    inc dx
    xor ax, ax
    xor cx, cx
    call dm_span
    mov ax, DM_W - 1
    mov cx, ax
    call dm_span
    pop dx
    xor ax, ax
    mov cx, 1
    call dm_span
    mov ax, DM_W - 2
    mov cx, DM_W - 1
    call dm_span
    dec dx
    xor ax, ax
    xor cx, cx
    call dm_span
    mov ax, DM_W - 1
    mov cx, ax
    call dm_span
    ret

; --- 2. Unavailable state (no SOUND.DRV mixer found) -------------------------
dm_draw_unavail_slab:
    call dm_is_compact
    jnz .cmp
    ; Full: centered message + disabled bottom buttons
    mov si, [dm_lp]
    mov al, [si + DL_ROW0Y]
    xor ah, ah
    mov dx, ax
    add dx, 14
    mov al, LC_BLK
    call dm_ink
    mov si, dm_s_nomix
    call dm_caps_w
    mov cx, DM_W
    sub cx, ax
    shr cx, 1
    mov ax, cx
    call dm_caps_str
    add dx, 14
    mov al, LC_BSH              ; a hint, not a control: solid on 1bpp
    call dm_ink
    mov si, dm_s_loadsnd
    call dm_caps_w
    mov cx, DM_W
    sub cx, ax
    shr cx, 1
    mov ax, cx
    call dm_caps_str
    call dm_draw_fbtns_slab
    ret
.cmp:
    mov dx, [dm_ch]
    sub dx, 7
    shr dx, 1
    mov al, LC_BLK
    call dm_ink
    mov si, dm_s_nomix
    call dm_caps_w
    mov cx, DM_W
    sub cx, ax
    shr cx, 1
    mov ax, cx
    call dm_caps_str
    ret
dm_s_nomix:   db 'NO SOUND MIXER', 0
dm_s_loadsnd: db 'LOAD SOUND.DRV', 0

; --- 3. Full slider row AL (0..2) --------------------------------------------
dm_draw_fslider_slab:
    push ax
    push bx
    push cx
    push dx
    push si
    mov di, ax                  ; DI = slot 0..2
    mov si, [dm_lp]
    mov al, [si + DL_RPITCH]
    mov cx, di
    mul cl
    add al, [si + DL_ROW0Y]
    xor ah, ah
    mov bx, ax                  ; BX = row top Y
    mov al, [si + DL_ROWH]
    xor ah, ah
    mov dx, bx
    add dx, ax
    dec dx                      ; DX = row bottom Y
    cmp [dm_y0], dx
    jg .ret
    cmp [dm_y1], bx
    jl .ret
    ; Label on left (x = 8..42) if columns reach x <= 42
    cmp word [dm_cx0], 42
    jg .track
    push bx
    push dx
    sub dx, bx
    sub dx, 6
    shr dx, 1
    add dx, bx                  ; text Y
    mov al, LC_BLK
    call dm_ink
    mov ax, di
    call dm_slot_lbl            ; DS:SI = label
    mov ax, 8
    call dm_caps_str
    mov ax, di
    cmp al, [dm_sel]
    jne .nofoc
    mov al, 3                   ; keyboard focus: a wedge at x = 3..5
    mov bx, dm_wedge
    mov cl, 5
    inc dx                      ; text rows 1..5
    call dm_mblk
.nofoc:
    pop dx
    pop bx
.track:
    ; Track & thumb (x = 48..159)
    cmp word [dm_cx1], 48
    jl .pct
    cmp word [dm_cx0], 159
    jg .pct
    mov al, [dm_lvl + di]
    mov cx, DM_F_TX0
    mov bp, DM_F_TX1
    call dm_draw_slider
.pct:
    ; Percentage right-aligned to DM_PCT_RIGHT (x = 160..183)
    cmp word [dm_cx1], 160
    jl .ret
    mov al, [dm_lvl + di]
    call dm_draw_pct
.ret:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- 4. Full bottom buttons ([Mute] & [Mixer ^]) -----------------------------
dm_draw_fbtns_slab:
    mov si, [dm_lp]
    mov bl, [si + DL_BTNY]
    xor bh, bh
    mov al, [si + DL_BTNH]
    xor ah, ah
    mov dx, bx
    add dx, ax
    dec dx
    cmp [dm_y0], dx
    jg .ret
    cmp [dm_y1], bx
    jl .ret
    ; Mute button (x = 8..71)
    cmp word [dm_cx0], 71
    jg .mixbtn
    mov ax, 8
    mov cx, 71
    call dm_draw_mutebtn
.mixbtn:
    ; Mixer button (x = 110..183)
    cmp word [dm_cx1], 110
    jl .ret
    mov ax, 110
    mov cx, 183
    mov byte [dm_bid], DM_H_MIXER
    mov si, dm_s_mixer
    mov di, 0                   ; style 0 = normal button (disabled if no mixer)
    cmp word [dm_mask], 0
    jne .mgo
    mov di, 2                   ; style 2 = disabled
.mgo:
    call dm_draw_btn_rect
.ret:
    ret

; --- 5. Compact single-row layout (MASTER + [M] + track + pct) ---------------
dm_draw_compact_slab:
    mov si, [dm_lp]
    mov bl, [si + DL_CROWY]
    xor bh, bh
    mov al, [si + DL_ROWH]
    xor ah, ah
    mov dx, bx
    add dx, ax
    dec dx
    cmp [dm_y0], dx
    jg .ret
    cmp [dm_y1], bx
    jl .ret
    ; MASTER label (x = 8..42)
    cmp word [dm_cx0], 42
    jg .mbtn
    push bx
    push dx
    sub dx, bx
    sub dx, 6
    shr dx, 1
    add dx, bx
    mov al, LC_BLK
    call dm_ink
    mov ax, 8
    mov si, dm_s_master
    call dm_caps_str
    pop dx
    pop bx
.mbtn:
    ; [M] button (x = 47..63, vertically centered)
    cmp word [dm_cx1], 47
    jl .track
    cmp word [dm_cx0], 63
    jg .track
    push bx
    push dx
    mov si, [dm_lp]
    mov al, [si + DL_CMBTNH]
    xor ah, ah
    sub dx, bx
    inc dx
    sub dx, ax
    shr dx, 1
    add bx, dx                  ; button top Y
    mov dx, bx
    add dx, ax
    dec dx                      ; button bottom Y
    mov ax, 47
    mov cx, 63
    call dm_draw_mutebtn
    pop dx
    pop bx
.track:
    ; Track & thumb (x = 69..153)
    cmp word [dm_cx1], 69
    jl .pct
    cmp word [dm_cx0], 153
    jg .pct
    mov al, [dm_lvl + 0]
    mov cx, DM_C_TX0
    mov bp, DM_C_TX1
    call dm_draw_slider
.pct:
    cmp word [dm_cx1], 160
    jl .ret
    mov al, [dm_lvl + 0]
    call dm_draw_pct
.ret:
    ret

; dm_draw_mutebtn - draw Mute / Muted / [M] button at AX..CX, BX..DX.
dm_draw_mutebtn:
    mov byte [dm_bid], DM_H_MUTE
    mov si, dm_s_m
    call dm_is_compact
    jnz .lbl_ok
    mov si, dm_s_mute
    test byte [KAP + DMP_FLAGS], DMF_MUTED
    jz .lbl_ok
    mov si, dm_s_muted
.lbl_ok:
    xor di, di                  ; normal
    cmp word [dm_mask], 0
    jne .chk_mute
    mov di, 2                   ; disabled
    jmp short .go
.chk_mute:
    test byte [KAP + DMP_FLAGS], DMF_MUTED
    jz .go
    mov di, 1                   ; active red / inverted
.go:
    jmp dm_draw_btn_rect

; dm_draw_slider - draw horizontal slider rail, 5 tick marks, and 9px ridged
; thumb at BX..DX (row top..bottom), track center CX..BP, level AL (0..100).
; Preserves BX, DX.
dm_draw_slider:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    ; Save AL = level, compute Y midpoint = (bx + dx) >> 1
    mov [dm_sl_lvl], al
    mov [dm_sl_x0], cx
    mov [dm_sl_x1], bp
    mov di, bx
    add di, dx
    shr di, 1                   ; DI = track Y
    ; 5 vertical tick marks (end caps taller: y-3..y+3 on TALL, y-2..y+2 on MID/CGA)
    mov al, LC_BLK
    call dm_ink
    mov si, 2
    mov cx, [dm_lp]
    push bx
    mov bx, cx
    cmp byte [bx + DL_THUMBH], 13
    pop bx
    jb .end_ok
    inc si                      ; TALL: 3 px above/below
.end_ok:
    ; End caps at x0 and x1
    push bx
    push dx
    mov bx, di
    sub bx, si
    mov dx, di
    add dx, si
    mov ax, [dm_sl_x0]
    mov cx, ax
    call dm_rect
    mov ax, [dm_sl_x1]
    mov cx, ax
    call dm_rect
    ; 3 inner quarter ticks at 25%, 50%, 75% (2 px above/below)
    mov bx, di
    sub bx, 2
    mov dx, di
    add dx, 2
    mov ax, [dm_sl_x1]
    sub ax, [dm_sl_x0]
    shr ax, 1                   ; half span
    mov si, ax
    shr si, 1                   ; quarter span
    mov ax, [dm_sl_x0]
    add ax, si                  ; 25%
    mov cx, ax
    call dm_rect
    add ax, si                  ; 50%
    mov cx, ax
    call dm_rect
    add ax, si                  ; 75%
    mov cx, ax
    call dm_rect
    pop dx
    pop bx
    ; Horizontal rail: black top line at DI, highlight bottom line at DI+1
    mov ax, [dm_sl_x0]
    mov cx, [dm_sl_x1]
    push dx
    mov dx, di
    call dm_span
    mov al, LC_TRKHI
    call dm_ink
    mov ax, [dm_sl_x0]
    mov cx, [dm_sl_x1]
    inc dx
    call dm_span
    pop dx
    ; Thumb center X = x0 + (lvl * span + 50) / 100
    mov al, [dm_sl_lvl]
    xor ah, ah
    mov cx, [dm_sl_x1]
    sub cx, [dm_sl_x0]
    push dx
    mul cx
    add ax, 50
    mov cx, 100
    div cx
    pop dx
    add ax, [dm_sl_x0]          ; AX = thumb center X
    sub ax, 4                   ; AX = thumb left (9 px wide: ax..ax+8)
    mov cx, ax
    add cx, 8                   ; CX = thumb right
    ; Thumb vertical bounds: centered on track_y DI with DL_THUMBH
    mov si, [dm_lp]
    mov bl, [si + DL_THUMBH]
    xor bh, bh                  ; BX = thumb height
    mov si, bx
    shr si, 1
    mov dx, di
    sub dx, si                  ; top = track_y - th/2
    push dx
    add dx, bx
    dec dx                      ; bottom = top + th - 1
    pop bx                      ; BX = top, DX = bottom
    ; Draw 9px bevelled thumb with 2 dark grip ridges (zero overdraw!)
    push ax
    mov al, LC_BLK
    call dm_ink
    pop ax
    push dx
    mov dx, bx
    call dm_span                ; top border
    pop dx
    call dm_span                ; bottom border
    push bx
    push dx
    inc bx
    dec dx
    push cx
    mov cx, ax
    call dm_rect                ; left border
    pop cx
    push ax
    mov ax, cx
    call dm_rect                ; right border
    pop ax
    ; Inner ring (ax+1..cx-1, bx..dx)
    inc ax
    dec cx
    ; Top/left highlight
    push ax
    mov al, LC_BHI
    call dm_ink
    pop ax
    push dx
    mov dx, bx
    call dm_span
    pop dx
    push cx
    mov cx, ax
    call dm_rect
    pop cx
    ; Bottom/right shadow
    push ax
    mov al, LC_BSH
    call dm_ink
    pop ax
    call dm_span
    push ax
    mov ax, cx
    call dm_rect
    pop ax
    ; Inner face (ax+1..cx-1, bx+1..dx-1)
    inc ax
    dec cx
    inc bx
    dec dx
    push ax
    mov al, LC_THM
    call dm_ink
    pop ax
    call dm_rect
    ; 2 vertical dark grip ridges at ax+1 and ax+3 (bx+1..dx-1)
    inc bx
    dec dx
    push ax
    mov al, LC_BLK
    call dm_ink
    pop ax
    inc ax
    mov cx, ax
    call dm_rect
    add ax, 2
    mov cx, ax
    call dm_rect
    pop dx
    pop bx
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_draw_pct - draw right-aligned percentage AL (0..100) ending at DM_PCT_RIGHT-1
; vertically centered inside row BX..DX. Preserves all registers.
dm_draw_pct:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov di, dm_pbuf
    cmp al, 100
    jb .lt100
    mov byte [di], '1'
    mov byte [di+1], '0'
    mov byte [di+2], '0'
    mov byte [di+3], '%'
    mov byte [di+4], 0
    jmp short .draw
.lt100:
    aam                         ; AH = tens, AL = ones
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
    add dx, bx                  ; text Y
    mov al, LC_BLK
    call dm_ink
    mov si, dm_pbuf
    call dm_caps_w
    mov cx, DM_PCT_RIGHT
    sub cx, ax
    mov ax, cx
    call dm_caps_str
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_draw_btn_rect - draw 3D bevelled button AX..CX, BX..DX, label DS:SI,
; style DI (0=normal, 1=active mute, 2=disabled), hit ID in [dm_bid].
dm_draw_btn_rect:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov byte [dm_bprs], 0
    cmp di, 2
    je .not_p
    push ax
    mov al, [dm_bid]
    cmp al, [dm_press]
    pop ax
    jne .not_p
    mov byte [dm_bprs], 1
.not_p:
    ; Pick (face, hi, sh, text_ink)
    cmp di, 1
    je .st_mute
    cmp di, 2
    je .st_dis
    mov byte [dm_bf], LC_BTN
    mov byte [dm_bh], LC_BHI
    mov byte [dm_bs], LC_BSH
    mov byte [dm_bi], LC_BLK
    jmp short .draw
.st_mute:
    mov byte [dm_bf], LC_MUTE
    mov byte [dm_bh], LC_WHT
    mov byte [dm_bs], LC_MUTES
    mov byte [dm_bi], LC_MUTET
    jmp short .draw
.st_dis:
    mov byte [dm_bf], LC_BTN
    mov byte [dm_bh], LC_BHI
    mov byte [dm_bs], LC_DIS
    mov byte [dm_bi], LC_DIS
    push ax
    mov al, LC_DIS              ; the frame greys with the caption (SPEC.md 47)
    jmp short .frame
.draw:
    ; Outer 1px black frame (4 sides)
    push ax
    mov al, LC_BLK
.frame:
    call dm_ink
    pop ax
    push dx
    mov dx, bx
    call dm_span
    pop dx
    call dm_span
    push bx
    push dx
    inc bx
    dec dx
    push cx
    mov cx, ax
    call dm_rect
    pop cx
    push ax
    mov ax, cx
    call dm_rect
    pop ax
    pop dx
    pop bx
    ; Inner rect (ax+1..cx-1, bx+1..dx-1)
    inc ax
    dec cx
    inc bx
    dec dx
    ; Inner face inside bevel ring
    push ax
    mov al, [dm_bf]
    call dm_ink
    pop ax
    push ax
    push bx
    push cx
    push dx
    inc ax
    dec cx
    inc bx
    dec dx
    call dm_rect
    pop dx
    pop cx
    pop bx
    pop ax
    ; Bevel ring (raised or pressed)
    cmp byte [dm_bprs], 0
    jne .bevel_p
    push ax
    mov al, [dm_bh]
    call dm_ink
    pop ax
    push dx
    mov dx, bx
    call dm_span
    pop dx
    push cx
    mov cx, ax
    call dm_rect
    pop cx
    push ax
    mov al, [dm_bs]
    call dm_ink
    pop ax
    call dm_span
    push ax
    mov ax, cx
    call dm_rect
    pop ax
    jmp short .cap
.bevel_p:
    push ax
    mov al, LC_BLK
    call dm_ink
    pop ax
    push dx
    mov dx, bx
    call dm_span
    pop dx
    push cx
    mov cx, ax
    call dm_rect
    pop cx
    push ax
    mov al, [dm_bh]
    call dm_ink
    pop ax
    call dm_span
    push ax
    mov ax, cx
    call dm_rect
    pop ax
.cap:
    push ax
    call dm_caps_w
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
    cmp byte [dm_bprs], 0
    je .cgo
    inc ax
    inc dx
.cgo:
    push ax
    mov al, [dm_bi]
    call dm_ink
    pop ax
    call dm_caps_str
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_slot_lbl - slot AX (0..2) -> DS:SI NUL label. Preserves all else.
dm_slot_lbl:
    or ax, ax
    jz .m
    cmp ax, 1
    je .w
    push bx
    mov bl, [dm_chan + 2]
    mov si, dm_s_fm
    cmp bl, 3
    je .ch3
    cmp bl, 4
    je .ch4
    cmp bl, 9
    je .ch9
    pop bx
    ret
.ch3:
    mov si, dm_s_cd
    pop bx
    ret
.ch4:
    mov si, dm_s_line
    pop bx
    ret
.ch9:
    mov si, dm_s_aux
    pop bx
    ret
.m:
    mov si, dm_s_master
    ret
.w:
    mov si, dm_s_wave
    ret

dm_s_master: db 'MASTER', 0
dm_s_wave:   db 'WAVE', 0
dm_s_fm:     db 'FM', 0
dm_s_cd:     db 'CD', 0
dm_s_line:   db 'LINE', 0
dm_s_aux:    db 'AUX B', 0
dm_s_mute:   db 'MUTE', 0
dm_s_muted:  db 'MUTED', 0
dm_s_m:      db 'M', 0
dm_s_mixer:  db 'MIXER ^', 0

; =============================================================================
; Targeted incremental redraws (only damaged rows + columns!)
; =============================================================================

; dm_rrowsx - redraw card-local columns AX..CX of rows BX..DX (inclusive)
dm_rrowsx:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov si, KERNEL_SEG
    mov es, si
    mov si, [dm_win]
    test byte [es:si + W_FLAGS], 2
    jz .x
    test byte [stik_fl], STIK_F_QUIT
    jnz .x
    mov di, dx
    push bx
    push cx
    push ax
    call stik_org               ; AX = fx, DX = fy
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

; dm_rall - redraw entire card
dm_rall:
    push ax
    push bx
    push cx
    push dx
    xor ax, ax
    xor bx, bx
    mov cx, DM_W - 1
    mov dx, [dm_ch]
    dec dx
    call dm_rrowsx
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_draw_row - redraw ONLY slider track + pct of slot AL (0..2) in 1 blit!
dm_draw_row:
    push ax
    push bx
    push cx
    push dx
    push si
    mov si, [dm_lp]
    call dm_is_compact
    jnz .cmp
    xor ah, ah
    mov cl, [si + DL_RPITCH]
    mul cl
    add al, [si + DL_ROW0Y]
    xor ah, ah
    mov bx, ax
    mov dl, [si + DL_ROWH]
    xor dh, dh
    add dx, bx
    dec dx
    mov ax, 48
    mov cx, 183
    call dm_rrowsx
    jmp short .x
.cmp:
    or al, al
    jnz .x
    mov bl, [si + DL_CROWY]
    xor bh, bh
    mov dl, [si + DL_ROWH]
    xor dh, dh
    add dx, bx
    dec dx
    mov ax, 69
    mov cx, 183
    call dm_rrowsx
.x:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_focus - focus slider slot AL (0..2). On a live Full card a change
; redraws ONLY the wedge + label columns of the three rows, which is the 2
; narrow blits the old and new rows would cost apart. Preserves all registers.
dm_focus:
    push ax
    push bx
    push cx
    push dx
    cmp al, [dm_sel]
    mov [dm_sel], al
    je .x
    cmp word [dm_mask], 0
    je .x
    call dm_is_compact
    jnz .x
    mov bx, [dm_lp]
    mov dl, [bx + DL_BTNY]
    mov bl, [bx + DL_ROW0Y]
    xor bh, bh
    xor dh, dh
    dec dx                      ; rows ROW0Y .. BTNY-1
    xor ax, ax
    mov cx, 42
    call dm_rrowsx
.x:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_draw_btn - redraw ONLY button AL (DM_H_MUTE or DM_H_MIXER) in 1 blit!
dm_draw_btn:
    push ax
    push bx
    push cx
    push dx
    push si
    mov si, [dm_lp]
    call dm_is_compact
    jnz .cmp
    mov bl, [si + DL_BTNY]
    xor bh, bh
    mov dl, [si + DL_BTNH]
    xor dh, dh
    add dx, bx
    dec dx
    cmp al, DM_H_MUTE
    jne .mix
    mov ax, 8
    mov cx, 71
    call dm_rrowsx
    jmp short .x
.mix:
    cmp al, DM_H_MIXER
    jne .x
    mov ax, 110
    mov cx, 183
    call dm_rrowsx
    jmp short .x
.cmp:
    cmp al, DM_H_MUTE
    jne .x
    mov bl, [si + DL_CROWY]
    xor bh, bh
    mov dl, [si + DL_ROWH]
    xor dh, dh
    add dx, bx
    dec dx
    mov ax, 47
    mov cx, 63
    call dm_rrowsx
.x:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_draw_mute_and_master - redraw Mute button + Master slider together.
; On Compact, [M] + track + pct are contiguous -> ONE single blit!
dm_draw_mute_and_master:
    push ax
    push bx
    push cx
    push dx
    push si
    call dm_is_compact
    jnz .cmp
    xor al, al
    call dm_draw_row
    mov al, DM_H_MUTE
    call dm_draw_btn
    jmp short .x
.cmp:
    mov si, [dm_lp]
    mov bl, [si + DL_CROWY]
    xor bh, bh
    mov dl, [si + DL_ROWH]
    xor dh, dh
    add dx, bx
    dec dx
    mov ax, 47
    mov cx, 183
    call dm_rrowsx
.x:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Hit testing & coordinate mapping
; =============================================================================

; dm_hit - hit-test card-local (CX=x, DX=y) -> AL = DM_H_*
dm_hit:
    push bx
    push cx
    push dx
    push si
    mov si, [dm_lp]
    call dm_is_compact
    jnz .cmp
    ; Full: check bottom buttons first
    mov bl, [si + DL_BTNY]
    xor bh, bh
    cmp dx, bx
    jl .sliders
    mov al, [si + DL_BTNH]
    xor ah, ah
    add ax, bx
    cmp dx, ax
    jge .none
    cmp cx, 8
    jl .none
    cmp cx, 71
    jle .h_mute
    cmp cx, 110
    jl .none
    cmp cx, 183
    jle .h_mix
    jmp short .none
.h_mute:
    mov al, DM_H_MUTE
    jmp short .x
.h_mix:
    mov al, DM_H_MIXER
    jmp short .x
.sliders:
    mov bl, [si + DL_ROW0Y]
    xor bh, bh
    sub dx, bx
    jl .none
    mov ax, dx
    mov bl, [si + DL_RPITCH]
    div bl                      ; AL = row 0..2, AH = offset in pitch
    cmp al, 3
    jae .none
    cmp ah, [si + DL_ROWH]
    jae .none
    cmp cx, DM_F_THIT0
    jl .none
    cmp cx, DM_F_THIT1
    jg .none
    jmp short .x
.cmp:
    mov bl, [si + DL_CROWY]
    xor bh, bh
    cmp dx, bx
    jl .none
    mov al, [si + DL_ROWH]
    xor ah, ah
    add ax, bx
    cmp dx, ax
    jge .none
    cmp cx, 47
    jl .none
    cmp cx, 63
    jle .h_mute
    cmp cx, DM_C_THIT0
    jl .none
    cmp cx, DM_C_THIT1
    jg .none
    xor al, al                  ; DM_H_SL0
    jmp short .x
.none:
    mov al, DM_H_NONE
.x:
    pop si
    pop dx
    pop cx
    pop bx
    ret

; dm_hit_x - map card-local CX to percentage AL (0..100) for active layout.
; Preserves BX, CX, DX, SI.
dm_hit_x:
    push bx
    push cx
    push dx
    call dm_is_compact
    jnz .cmp
    sub cx, DM_F_TX0
    jns .f0
    xor cx, cx
.f0:
    cmp cx, DM_F_TX1 - DM_F_TX0
    jbe .f1
    mov cx, DM_F_TX1 - DM_F_TX0
.f1:
    mov al, cl
    jmp short .x
.cmp:
    sub cx, DM_C_TX0
    jns .c0
    xor cx, cx
.c0:
    cmp cx, DM_C_TX1 - DM_C_TX0
    jbe .c1
    mov cx, DM_C_TX1 - DM_C_TX0
.c1:
    mov ax, cx
    mov bx, 100
    mul bx
    add ax, (DM_C_TX1 - DM_C_TX0) / 2
    mov bx, DM_C_TX1 - DM_C_TX0
    div bx
.x:
    pop dx
    pop cx
    pop bx
    ret
