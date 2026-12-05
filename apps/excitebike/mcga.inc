; MCGA card side (SPEC.md 39.35.4).  The CGA back end (cga.inc) is shared whole, but an MCGA has neither
; the 6845 start address nor a 16KB wrap in B800, so the ring the engine writes is a RAM claim
; ([xm_rseg], [xc_vseg] points at it) and each frame is PRESENTED to the card here:
;
;   * a frame that scrolled (or the first, or a jump) copies the whole window.  The window is the
;     contiguous 8,000 bytes of each bank that start at ring offset 2S mod 8192 (a row is 80 bytes and
;     a column 2, so the 100-row window is linear in the ring), i.e. two word copies a bank, split where
;     the ring wraps;
;   * a frame that did not scroll copies only the boxes the engine wrote (xc_bd: ux0, uy0, W words,
;     H lines, buffer) and the HUD's four rows.  A box lies inside the window, so its screen column
;     is ux0 - S and it never wraps on the card; in the ring it can wrap, and is split there.
;
; Every copy is `rep movsw` RAM to B800, in chunks with the sub-tick clock sampled between (a whole
; window is longer than a sub-tick).  Nothing here writes a pixel twice and nothing writes the 6845.

XM_CHUNK        equ 256                 ; words a chunk: ~15k clocks at 60 a word, under a sub-tick

; DS = the package, ES = the card.  SI = ring offset, DI = card offset, CX = words
xm_cp:
.c:
    mov ax, cx
    cmp ax, XM_CHUNK
    jbe .l
    mov ax, XM_CHUNK
.l:
    sub cx, ax
    push cx
    mov cx, ax
    mov dx, [xm_rseg]
    push ds
    mov ds, dx
    rep movsw
    pop ds
    pop cx
    call xb_clk_sample
    or cx, cx
    jnz .c
    ret

; the bytes [AX, AX + CX) of both banks' window, to the card
xm_span:
    mov [xm_a], ax
    mov bx, [xc_new]
    shl bx, 1
    add bx, ax
    and bx, 1fffh                   ; the ring offset of the first byte
    mov [xm_ro], bx
    mov dx, 2000h
    sub dx, bx                      ; the bytes before the wrap
    cmp dx, cx
    jb .w
    mov dx, cx
.w:
    sub cx, dx
    shr dx, 1
    shr cx, 1
    mov [xm_n1], dx
    mov [xm_n2], cx
    xor ax, ax                      ; the bank's base
.bank:
    mov [xm_par], ax
    mov di, [xm_a]
    add di, ax
    mov si, [xm_ro]
    add si, ax
    mov cx, [xm_n1]
    call xm_cp
    mov si, [xm_par]
    mov cx, [xm_n2]
    call xm_cp
    mov ax, [xm_par]
    add ax, 2000h
    cmp ax, 4000h
    jb .bank
    ret

; the boxes of this frame (xc_bd), line by line
xm_boxes:
    xor bp, bp
.box:
    cmp bp, [xc_nbx]
    jae .out
    call xb_clk_sample
    mov si, bp
    mov cl, 4
    shl si, cl
    add si, xc_bd
    mov ax, [si + 2]                ; uy0
    mov bx, ax
    and bx, 1
    mov cl, 13
    shl bx, cl
    mov [xm_par], bx                ; the first line's bank
    shr ax, 1
    mov cx, 80
    mul cx                          ; AX = 80 x its row in the bank
    mov dx, [si]                    ; ux0
    shl dx, 1
    mov cx, ax
    add ax, dx
    and ax, 1fffh
    mov [xm_ro], ax                 ; ...its ring offset
    add cx, dx
    mov ax, [xc_new]
    shl ax, 1
    sub cx, ax
    mov [xm_so], cx                 ; ...and its card offset: the screen column is ux0 - S
    mov ax, [si + 4]
    mov [xm_w], ax
    mov ax, [si + 6]
    mov [xm_h], ax
    call xm_lines
    add bp, 1
    jmp .box
.out:
    ret

xm_lines:
.line:
    mov si, [xm_ro]
    mov di, [xm_so]
    mov ax, [xm_par]                ; 0 or 2000h
    add di, ax
    mov bx, [xm_w]
    mov cx, bx
    add cx, cx
    add cx, si                      ; the line's end in the bank
    add si, ax
    mov dx, [xm_rseg]
    cmp cx, 2000h
    ja .wrap
    mov cx, bx
    push ds
    mov ds, dx
    rep movsw
    pop ds
    jmp short .next
.wrap:
    mov cx, [xm_ro]
    neg cx
    add cx, 2000h
    shr cx, 1                       ; the words before the wrap
    sub bx, cx
    push ds
    mov ds, dx
    rep movsw
    mov si, ax                      ; the rest from the bank's start
    mov cx, bx
    rep movsw
    pop ds
.next:
    cmp word [xm_par], 0
    jne .odd
    mov word [xm_par], 2000h
    jmp short .cnt
.odd:
    mov word [xm_par], 0
    add word [xm_so], 80
    mov ax, [xm_ro]
    add ax, 80
    and ax, 1fffh
    mov [xm_ro], ax
.cnt:
    dec word [xm_h]
    jnz .line
    ret

; the card side of xc_xferp: the engine writes its boxes into the ring, then the frame is presented.
; DS = the package, ES = [xc_vseg] (the ring).
xm_xfer:
    call xc_xfer
    mov es, [xb_fsi + FSI_SEG]
    cld
    cmp word [xc_k], 0
    jne .win
    cmp byte [xc_full], 0
    jne .win
    call xm_boxes
    mov ax, 80 * 96                 ; the HUD's rows 96..99 of each bank
    mov cx, 80 * 4
    jmp xm_span
.win:
    xor ax, ax
    mov cx, 8000
    jmp xm_span
