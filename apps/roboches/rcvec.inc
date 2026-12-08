; =============================================================================
; os8088 - apps/roboches/rcvec.inc
;
; Fast 8086 1bpp horizontal-band vector rasterizer (SPEC.md 142.1).
;
; Renders crisp black-and-white vector primitives into a 640x64 offscreen band
; buffer (5,120 bytes in BSS) and commits once per band with OSAPI_GFX_BLIT1.
; Supports four monochrome vector tones (BLACK, WHITE, 50% HATCH, 75% DARK
; HATCH) and true bit-level polarity inversion for monochrome screens (where
; OSAPI_GFX_BLIT1_PEN is ignored by the kernel).
;
; Coordinates passed to primitives are signed 16-bit CANVAS coordinates:
;   X in [0 .. rcv_w - 1], Y in [0 .. canvas_h - 1]
; Every primitive clips cleanly against the active horizontal band:
;   Y in [rcv_y0 .. rcv_y1], X in [0 .. rcv_w - 1]
; =============================================================================

RCV_MAX_W   equ 640                 ; max band width in pixels (multiple of 8)
RCV_STRIDE  equ 80                  ; bytes per band row (640 / 8)
RCV_BAND_H  equ 216                 ; rows per band: a VGA Battle Stage (211) in one
RCV_BAND_SZ equ RCV_STRIDE * RCV_BAND_H ; 17,280 bytes

INK_BLACK   equ 0                   ; 0 bits (black vector ink / solid black)
INK_WHITE   equ 1                   ; 1 bits (white silhouette / white ribs)
INK_HATCH   equ 2                   ; 50% diagonal checker (0AAh / 055h)
INK_DHATCH  equ 3                   ; 75% dark crosshatch (022h / 088h)

; -----------------------------------------------------------------------------
; rcv_begin - set up active band window and clear its rows to paper
; in:  AX = screen_x0 (multiple of 8), BX = screen_y0, CX = width (mult of 8,
;      <= 640), DX = height (<= 64), SI = canvas_y0 for this band
;      [rcv_paper] = 0FFFFh (white) or 0000h (black)
; preserves: BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_begin:
    call rcv_begin_nc
    push ax
    push cx
    push dx
    push di
    push es
    push ds
    pop es
    mov di, rc_band
    mov ax, dx
    mov cx, RCV_STRIDE / 2
    mul cx
    mov cx, ax
    mov ax, [rcv_paper]
    cld
    rep stosw
    pop es
    pop di
    pop dx
    pop cx
    pop ax
    ret

; rcv_begin_nc - rcv_begin without the clear, for a band whose committed bytes
; are all copied in (the scene cache). Commits the whole width unless the
; caller narrows [rcv_cb0] (first byte column) / [rcv_cbn] (bytes) after it.
; preserves: every register
rcv_begin_nc:
    push ax
    mov [rcv_sx0], ax
    mov [rcv_sy0], bx
    mov [rcv_w], cx
    mov [rcv_h], dx
    mov [rcv_y0], si
    mov ax, si
    add ax, dx
    dec ax
    mov [rcv_y1], ax
    mov word [rcv_cb0], 0
    mov ax, cx
    add ax, 7
    shr ax, 1
    shr ax, 1
    shr ax, 1
    mov [rcv_cbn], ax
    pop ax
    ret

; -----------------------------------------------------------------------------
; rcv_commit - optionally invert band bits (monochrome invert!) and blit once:
; columns [rcv_cb0] .. + [rcv_cbn] bytes of every band row
; in:  gfx lock held, clip armed
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_commit:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es

    mov si, rc_band
    add si, [rcv_cb0]
    cmp byte [rc_invert], 0
    je .no_inv
    mov dx, [rcv_h]
    mov di, si
.inv_row:
    mov cx, [rcv_cbn]
    push di
    shr cx, 1
    jz .inv_b
.inv_lp:
    not word [di]
    inc di
    inc di
    loop .inv_lp
.inv_b:
    test byte [rcv_cbn], 1
    jz .inv_e
    not byte [di]
.inv_e:
    pop di
    add di, RCV_STRIDE
    dec dx
    jnz .inv_row
.no_inv:

    ; On 4bpp color displays keep crisp White on Black; 1bpp ignores BLIT1_PEN
    mov al, CWHITE
    mov ah, CBLACK
    call OSAPI_GFX_BLIT1_PEN

    push ds
    pop es
    mov bp, RCV_STRIDE
    mov ax, [rcv_cb0]
    mov cl, 3
    shl ax, cl
    add ax, [rcv_sx0]
    mov bx, [rcv_sy0]
    mov cx, [rcv_cbn]
    shl cx, 1
    shl cx, 1
    shl cx, 1
    mov dx, [rcv_cb0]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    neg dx
    add dx, [rcv_w]                 ; pixels from the first column to the edge
    cmp cx, dx
    jbe .wok
    mov cx, dx                      ; a band whose width is not whole bytes
.wok:
    mov dx, [rcv_h]
    call OSAPI_GFX_BLIT1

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
; rcv_hline - fast clipped horizontal span at canvas Y=DX from X1=AX to X2=BX
; uses [rcv_ink] (INK_BLACK / INK_WHITE / INK_HATCH / INK_DHATCH)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_hline:
    cmp dx, [rcv_y0]
    jl .ret
    cmp dx, [rcv_y1]
    jg .ret

    push ax
    push bx
    push cx
    push dx
    push si
    push di

    cmp ax, bx
    jle .ord
    xchg ax, bx
.ord:
    test bx, bx
    js .done
    mov cx, [rcv_w]
    dec cx
    cmp ax, cx
    jg .done
    test ax, ax
    jns .x1ok
    xor ax, ax
.x1ok:
    cmp bx, cx
    jle .x2ok
    mov bx, cx
.x2ok:
    ; DI = the row: rc_band + (y - rcv_y0) * 80
    mov di, dx
    sub di, [rcv_y0]
    mov cl, 4
    shl di, cl
    mov si, di
    shl di, 1
    shl di, 1
    add di, si
    ; DL = the ink's pattern for this row's parity
    mov si, dx
    and si, 1
    mov cl, [rcv_ink]
    xor ch, ch
    shl cx, 1
    add si, cx
    mov dl, [rcv_pat_tab + si]
    ; masks: CH = left (FFh >> x1&7), DH = right (80h sar x2&7)
    mov cl, al
    and cl, 7
    mov ch, 0FFh
    shr ch, cl
    mov cl, bl
    and cl, 7
    mov dh, 80h
    sar dh, cl
    ; byte columns: DI += x1 / 8, BX = x2/8 - x1/8
    mov cl, 3
    shr ax, cl
    shr bx, cl
    sub bx, ax
    add di, ax
    add di, rc_band
    test bx, bx
    jnz .multi
    and ch, dh                      ; one byte: both masks
    mov al, [di]                    ; byte ^= (byte ^ pattern) & mask
    xor al, dl
    and al, ch
    xor [di], al
    jmp short .done

.multi:
    mov al, [di]
    xor al, dl
    and al, ch
    xor [di], al
    inc di
    mov cx, bx
    dec cx                          ; whole bytes between
    jz .rbyte
    mov al, dl
    push es
    push ds
    pop es
    cld
    rep stosb
    pop es
.rbyte:
    mov al, [di]
    xor al, dl
    and al, dh
    xor [di], al

.done:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret

; [rcv_ink] * 2 + (row & 1) -> the byte the ink fills a row with
rcv_pat_tab:
    db 000h, 000h                   ; INK_BLACK
    db 0FFh, 0FFh                   ; INK_WHITE
    db 0AAh, 055h                   ; INK_HATCH
    db 022h, 088h                   ; INK_DHATCH

; -----------------------------------------------------------------------------
; rcv_rect_fill - clipped filled rectangle (AX=x1, BX=y1, CX=x2, DX=y2)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_rect_fill:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es

    cmp bx, dx
    jle .yord
    xchg bx, dx
.yord:
    cmp dx, [rcv_y0]
    jl .done
    cmp bx, [rcv_y1]
    jg .done
    cmp bx, [rcv_y0]
    jge .y1ok
    mov bx, [rcv_y0]
.y1ok:
    cmp dx, [rcv_y1]
    jle .y2ok
    mov dx, [rcv_y1]
.y2ok:
    ; x1 = AX, x2 = CX: order and clip to the canvas, as rcv_hline does
    cmp ax, cx
    jle .xord
    xchg ax, cx
.xord:
    test cx, cx
    js .done
    mov si, [rcv_w]
    dec si
    cmp ax, si
    jg .done
    test ax, ax
    jns .x1ok
    xor ax, ax
.x1ok:
    cmp cx, si
    jle .x2ok
    mov cx, si
.x2ok:
    ; One span set up for every row (what rcv_hline does per row):
    ; BP = rows, DI = first byte, DL = pattern, DH = its row toggle,
    ; BH = left mask, BL = right mask, SI = x2/8 - x1/8
    mov bp, dx
    sub bp, bx
    inc bp
    mov di, bx
    sub di, [rcv_y0]
    push cx
    mov cl, 4
    shl di, cl
    mov si, di
    shl di, 1
    shl di, 1
    add di, si                      ; row * 80
    mov cl, [rcv_ink]
    xor ch, ch
    shl cx, 1
    mov si, cx
    mov dh, [rcv_pat_tab + si]
    xor dh, [rcv_pat_tab + si + 1]  ; toggle = even ^ odd
    and bx, 1
    add si, bx
    mov dl, [rcv_pat_tab + si]
    pop cx
    mov si, cx                      ; SI = x2
    mov cl, al
    and cl, 7
    mov bh, 0FFh
    shr bh, cl                      ; left mask
    mov cx, si
    and cl, 7
    mov bl, 80h
    sar bl, cl                      ; right mask
    mov cl, 3
    shr ax, cl
    shr si, cl
    sub si, ax
    add di, ax
    add di, rc_band
    push ds
    pop es
    cld
    test si, si
    jnz .mrow
    and bh, bl
.one:
    mov al, [di]                    ; byte ^= (byte ^ pattern) & mask
    xor al, dl
    and al, bh
    xor [di], al
    add di, RCV_STRIDE
    xor dl, dh
    dec bp
    jnz .one
    jmp short .done
.mrow:
    mov al, [di]
    xor al, dl
    and al, bh
    xor [di], al
    inc di
    mov cx, si
    dec cx
    mov al, dl
    rep stosb                       ; the whole bytes between (maybe none)
    mov al, [di]
    xor al, dl
    and al, bl
    xor [di], al
    sub di, si
    add di, RCV_STRIDE
    xor dl, dh
    dec bp
    jnz .mrow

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

; -----------------------------------------------------------------------------
; rcv_rect_frame - clipped 1px rectangle outline (AX=x1, BX=y1, CX=x2, DX=y2)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_rect_frame:
    push ax
    push bx
    push cx
    push dx
    ; top edge: (x1..x2, y1)
    push bx
    push dx
    mov dx, bx
    mov bx, cx
    call rcv_hline
    ; bottom edge: (x1..x2, y2)
    pop dx
    call rcv_hline
    pop bx
    ; left edge: (x1, y1..y2)
    push cx
    mov cx, ax
    call rcv_line
    ; right edge: (x2, y1..y2)
    pop ax
    mov cx, ax
    call rcv_line
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rcv_line - clipped Bresenham line from (AX=x1, BX=y1) to (CX=x2, DX=y2)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_line:
    ; Fast band reject on Y before pushing anything
    cmp bx, dx
    jle .chk_y
    cmp bx, [rcv_y0]
    jl .ret
    cmp dx, [rcv_y1]
    jg .ret
    jmp short .go
.chk_y:
    cmp dx, [rcv_y0]
    jl .ret
    cmp bx, [rcv_y1]
    jg .ret
.go:
    ; Fast path for horizontal lines
    cmp bx, dx
    jne .not_h
    push bx
    mov bx, cx
    call rcv_hline
    pop bx
    ret
.not_h:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    ; Order left-to-right: x1 <= x2
    cmp ax, cx
    jle .xord
    xchg ax, cx
    xchg bx, dx
.xord:
    ; Reject if completely off left or right of canvas
    cmp cx, 0
    jl .done
    cmp ax, [rcv_w]
    jge .done

    ; SI = dx = x2 - x1 (>= 0)
    mov si, cx
    sub si, ax
    ; DI = |y2 - y1|; [rcv_lsy] = +1 or -1, [rcv_lsy80] = +80 or -80
    mov di, dx
    sub di, bx
    mov word [rcv_lsy], 1
    mov word [rcv_lsy80], RCV_STRIDE
    jns .dy_pos
    neg di
    mov word [rcv_lsy], -1
    mov word [rcv_lsy80], -RCV_STRIDE
.dy_pos:
    mov dx, bx                      ; DX = y
    push ax
    call rcv_ink_pat                ; BL = pattern for row DX, BH = row toggle
    pop ax

    cmp si, di
    jl .maj_y

    ; --- X-major Bresenham (SI = dx >= DI = dy) ---
    ; The same decisions as a per-pixel plot (x steps every pixel, y when the
    ; error is >= 0); pixels outside the band or the canvas are stepped past
    ; without plotting, and since x and y are monotonic the plot stops at the
    ; first one that leaves.
    mov cx, si
    inc cx                          ; pixel count = dx + 1
    mov bp, di
    add bp, bp                      ; 2*dy
    mov [rcv_le1], bp
    sub bp, si                      ; err = 2*dy - dx
    shl si, 1
    mov [rcv_le2], si               ; 2*dx
    call rcv_rows_before            ; SI = m, rows before the band (0: none)
    jz .xs_lp
    ; Jump straight to the m-th row change: it happens at step
    ;   i = floor((2dx*(m-1) + dx - 1) / 2dy) + 1
    ; with error e0 + 2dy*i - 2dx*m (exact: Bresenham's own decisions)
    push dx
    push ax
    mov ax, si
    dec ax
    mul word [rcv_le2]              ; DX:AX = 2dx * (m-1)
    mov di, [rcv_le2]
    shr di, 1                       ; dx
    dec di
    add ax, di
    adc dx, 0
    div word [rcv_le1]              ; AX = i - 1
    inc ax                          ; AX = i
    cmp ax, cx
    jb .xj_ok
    pop ax
    pop dx
    jmp .done                       ; never reaches the band (cannot happen)
.xj_ok:
    sub cx, ax                      ; pixels left
    mov di, ax                      ; DI = i
    mul word [rcv_le1]              ; AX = 2dy * i (low word is enough)
    add bp, ax
    mov ax, si
    mul word [rcv_le2]              ; AX = 2dx * m
    sub bp, ax                      ; e = e0 + 2dy*i - 2dx*m
    pop ax
    add ax, di                      ; x += i
    pop dx
    call rcv_rows_step              ; y += m * sy, pattern by m's parity
.xs_lp:
    cmp dx, [rcv_y0]
    jl .xs_out
    cmp dx, [rcv_y1]
    jg .xs_out
    test ax, ax
    jns .xs_in
.xs_out:
    inc ax
    test bp, bp
    jl .xs_nx
    add dx, [rcv_lsy]
    xor bl, bh
    sub bp, [rcv_le2]
.xs_nx:
    add bp, [rcv_le1]
    loop .xs_lp
    jmp .done
.xs_in:
    ; Pixels left before the canvas's right edge bound the count
    mov si, [rcv_w]
    sub si, ax
    jle .done                       ; it reached the band past the edge
    cmp cx, si
    jbe .xs_cnt
    mov cx, si
.xs_cnt:
    call rcv_addr                   ; DI = byte, AH = bit mask; SI = rows left
    mov al, ah
    mov ah, bl                      ; AH = pattern
    mov bl, al                      ; BL = mask
    mov dx, si                      ; DX = rows left in the band
    mov si, [rcv_lsy80]
.xp_lp:
    mov al, [di]                    ; byte ^= (byte ^ pattern) & mask
    xor al, ah
    and al, bl
    xor [di], al
    ror bl, 1
    adc di, 0
    test bp, bp
    jl .xp_nx
    dec dx
    jz .xp_out
    add di, si
    xor ah, bh
    sub bp, [rcv_le2]
.xp_nx:
    add bp, [rcv_le1]
    loop .xp_lp
.xp_out:
    jmp .done

    ; --- Y-major Bresenham (DI = dy > SI = dx) ---
.maj_y:
    mov cx, di
    inc cx                          ; pixel count = dy + 1
    mov bp, si
    add bp, bp                      ; 2*dx
    mov [rcv_le1], bp
    sub bp, di                      ; err = 2*dx - dy
    shl di, 1
    mov [rcv_le2], di               ; 2*dy
    call rcv_rows_before            ; SI = k, rows before the band (0: none)
    jz .ys_lp
    cmp si, cx
    jae .done                       ; never reaches the band (cannot happen)
    ; Jump k rows: x advances n = floor((e0 + 2dx*(k-1) + 2dy) / 2dy) and
    ; the error becomes e0 + 2dx*k - 2dy*n (exact: Bresenham's decisions)
    sub cx, si
    push dx
    push ax
    mov ax, si
    dec ax
    mul word [rcv_le1]              ; DX:AX = 2dx * (k-1)
    mov di, bp
    add di, [rcv_le2]               ; e0 + 2dy > 0
    add ax, di
    adc dx, 0
    div word [rcv_le2]              ; AX = n
    mov di, ax
    mul word [rcv_le2]
    sub bp, ax                      ; e0 - 2dy*n
    mov ax, si
    mul word [rcv_le1]
    add bp, ax                      ; + 2dx*k
    pop ax
    add ax, di                      ; x += n
    pop dx
    call rcv_rows_step              ; y += k * sy, pattern by k's parity
.ys_lp:
    cmp dx, [rcv_y0]
    jl .ys_out
    cmp dx, [rcv_y1]
    jg .ys_out
    test ax, ax
    jns .ys_in
.ys_out:
    add dx, [rcv_lsy]
    xor bl, bh
    test bp, bp
    jl .ys_nx
    inc ax
    sub bp, [rcv_le2]
.ys_nx:
    add bp, [rcv_le1]
    loop .ys_lp
    jmp short .done
.ys_in:
    mov si, [rcv_w]
    sub si, ax                      ; columns left on the canvas (before
    jle .done                       ; rcv_addr puts the mask in AH)
    push si
    call rcv_addr                   ; DI = byte, AH = bit mask; SI = rows left
    cmp cx, si                      ; one pixel per row: rows left bound it
    jbe .ys_cnt
    mov cx, si
.ys_cnt:
    pop dx                          ; DX = columns left on the canvas
    mov al, ah
    mov ah, bl                      ; AH = pattern
    mov bl, al                      ; BL = mask
    mov si, [rcv_lsy80]
.yp_lp:
    mov al, [di]
    xor al, ah
    and al, bl
    xor [di], al
    add di, si
    xor ah, bh
    test bp, bp
    jl .yp_nx
    dec dx
    jz .done
    ror bl, 1
    adc di, 0
    sub bp, [rcv_le2]
.yp_nx:
    add bp, [rcv_le1]
    loop .yp_lp

.done:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret

; rcv_rows_before - SI = rows from y=DX to the band in [rcv_lsy]'s direction,
; 0 when DX is in the band or past it; ZF = (SI == 0). Preserves the rest.
rcv_rows_before:
    cmp word [rcv_lsy], 0
    jl .up
    mov si, [rcv_y0]
    sub si, dx
    jmp short .k
.up:
    mov si, dx
    sub si, [rcv_y1]
.k:
    jg .ret
    xor si, si                      ; sets ZF
.ret:
    ret

; rcv_rows_step - DX += SI * [rcv_lsy]; BL ^= BH when SI is odd
rcv_rows_step:
    cmp word [rcv_lsy], 0
    jl .up
    add dx, si
    jmp short .p
.up:
    sub dx, si
.p:
    test si, 1
    jz .ret
    xor bl, bh
.ret:
    ret

; -----------------------------------------------------------------------------
; rcv_ink_pat - [rcv_ink]'s byte pattern for canvas row DX
; out: BL = the row's pattern (solid 00h/FFh, hatch AAh/55h, dark 22h/88h by
;      row parity), BH = what XORs it into the next row's (0, FFh or AAh)
; preserves: CX, DX, SI, DI, BP, ES (clobbers AX)
; -----------------------------------------------------------------------------
rcv_ink_pat:
    mov al, [rcv_ink]
    xor bh, bh
    mov bl, bh                      ; black: 00h
    cmp al, INK_BLACK
    je .ret
    dec bl                          ; white: FFh
    cmp al, INK_WHITE
    je .ret
    cmp al, INK_HATCH
    jne .dh
    mov bx, 0FFAAh
    test dl, 1
    jz .ret
    mov bl, 055h
    ret
.dh:
    mov bx, 0AA22h
    test dl, 1
    jz .ret
    mov bl, 088h
.ret:
    ret

; -----------------------------------------------------------------------------
; rcv_addr - band byte and bit for canvas (AX=x, DX=y), both inside the band
; out: DI = rc_band byte, AH = bit mask (80h >> (x & 7)),
;      SI = rows left in the band in [rcv_lsy]'s direction, this one included
; preserves: AL, BX, CX, DX, BP, ES
; -----------------------------------------------------------------------------
rcv_addr:
    push cx
    push ax
    mov di, dx
    sub di, [rcv_y0]                ; local row
    mov si, [rcv_h]
    sub si, di                      ; rows left going down
    cmp word [rcv_lsy], 0
    jg .dn
    mov si, di
    inc si                          ; rows left going up
.dn:
    mov cl, 4
    shl di, cl                      ; row * 16
    mov cx, di
    shl di, 1
    shl di, 1                       ; row * 64
    add di, cx                      ; row * 80
    mov cx, ax
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add di, ax
    add di, rc_band
    and cl, 7
    mov ah, 80h
    shr ah, cl
    pop cx                          ; CL = x's low byte
    mov al, cl                      ; restore AL
    pop cx
    ret

; -----------------------------------------------------------------------------
; rcv_thick_line - bold 2px vector beam (AX=x1, BX=y1, CX=x2, DX=y2)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_thick_line:
    call rcv_line
    push ax
    push bx
    push cx
    push dx
    inc ax
    inc cx
    call rcv_line
    dec ax
    dec cx
    inc bx
    inc dx
    call rcv_line
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rcv_trap - clipped filled trapezoid using [rcv_ink]
; in:  [rcv_ty1], [rcv_tx1l], [rcv_tx1r] = top scanline & endpoints
;      [rcv_ty2], [rcv_tx2l], [rcv_tx2r] = bottom scanline & endpoints (ty2>=ty1)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_trap:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    mov ax, [rcv_ty1]
    mov dx, [rcv_ty2]
    cmp dx, ax
    jge .ok_ord
    ; swap top and bottom if inverted
    mov [rcv_ty1], dx
    mov [rcv_ty2], ax
    mov ax, [rcv_tx1l]
    xchg ax, [rcv_tx2l]
    mov [rcv_tx1l], ax
    mov ax, [rcv_tx1r]
    xchg ax, [rcv_tx2r]
    mov [rcv_tx1r], ax
.ok_ord:
    ; Band reject
    mov ax, [rcv_ty2]
    cmp ax, [rcv_y0]
    jl .done
    mov ax, [rcv_ty1]
    cmp ax, [rcv_y1]
    jg .done

    ; Height h = ty2 - ty1
    mov cx, [rcv_ty2]
    sub cx, [rcv_ty1]
    jnz .multi_row
    ; Single row
    mov ax, [rcv_tx1l]
    mov bx, [rcv_tx1r]
    mov dx, [rcv_ty1]
    call rcv_hline
    jmp .done

.multi_row:
    mov [rcv_th], cx                ; h >= 1
    ; Clamp loop y range to band [rcv_y0 .. rcv_y1]
    mov si, [rcv_ty1]
    cmp si, [rcv_y0]
    jge .y1ok
    mov si, [rcv_y0]
.y1ok:
    mov di, [rcv_ty2]
    cmp di, [rcv_y1]
    jle .y2ok
    mov di, [rcv_y1]
.y2ok:
    ; For each y in SI..DI, t = y - ty1:
    ;   xl = tx1l + (tx2l - tx1l) * t / h,  xr = tx1r + (tx2r - tx1r) * t / h
    ; with the quotient truncated toward zero (idiv's rounding), stepped one
    ; row at a time: two divides per trapezoid instead of four per row.
    mov bp, si
    sub bp, [rcv_ty1]               ; BP = first t
    mov ax, [rcv_tx2l]
    sub ax, [rcv_tx1l]
    mov cx, [rcv_tx1l]
    mov bx, rcv_edl
    call rcv_edge_init
    mov ax, [rcv_tx2r]
    sub ax, [rcv_tx1r]
    mov cx, [rcv_tx1r]
    mov bx, rcv_edr
    call rcv_edge_init
    mov cx, [rcv_th]
.row_lp:
    mov ax, [rcv_edl + RCV_E_X]
    mov bx, [rcv_edr + RCV_E_X]
    mov dx, si                      ; DX = y
    call rcv_hline
    ; step both edges by one row
    mov ax, [rcv_edl + RCV_E_R]
    add ax, [rcv_edl + RCV_E_RA]
    cmp ax, cx
    jb .l_nc
    sub ax, cx
    mov bx, [rcv_edl + RCV_E_C]
    add [rcv_edl + RCV_E_X], bx
.l_nc:
    mov [rcv_edl + RCV_E_R], ax
    mov ax, [rcv_edl + RCV_E_Q]
    add [rcv_edl + RCV_E_X], ax
    mov ax, [rcv_edr + RCV_E_R]
    add ax, [rcv_edr + RCV_E_RA]
    cmp ax, cx
    jb .r_nc
    sub ax, cx
    mov bx, [rcv_edr + RCV_E_C]
    add [rcv_edr + RCV_E_X], bx
.r_nc:
    mov [rcv_edr + RCV_E_R], ax
    mov ax, [rcv_edr + RCV_E_Q]
    add [rcv_edr + RCV_E_X], ax

    inc si
    cmp si, di
    jle .row_lp

.done:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rcv_edge_init - one trapezoid edge at row t = BP: x = CX + trunc(AX * t / h)
; in:  AX = edge delta, CX = edge x at t = 0, BP = t, BX -> edge, [rcv_th] = h
; preserves: BX, CX, SI, DI, BP, ES (clobbers AX, DX)
RCV_E_X  equ 0                      ; x at the current row
RCV_E_Q  equ 2                      ; whole pixels per row (signed)
RCV_E_C  equ 4                      ; +1 / -1: the carry's direction
RCV_E_R  equ 6                      ; remainder so far (0 .. h-1)
RCV_E_RA equ 8                      ; remainder per row
RCV_E_SZ equ 10
rcv_edge_init:
    mov word [bx + RCV_E_C], 1
    test ax, ax
    jns .pos
    neg ax
    mov word [bx + RCV_E_C], -1
.pos:
    push ax                         ; a = |delta|
    xor dx, dx
    div word [rcv_th]               ; AX = a / h, DX = a % h
    mov [bx + RCV_E_RA], dx
    cmp word [bx + RCV_E_C], 0
    jg .qp
    neg ax
.qp:
    mov [bx + RCV_E_Q], ax
    pop ax
    mul bp                          ; DX:AX = a * t
    div word [rcv_th]               ; AX = floor(a*t/h) <= a, DX = remainder
    mov [bx + RCV_E_R], dx
    cmp word [bx + RCV_E_C], 0
    jg .xp
    neg ax                          ; trunc toward zero of a negative delta
.xp:
    add ax, cx
    mov [bx + RCV_E_X], ax
    ret

; -----------------------------------------------------------------------------
; rcv_circle - aspect-aware wireframe ellipse/circle
; in:  AX = cx, BX = cy, CX = rx (horizontal radius), DX = ry (vertical radius)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_circle:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    ; Band reject
    mov si, bx
    sub si, dx
    cmp si, [rcv_y1]
    jg .done
    mov si, bx
    add si, dx
    cmp si, [rcv_y0]
    jl .done

    ; Draw 16-segment octagon/hexadecagon wireframe using 16-entry sin/cos table
    ; Crisp, lightning fast on 8086, handles arbitrary aspect ratio (rx, ry)!
    mov [rcv_ccx], ax
    mov [rcv_ccy], bx
    mov [rcv_crx], cx
    mov [rcv_cry], dx

    ; Step 2 (8 segments) for small circles (rx <= 12) for 2x XT speed, step 1 for large
    mov di, 1
    cmp word [rcv_crx], 12
    ja .step_ok
    mov di, 2
.step_ok:
    xor si, si                      ; angle index 0..15
.seg:
    ; pt0 = (cx + cos[i]*rx/64, cy + sin[i]*ry/64)
    mov bx, si
    mov al, [rcv_cos16 + bx]
    cbw
    imul word [rcv_crx]
    mov cl, 6
    sar ax, cl
    add ax, [rcv_ccx]
    push ax                         ; x1

    mov al, [rcv_sin16 + bx]
    cbw
    imul word [rcv_cry]
    mov cl, 6
    sar ax, cl
    add ax, [rcv_ccy]
    push ax                         ; y1

    ; pt1 = next index (i+step) & 15
    mov bx, si
    add bx, di
    and bx, 15
    mov al, [rcv_cos16 + bx]
    cbw
    imul word [rcv_crx]
    mov cl, 6
    sar ax, cl
    add ax, [rcv_ccx]
    push ax                         ; x2 (save across mov cl, 6!)

    mov al, [rcv_sin16 + bx]
    cbw
    imul word [rcv_cry]
    mov cl, 6
    sar ax, cl
    add ax, [rcv_ccy]
    mov dx, ax                      ; y2

    pop cx                          ; x2
    pop bx                          ; y1
    pop ax                          ; x1
    call rcv_line

    add si, di
    cmp si, 16
    jb .seg

.done:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rcv_disc - filled aspect-aware ellipse (great for sensor domes & shields!)
; in:  AX = cx, BX = cy, CX = rx, DX = ry
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_disc:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    test dx, dx
    jle .done
    mov si, bx
    sub si, dx
    cmp si, [rcv_y1]
    jg .done
    mov si, bx
    add si, dx
    cmp si, [rcv_y0]
    jl .done

    mov [rcv_ccx], ax
    mov [rcv_ccy], bx
    mov [rcv_crx], cx
    mov [rcv_cry], dx

    ; Scan dy from 0 to ry, using fast 16-entry chord table lookup
    xor si, si                      ; dy = 0..ry
.lp:
    ; idx = dy * 15 / ry -> chord width fraction in [rcv_chord + idx] (0..64)
    mov ax, si
    mov cx, 15
    mul cx
    div word [rcv_cry]
    mov bx, ax
    cmp bx, 15
    jbe .idx_ok
    mov bx, 15
.idx_ok:
    mov al, [rcv_chord + bx]
    xor ah, ah
    mul word [rcv_crx]
    mov cl, 6
    shr ax, cl                      ; half-width hw
    mov bp, ax

    mov ax, [rcv_ccx]
    sub ax, bp
    mov bx, [rcv_ccx]
    add bx, bp
    mov dx, [rcv_ccy]
    add dx, si
    call rcv_hline
    test si, si
    jz .nx
    mov dx, [rcv_ccy]
    sub dx, si
    call rcv_hline
.nx:
    inc si
    cmp si, [rcv_cry]
    jle .lp

.done:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rcv_bolt - jagged electric/lightning vector bolt from (AX,BX) to (CX,DX)
; in:  AX=x1, BX=y1, CX=x2, DX=y2, SI=jitter seed (0..15), DI=amplitude (px)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_bolt:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    mov [rcv_bx1], ax
    mov [rcv_by1], bx
    mov [rcv_bx2], cx
    mov [rcv_by2], dx
    mov [rcv_bseed], si
    mov [rcv_bamp], di

    ; Subdivide into 4 segments (5 vertices: k=0..4)
    mov [rcv_px], ax
    mov [rcv_py], bx
    mov bp, 1                       ; k = 1..4
.seg:
    ; nx = x1 + (x2 - x1)*k/4, ny = y1 + (y2 - y1)*k/4
    mov ax, [rcv_bx2]
    sub ax, [rcv_bx1]
    imul bp
    sar ax, 1
    sar ax, 1
    add ax, [rcv_bx1]
    mov cx, ax

    mov ax, [rcv_by2]
    sub ax, [rcv_by1]
    imul bp
    sar ax, 1
    sar ax, 1
    add ax, [rcv_by1]
    mov dx, ax

    cmp bp, 4
    je .no_jit
    ; Deterministic alternating perpendicular jitter off seed + k
    ; Save ny (DX) across imul (which writes DX!)
    push dx
    mov bx, [rcv_bseed]
    add bx, bp
    add bx, bp
    and bx, 7
    mov al, [rcv_jit8 + bx]
    cbw
    imul word [rcv_bamp]
    sar ax, 1
    sar ax, 1
    pop dx
    add dx, ax
    ; slight x jitter too
    push dx
    inc bx
    and bx, 7
    mov al, [rcv_jit8 + bx]
    cbw
    imul word [rcv_bamp]
    sar ax, 1
    sar ax, 1
    sar ax, 1
    add cx, ax
    pop dx
.no_jit:
    mov ax, [rcv_px]
    mov bx, [rcv_py]
    call rcv_thick_line
    mov [rcv_px], cx
    mov [rcv_py], dx

    inc bp
    cmp bp, 4
    jle .seg

    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rcv_burst - radiating 8-ray vector starburst & debris explosion
; in:  AX=cx, BX=cy, CX=rx, DX=ry, SI=phase (0..7)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_burst:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    mov [rcv_ccx], ax
    mov [rcv_ccy], bx
    mov [rcv_crx], cx
    mov [rcv_cry], dx

    xor di, di                      ; ray 0..7
.ray:
    mov bx, di
    shl bx, 1
    add bx, si
    and bx, 15
    ; inner start (1/4 radius)
    mov al, [rcv_cos16 + bx]
    cbw
    imul word [rcv_crx]
    mov cl, 8
    sar ax, cl
    add ax, [rcv_ccx]
    push ax                         ; x1

    mov al, [rcv_sin16 + bx]
    cbw
    imul word [rcv_cry]
    mov cl, 8
    sar ax, cl
    add ax, [rcv_ccy]
    push ax                         ; y1

    ; outer tip (full radius, alternating long/short rays)
    mov al, [rcv_cos16 + bx]
    cbw
    imul word [rcv_crx]
    mov cl, 6
    test di, 1
    jz .rlongx
    mov cl, 7
.rlongx:
    sar ax, cl
    add ax, [rcv_ccx]
    push ax                         ; x2 (save across mov cl, 6/7!)

    mov al, [rcv_sin16 + bx]
    cbw
    imul word [rcv_cry]
    mov cl, 6
    test di, 1
    jz .rlongy
    mov cl, 7
.rlongy:
    sar ax, cl
    add ax, [rcv_ccy]
    mov dx, ax

    pop cx                          ; x2
    pop bx                          ; y1
    pop ax                          ; x1
    call rcv_line

    inc di
    cmp di, 8
    jb .ray

    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- Read-only lookup tables for rcvec.inc ---
; 16-step cos/sin scaled by 64 (0..15 = 0..337.5 deg)
rcv_cos16:
    db  64,  59,  45,  24,   0, -24, -45, -59
    db -64, -59, -45, -24,   0,  24,  45,  59
rcv_sin16:
    db   0,  24,  45,  59,  64,  59,  45,  24
    db   0, -24, -45, -59, -64, -59, -45, -24

; Quarter-circle chord half-widths sqrt(1 - (i/15)^2) * 64
rcv_chord:
    db 64, 64, 63, 63, 62, 60, 59, 57
    db 54, 51, 48, 44, 38, 32, 23,  0

; Alternating lightning jitter (-4..+4)
rcv_jit8:
    db -4, 3, -2, 4, -3, 2, -4, 3
