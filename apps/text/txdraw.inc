; =============================================================================
; os8088 - apps/text/txdraw.inc - teXT's drawing (SPEC.md 154.3, 154.4)
;
; The band is four planes of TX_BSTR x TX_BROWS bytes, in FINAL screen polarity
; (a set bit is paper). A four-level pixel is two bits:
;
;       level    0 paper   1 light grey   2 dark grey   3 ink
;       colour     15          7              8           0
;       plane A     1          1              0           0      = planes 0, 1, 2
;       plane B     1          0              1           0      = plane 3
;
; so glyphs are composed into TWO planes - A at TX_PA and B at TX_PB - and A is
; copied twice to make the four OSAPI_GFX_BLITP takes. A one-bit face uses A
; alone and goes out through OSAPI_GFX_BLIT1.
; =============================================================================

TX_BSTR   equ 72                    ; bytes a band row: 520 px, one to spill
TX_BROWS  equ 18
TX_PLSZ   equ TX_BSTR * TX_BROWS
TX_PA     equ tx_band + TX_PLSZ * 2 ; plane 2
TX_PB     equ tx_band + TX_PLSZ * 3 ; plane 3
%if TX_COLMAX / 8 + 2 > TX_BSTR
  %error "the band is narrower than the column"
%endif

%macro TXD_BSS 0
    TXV p_st, 2                     ; the line tx_lb and tx_pen hold
    TXV p_n, 2
    TXV d_n0, 2                     ; the selection's span on this row, px
    TXV d_n1, 2
    TXV d_x0, 2                     ; what a draw covers, px, x0 on a byte
    TXV d_x1, 2
    TXV d_b0, 2                     ; ...and its band bytes
    TXV d_bw, 2
    TXV d_y, 2                      ; ...and its screen row
    TXV d_row, 2
    TXV d_i, 2
    TXV d_dim, 1
    TXV d_pad, 1
    TXV d_h, 2
    TXV d_p, 2
    TXV d_w, 2
%endmacro

tx_rowtab:
%assign i 0
%rep TX_BROWS
    dw i * TX_BSTR
%assign i i + 1
%endrep

; -----------------------------------------------------------------------------
; tx_sync - make the glass show what the layout says
; -----------------------------------------------------------------------------
tx_sync:
    call tx_clip
    jnc tx_syncd
    ret
tx_syncd:                           ; ...with the clip already whatever it is
    push ds
    pop es
    call tx_kclear
    call tx_slide
    xor bx, bx
.l:
    mov [d_row], bx
    call tx_row
    mov bx, [d_row]
    inc bx
    inc bx
    cmp bx, [t_rows2]
    jb .l
    call tx_kdraw
    call tx_bar
    cmp byte [s_owed], 0
    je .r
    cmp byte [t_timer], 0           ; the count waits for a quiet moment where
    je tx_status                    ; there is a timer to find one
.r:
    ret

; --- scroll what moved ---------------------------------------------------------
tx_slide:
    xor bx, bx                      ; BX = a layout row, DI = the glass row
    xor di, di                      ; that shows it
.r:
    cmp bx, [t_rows2]
    jae .x
    mov si, [m_st+bx]
    cmp si, NOROW
    je .x
.j:
    cmp di, [t_rows2]
    jae .x
    mov ax, [g_st+di]
    cmp ax, BADROW
    jae .jn
    cmp ax, si
    jae .c
.jn:
    inc di
    inc di
    jmp short .j
.c:
    ja .n
    cmp di, bx
    je .n
    test byte [g_dt+di], 1
    jnz .n
    mov ax, [g_en+di]
    cmp ax, [m_en+bx]
    je .go
.n:
    inc bx
    inc bx
    jmp short .r
.x:
    ret
.go:
    mov ax, di                      ; AX = rows (x2) the text moves up
    sub ax, bx
    mov [d_i], ax
    mov cx, bx                      ; the band moved starts at the upper of
    cmp cx, di                      ; the two
    jbe .a
    mov cx, di
.a:
    mov [d_w], cx
    sar ax, 1
    imul word [f_pitch]
    mov si, ax                      ; SI = dy
    mov ax, cx
    shr ax, 1
    mul word [f_pitch]
    add ax, [t_y]
    mov bx, ax
    mov ax, [t_x]
    mov cx, ax
    add cx, [t_colw]
    dec cx
    mov dx, [t_yb]
    dec dx
    call OSAPI_GFX_SCROLL
    jc .x                           ; refused: every row is simply redrawn
    mov cx, 6                       ; ...and the tables move with the pixels
    mov bx, g_st
.t:
    push cx
    mov ax, [d_i]
    mov cx, [t_rows2]
    sub cx, [d_w]                   ; CX = bytes of this table in the band
    or ax, ax
    js .dn
    sub cx, ax
    mov di, bx
    add di, [d_w]
    mov si, di
    add si, ax
    shr cx, 1
    rep movsw
    jmp short .tn
.dn:
    add cx, ax
    mov di, bx
    add di, [t_rows2]
    dec di
    dec di
    mov si, di
    add si, ax
    shr cx, 1
    std
    rep movsw
    cld
.tn:
    add bx, TX_MAXROWS * 2
    pop cx
    loop .t
    ; the rows uncovered show whatever was there: nothing is known of them
    mov ax, [d_i]
    or ax, ax
    js .top
    mov bx, [t_rows2]
    mov cx, bx
    sub bx, ax
    jmp short .b
.top:
    mov bx, [d_w]
    mov cx, bx
    sub cx, ax
.b:
    mov word [g_st+bx], BADROW
    mov ax, [t_colw]
    mov [g_rx+bx], ax
    xor ax, ax
    mov [g_s0+bx], ax
    mov [g_s1+bx], ax
    mov [g_dt+bx], ax
    inc bx
    inc bx
    cmp bx, cx
    jb .b
    ret

; --- pens for row BX: tx_lb = its characters, tx_pen[i] = x of each, and one
;     more for the end. Kept until the text changes -----------------------------
tx_rowpens:
    mov si, [m_st+bx]
    mov cx, [m_en+bx]
    sub cx, si
    cmp si, [p_st]
    jne .do
    cmp cx, [p_n]
    jne .do
    ret
.do:
    mov [p_st], si
    mov [p_n], cx
    call tx_fetch
; ...and for the CX characters already in tx_lb
tx_pens:
    push ds
    pop es
    mov si, tx_lb
    mov di, tx_pen
    xor dx, dx
    jcxz .e
    mov bx, [f_adv]
.l:
    mov ax, dx
    stosw
    lodsb
    cmp al, 32
    jb .ctl
    xlat
    xor ah, ah
    add dx, ax
    loop .l
.e:
    mov ax, dx
    stosw
    ret
.ctl:
    cmp al, 9
    jne .n
    or dx, TX_TAB - 1
    inc dx
.n:
    loop .l
    jmp short .e

; --- the selection on row BX -> [d_n0], [d_n1]; DX = 1 if it has any ------------
tx_rowsel:
    xor dx, dx
    mov [d_n0], dx
    mov [d_n1], dx
    mov si, [t_cur]
    mov di, [t_anc]
    cmp si, di
    je .r
    jb .o
    xchg si, di
.o:
    cmp word [m_st+bx], NOROW
    je .r
    cmp si, [m_st+bx]
    jae .a
    mov si, [m_st+bx]
.a:
    cmp di, [m_en+bx]
    jbe .b
    mov di, [m_en+bx]
.b:
    cmp si, di
    jae .r
    push si
    push di
    push bx
    call tx_rowpens
    pop bx
    pop di
    pop si
    mov ax, [m_st+bx]
    sub si, ax
    sub di, ax
    mov cl, [tx_lb+di-1]
    shl si, 1
    shl di, 1
    mov ax, [tx_pen+si]
    call tx_clamp
    mov [d_n0], ax
    mov ax, [tx_pen+di]
    cmp cl, 13
    jne .c
    add ax, TX_NLSEL
.c:
    call tx_clamp
    mov [d_n1], ax
.r:
    ret

tx_clamp:                           ; spaces may hang past the column
    cmp ax, [t_colw]
    jbe .r
    mov ax, [t_colw]
.r:
    ret

; --- draw what differs on row [d_row] ------------------------------------------
tx_row:
    mov bx, [d_row]
    mov ax, bx
    shr ax, 1
    mul word [f_pitch]
    add ax, [t_y]
    mov [d_y], ax
    call tx_rowsel
    mov bx, [d_row]
    mov ax, [m_st+bx]
    cmp ax, [g_st+bx]
    jne .text
    mov cx, [m_en+bx]
    cmp cx, [g_en+bx]
    jne .text
    test byte [g_dt+bx], 1
    jz .sel
.text:
    ; the characters both show, from the start of the line: they stand
    xor cx, cx
    cmp ax, [g_st+bx]
    jne .k
    mov dx, [d_n1]                  ; (an inverted one is not worth the sums)
    or dx, [g_s1+bx]
    jnz .k
    mov cx, [g_en+bx]
    cmp cx, [m_en+bx]
    jbe .k1
    mov cx, [m_en+bx]
.k1:
    sub cx, ax
.k:
    push cx
    call tx_rowpens                 ; (a row past the end: no characters)
    pop cx
    mov bx, [p_n]
    shl bx, 1
    mov ax, [tx_pen+bx]
    call tx_clamp                   ; AX = the new extent
    mov bx, [d_row]
    mov dx, [g_rx+bx]
    mov [g_rx+bx], ax
    cmp dx, ax
    jae .m1
    mov dx, ax
.m1:
    cmp dx, [g_s1+bx]
    jae .m2
    mov dx, [g_s1+bx]
.m2:
    cmp dx, [d_n1]
    jae .m3
    mov dx, [d_n1]
.m3:
    mov si, cx
    shl si, 1
    mov ax, [tx_pen+si]
    cmp ax, dx
    jae .done
    mov byte [d_dim], 0
    call tx_compose
.done:
    mov bx, [d_row]
    mov ax, [m_st+bx]
    mov [g_st+bx], ax
    mov ax, [m_en+bx]
    mov [g_en+bx], ax
    mov ax, [d_n0]
    mov [g_s0+bx], ax
    mov ax, [d_n1]
    mov [g_s1+bx], ax
    mov word [g_dt+bx], 0
    ret
.sel:                               ; same text: turn over only the pixels
    mov ax, [d_n0]                  ; whose selection changed
    mov cx, [d_n1]
    mov si, [g_s0+bx]
    mov di, [g_s1+bx]
    cmp ax, si
    jne .s1
    cmp cx, di
    je .done
.s1:
    cmp ax, cx                      ; one side empty: the other, whole
    je .old
    cmp si, di
    je .new
    push cx
    push di
    mov cx, si
    call tx_xor                     ; both: the difference at each end
    pop cx
    pop ax
    call tx_xor
    jmp short .done
.old:
    mov ax, si
    mov cx, di
.new:
    call tx_xor
    jmp short .done

; invert [AX, CX) of the row at [d_y], either way round
tx_xor:
    cmp ax, cx
    je .r
    jb .o
    xchg ax, cx
.o:
    mov bx, [t_x]
    add ax, bx
    add cx, bx
    dec cx
    mov bx, [d_y]
    mov dx, bx
    add dx, [f_rows]
    dec dx
    call OSAPI_GFX_XOR_FILL
.r:
    ret

; -----------------------------------------------------------------------------
; tx_compose - letter part of a line and put it up
; in:  tx_lb/tx_pen/[p_n] = the line; CX = the first character that changed, AX
;      its x, DX = the x to draw to (> AX); [d_n0], [d_n1] = the inverted span;
;      [d_y] = the screen row; [d_dim] = 1 for the quieter ink
; -----------------------------------------------------------------------------
tx_compose:
    push ds
    pop es
    and ax, ~7
    mov [d_x0], ax
    add dx, 7
    and dx, ~7
    mov [d_x1], dx
    mov si, cx                      ; back to a character that starts at or
    shl si, 1                       ; before that byte
.b:
    cmp [tx_pen+si], ax
    jbe .b1
    dec si
    dec si
    jnz .b
.b1:
    mov [d_i], si
    mov bx, [tx_pen+si]
    mov cl, 3
    shr bx, cl                      ; BX = the first band byte
    shr dx, cl
    sub dx, bx
    inc dx                          ; DX = bytes, with one to spill into
    mov ax, 0xFFFF                  ; paper
    lea di, [TX_PA+bx]
    call tx_wipe
    cmp byte [f_planes], 1
    je .wp
    lea di, [TX_PB+bx]
    call tx_wipe
.wp:
    call tx_glyphs
    mov ax, [d_x0]
    mov cl, 3
    shr ax, cl
    mov [d_b0], ax
    mov bx, [d_x1]
    shr bx, cl
    sub bx, ax
    mov [d_bw], bx
    call tx_invert
    cmp byte [f_planes], 1
    je tx_put1
    cmp byte [d_dim], 0
    je .nd
    call tx_dim
.nd:
    jmp tx_put4

; DI = a plane's first byte, DX = bytes a row, AX = the fill. Keeps AX, BX, DX
tx_wipe:
    push bx
    mov bx, [f_rows]
    mov si, TX_BSTR
    sub si, dx
.l:
    mov cx, dx
    shr cx, 1
    rep stosw
    jnc .e
    stosb
.e:
    add di, si
    dec bx
    jnz .l
    pop bx
    ret

; --- the glyphs, from character [d_i]/2 to the end -----------------------------
; One `ror` puts a byte of glyph across two band bytes: AL is its eight pixels,
; AH eight of paper, and a rotate right by the pen's bit offset leaves AL the
; left byte and AH the right one, paper in every bit the glyph did not reach.
tx_glyphs:
    mov bx, [d_i]
.ch:
    mov ax, bx
    shr ax, 1
    cmp ax, [p_n]
    jae .r
    mov di, ax
    mov dx, [tx_pen+bx]
    cmp dx, [d_x1]
    jae .r
    push bx
    mov bl, [tx_lb+di]
    cmp bl, 33
    jb .nx
    xor bh, bh
    shl bx, 1
    add bx, [f_ptr]
    mov si, [bx]
    lodsb
    or al, al
    jz .nx
    mov bh, al                      ; BH = columns left
.col:
    lodsw                           ; AL = its x from the pen, AH = its top row
    mov bl, ah
    xor ah, ah
    add ax, dx
    mov cl, al
    and cl, 7
    shr ax, 1
    shr ax, 1
    shr ax, 1
    mov di, ax
    lodsb                           ; AL = rows
    push bx
    push dx
    xor bh, bh
    shl bx, 1
    add di, [tx_rowtab+bx]
    add di, TX_PA
    xor ah, ah
    mov dx, ax
    cmp byte [f_planes], 1
    je .one
    or cl, cl
    jz .aligned
.r4:
    lodsw
    mov bl, ah
    mov ah, 0xFF
    ror ax, cl
    and [di], ax
    mov al, bl
    mov ah, 0xFF
    ror ax, cl
    and [di+TX_PLSZ], ax
    add di, TX_BSTR
    dec dx
    jnz .r4
    jmp short .cn
.aligned:
    lodsw
    and [di], al
    and [di+TX_PLSZ], ah
    add di, TX_BSTR
    dec dx
    jnz .aligned
    jmp short .cn
.one:
    lodsb
    mov ah, 0xFF
    ror ax, cl
    and [di], ax
    add di, TX_BSTR
    dec dx
    jnz .one
.cn:
    pop dx
    pop bx
    dec bh
    jnz .col
.nx:
    pop bx
    inc bx
    inc bx
    jmp .ch
.r:
    ret

; --- turn over [d_n0, d_n1) where the blit covers it ----------------------------
tx_invert:
    mov ax, [d_n0]
    mov dx, [d_n1]
    cmp ax, [d_x0]
    jae .a
    mov ax, [d_x0]
.a:
    cmp dx, [d_x1]
    jbe .b
    mov dx, [d_x1]
.b:
    cmp ax, dx
    jae .r
    mov di, TX_PA
    call .plane
    cmp byte [f_planes], 1
    je .r
    mov di, TX_PB
.plane:                             ; DI = the plane, [AX, DX) in px
    push ax
    push dx
    mov bx, ax
    mov cl, 3
    shr bx, cl
    add di, bx                      ; DI = the first byte
    mov cl, al
    and cl, 7
    mov ch, 0xFF
    shr ch, cl                      ; CH = its mask
    dec dx
    mov cl, dl
    and cl, 7
    mov al, 0x80
    sar al, cl                      ; AL = the last byte's
    mov cl, 3
    shr dx, cl
    sub dx, bx                      ; DX = bytes after the first
    jnz .w
    and ch, al
.w:
    mov ah, ch
    mov si, [f_rows]
.l:
    xor [di], ah
    mov bx, dx
    or bx, bx
    jz .ln
    xor [di+bx], al
.m:
    dec bx
    jz .ln
    not byte [di+bx]
    jmp short .m
.ln:
    add di, TX_BSTR
    dec si
    jnz .l
    pop dx
    pop ax
.r:
    ret

; --- the quieter ink: black becomes dark grey, the greys stand -----------------
tx_dim:
    mov si, TX_PA
    add si, [d_b0]
    mov dx, [f_rows]
.l:
    mov cx, [d_bw]
    push si
.b:
    lodsb
    not al
    or [si+TX_PLSZ-1], al
    loop .b
    pop si
    add si, TX_BSTR
    dec dx
    jnz .l
    ret

; --- out it goes: one plane... -------------------------------------------------
tx_put1:
    mov si, TX_PA
    add si, [d_b0]
    call tx_dest
    mov bp, TX_BSTR
    call OSAPI_GFX_BLIT1
    ret

; AX, BX, CX, DX = where and how big. Keeps SI
tx_dest:
    mov cl, 3
    mov ax, [d_bw]
    shl ax, cl
    mov cx, ax
    mov ax, [d_x0]
    add ax, [t_x]
    mov bx, [d_y]
    mov dx, [f_rows]
    ret

; --- ...four... ----------------------------------------------------------------
tx_put4:
    cmp byte [t_depth], 4
    jne tx_putpk
    mov si, TX_PA
    add si, [d_b0]
    mov dx, [f_rows]
.r:
    mov bx, si
    mov ax, [d_bw]
    lea di, [si-TX_PLSZ]
    mov cx, ax
    shr cx, 1
    rep movsw
    jnc .e1
    movsb
.e1:
    mov si, bx
    lea di, [si-TX_PLSZ*2]
    mov cx, ax
    shr cx, 1
    rep movsw
    jnc .e2
    movsb
.e2:
    lea si, [bx+TX_BSTR]
    dec dx
    jnz .r
    mov si, tx_band
    add si, [d_b0]
    call tx_dest
    mov bp, TX_BSTR
    mov di, TX_PLSZ | 0x4000        ; ...walking a clip, if one is armed
    call OSAPI_GFX_BLITP
    jc tx_putpk                     ; two displays at once: as pixels
    ret

; --- ...or packed pixels, for a VESA display: half the rows at a time, staged
;     where planes 0 and 1 would have been ----------------------------------------
TX_PKROWS equ (TX_BROWS + 1) / 2
tx_putpk:
    mov word [d_p], 0               ; the first row of this half
.half:
    mov ax, [f_rows]
    sub ax, [d_p]
    jbe .r
    cmp ax, TX_PKROWS
    jbe .h
    mov ax, TX_PKROWS
.h:
    mov [d_h], ax
    mov bx, [d_p]
    shl bx, 1
    mov si, [tx_rowtab+bx]
    add si, TX_PA
    add si, [d_b0]
    mov di, tx_band
.row:
    push ax
    push si
    mov cx, [d_bw]
.by:
    lodsb                           ; A's eight pixels...
    mov ah, [si+TX_PLSZ-1]          ; ...and B's
    push cx
    mov dx, ax
    mov cl, 4
    shr al, cl                      ; the left four
    shr ah, cl
    call .four
    mov ax, dx
    and ax, 0x0F0F
    call .four
    pop cx
    loop .by
    pop si
    add si, TX_BSTR
    pop ax
    dec ax
    jnz .row
    mov cl, 2
    mov bp, [d_bw]
    shl bp, cl
    mov si, tx_band
    call tx_dest
    add bx, [d_p]
    mov dx, [d_h]
    call OSAPI_GFX_BLIT4
    mov ax, [d_h]
    add [d_p], ax
    jmp short .half
.r:
    ret
.four:
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov cx, [tx_nib7+bx]
    mov bl, ah
    shl bl, 1
    or cx, [tx_nib8+bx]
    mov ax, cx
    stosw
    ret
%macro NIBS 1                       ; four pixels: %1 where the bit is set
%assign i 0
%rep 16
    db ((i >> 3) & 1) * %1 * 16 + ((i >> 2) & 1) * %1
    db ((i >> 1) & 1) * %1 * 16 + (i & 1) * %1
%assign i i + 1
%endrep
%endmacro
tx_nib7: NIBS 7
tx_nib8: NIBS 8

; =============================================================================
; The caret: two columns, inverted
; =============================================================================
tx_kclear:
    cmp byte [k_on], 0
    je tx_krect.r
tx_kflip:                           ; turn it over, wherever it stands
    cmp byte [k_on], 0
    jne .go
    call tx_kplace                  ; ...which is only a place while there is
    jc tx_krect.r                   ; no selection and its row is in view
.go:
    call tx_krect
    call OSAPI_GFX_XOR_FILL
    xor byte [k_on], 1
    ret
tx_krect:
    mov ax, [k_x]
    mov cx, ax
    inc cx
    mov bx, [k_y]
    mov dx, bx
    add dx, [f_crows]
    dec dx
.r:
    ret
tx_kdraw:
    call tx_kplace
    jnc tx_kflip.go
    ret
tx_kplace:
    mov ax, [t_cur]
    cmp ax, [t_anc]
    jne .no
    call tx_caretx
    jc .no
    add ax, [t_x]
    dec ax
    mov [k_x], ax
    mov ax, bx
    shr ax, 1
    mul word [f_pitch]
    add ax, [t_y]
    add ax, [f_ctop]
    mov [k_y], ax
    clc
    ret
.no:
    stc
    ret

; AX = the caret's x in the column, BX = its row; CF=1 out of view
tx_caretx:
    call tx_caretrow
    jc .r
    push bx
    call tx_rowpens
    pop bx
    mov si, [t_cur]
    sub si, [m_st+bx]
    shl si, 1
    mov ax, [tx_pen+si]
    call tx_clamp
    clc
.r:
    ret

; =============================================================================
; The thumb: where the view is in the text. None while it all fits
; =============================================================================
tx_bar:
    xor ax, ax
    xor cx, cx                      ; AX = its top, CX = its height
    call tx_lastrow
    mov bx, [m_en+di]
    sub bx, [t_top]                 ; BX = bytes in view
    mov si, [t_len]
    sub si, bx                      ; SI = and not
    jbe .have
    mov [b_range], si
    mov ax, [b_track]
    mul bx
    div word [t_len]
    mov cx, ax
    cmp cx, 16
    jae .h
    mov cx, 16
.h:
    mov ax, [b_track]
    sub ax, cx
    ja .room
    xor ax, ax
    xor cx, cx
    jmp short .have
.room:
    mul word [t_top]
    cmp dx, si
    jae .end
    div si
    jmp short .y
.end:
    mov ax, 0xFFFF
.y:
    mov dx, [b_track]
    sub dx, cx
    cmp ax, dx
    jbe .y1
    mov ax, dx
.y1:
    add ax, [t_y]
.have:
    mov si, [b_y]
    mov di, [b_h]
    cmp cx, di
    jne .go
    cmp ax, si
    jne .go
    ret
.go:
    mov [b_y], ax
    mov [b_h], cx
    push ax
    push cx
    add di, si                      ; the old one is [SI, DI), the new [AX, CX)
    add cx, ax
    push cx
    push ax
    mov al, CWHITE
    call OSAPI_SET_COLOR
    pop ax
    pop cx
    push cx
    push di
    cmp di, ax                      ; above the new one
    jbe .ab
    mov di, ax
.ab:
    call .part
    pop di
    pop cx
    cmp si, cx                      ; below it
    jae .be
    mov si, cx
.be:
    call .part
    pop cx
    pop si
    jcxz .r
    mov al, CLGRAY
    call OSAPI_SET_COLOR
    mov di, si
    add di, cx
.part:                              ; fill rows [SI, DI), if there are any
    cmp si, di
    jae .r
    push ax
    push cx
    mov ax, [b_x]
    mov bx, si
    mov cx, ax
    add cx, 5
    mov dx, di
    dec dx
    call OSAPI_GFX_FILL
    pop cx
    pop ax
.r:
    ret

; =============================================================================
; The word count, in the same type and a quieter ink
; =============================================================================
tx_status:
    push ds
    pop es
    mov byte [s_owed], 0
    mov ax, [t_words]
    mov di, tx_lb
    push ax
    call dec_u16
    pop ax
    mov si, tx_s_word
    cmp ax, 1
    je .one
    mov si, tx_s_words
.one:
    call tx_cpy
    mov ax, [u_pos]
    cmp ax, [u_save]
    je .sv
    mov si, tx_s_mod
    call tx_cpy
.sv:
    mov cx, di
    sub cx, tx_lb
    mov [p_n], cx
    mov word [p_st], NOROW          ; the line buffer is no row's now
    call tx_pens                    ; DX = the width
    mov ax, dx
    xchg ax, [s_w]
    cmp dx, ax
    jae .w
    mov dx, ax
.w:
    xor ax, ax
    mov [d_n0], ax
    mov [d_n1], ax
    xor cx, cx
    mov ax, [s_y]
    mov [d_y], ax
    mov byte [d_dim], 1
    xor ax, ax
    jmp tx_compose
