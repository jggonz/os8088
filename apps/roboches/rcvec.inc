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
RCV_BAND_H  equ 64                  ; rows per horizontal band
RCV_BAND_SZ equ RCV_STRIDE * RCV_BAND_H ; 5,120 bytes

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
    push ax
    push cx
    push dx
    push di
    push es

    mov [rcv_sx0], ax
    mov [rcv_sy0], bx
    mov [rcv_w], cx
    mov [rcv_h], dx
    mov [rcv_y0], si
    mov ax, si
    add ax, dx
    dec ax
    mov [rcv_y1], ax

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

; -----------------------------------------------------------------------------
; rcv_commit - optionally invert band bits (monochrome invert!) and blit once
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

    cmp byte [rc_invert], 0
    je .no_inv
    mov ax, [rcv_h]
    mov cx, RCV_STRIDE / 2
    mul cx
    mov cx, ax
    mov di, rc_band
.inv_lp:
    not word [di]
    add di, 2
    loop .inv_lp
.no_inv:

    ; On 4bpp color displays keep crisp White on Black; 1bpp ignores BLIT1_PEN
    mov al, CWHITE
    mov ah, CBLACK
    call OSAPI_GFX_BLIT1_PEN

    push ds
    pop es
    mov si, rc_band
    mov bp, RCV_STRIDE
    mov ax, [rcv_sx0]
    mov bx, [rcv_sy0]
    mov cx, [rcv_w]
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
; rcv_row_off - local band Y (0..63) in AX -> AX = Y * 80 (no mul!)
; clobbers: AX, DX
; -----------------------------------------------------------------------------
rcv_row_off:
    shl ax, 1
    shl ax, 1
    shl ax, 1
    shl ax, 1                       ; * 16
    mov dx, ax
    shl ax, 1
    shl ax, 1                       ; * 64
    add ax, dx                      ; * 80
    ret

; -----------------------------------------------------------------------------
; rcv_pixel - plot one clipped pixel at canvas (AX=x, DX=y) using [rcv_ink]
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_pixel:
    cmp dx, [rcv_y0]
    jl .ret
    cmp dx, [rcv_y1]
    jg .ret
    test ax, ax
    js .ret
    cmp ax, [rcv_w]
    jge .ret

    push ax
    push bx
    push cx
    push dx
    push di

    mov bx, ax
    mov ax, dx
    sub ax, [rcv_y0]
    push dx
    call rcv_row_off
    mov di, ax
    mov ax, bx
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add di, ax
    add di, rc_band

    mov cl, bl
    and cl, 7
    mov ch, 80h
    shr ch, cl

    pop dx
    mov al, [rcv_ink]
    cmp al, INK_WHITE
    je .set
    cmp al, INK_BLACK
    je .clr
    mov ah, 0AAh
    cmp al, INK_HATCH
    je .h_ok
    mov ah, 022h
.h_ok:
    test dl, 1
    jz .h_r0
    ror ah, 1
    cmp al, INK_HATCH
    je .h_r0
    ror ah, 1
.h_r0:
    test ah, ch
    jnz .set
.clr:
    not ch
    and [di], ch
    jmp short .done
.set:
    or [di], ch
.done:
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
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
    push es

    cmp ax, bx
    jle .ord
    xchg ax, bx
.ord:
    cmp bx, 0
    jl .done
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
    mov si, ax                      ; SI = clipped x1, BX = clipped x2

    ; Select 8-bit fill pattern into [rcv_pat]
    mov al, [rcv_ink]
    cmp al, INK_BLACK
    jne .not_blk
    xor cl, cl
    jmp short .pat_ok
.not_blk:
    cmp al, INK_WHITE
    jne .not_wht
    mov cl, 0FFh
    jmp short .pat_ok
.not_wht:
    cmp al, INK_HATCH
    jne .is_dh
    mov cl, 0AAh
    test dl, 1
    jz .pat_ok
    mov cl, 055h
    jmp short .pat_ok
.is_dh:
    mov cl, 022h
    test dl, 1
    jz .pat_ok
    mov cl, 088h
.pat_ok:
    mov [rcv_pat], cl

    ; Row address DI = rc_band + (dx - rcv_y0) * 80
    mov ax, dx
    sub ax, [rcv_y0]
    call rcv_row_off
    mov di, ax
    add di, rc_band

    ; Byte indices AX = b1, DX = b2
    mov ax, si
    shr ax, 1
    shr ax, 1
    shr ax, 1
    mov dx, bx
    shr dx, 1
    shr dx, 1
    shr dx, 1
    add di, ax
    sub dx, ax                      ; DX = b2 - b1 (>= 0)
    push dx                         ; preserve byte span across mask shifts

    ; Left mask -> CH, Right mask -> [rcv_rmask]
    mov cx, si
    and cl, 7
    mov ch, 0FFh
    shr ch, cl

    mov cl, bl
    and cl, 7
    mov ah, 7
    sub ah, cl
    mov cl, ah
    mov bl, 0FFh
    shl bl, cl
    mov [rcv_rmask], bl

    pop dx                          ; DX = b2 - b1
    mov bl, [rcv_pat]

    test dx, dx
    jnz .multi
    and ch, [rcv_rmask]
    mov al, [di]
    mov ah, ch
    not ah
    and al, ah
    and ch, bl
    or al, ch
    mov [di], al
    jmp short .done

.multi:
    ; Left partial byte
    mov al, [di]
    mov ah, ch
    not ah
    and al, ah
    and ch, bl
    or al, ch
    mov [di], al
    inc di

    ; Middle whole bytes: count = (b2 - b1) - 1
    mov cx, dx
    dec cx
    jz .rbyte
    push ds
    pop es
    mov al, bl
    cld
    rep stosb

.rbyte:
    mov ch, [rcv_rmask]
    mov al, [di]
    mov ah, ch
    not ah
    and al, ah
    and ch, bl
    or al, ch
    mov [di], al

.done:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret

; -----------------------------------------------------------------------------
; rcv_rect_fill - clipped filled rectangle (AX=x1, BX=y1, CX=x2, DX=y2)
; preserves: AX, BX, CX, DX, SI, DI, BP, ES
; -----------------------------------------------------------------------------
rcv_rect_fill:
    push ax
    push bx
    push cx
    push dx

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
    ; loop y from bx to dx, calling rcv_hline(x1=ax, x2=cx, y=row)
    push dx                         ; y2
    mov dx, bx                      ; current y
    mov bx, cx                      ; x2
    pop cx                          ; y2
.lp:
    call rcv_hline
    inc dx
    cmp dx, cx
    jle .lp

.done:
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
    ; DI = |y2 - y1|, [rcv_lsy] = +1 or -1
    mov di, dx
    sub di, bx
    mov word [rcv_lsy], 1
    jns .dy_pos
    neg di
    mov word [rcv_lsy], -1
.dy_pos:
    ; Cur point: AX = x, DX = y (moved from BX)
    mov dx, bx

    cmp si, di
    jl .maj_y

    ; --- X-major Bresenham (SI = dx >= DI = dy) ---
    mov cx, si
    inc cx                          ; pixel count = dx + 1
    mov bp, di
    add bp, bp                      ; 2*dy
    mov [rcv_le1], bp
    sub bp, si                      ; err = 2*dy - dx
    mov bx, si
    add bx, bx
    mov [rcv_le2], bx               ; 2*dx
.lp_x:
    cmp dx, [rcv_y0]
    jl .sk_x
    cmp dx, [rcv_y1]
    jg .sk_x
    call rcv_pixel                  ; (AX, DX)
.sk_x:
    inc ax
    cmp bp, 0
    jl .nx_x
    add dx, [rcv_lsy]
    sub bp, [rcv_le2]
.nx_x:
    add bp, [rcv_le1]
    loop .lp_x
    jmp short .done

    ; --- Y-major Bresenham (DI = dy > SI = dx) ---
.maj_y:
    mov cx, di
    inc cx                          ; pixel count = dy + 1
    mov bp, si
    add bp, bp                      ; 2*dx
    mov [rcv_le1], bp
    sub bp, di                      ; err = 2*dx - dy
    mov bx, di
    add bx, bx
    mov [rcv_le2], bx               ; 2*dy
.lp_y:
    cmp dx, [rcv_y0]
    jl .sk_y
    cmp dx, [rcv_y1]
    jg .sk_y
    call rcv_pixel                  ; (AX, DX)
.sk_y:
    add dx, [rcv_lsy]
    cmp bp, 0
    jl .nx_y
    inc ax
    sub bp, [rcv_le2]
.nx_y:
    add bp, [rcv_le1]
    loop .lp_y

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
    jmp short .done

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
    ; For each y in SI..DI:
    ;   t = y - ty1
    ;   xl = tx1l + (tx2l - tx1l) * t / h
    ;   xr = tx1r + (tx2r - tx1r) * t / h
.row_lp:
    mov bp, si
    sub bp, [rcv_ty1]               ; BP = t

    mov ax, [rcv_tx2l]
    sub ax, [rcv_tx1l]
    imul bp                         ; DX:AX = (tx2l - tx1l) * t
    idiv word [rcv_th]
    add ax, [rcv_tx1l]
    push ax                         ; save xl

    mov ax, [rcv_tx2r]
    sub ax, [rcv_tx1r]
    imul bp
    idiv word [rcv_th]
    add ax, [rcv_tx1r]
    mov bx, ax                      ; BX = xr
    pop ax                          ; AX = xl
    mov dx, si                      ; DX = y
    call rcv_hline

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
