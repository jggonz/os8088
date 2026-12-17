; =============================================================================
; os8088 - apps/deskcalc/kadraw.inc
;
; Desk Calculator skeuomorphic composer, layouts, incremental redraws and
; hit-testing (SPEC.md 110.16.1-2).
;
; EVERY PIXEL IS COMPOSED ONCE into ka_band (3,200 bytes: 4 planes x 20 bytes
; x 40 rows on colour displays, 1 plane on 1bpp displays) and put on the glass
; in ONE OSAPI_GFX_BLITP (DI bit 14 = walk clip) or ONE OSAPI_GFX_BLIT1.
; Desktop margins beside the narrower paper tape and the body's rounded corners
; sample the desktop ground off the include's left ground column (ka_gsample,
; supporting 4bpp planar and VESA 8bpp/16bpp packed displays).
; =============================================================================

KA_TAPE_X1  equ 12              ; paper tape left/right (136 px wide)
KA_TAPE_X2  equ 147

; --- Hit target IDs (returned by ka_hit) -------------------------------------
KA_H_NONE    equ 0xFF           ; bezel / drag area
KA_H_KEY0    equ 0              ; 0..19: main 4x5 keypad buttons
KA_H_HEX0    equ 20             ; 20..25: HEX A..F buttons
KA_H_MODE    equ 26             ; [DEC]/[HEX] bezel pill
KA_H_TAPEBTN equ 27             ; [TAPE] bezel pill
KA_H_TAPE0   equ 28             ; 28..31: visible tape rows (0 = top visible)

; --- Logical colours (VGA c1, VGA c2, 1bpp mono pattern) ---------------------
KAM_BLK     equ 0
KAM_WHT     equ 1
KAM_50      equ 2               ; 50% checkerboard
KAM_LITE    equ 3               ; 75% white
KAM_DARK    equ 4               ; 25% white
%macro KALC 4
%1 equ ($ - ka_lc) / 3
    db %2, %3, %4
%endmacro
ka_lc:
    KALC LC_BLK,   CBLACK,   CBLACK,   KAM_BLK   ; outer borders, shadows, 1bpp ink
    KALC LC_WHT,   CWHITE,   CWHITE,   KAM_WHT   ; highlights, paper tape, digit caps
    KALC LC_BODY,  CDGRAY,   CDGRAY,   KAM_50    ; charcoal plastic housing
    KALC LC_BHI,   CLGRAY,   CLGRAY,   KAM_WHT   ; housing top-left bevel
    KALC LC_SOLAR, CBROWN,   CBLACK,   KAM_DARK  ; 4-cell solar panel glass
    KALC LC_LCDG,  CLGREEN,  CLGREEN,  KAM_WHT   ; Classic 80s sage-green LCD glass
    KALC LC_LCDSH, CGREEN,   CGREEN,   KAM_WHT   ; Classic LCD inner top shadow
    KALC LC_LCDI,  CBLACK,   CBLACK,   KAM_BLK   ; Classic LCD dark ink
    KALC LC_AMBG,  CBLACK,   CBLACK,   KAM_BLK   ; Amber LED smoked glass
    KALC LC_AMBS,  CDGRAY,   CBLACK,   KAM_BLK   ; Amber LED inner top shadow
    KALC LC_AMBI,  CYELLOW,  CLRED,    KAM_WHT   ; Amber LED glowing dither ink
    KALC LC_KOP,   CLGRAY,   CLGRAY,   KAM_WHT   ; operator key face
    KALC LC_KOSH,  CDGRAY,   CDGRAY,   KAM_BLK   ; operator key shadow
    KALC LC_KDSH,  CLGRAY,   CLGRAY,   KAM_BLK   ; digit key shadow (2px on 1bpp!)
    KALC LC_KCLR,  CLRED,    CLRED,    KAM_BLK   ; iconic orange-red C key
    KALC LC_KCSH,  CRED,     CRED,     KAM_BLK   ; C key shadow
    KALC LC_KEQ,   CCYAN,    CCYAN,    KAM_BLK   ; teal = key
    KALC LC_KEHI,  CLCYAN,   CLCYAN,   KAM_WHT   ; = key highlight
    KALC LC_KHEX,  CBLUE,    CBLUE,    KAM_BLK   ; graphite/blue A-F programmer key
    KALC LC_KHI2,  CLBLUE,   CLBLUE,   KAM_WHT   ; A-F key highlight
    KALC LC_PILL,  CBLACK,   CBLACK,   KAM_BLK   ; inactive bezel micro-switch
    KALC LC_PACT,  CGREEN,   CGREEN,   KAM_WHT   ; active bezel micro-switch
    KALC LC_PRULE, CLGRAY,   CLGRAY,   KAM_50    ; paper tape rule / margin
ka_mpat:    dw 00000h, 0FFFFh, 055AAh, 077FFh, 08800h

; =============================================================================
; Layout tables (TALL=0 VGA, MID=1 EGA/Herc, COMPACT=2 CGA)
; =============================================================================
ka_lays:
    STIK_LAYOUT 430, 56, 12, 240, 4       ; TALL (max 240 with HEX + Tape)
    STIK_LAYOUT 310, 36, 11, 194, 3       ; MID  (max 194 with HEX + Tape)
    STIK_LAYOUT 166, 16, 11, 146, 3       ; COMPACT (max 146 with HEX + Tape)

; Per-layout geometry records (16 bytes each, indexed by [stik_li] << 4):
KL_HDRH     equ 0               ; db header bezel height (16, 14, 11)
KL_LCDH     equ 1               ; db LCD well height (35, 30, 22)
KL_DIGOFF   equ 2               ; db digit Y offset inside LCD well (14, 12, 10)
KL_DIGH     equ 3               ; db 7-seg digit height (18, 14, 10)
KL_HEXH     equ 4               ; db HEX row total height (20, 17, 13)
KL_HEXKH    equ 5               ; db HEX keycap height (17, 15, 11)
KL_KPITCH   equ 6               ; db main key row pitch (22, 18, 14)
KL_KEYH     equ 7               ; db main keycap height (19, 16, 12)
KL_KGAP     equ 8               ; db gap above keypad (4, 3, 2)
KL_BOTP     equ 9               ; db bottom bezel padding (6, 5, 4)
KL_TAPEH    equ 10              ; db total paper tape height (49, 35, 24)
KL_TROWS    equ 11              ; db visible tape rows (4, 3, 2)
KL_TRH      equ 12              ; db tape row height (10, 9, 9)
KL_TY0      equ 13              ; db first tape row Y (6, 5, 4)
KL_DIGSET   equ 14              ; dw pointer to kcart_dt / kcart_dm / kcart_dc
ka_ltab:
    ; TALL (VGA): base = 16+35+4+5*22+6 = 171; +HEX 20=191; +Tape 49=220; both=240
    db 16, 35, 14, 18, 20, 17, 22, 19, 4, 6, 49, 4, 10, 6
    dw kcart_dt
    ; MID (EGA/Herc): base = 14+30+3+5*18+5 = 142; +HEX 17=159; +Tape 35=177; both=194
    db 14, 30, 12, 14, 17, 15, 18, 16, 3, 5, 35, 3, 9, 5
    dw kcart_dm
    ; COMPACT (CGA): base = 11+22+2+5*14+4 = 109; +HEX 13=122; +Tape 24=133; both=146
    db 11, 22, 10, 10, 13, 11, 14, 12, 2, 4, 24, 2, 9, 4
    dw kcart_dc

ka_ltag:    db 12, 11, 11       ; tag height per layout
ka_lgap:    db 4, 3, 3          ; gap under card
ka_lfy:     dw 56, 36, 16       ; default face y

; =============================================================================
; ka_sizeup - STIK_SIZEUP callback (SPEC.md 110.14.1): compute layout & card
; height from [stik_li] and [KAP + KAP_FLAGS] (HEX / Tape), fill ka_lay.
; =============================================================================
ka_sizeup:
    push ax
    push bx
    push cx
    push dx
    push si
    call ka_check_pay           ; validate / init payload defaults
    call ka_geom                ; compute ka_by, ka_ly, ka_hy, ka_ky, ka_ch
    mov word [stik_fw], KA_W
    mov byte [stik_np], 0
    mov byte [ka_lay + STIKL_N], 1
    mov bl, [stik_li]
    xor bh, bh
    mov al, [ka_ltag + bx]
    mov [ka_lay + STIKL_TAG], al
    mov al, [ka_lgap + bx]
    mov [ka_lay + STIKL_CARDS + 1], al
    shl bx, 1
    mov ax, [ka_lfy + bx]
    mov [ka_lay + STIKL_FY], ax
    mov ax, [ka_ch]
    mov [ka_lay + STIKL_CARDS], al
    mov word [stik_lay], ka_lay
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; ka_geom - compute card-local Y coordinates for current [stik_li] and flags
ka_geom:
    push ax
    push bx
    push cx
    push si
    mov bl, [stik_li]
    xor bh, bh
    mov cl, 4
    shl bx, cl
    lea si, [ka_ltab + bx]
    mov [ka_lp], si
    xor ax, ax
    test byte [KAP + KAP_FLAGS], KAF_TAPE
    jz .notape
    mov al, [si + KL_TAPEH]
.notape:
    mov [ka_by], ax             ; body top Y
    mov bl, [si + KL_HDRH]
    xor bh, bh
    add ax, bx
    mov [ka_ly], ax             ; LCD well top Y
    mov bl, [si + KL_LCDH]
    add ax, bx
    mov bl, [si + KL_KGAP]
    add ax, bx
    mov [ka_hy], ax             ; HEX row top Y (if shown)
    test byte [KAP + KAP_FLAGS], KAF_HEX
    jz .nohex
    mov bl, [si + KL_HEXH]
    add ax, bx
.nohex:
    mov [ka_ky], ax             ; main 4x5 keypad top Y
    mov bl, [si + KL_KPITCH]
    mov al, bl
    shl al, 1
    shl al, 1
    add al, bl                  ; 5 * pitch
    xor ah, ah
    add ax, [ka_ky]
    mov bl, [si + KL_BOTP]
    add ax, bx
    mov [ka_ch], ax             ; total card height
    pop si
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Low-level RAM band composer (1 or 4 planes, span-based, Desk Clock style)
; =============================================================================

; ka_ink - AL = LC_* logical colour -> fill [ka_pat] (8 bytes) & set [ka_pp]
ka_ink:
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
    add si, ka_lc
    mov word [ka_pp], ka_pat
    mov byte [ka_par], 0
    cmp byte [ka_np], 1
    je .mono
    mov dl, [si]
    mov dh, [si+1]
    mov bx, ka_pat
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
    mov ax, [ka_mpat + bx]
    mov [ka_pat], ax
.x:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; ka_ground - set pen to sampled desktop ground
ka_ground:
    push ax
    mov word [ka_pp], ka_gnd
    mov al, [ka_gpar]
    mov [ka_par], al
    pop ax
    ret

; ka_gwhite - fallback white ground pattern
ka_gwhite:
    push ax
    push cx
    push di
    push es
    push ds
    pop es
    mov di, ka_gnd
    mov ax, 0FFFFh
    mov cx, 4
    cld
    rep stosw
    mov byte [ka_gpar], 0
    pop es
    pop di
    pop cx
    pop ax
    ret

; ka_span - paint horizontal span AX..CX (inclusive, card-local X) at card-local
; row DX using current [ka_pp]/[ka_par] into ka_band: ka_rect's one-row case.
; Preserves all registers.
ka_span:
    push bx
    mov bx, dx
    call ka_rect
    pop bx
    ret

; ka_rect - fill inclusive card-local rect AX=x1, BX=y1, CX=x2, DX=y2 with
; current ink. Clips to slab [ka_y0..ka_y1] and the paint's columns
; [ka_cx0..ka_cx1] (whole bytes inside 0..KA_W-1: ka_pcard). The masks, the
; byte columns and the start are worked out ONCE and every row of every plane
; is a store loop (a 1-px vertical is 4 instructions a row): a call per row
; was ~0.5 ms on a 4.77 MHz XT, and a keypad row made ~400 of them.
; Preserves all registers.
ka_rect:
    cmp bx, [ka_y1]
    jg .ret
    cmp dx, [ka_y0]
    jl .ret
    cmp ax, cx
    jg .ret
    cmp cx, [ka_cx0]
    jl .ret
    cmp ax, [ka_cx1]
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
    pop es                      ; ES = DS for the middle's REP STOSB
    cld
    cmp bx, [ka_y0]
    jge .y0ok
    mov bx, [ka_y0]
.y0ok:
    cmp dx, [ka_y1]
    jle .y1ok
    mov dx, [ka_y1]
.y1ok:
    sub dx, bx
    jl .out                     ; y1 > y2: nothing
    inc dx
    mov [ka_sp_b0], dx          ; row count
    cmp ax, [ka_cx0]
    jge .x0ok
    mov ax, [ka_cx0]
.x0ok:
    cmp cx, [ka_cx1]
    jle .x1ok
    mov cx, [ka_cx1]
.x1ok:
    ; Pattern row parity of the first row: (y + [ka_par]) & 1
    mov dl, bl
    add dl, [ka_par]
    and dl, 1
    mov [ka_sp_par], dl
    ; BP -> first byte in plane 0: ka_band + (y - [ka_y0]) * KA_STRIDE + x1 >> 3
    sub bx, [ka_y0]
    shl bx, 1
    shl bx, 1                   ; *4
    mov bp, bx
    shl bx, 1
    shl bx, 1                   ; *16
    add bp, bx                  ; *20
    add bp, ka_band
    mov si, ax
    shr si, 1
    shr si, 1
    shr si, 1                   ; SI = b0
    add bp, si
    mov di, cx
    shr di, 1
    shr di, 1
    shr di, 1                   ; DI = b1
    ; Left mask (bits x1&7 .. 7), right mask (bits 0 .. x2&7)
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
    sub di, si                  ; DI = b1 - b0
    jnz .multi
    and ch, bl                  ; one byte: lm & rm
    mov cl, ch
    not ch                      ; CL = mask, CH = keep
    mov si, [ka_pp]
    mov al, [ka_np]
    mov [ka_sp_pl], al
.sp:
    mov dx, [si]                ; DL = even-parity byte, DH = odd
    test byte [ka_sp_par], 1
    jz .sp0
    xchg dl, dh
.sp0:
    mov di, bp
    mov bx, [ka_sp_b0]
.srow:
    mov al, dl
    and al, cl
    and [di], ch
    or [di], al
    add di, KA_STRIDE
    xchg dl, dh                 ; next row's parity
    dec bx
    jnz .srow
    add bp, [ka_ps]
    add si, 2
    dec byte [ka_sp_pl]
    jnz .sp
    jmp short .out
.multi:
    mov [ka_sp_lm], ch
    mov [ka_sp_rm], bl
    dec di
    mov [ka_sp_b1], di          ; whole middle bytes
    neg di
    add di, KA_STRIDE - 1       ; row advance from the last byte
    mov [ka_sp_adv], di
    mov si, [ka_pp]
    mov al, [ka_np]
    mov [ka_sp_pl], al
.mp:
    mov dx, [si]
    test byte [ka_sp_par], 1
    jz .mp0
    xchg dl, dh
.mp0:
    mov di, bp
    mov bx, [ka_sp_b0]
.mrow:
    mov al, [ka_sp_lm]
    mov ah, al
    not ah
    and [di], ah
    and al, dl
    or [di], al
    inc di
    mov cx, [ka_sp_b1]
    mov al, dl
    rep stosb
    mov al, [ka_sp_rm]
    mov ah, al
    not ah
    and [di], ah
    and al, dl
    or [di], al
    add di, [ka_sp_adv]
    xchg dl, dh
    dec bx
    jnz .mrow
    add bp, [ka_ps]
    add si, 2
    dec byte [ka_sp_pl]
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

; ka_mblk - stamp CL rows (at most KA_MBMAX) of ink masks from the table at BX
; - CH = its stride: 1 = a byte a row, bit 7 leftmost; 2 = a big-endian word,
; bit 15 leftmost - at card-local X = AX from row DX down, using current
; [ka_pp]/[ka_par]. Clips to the slab and to byte columns 0..KA_STRIDE-1.
; A digit or a glyph is ONE call: each row is split across its 3 bytes once
; (ka_mb), then every plane walks the rows - a call per row was ~0.5 ms.
; Preserves all registers.
ka_mblk:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov si, bx                  ; SI = mask table
    mov bl, ch
    xor bh, bh                  ; BX = stride
    xor ch, ch                  ; CX = rows
    mov di, [ka_y0]
    sub di, dx                  ; rows above the slab
    jle .top
    cmp di, cx
    jge .x
    sub cx, di
    add dx, di                  ; DX = [ka_y0]
    add si, di
    cmp bl, 1
    je .top
    add si, di
.top:
    mov di, [ka_y1]
    sub di, dx
    jl .x                       ; below the slab
    inc di                      ; rows left in it
    cmp cx, di
    jbe .rows
    mov cx, di
.rows:
    jcxz .x
    jmp short .go
.x:
    jmp .out
.go:
    mov [ka_mb_n], cx
    ; Pattern row parity of the first row: (y + [ka_par]) & 1
    mov cl, dl
    add cl, [ka_par]
    and cl, 1
    mov [ka_sp_par], cl
    ; BP -> ka_band + (y - [ka_y0]) * KA_STRIDE + b0
    sub dx, [ka_y0]
    shl dx, 1
    shl dx, 1                   ; *4
    mov bp, dx
    shl dx, 1
    shl dx, 1                   ; *16
    add bp, dx                  ; *20
    add bp, ka_band
    mov dx, ax
    sar dx, 1
    sar dx, 1
    sar dx, 1                   ; DX = b0
    add bp, dx
    ; Which of the 3 byte columns b0..b0+2 are inside the band
    mov di, ka_mb_k
    mov cx, 3
.kc:
    mov byte [di], 0
    cmp dx, 0
    jl .kn
    cmp dx, KA_STRIDE
    jge .kn
    mov byte [di], 0FFh
.kn:
    inc di
    inc dx
    loop .kc
    ; Split each row's mask across its 3 bytes, once for every plane
    mov cl, al
    and cl, 7                   ; CL = shift right 0..7
    mov ch, 8
    sub ch, cl                  ; CH = 8 - shift
    mov di, ka_mb
    push bp
    mov bp, [ka_mb_n]
.pre:
    mov ah, [si]
    xor al, al
    cmp bl, 1
    je .p1
    mov al, [si+1]
.p1:
    mov dl, al                  ; DL = the mask's low byte
    shr ax, cl                  ; AH = byte 0, AL = byte 1
    and ah, [ka_mb_k]
    and al, [ka_mb_k+1]
    mov [di], ah
    mov [di+1], al
    xor al, al
    or cl, cl
    jz .p2
    xchg cl, ch
    shl dl, cl                  ; byte 2 = low byte << (8 - shift)
    xchg cl, ch
    mov al, dl
.p2:
    and al, [ka_mb_k+2]
    mov [di+2], al
    add di, 3
    add si, bx
    dec bp
    jnz .pre
    pop bp
    ; Every plane: the rows, each byte's mask with this plane's pattern
    mov si, [ka_pp]
    mov al, [ka_np]
    mov [ka_sp_pl], al
.pl:
    mov dx, [si]                ; DL = even-parity byte, DH = odd
    test byte [ka_sp_par], 1
    jz .pl0
    xchg dl, dh
.pl0:
    mov di, bp
    mov bx, ka_mb
    mov cx, [ka_mb_n]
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
    mov al, [bx+2]
    or al, al
    jz .c3
    mov ah, al
    not ah
    and [di+2], ah
    and al, dl
    or [di+2], al
.c3:
    add bx, 3
    add di, KA_STRIDE
    xchg dl, dh                 ; next row's parity
    loop .row
    add bp, [ka_ps]
    add si, 2
    dec byte [ka_sp_pl]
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

; ka_caps_str - draw NUL-terminated 5x7 small-caps string DS:SI at card-local
; (AX = x, DX = y) using current ink, 6 px pitch. Preserves all registers.
ka_caps_str:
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
    cmp bl, KCART_CAPS_FIRST
    jb .adv
    cmp bl, KCART_CAPS_LAST
    ja .adv
    sub bl, KCART_CAPS_FIRST
    xor bh, bh
    mov bl, [kcart_caps_ix + bx]
    or bl, bl
    jz .adv
    dec bl
    ; glyph offset = bl * 7
    mov di, bx
    shl di, 1
    shl di, 1
    shl di, 1
    sub di, bx
    add di, kcart_caps
    mov bx, di
    mov cx, 0107h               ; 7 rows, a byte each
    call ka_mblk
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

; ka_caps_w - measure pixel width of NUL string DS:SI in 5x7 caps (6*n - 1, or 0)
; out: AX = pixel width; preserves all other registers
ka_caps_w:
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

; ka_draw_dig - draw 7-segment digit index AL (0..18) at card-local (BX=x, DX=y)
; using active layout's digit set ([ka_lp]->KL_DIGSET, KL_DIGH) and current ink.
ka_draw_dig:
    cmp al, KCART_D_BLANK
    je .ret
    push ax
    push bx
    push cx
    push dx
    push si
    mov si, [ka_lp]
    mov cl, [si + KL_DIGH]      ; CL = rows (18, 14, or 10)
    xor ch, ch
    mov si, [si + KL_DIGSET]    ; SI = base of digit bitmap table
    ; offset = AL * CL * 2
    push dx
    mul cl                      ; AX = AL * CL
    shl ax, 1
    add si, ax
    pop dx
    mov ax, bx                  ; AX = x
    mov bx, si
    mov ch, 2                   ; CL rows, a big-endian word each
    call ka_mblk
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret

; =============================================================================
; Display mode probe + desktop ground sampler (4bpp planar + VESA 8/16bpp)
; =============================================================================

; ka_mode - ask OSAPI_WM_DISPLAY + BLITP probe -> [ka_np] (1 or 4), [ka_dbpp]
ka_mode:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov byte [ka_np], 1
    mov bx, [ka_win]
    call OSAPI_WM_DISPLAY       ; DH = bpp (1, 4, 8, 16)
    mov [ka_dbpp], dh
    cmp dh, 1
    jbe .x
    mov si, [ka_win]
    call stik_org               ; AX = fx, DX = fy
    mov bx, dx
    mov cx, KA_W
    mov dx, [ka_ch]
    mov di, 0C000h              ; bit 15 = probe, bit 14 = walk armed clip
    call OSAPI_GFX_BLITP
    jc .x
    mov byte [ka_np], 4
.x:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; ka_probe - CF = 1 if desktop ground is a wallpaper (SPEC.md 136.9)
ka_probe:
    push ax
    push bx
    push cx
    push dx
    mov ax, [stik_fx]
    dec ax
    jns .x
    mov ax, [stik_fx]
    add ax, KA_W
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

; ka_gsample - sample 2 vertical desktop pixels from the include's ground column
ka_gsample:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov si, ka_gcand
.c:
    cmp si, ka_gcand + 8
    jae .none
    mov ax, [stik_fx]
    cmp word [si], 0
    jne .rx
    dec ax
    jmp short .y
.rx:
    add ax, KA_W
.y:
    or ax, ax
    js .n
    mov bx, [stik_fy]
    cmp word [si+2], 0
    je .t
    add bx, [ka_ch]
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
    cmp byte [ka_gok], 0
    jne .keep
    call ka_gwhite
.keep:
    mov al, [stik_fy]
    and al, 1
    mov [ka_gpar], al
    jmp .x
.take:
    mov [ka_gsx], ax
    mov [ka_gsy], bx
    push es
    push ds
    pop es
    mov di, ka_gsv
    call OSAPI_GFX_SAVE
    jc .sv
    test byte [ka_dbpp], 8 | 16
    jz .sv
    ; Packed VESA 8bpp / 16bpp -> convert 2 sampled pixels into 4 planar words
    mov bx, [ka_gsx]
    and bx, 7
    lea si, [ka_gsv + bx]
    mov dx, 8
    cmp byte [ka_dbpp], dl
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
    mov di, ka_gsv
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
    mov al, [ka_dbpp]
    mov ah, 1
    cmp al, 1
    jbe .pn
    mov ah, 4
.pn:
    cmp ah, [ka_np]
    je .ok
    call ka_gwhite
    jmp short .keep
.ok:
    mov cx, [ka_gsx]
    not cl
    and cl, 7
    mov ax, [ka_gsx]
    add ax, [ka_gsy]
    and al, 1
    mov [ka_gq], al
    mov si, ka_gsv
    mov di, ka_gnd
    mov dl, [ka_np]
.pl:
    mov al, [si]
    shr al, cl
    and al, 1
    mov ah, [si+1]
    shr ah, cl
    and ah, 1
    xor bx, bx
    cmp byte [ka_gq], 0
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
    mov byte [ka_gok], 1
    jmp .keep
.ix:
    mov ax, [si]                ; not LODSB: the caller steps SI (dkwid .ix)
    cmp byte [ka_dbpp], 8
    je .ixd
    push cx
    push di
    mov di, ka_rgb565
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
ka_gcand:   dw 0, 0, 1, 0, 0, 1, 1, 1
; Standard 16 VGA desktop colours in RGB565 (matches VESA.DRV vx_mkpal)
ka_rgb565:  dw 0x0000, 0x0015, 0x0540, 0x0555, 0xA800, 0xA815, 0xAAA0, 0xAD55
            dw 0x52AA, 0x52BF, 0x57EA, 0x57FF, 0xFAAA, 0xFABF, 0xFFEA, 0xFFFF

; =============================================================================
; ka_pcard - STIK_PAINTCARD callback (AL = card 0, BX..DX = damaged card rows)
; =============================================================================
ka_pcard:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov [ka_r0], bx
    mov [ka_r1], dx
    mov ax, KERNEL_SEG
    mov es, ax
    call ka_mode
    call ka_probe
    jc .white
    call ka_gsample
    jmp short .gnd
.white:
    call ka_gwhite
.gnd:
    call ka_fmt_lcd             ; ensure ka_dgts / ka_ctx match live state
    ; The columns the damage reaches, card-local and widened to whole bytes:
    ; a key's flash composes and puts down its own 5 bytes of the 20, and no
    ; more (Desk Clock's dk_cols). The damage may be stik_redraw's 8000h ..
    ; 7FFFh, so it is cut to the card BEFORE the subtraction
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
    dec cx                      ; wholly left of it: nothing
.c0:
    sub cx, di
    and ax, 0FFF8h
    or cx, 7
    cmp cx, KA_W - 1
    jle .c1
    mov cx, KA_W - 1
.c1:
    mov [ka_cx0], ax
    mov [ka_cx1], cx
    cmp ax, cx
    jg .done
    ; Loop over slabs of up to KA_SLAB rows covering [ka_r0..ka_r1]
    mov ax, [ka_r0]
.slab:
    cmp ax, [ka_r1]
    jg .done
    mov [ka_y0], ax
    mov bx, [ka_r1]
    sub bx, ax
    inc bx                      ; remaining rows
    cmp bx, KA_SLAB
    jbe .sh_ok
    mov bx, KA_SLAB
.sh_ok:
    mov [ka_sh], bx             ; slab height
    mov cx, ax
    add cx, bx
    dec cx
    mov [ka_y1], cx             ; slab inclusive bottom row
    ; plane step = ka_sh * KA_STRIDE (20)
    mov dx, bx
    shl dx, 1
    shl dx, 1                   ; *4
    mov cx, dx
    shl dx, 1
    shl dx, 1                   ; *16
    add dx, cx                  ; *20
    mov [ka_ps], dx
    call ka_compose_slab
    ; Blit slab columns [ka_cx0..ka_cx1] to screen at (stik_fx + ka_cx0,
    ; stik_cy + ka_y0), height ka_sh
    push ax
    push es
    push ds
    pop es
    mov si, [ka_cx0]
    mov ax, [stik_fx]
    add ax, si
    mov bx, [stik_cy]
    add bx, [ka_y0]
    mov cx, [ka_cx1]
    sub cx, si
    inc cx
    mov dx, [ka_sh]
    shr si, 1
    shr si, 1
    shr si, 1
    add si, ka_band
    mov bp, KA_STRIDE
    cmp byte [ka_np], 1
    je .b1
    mov di, [ka_ps]
    or di, 4000h                ; walk armed clip
    call OSAPI_GFX_BLITP
    jmp short .bnext
.b1:
    call OSAPI_GFX_BLIT1
.bnext:
    pop es
    pop ax
    add ax, [ka_sh]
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
; ka_compose_slab - compose all calculator layers touching [ka_y0..ka_y1]
; =============================================================================
ka_compose_slab:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    ; 1. Optional Paper Tape (rows 0 .. ka_by - 1)
    test byte [KAP + KAP_FLAGS], KAF_TAPE
    jz .body
    mov ax, [ka_by]
    dec ax
    cmp [ka_y0], ax
    jg .body
    call ka_draw_tape_slab
.body:
    ; 2. Calculator Body (rows ka_by .. ka_ch - 1)
    mov ax, [ka_by]
    cmp [ka_y1], ax
    jl .x
    call ka_draw_body_slab
    call ka_draw_hdr_slab
    call ka_draw_lcd_slab
    test byte [KAP + KAP_FLAGS], KAF_HEX
    jz .keypad
    call ka_draw_hex_slab
.keypad:
    call ka_draw_keypad_slab
.x:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- 1. Paper Tape slab (serrated torn edge, desktop side margins, text rows) -
ka_draw_tape_slab:
    ; Fill tape band background with desktop ground first (margins + above tear)
    call ka_ground
    xor ax, ax
    mov bx, 0
    mov cx, KA_W - 1
    mov dx, [ka_by]
    dec dx
    call ka_rect
    ; White paper body below serrated top (rows 4 .. ka_by - 1)
    mov al, LC_WHT
    call ka_ink
    mov ax, KA_TAPE_X1 + 1
    mov bx, 4
    mov cx, KA_TAPE_X2 - 1
    mov dx, [ka_by]
    dec dx
    call ka_rect
    ; Serrated zig-zag torn top edge (rows 0..3, period 8 px across 12..147)
    ; Tooth k at x0 = 12 + 8*k:
    ;   row 0: black pixel at x0+3..x0+4
    ;   row 1: black at x0+2, white at x0+3..x0+4, black at x0+5
    ;   row 2: black at x0+1, white at x0+2..x0+5, black at x0+6
    ;   row 3: black at x0+0, white at x0+1..x0+6, black at x0+7
    cmp word [ka_y0], 3
    jg .sides
    mov si, KA_TAPE_X1
.tooth:
    cmp si, KA_TAPE_X2 - 7
    jg .sides
    ; Row 0: peak
    mov al, LC_BLK
    call ka_ink
    lea ax, [si+3]
    lea cx, [si+4]
    mov dx, 0
    call ka_span
    ; Row 1
    mov al, LC_WHT
    call ka_ink
    lea ax, [si+3]
    lea cx, [si+4]
    mov dx, 1
    call ka_span
    mov al, LC_BLK
    call ka_ink
    lea ax, [si+2]
    mov cx, ax
    call ka_span
    lea ax, [si+5]
    mov cx, ax
    call ka_span
    ; Row 2
    mov al, LC_WHT
    call ka_ink
    lea ax, [si+2]
    lea cx, [si+5]
    mov dx, 2
    call ka_span
    mov al, LC_BLK
    call ka_ink
    lea ax, [si+1]
    mov cx, ax
    call ka_span
    lea ax, [si+6]
    mov cx, ax
    call ka_span
    ; Row 3
    mov al, LC_WHT
    call ka_ink
    lea ax, [si+1]
    lea cx, [si+6]
    mov dx, 3
    call ka_span
    mov al, LC_BLK
    call ka_ink
    mov ax, si
    mov cx, ax
    call ka_span
    lea ax, [si+7]
    mov cx, ax
    call ka_span
    add si, 8
    jmp .tooth
.sides:
    ; Left & right paper edges (black 1px outline) + faint left margin rule
    mov al, LC_BLK
    call ka_ink
    mov ax, KA_TAPE_X1
    mov cx, ax
    mov bx, 3
    mov dx, [ka_by]
    dec dx
    call ka_rect
    mov ax, KA_TAPE_X2
    mov cx, ax
    call ka_rect
    ; Subtle right drop shadow beside paper (x = 148, rows 4..ka_by-1)
    mov al, LC_PRULE
    call ka_ink
    mov ax, KA_TAPE_X2 + 1
    mov cx, ax
    mov bx, 4
    call ka_rect
    ; Dark paper feed slot at bottom of tape (2 rows above ka_by)
    mov al, LC_BLK
    call ka_ink
    mov ax, KA_TAPE_X1 - 2
    mov cx, KA_TAPE_X2 + 2
    mov dx, [ka_by]
    dec dx
    mov bx, dx
    dec bx
    call ka_rect
    ; Printed tape lines (newest at bottom row, older scrolling up)
    mov si, [ka_lp]
    mov cl, [si + KL_TROWS]     ; visible rows (4, 3, or 2)
    xor ch, ch
    mov dl, [si + KL_TY0]       ; starting Y
    xor dh, dh
    mov bl, [si + KL_TRH]       ; row pitch
    xor bh, bh
    ; Empty tape hint on bottom row if ka_tn == 0
    cmp byte [ka_tn], 0
    jne .have_rows
    ; Place "NO TAPE ENTRIES" on bottom visible row in muted ink
    mov ax, cx
    dec ax
    push dx
    mul bl
    pop dx
    add dx, ax
    mov al, LC_PRULE
    cmp byte [ka_np], 1         ; 1bpp: LC_PRULE is a 50% stipple, which
    jne .hink                   ; breaks 1px 5x7 caps up - ink them solid
    mov al, LC_BLK
.hink:
    call ka_ink
    mov si, ka_s_notape
    call ka_caps_w
    mov bx, KA_TAPE_X2 - 3
    sub bx, ax
    mov ax, bx
    call ka_caps_str
    ret
.have_rows:
    ; Row i (0..TROWS-1, top to bottom) maps to entry idx = (TROWS - 1 - i)
    mov al, LC_BLK
    call ka_ink
.trow:
    mov ax, cx
    dec ax                      ; AX = entry index (TROWS-1 down to 0)
    cmp al, [ka_tn]
    jae .tskip
    push cx
    push dx
    mov cl, 5                   ; * 32 (KT_SZ)
    shl ax, cl
    mov si, ax
    add si, ka_tape + KT_TXT
    call ka_caps_w
    mov cx, KA_TAPE_X2 - 3
    sub cx, ax
    mov ax, cx
    call ka_caps_str
    pop dx
    pop cx
.tskip:
    add dx, bx
    loop .trow
    ret
ka_s_notape: db 'TAPE READY', 0

; --- 2. Calculator Body shell (bevelled 3D charcoal casing + rounded corners) -
ka_draw_body_slab:
    mov bx, [ka_by]
    mov dx, [ka_ch]
    dec dx                      ; DX = bottom row
    ; Fill the body interior with LC_BODY - all but the LCD well (x 6..153
    ; of its rows), which ka_draw_lcd_slab covers whole (frame, glass, lip):
    ; every pixel once
    mov al, LC_BODY
    call ka_ink
    push dx
    mov si, [ka_lp]
    mov dx, [ka_ly]
    dec dx
    xor ax, ax
    mov cx, KA_W - 1
    call ka_rect                ; above the well: the whole width
    inc dx
    mov bx, dx                  ; BX = the well's top
    mov al, [si + KL_LCDH]
    xor ah, ah
    add dx, ax
    dec dx                      ; DX = its bottom
    xor ax, ax
    mov cx, 5
    call ka_rect                ; beside it, left...
    mov ax, KA_W - 6
    mov cx, KA_W - 1
    call ka_rect                ; ...and right
    mov bx, dx
    inc bx                      ; below it to the bottom
    pop dx
    xor ax, ax
    mov cx, KA_W - 1
    call ka_rect
    mov bx, [ka_by]
    ; Inner top/left 1px highlight bevel (x=1, y=ka_by+1)
    mov al, LC_BHI
    call ka_ink
    mov ax, 2
    mov cx, KA_W - 3
    push dx
    mov dx, bx
    inc dx
    call ka_span                ; top highlight
    pop dx
    mov ax, 1
    mov cx, 1
    push bx
    push dx
    add bx, 2
    sub dx, 2
    call ka_rect                ; left highlight
    pop dx
    pop bx
    ; Outer 1px black frame (inset 2px at top/bottom for rounded corners)
    mov al, LC_BLK
    call ka_ink
    mov ax, 2
    mov cx, KA_W - 3
    push dx
    mov dx, bx
    call ka_span                ; top border
    pop dx
    call ka_span                ; bottom border
    ; Left & right vertical borders
    mov ax, 0
    mov cx, 0
    push bx
    push dx
    add bx, 2
    sub dx, 2
    call ka_rect
    mov ax, KA_W - 1
    mov cx, ax
    call ka_rect
    ; Inner right/bottom 1px shadow for depth
    mov ax, KA_W - 2
    mov cx, ax
    call ka_rect
    pop dx
    pop bx
    mov ax, 2
    mov cx, KA_W - 3
    push dx
    dec dx
    call ka_span
    pop dx
    ; Corner pixels at row ka_by+1 and ka_ch-2: black at x=1 and x=158
    mov ax, 1
    mov cx, 1
    push dx
    mov dx, bx
    inc dx
    call ka_span
    mov ax, KA_W - 2
    mov cx, ax
    call ka_span
    pop dx
    push dx
    dec dx
    mov ax, 1
    mov cx, 1
    call ka_span
    mov ax, KA_W - 2
    mov cx, ax
    call ka_span
    pop dx
    ; Desktop ground in the 4 rounded corners (2px on outer row, 1px on next)
    call ka_ground
    ; Top-left & top-right
    push dx
    mov dx, bx
    mov ax, 0
    mov cx, 1
    call ka_span
    mov ax, KA_W - 2
    mov cx, KA_W - 1
    call ka_span
    inc dx
    mov ax, 0
    mov cx, 0
    call ka_span
    mov ax, KA_W - 1
    mov cx, ax
    call ka_span
    pop dx
    ; Bottom-left & bottom-right
    mov ax, 0
    mov cx, 1
    call ka_span
    mov ax, KA_W - 2
    mov cx, KA_W - 1
    call ka_span
    dec dx
    mov ax, 0
    mov cx, 0
    call ka_span
    mov ax, KA_W - 1
    mov cx, ax
    call ka_span
    ret

; --- 3. Header bezel bar: brand badge, 4-cell solar panel, DEC/HEX + TAPE pills
ka_draw_hdr_slab:
    mov bx, [ka_by]
    mov si, [ka_lp]
    mov al, [si + KL_HDRH]
    xor ah, ah
    mov dx, bx
    add dx, ax
    dec dx
    cmp [ka_y0], dx
    jg .ret
    cmp [ka_y1], bx
    jl .ret
    ; Text Y inside header: ka_by + (hdrh - 7)/2
    mov ax, dx
    sub ax, bx
    sub ax, 6
    shr ax, 1
    add ax, bx                  ; AX = text Y
    mov [ka_ty], ax
    ; Brand label "DESK-88" at x = 6 (on 1bpp, on a crisp black nameplate so it
    ; never blends into the dithered bezel!)
    cmp byte [ka_np], 1
    jne .brand_txt
    mov al, LC_BLK
    call ka_ink
    mov ax, 4
    mov cx, 49
    mov bx, [ka_ty]
    dec bx
    lea dx, [bx + 8]
    call ka_rect
.brand_txt:
    mov al, LC_WHT
    call ka_ink
    mov ax, 6
    mov dx, [ka_ty]
    mov si, ka_s_brand
    call ka_caps_str
    ; Decorative 4-cell solar panel on TALL/MID (hdrh >= 14) at x=53..84
    mov si, [ka_lp]
    cmp byte [si + KL_HDRH], 14
    jae .sol
    jmp .pills
.sol:
    mov bx, [ka_ty]
    dec bx
    lea dx, [bx + 8]
    ; Black sunken surround
    mov al, LC_BLK
    call ka_ink
    mov ax, 53
    mov cx, 85
    call ka_rect
    ; Solar bronze interior
    mov al, LC_SOLAR
    call ka_ink
    mov ax, 54
    mov cx, 84
    inc bx
    dec dx
    call ka_rect
    ; 3 vertical cell dividers
    mov al, LC_BHI
    call ka_ink
    mov ax, 61
    mov cx, 61
    call ka_rect
    mov ax, 69
    mov cx, 69
    call ka_rect
    mov ax, 77
    mov cx, 77
    call ka_rect
.pills:
    ; Pill 1: [HEX]/[DEC] at x=91..119, y=ka_ty-1 .. ka_ty+7
    mov bx, [ka_ty]
    dec bx
    lea dx, [bx + 8]
    mov al, LC_PILL
    mov si, ka_s_dec
    test byte [KAP + KAP_FLAGS], KAF_HEX
    jz .p1_go
    mov al, LC_PACT
    mov si, ka_s_hex
.p1_go:
    push si
    mov si, ax
    mov ax, 91
    mov cx, 119
    call ka_draw_pill
    pop si
    mov al, LC_WHT
    cmp byte [ka_np], 1
    jne .p1_t
    test byte [KAP + KAP_FLAGS], KAF_HEX
    jz .p1_t
    mov al, LC_BLK              ; active pill on 1bpp is white with black text
.p1_t:
    call ka_ink
    mov ax, 97
    push dx
    mov dx, [ka_ty]
    call ka_caps_str
    pop dx
    ; Pill 2: [TAPE] at x=123..153
    mov al, LC_PILL
    test byte [KAP + KAP_FLAGS], KAF_TAPE
    jz .p2_go
    mov al, LC_PACT
.p2_go:
    mov si, ax
    mov ax, 123
    mov cx, 153
    call ka_draw_pill
    mov al, LC_WHT
    cmp byte [ka_np], 1
    jne .p2_t
    test byte [KAP + KAP_FLAGS], KAF_TAPE
    jz .p2_t
    mov al, LC_BLK
.p2_t:
    call ka_ink
    mov ax, 127
    mov dx, [ka_ty]
    mov si, ka_s_tape
    call ka_caps_str
.ret:
    ret
ka_s_brand: db 'DESK-88', 0
ka_s_dec:   db 'DEC', 0
ka_s_hex:   db 'HEX', 0
ka_s_tape:  db 'TAPE', 0

; ka_draw_pill - AX..CX, BX..DX rect, SI low byte = fill LC_*
ka_draw_pill:
    push ax
    push bx
    push cx
    push dx
    push ax
    mov al, LC_BLK
    call ka_ink
    pop ax
    call ka_rect                ; black outer frame
    push ax
    mov ax, si
    call ka_ink
    pop ax
    inc ax
    dec cx
    inc bx
    dec dx
    call ka_rect                ; inner face
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- 4. Sunken LCD Well (glass, top shadow, small-caps status, 7-seg digits) -
ka_draw_lcd_slab:
    mov bx, [ka_ly]
    mov si, [ka_lp]
    mov al, [si + KL_LCDH]
    xor ah, ah
    mov dx, bx
    add dx, ax
    dec dx
    cmp [ka_y0], dx
    jg .ret
    cmp [ka_y1], bx
    jl .ret
    ; Sunken bezel frame: x=6..153, y=ka_ly..ka_ly+lcdh-1
    ; Black top/left/all surround - the well less the glass (x 8..151 from
    ; its top to the row above the lip) and the lip (the bottom row, x 153),
    ; which cover the rest: every pixel once
    mov al, LC_BLK
    call ka_ink
    push bx
    push dx
    mov dx, bx                  ; DX = the row above the glass: ka_ly + 1
    cmp byte [stik_li], 2       ; (COMPACT: ka_ly)
    je .bk1
    inc dx
.bk1:
    mov ax, 6
    mov cx, 152
    call ka_rect                ; above the glass
    inc dx
    mov bx, dx                  ; BX = the glass's top
    pop dx
    push dx
    dec dx                      ; DX = its bottom
    mov ax, 6
    mov cx, 7
    call ka_rect                ; left of it
    mov ax, 152
    mov cx, ax
    call ka_rect                ; right of it
    pop dx
    pop bx
    ; Bottom & right 1px highlight lip (makes well look recessed!)
    mov al, LC_BHI
    call ka_ink
    mov ax, 6
    mov cx, 153
    call ka_span                ; bottom row DX
    mov ax, 153
    mov cx, 153
    call ka_rect                ; right edge
    ; Choose LCD theme colours (Classic LCD vs Amber LED)
    mov byte [ka_cg], LC_LCDG
    mov byte [ka_cs], LC_LCDSH
    mov byte [ka_ci], LC_LCDI
    cmp byte [ka_np], 1
    je .glass
    cmp byte [KAP + KAP_THEME], 1
    jne .glass
    mov byte [ka_cg], LC_AMBG
    mov byte [ka_cs], LC_AMBS
    mov byte [ka_ci], LC_AMBI
.glass:
    ; Fill inner LCD glass: x=8..151, y=ka_ly+2 .. ka_ly+lcdh-2 (COMPACT: +1)
    mov ax, 8
    mov cx, 151
    push bx
    push dx
    inc bx
    cmp byte [stik_li], 2
    je .g_cga
    inc bx
.g_cga:
    dec dx
    push ax
    mov al, [ka_cg]
    call ka_ink
    pop ax
    call ka_rect
    ; 1px inner top shadow across glass for physical bezel depth
    push ax
    mov al, [ka_cs]
    call ka_ink
    pop ax
    push dx
    mov dx, bx
    call ka_span
    pop dx
    ; Status line inside LCD glass (at y = glass_top + 2, or + 1 on CGA)
    mov dx, bx
    inc dx
    cmp byte [stik_li], 2
    je .st_go
    inc dx
.st_go:
    mov al, [ka_ci]
    call ka_ink
    ; Mode badge left ("DEC" / "HEX" / "ERR") at x=11
    mov si, ka_s_dec
    test byte [KAP + KAP_FLAGS], KAF_HEX
    jz .st_e
    mov si, ka_s_hex
.st_e:
    cmp byte [ka_err], 0
    je .st_m
    mov si, ka_s_err
.st_m:
    mov ax, 11
    call ka_caps_str
    ; Pending context right-aligned inside x <= 148
    cmp byte [ka_ctx], 0
    je .digits
    mov si, ka_ctx
    call ka_caps_w
    mov cx, 148
    sub cx, ax
    mov ax, cx
    call ka_caps_str
.digits:
    pop dx
    pop bx
    ; 10 large 7-segment digit slots at x = 14 + slot*13, y = ka_ly + KL_DIGOFF
    mov si, [ka_lp]
    mov al, [si + KL_DIGOFF]
    xor ah, ah
    mov dx, [ka_ly]
    add dx, ax                  ; DX = digit top Y
    mov al, [ka_ci]
    call ka_ink
    mov si, 0                   ; slot 0..9
    mov bx, 14                  ; slot X
.dloop:
    mov al, [ka_dgts + si]
    call ka_draw_dig
    ; Decimal point in the 2px gutter right after this slot?
    mov ax, si
    cmp al, [ka_dpt]
    jne .dnext
    push ax
    push bx
    push cx
    push dx
    mov di, [ka_lp]
    mov al, [di + KL_DIGH]
    xor ah, ah
    add dx, ax
    sub dx, 2                   ; 2x2 dot at digit baseline
    lea ax, [bx + 11]
    lea cx, [bx + 12]
    mov bx, dx
    inc dx
    call ka_rect
    pop dx
    pop cx
    pop bx
    pop ax
.dnext:
    add bx, 13
    inc si
    cmp si, 10
    jb .dloop
.ret:
    ret
ka_s_err:   db 'ERR', 0

; --- 5. Optional HEX key row (A B C D E F) -----------------------------------
ka_draw_hex_slab:
    mov bx, [ka_hy]
    mov si, [ka_lp]
    mov al, [si + KL_HEXKH]
    xor ah, ah
    mov dx, bx
    add dx, ax
    dec dx
    cmp [ka_y0], dx
    jg .ret
    cmp [ka_y1], bx
    jl .ret
    ; 6 keys: x = 6 + i*25, w = 23 (x2 = x + 22)
    mov di, 0                   ; i = 0..5 (hit ID = KA_H_HEX0 + i)
    mov ax, 6
.hlp:
    mov cx, ax
    add cx, 22
    cmp cx, [ka_cx0]
    jl .hnext                   ; outside the paint's columns
    cmp ax, [ka_cx1]
    jg .hnext
    push ax
    mov ax, di
    add al, KA_H_HEX0
    mov [ka_bid], al
    mov byte [ka_bstyle], 4     ; style 4 = HEX key
    pop ax
    lea si, [ka_hex_lbls + di]
    add si, di
    call ka_draw_key
.hnext:
    add ax, 25
    inc di
    cmp di, 6
    jb .hlp
.ret:
    ret
ka_hex_lbls: db 'A',0,'B',0,'C',0,'D',0,'E',0,'F',0

; --- 6. Main 4x5 Keypad (20 raised 3D tactile keys) --------------------------
; Style per key: 0=digit (white), 1=op (grey), 2=clear (orange-red), 3=eq (teal)
ka_kstyles:
    db 2, 1, 1, 1               ; Row 0: C  <-  ±/~  ÷
    db 0, 0, 0, 1               ; Row 1: 7   8   9   ×
    db 0, 0, 0, 1               ; Row 2: 4   5   6   -
    db 0, 0, 0, 1               ; Row 3: 1   2   3   +
    db 1, 0, 0, 3               ; Row 4: %/& 0  ./|  =

ka_klbl_dec:
    db 'C',0, '[',0, '\',0, ']',0
    db '7',0, '8',0, '9',0, '_',0
    db '4',0, '5',0, '6',0, '-',0
    db '1',0, '2',0, '3',0, '+',0
    db '%',0, '0',0, '.',0, '=',0

ka_klbl_hex:
    db 'C',0, '[',0, '~',0, ']',0
    db '7',0, '8',0, '9',0, '_',0
    db '4',0, '5',0, '6',0, '-',0
    db '1',0, '2',0, '3',0, '+',0
    db '&',0, '0',0, '|',0, '=',0

ka_draw_keypad_slab:
    mov bx, [ka_ky]             ; row 0 top Y
    mov di, 0                   ; key index 0..19
    mov ch, 0                   ; row 0..4
.rloop:
    mov si, [ka_lp]
    mov al, [si + KL_KEYH]
    xor ah, ah
    mov dx, bx
    add dx, ax
    dec dx                      ; DX = row bottom Y
    cmp [ka_y0], dx
    jg .nextr
    cmp [ka_y1], bx
    jl .done
    ; Draw 4 columns: x = 6 + col*38, w = 34 (x2 = x + 33)
    push cx
    mov ax, 6
    mov cl, 4
.cloop:
    push cx
    mov cx, ax
    add cx, 33
    cmp cx, [ka_cx0]
    jl .cnext                   ; outside the paint's columns
    cmp ax, [ka_cx1]
    jg .cnext
    push ax
    mov ax, di
    mov [ka_bid], al
    mov al, [ka_kstyles + di]
    ; In HEX mode, key 18 ('.' -> '|') gets op style (1)
    cmp di, 18
    jne .st_ok
    test byte [KAP + KAP_FLAGS], KAF_HEX
    jz .st_ok
    mov al, 1
.st_ok:
    mov [ka_bstyle], al
    pop ax
    mov si, ka_klbl_dec
    test byte [KAP + KAP_FLAGS], KAF_HEX
    jz .lb_ok
    mov si, ka_klbl_hex
.lb_ok:
    add si, di
    add si, di
    call ka_draw_key
.cnext:
    add ax, 38
    inc di
    pop cx
    dec cl
    jnz .cloop
    pop cx
    jmp short .advr
.nextr:
    add di, 4
.advr:
    mov si, [ka_lp]
    mov al, [si + KL_KPITCH]
    xor ah, ah
    add bx, ax
    inc ch
    cmp ch, 5
    jb .rloop
.done:
    ret

; ka_draw_key - draw one 3D bevelled keycap at AX..CX, BX..DX, NUL label DS:SI,
; style in [ka_bstyle] (0..4), ID in [ka_bid]. Pressed if [ka_press] or [ka_fkey]
; matches [ka_bid]. Preserves all registers.
ka_draw_key:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    ; Determine pressed state -> [ka_bprs] = 0 or 1
    mov byte [ka_bprs], 0
    mov di, ax                  ; save x1
    mov al, [ka_bid]
    cmp al, [ka_press]
    je .is_p
    cmp al, [ka_fkey]
    jne .not_p
.is_p:
    mov byte [ka_bprs], 1
.not_p:
    ; Pick (face, hi, sh, ink) from style table
    push bx
    mov bl, [ka_bstyle]
    xor bh, bh
    shl bx, 1
    shl bx, 1                   ; *4
    mov al, [ka_bstab + bx + 0]
    mov [ka_kf], al
    mov al, [ka_bstab + bx + 1]
    mov [ka_kh], al
    mov al, [ka_bstab + bx + 2]
    mov [ka_ks], al
    mov al, [ka_bstab + bx + 3]
    mov [ka_ki], al
    pop bx
    mov ax, di                  ; restore x1
    ; Outer 1px black border around full keycap: its 4 sides alone, the face
    ; and the bevels cover the rest (every pixel once)
    push ax
    mov al, LC_BLK
    call ka_ink
    pop ax
    push dx
    mov dx, bx
    call ka_span                ; top
    pop dx
    call ka_span                ; bottom
    push bx
    push dx
    inc bx
    dec dx
    push cx
    mov cx, ax
    call ka_rect                ; left
    pop cx
    push ax
    mov ax, cx
    call ka_rect                ; right
    pop ax
    pop dx
    pop bx
    ; Inner key face (x1+1..x2-1, y1+1..y2-1): filled inside its 1px bevel
    ; ring (x1+2..x2-2, y1+2..y2-2), which the bevel lines below draw
    inc ax
    dec cx
    inc bx
    dec dx
    push ax
    mov al, [ka_kf]
    call ka_ink
    pop ax
    push ax
    push bx
    push cx
    push dx
    inc ax
    dec cx
    inc bx
    dec dx
    call ka_rect
    pop dx
    pop cx
    pop bx
    pop ax
    ; 3D bevel: top/left highlight + bottom/right shadow (swapped when pressed!)
    cmp byte [ka_bprs], 0
    jne .bevel_p
    ; Raised: top & left = kh, bottom & right = ks
    push ax
    mov al, [ka_kh]
    call ka_ink
    pop ax
    push dx
    mov dx, bx
    call ka_span                ; top highlight
    pop dx
    push cx
    mov cx, ax
    call ka_rect                ; left highlight
    pop cx
    push ax
    mov al, [ka_ks]
    call ka_ink
    pop ax
    call ka_span                ; bottom shadow (row DX)
    push ax
    mov ax, cx
    call ka_rect                ; right shadow (col CX)
    pop ax
    jmp short .cap
.bevel_p:
    ; Pressed: top & left = LC_BLK (sunken), bottom & right = kh
    push ax
    mov al, LC_BLK
    call ka_ink
    pop ax
    push dx
    mov dx, bx
    call ka_span
    pop dx
    push cx
    mov cx, ax
    call ka_rect
    pop cx
    push ax
    mov al, [ka_kh]
    call ka_ink
    pop ax
    call ka_span
    push ax
    mov ax, cx
    call ka_rect
    pop ax
.cap:
    ; Center 5x7 caption inside inner rect (AX..CX, BX..DX), +1px if pressed
    push ax
    call ka_caps_w              ; AX = caption pixel width
    mov di, ax
    pop ax
    push cx
    sub cx, ax
    inc cx                      ; inner width
    sub cx, di
    shr cx, 1
    add ax, cx                  ; text X
    pop cx
    sub dx, bx
    inc dx                      ; inner height
    sub dx, 7
    shr dx, 1
    add dx, bx                  ; text Y
    cmp byte [ka_bprs], 0
    je .cgo
    inc ax
    inc dx
.cgo:
    push ax
    mov al, [ka_ki]
    call ka_ink
    pop ax
    call ka_caps_str
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; Style table: face, highlight, shadow, text-ink
ka_bstab:
    db LC_WHT,  LC_WHT,  LC_KDSH, LC_BLK   ; 0: digit (warm white cap)
    db LC_KOP,  LC_WHT,  LC_KOSH, LC_BLK   ; 1: operator (cool grey cap)
    db LC_KCLR, LC_WHT,  LC_KCSH, LC_WHT   ; 2: C clear (orange-red cap)
    db LC_KEQ,  LC_KEHI, LC_BLK,  LC_WHT   ; 3: = equals (teal cap)
    db LC_KHEX, LC_KHI2, LC_BLK,  LC_WHT   ; 4: A-F programmer (blue cap)

; =============================================================================
; Targeted incremental redraws (only damaged rows of the changed region!)
; =============================================================================

; ka_rrows - redraw card-local rows BX..DX (inclusive) via stik_redrawr
ka_rrows:
    push ax
    push cx
    xor ax, ax
    mov cx, KA_W - 1
    call ka_rrowsx
    pop cx
    pop ax
    ret

; ka_rrowsx - redraw card-local columns AX..CX of rows BX..DX (inclusive)
ka_rrowsx:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov si, KERNEL_SEG          ; not through AX: it is the left column
    mov es, si
    mov si, [ka_win]
    test byte [es:si + W_FLAGS], 2
    jz .x
    test byte [stik_fl], STIK_F_QUIT
    jnz .x
    mov di, dx                  ; DI = last card row
    push bx
    push cx
    push ax
    call stik_org               ; AX = fx, DX = fy (= card 0 screen top)
    pop bx
    add bx, ax                  ; x1 = fx + AX
    pop cx
    add cx, ax                  ; x2 = fx + CX
    mov ax, bx
    pop bx
    add bx, dx                  ; y1 = fy + r0
    add dx, di                  ; y2 = fy + r1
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

; ka_draw_lcd - redraw ONLY the LCD glass (x 8..151, bytes 1..18) of the LCD
; well rows (1 blit!): the bezel and the body beside it never change
ka_draw_lcd:
    push ax
    push bx
    push cx
    push dx
    push si
    mov si, [ka_lp]
    mov bx, [ka_ly]
    mov dl, [si + KL_LCDH]
    xor dh, dh
    add dx, bx
    dec dx
    mov ax, 8
    mov cx, 151
    call ka_rrowsx
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; ka_draw_tape - redraw ONLY the paper tape's printed rows (when tape is
; visible): KL_TY0 .. + KL_TROWS * KL_TRH - 1, 40 rows on TALL, 1 blit. The
; torn edge above them and the feed slot below never change
ka_draw_tape:
    test byte [KAP + KAP_FLAGS], KAF_TAPE
    jz .ret
    push ax
    push bx
    push dx
    push si
    mov si, [ka_lp]
    mov bl, [si + KL_TY0]
    xor bh, bh
    mov al, [si + KL_TROWS]
    mul byte [si + KL_TRH]      ; AX = the printed rows
    mov dx, bx
    add dx, ax
    dec dx
    call ka_rrows
    pop si
    pop dx
    pop bx
    pop ax
.ret:
    ret

; ka_draw_onekey - redraw ONLY key ID AL (0..25): its rows and its own
; columns, 1 blit of 5 bytes (4 on the HEX row) of the 20
ka_draw_onekey:
    cmp al, KA_H_MODE
    jae .ret
    push ax
    push bx
    push cx
    push dx
    push si
    mov si, [ka_lp]
    cmp al, KA_H_HEX0
    jae .hex
    ; Main keypad key 0..19 -> row = AL >> 2, x = 6 + (AL & 3) * 38, w = 34
    mov cl, al
    and cl, 3
    shr al, 1
    shr al, 1
    mov bl, [si + KL_KPITCH]
    mul bl
    add ax, [ka_ky]
    mov bx, ax
    mov dl, [si + KL_KEYH]
    xor dh, dh
    add dx, bx
    dec dx
    mov al, 38
    mul cl
    add ax, 6
    mov cx, ax
    add cx, 33
    call ka_rrowsx
    jmp short .x
.hex:
    test byte [KAP + KAP_FLAGS], KAF_HEX
    jz .x
    ; HEX key i -> x = 6 + i * 25, w = 23
    sub al, KA_H_HEX0
    mov cl, 25
    mul cl
    add ax, 6
    mov cx, ax
    add cx, 22
    mov bx, [ka_hy]
    mov dl, [si + KL_HEXKH]
    xor dh, dh
    add dx, bx
    dec dx
    call ka_rrowsx
.x:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret

; =============================================================================
; ka_hit - hit-test card-local (CX=x, DX=y) -> AL = KA_H_*
; =============================================================================
ka_hit:
    push bx
    push cx
    push dx
    push si
    mov si, [ka_lp]
    ; 1. Paper tape rows (if tape visible and y < ka_by)
    test byte [KAP + KAP_FLAGS], KAF_TAPE
    jz .notape
    cmp dx, [ka_by]
    jge .notape
    cmp cx, KA_TAPE_X1
    jl .none
    cmp cx, KA_TAPE_X2
    jg .none
    mov bl, [si + KL_TY0]
    xor bh, bh
    sub dx, bx
    jl .none
    mov ax, dx
    mov bl, [si + KL_TRH]
    div bl                      ; AL = visible row 0..TROWS-1
    cmp al, [si + KL_TROWS]
    jae .none
    add al, KA_H_TAPE0
    jmp .x
.notape:
    ; 2. Header bezel pills ([DEC]/[HEX] and [TAPE])
    mov bx, [ka_by]
    cmp dx, bx
    jl .none
    mov al, [si + KL_HDRH]
    xor ah, ah
    add ax, bx
    cmp dx, ax
    jge .not_hdr
    cmp cx, 91
    jl .none
    cmp cx, 119
    jle .h_mode
    cmp cx, 123
    jl .none
    cmp cx, 153
    jle .h_tape
    jmp short .none
.h_mode:
    mov al, KA_H_MODE
    jmp .x
.h_tape:
    mov al, KA_H_TAPEBTN
    jmp .x
.not_hdr:
    ; 3. Optional HEX key row (A..F)
    test byte [KAP + KAP_FLAGS], KAF_HEX
    jz .mainkeys
    mov bx, [ka_hy]
    cmp dx, bx
    jl .none
    mov al, [si + KL_HEXKH]
    xor ah, ah
    add ax, bx
    cmp dx, ax
    jge .mainkeys
    sub cx, 6
    jl .none
    mov ax, cx
    mov bl, 25
    div bl                      ; AL = col 0..5, AH = offset in pitch
    cmp al, 6
    jae .none
    cmp ah, 23
    jae .none
    add al, KA_H_HEX0
    jmp short .x
.mainkeys:
    ; 4. Main 4x5 keypad
    mov bx, [ka_ky]
    sub dx, bx
    jl .none
    mov ax, dx
    mov bl, [si + KL_KPITCH]
    div bl                      ; AL = row 0..4, AH = offset in pitch
    cmp al, 5
    jae .none
    cmp ah, [si + KL_KEYH]
    jae .none
    mov bh, al                  ; BH = row
    sub cx, 6
    jl .none
    mov ax, cx
    mov bl, 38
    div bl                      ; AL = col 0..3, AH = offset in pitch
    cmp al, 4
    jae .none
    cmp ah, 34
    jae .none
    shl bh, 1
    shl bh, 1
    add al, bh                  ; AL = row*4 + col (0..19)
    jmp short .x
.none:
    mov al, KA_H_NONE
.x:
    pop si
    pop dx
    pop cx
    pop bx
    ret
